import json
import os
import re
import time
import requests
from tqdm import tqdm


class BaiduNetdisk:
    """百度网盘 Web API 封装"""

    BASE_URL = "https://pan.baidu.com"
    USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )

    def __init__(self, config):
        cookies = config["cookies"]
        self.bduss = cookies.get("BDUSS", "")
        self.stoken = cookies.get("STOKEN", "")
        self.session = requests.Session()
        self.session.cookies.set("BDUSS", self.bduss)
        self.session.cookies.set("STOKEN", self.stoken)
        self.session.headers.update({"User-Agent": self.USER_AGENT})
        self._bdstoken = self.stoken

    def _request(self, method, endpoint, **kwargs):
        """统一请求方法"""
        url = f"{self.BASE_URL}{endpoint}"
        kwargs.setdefault("timeout", 30)
        resp = self.session.request(method, url, **kwargs)
        resp.raise_for_status()
        return resp

    def _api_get(self, endpoint, params=None):
        """调用 GET API"""
        if params is None:
            params = {}
        params.setdefault("bdstoken", self._bdstoken)
        resp = self._request("GET", endpoint, params=params)
        try:
            return resp.json()
        except json.JSONDecodeError:
            return {"errno": -1, "error_msg": f"非 JSON 响应: {resp.status_code}"}

    def check_login(self):
        """检查登录状态"""
        data = self._api_get("/api/quota")
        if data.get("errno") == 0:
            used = int(data.get("used", 0)) / (1024**3)
            total = int(data.get("total", 0)) / (1024**3)
            return True, f"已用 {used:.2f}G / 总共 {total:.2f}G"
        return False, data.get("error_msg", "未知错误")

    def list_files(self, remote_path, page=1, num=100):
        """
        列出远程目录中的文件
        返回: (文件列表, 是否有更多)
        """
        data = self._api_get("/api/list", params={
            "dir": remote_path,
            "order": "time",
            "desc": 1,
            "num": num,
            "page": page,
        })

        if data.get("errno") != 0:
            error_msg = data.get("error_msg", "未知错误")
            raise RuntimeError(f"列出目录失败: {error_msg} (errno={data.get('errno')})")

        entries = data.get("list", [])
        has_more = data.get("has_more", 0) == 1
        return entries, has_more

    def list_all_files(self, remote_path):
        """列出目录中的所有文件（自动翻页）"""
        all_entries = []
        page = 1
        while True:
            entries, has_more = self.list_files(remote_path, page=page)
            all_entries.extend(entries)
            if not has_more:
                break
            page += 1
            time.sleep(0.5)
        return all_entries

    def search_files(self, remote_path, keyword):
        """
        在远程目录中搜索文件
        百度网盘 API 的 search 接口搜索范围有限，这里用 list + 本地过滤
        """
        all_files = self.list_all_files(remote_path)
        results = []
        for f in all_files:
            name = f.get("server_filename", "")
            if keyword.lower() in name.lower():
                results.append(f)
        return results

    def download_file(self, remote_path, local_path, fs_id=None):
        """
        下载单个文件
        remote_path: 网盘中的文件完整路径
        local_path: 本地保存路径
        """
        local_dir = os.path.dirname(local_path)
        if local_dir:
            os.makedirs(local_dir, exist_ok=True)

        # 使用 d.pcs.baidu.com 直接下载
        from urllib.parse import quote
        encoded_path = quote(remote_path, safe="/")
        dlink = f"https://d.pcs.baidu.com/rest/2.0/pcs/file?method=download&app_id=250528&path={encoded_path}"

        existing_size = 0
        if os.path.exists(local_path):
            existing_size = os.path.getsize(local_path)

        headers = {}
        if existing_size > 0:
            headers["Range"] = f"bytes={existing_size}-"

        resp = self.session.get(dlink, headers=headers, stream=True, timeout=60)
        if resp.status_code == 416:
            return local_path
        if resp.status_code not in (200, 206):
            raise RuntimeError(f"下载失败: HTTP {resp.status_code}")

        total_size = existing_size + int(resp.headers.get("content-length", 0))
        mode = "ab" if existing_size else "wb"

        desc = os.path.basename(local_path)[:40]
        with open(local_path, mode) as f:
            with tqdm(
                total=total_size,
                initial=existing_size,
                unit="B",
                unit_scale=True,
                desc=desc,
            ) as pbar:
                for chunk in resp.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        pbar.update(len(chunk))

        return local_path

    def download_batch(self, files, local_dir, progress_callback=None):
        """
        批量下载文件
        files: [(remote_path, fs_id, filename), ...]
        返回: (成功列表, 失败列表)
        """
        success = []
        failed = []
        for i, (remote_path, fs_id, filename) in enumerate(files, 1):
            local_path = os.path.join(local_dir, filename)
            try:
                print(f"\n[{i}/{len(files)}] 下载: {filename}")
                self.download_file(remote_path, local_path, fs_id=fs_id)
                success.append((remote_path, filename))
                if progress_callback:
                    progress_callback(i, len(files), filename, "success")
            except Exception as e:
                print(f"  下载失败: {e}")
                failed.append((remote_path, filename, str(e)))
                if progress_callback:
                    progress_callback(i, len(files), filename, "failed")
            time.sleep(1)  # 避免触发风控
        return success, failed

    @staticmethod
    def format_size(size_bytes):
        """格式化文件大小"""
        for unit in ["B", "KB", "MB", "GB"]:
            if size_bytes < 1024:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024
        return f"{size_bytes:.1f} TB"

    @staticmethod
    def is_book_file(filename):
        """判断是否为书籍文件"""
        ext = filename.lower().split(".")[-1] if "." in filename else ""
        return ext in ("pdf", "epub", "mobi", "azw3", "djvu", "doc", "docx", "azw")


if __name__ == "__main__":
    # 测试用
    CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    nd = BaiduNetdisk(cfg)
    ok, msg = nd.check_login()
    print(f"登录状态: {'成功' if ok else '失败'} — {msg}")
