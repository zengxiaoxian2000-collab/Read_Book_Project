import json
import os
import sys
import time

# 确保能找到同目录的模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 修复 Windows 终端中文显示问题
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from auth import setup_auth, validate_cookies, load_config, save_config
from netdisk import BaiduNetdisk
from classifier import BookClassifier
from recommender import BookRecommender, CLASSIC_RECOMMENDATIONS


CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")
BOOK_EXTS = {".pdf", ".epub", ".mobi", ".azw3", ".djvu", ".azw"}


def get_netdisk():
    """获取网盘客户端实例，如果 Cookie 无效则提示配置"""
    config = load_config()
    bduss = config.get("cookies", {}).get("BDUSS", "")
    stoken = config.get("cookies", {}).get("STOKEN", "")
    if not bduss or not stoken:
        print("未配置 Cookie，请先执行'配置 Cookie'")
        return None

    nd = BaiduNetdisk(config)
    valid, msg = nd.check_login()
    if not valid:
        print(f"Cookie 已失效: {msg}")
        print("请重新配置 Cookie")
        return None
    return nd


def menu_config():
    """Cookie / 设置管理"""
    while True:
        print("\n========== 配置管理 ==========")
        print("1. 设置 / 更新 Cookie")
        print("2. 修改共享文件夹路径")
        print("3. 查看当前配置")
        print("4. 编辑分类规则")
        print("0. 返回主菜单")

        choice = input("请选择: ").strip()

        if choice == "1":
            setup_auth()
        elif choice == "2":
            config = load_config()
            current = config["remote"]["shared_folder"]
            print(f"当前路径: {current}")
            new_path = input("输入新路径（留空不变）: ").strip()
            if new_path:
                config["remote"]["shared_folder"] = new_path
                save_config(config)
                print("已保存。")
        elif choice == "3":
            config = load_config()
            print(f"\n共享文件夹: {config['remote']['shared_folder']}")
            print(f"下载目录: {config['local']['download_dir']}")
            bduss = config["cookies"].get("BDUSS", "")
            stoken = config["cookies"].get("STOKEN", "")
            if bduss and stoken:
                valid, msg = validate_cookies(bduss, stoken)
                print(f"Cookie 状态: {'有效' if valid else '无效'} — {msg}")
            else:
                print("Cookie 状态: 未配置")
            cats = config.get("categories", {})
            print(f"分类规则: {len(cats)} 个类别")
            for cat, kws in cats.items():
                print(f"  {cat}: {', '.join(kws[:5])}{'...' if len(kws) > 5 else ''}")
        elif choice == "4":
            edit_categories()
        elif choice == "0":
            break


def edit_categories():
    """编辑分类规则"""
    config = load_config()
    cats = config.get("categories", {})

    while True:
        print("\n========== 编辑分类规则 ==========")
        for i, (cat, kws) in enumerate(cats.items(), 1):
            print(f"{i}. {cat}: {', '.join(kws)}")
        print("\na. 添加新类别")
        print("d. 删除类别")
        print("0. 返回")

        choice = input("请选择: ").strip()

        if choice == "0":
            break
        elif choice.lower() == "a":
            name = input("类别名称: ").strip()
            if name:
                kws = input("关键词（逗号分隔）: ").strip()
                cats[name] = [k.strip() for k in kws.split(",") if k.strip()]
                config["categories"] = cats
                save_config(config)
                print(f"已添加类别: {name}")
        elif choice.lower() == "d":
            idx = input("要删除的类别序号: ").strip()
            try:
                idx = int(idx) - 1
                cat_names = list(cats.keys())
                if 0 <= idx < len(cat_names):
                    del cats[cat_names[idx]]
                    config["categories"] = cats
                    save_config(config)
                    print("已删除。")
                else:
                    print("无效序号。")
            except ValueError:
                print("请输入数字。")
        else:
            try:
                idx = int(choice) - 1
                cat_names = list(cats.keys())
                if 0 <= idx < len(cat_names):
                    cat = cat_names[idx]
                    new_kws = input(f"{cat} 的新关键词（逗号分隔，留空不变）: ").strip()
                    if new_kws:
                        cats[cat] = [k.strip() for k in new_kws.split(",") if k.strip()]
                        config["categories"] = cats
                        save_config(config)
                        print(f"已更新 {cat}")
                else:
                    print("无效序号。")
            except ValueError:
                print("无效输入。")


def menu_browse():
    """浏览网盘文件库"""
    nd = get_netdisk()
    if not nd:
        return

    config = load_config()
    remote_path = config["remote"]["shared_folder"]

    print(f"\n正在加载目录: {remote_path}")
    try:
        entries, has_more = nd.list_files(remote_path, page=1, num=50)
    except Exception as e:
        print(f"加载失败: {e}")
        return

    if not entries:
        print("目录为空或路径不存在。")
        return

    # 分类统计
    total_files = 0
    total_dirs = 0
    total_size = 0
    book_count = 0

    print(f"\n========== {remote_path} ==========\n")

    for entry in entries:
        is_dir = entry.get("isdir", 0) == 1
        if is_dir:
            print(f"  [目录] {entry['server_filename']}")
            total_dirs += 1
        else:
            fname = entry["server_filename"]
            fsize = int(entry.get("size", 0))
            marker = " ★" if nd.is_book_file(fname) else ""
            print(f"  {fname} ({nd.format_size(fsize)}){marker}")
            total_files += 1
            total_size += fsize
            if nd.is_book_file(fname):
                book_count += 1

    print(f"\n共 {len(entries)} 项 ({total_dirs} 个目录, {total_files} 个文件, "
          f"{book_count} 本书籍, {nd.format_size(total_size)})")
    if has_more:
        print("（还有更多文件，使用搜索功能缩小范围）")


def menu_search_download():
    """搜索并下载书籍"""
    nd = get_netdisk()
    if not nd:
        return

    config = load_config()
    remote_path = config["remote"]["shared_folder"]
    local_dir = config["local"]["download_dir"]

    # 选择搜索方式
    print("\n========== 搜索下载 ==========")
    print("1. 按书名关键词搜索")
    print("2. 按文件类型筛选（如 pdf、epub）")
    print("3. 列出所有书籍文件")
    print("0. 返回")

    choice = input("请选择: ").strip()
    if choice == "0":
        return

    keyword = None
    file_type = None

    if choice == "1":
        keyword = input("请输入书名关键词: ").strip()
        if not keyword:
            print("关键词不能为空。")
            return
    elif choice == "2":
        file_type = input("请输入文件类型（pdf/epub/mobi/azw3 等）: ").strip().lower()
        if not file_type:
            print("文件类型不能为空。")
            return
    elif choice == "3":
        pass  # 列出所有
    else:
        return

    # 搜索
    print(f"\n正在搜索...")
    try:
        if keyword:
            results = nd.search_files(remote_path, keyword)
        else:
            all_files = nd.list_all_files(remote_path)
            if file_type:
                results = [f for f in all_files
                           if nd.is_book_file(f["server_filename"])
                           and f["server_filename"].lower().endswith(f".{file_type}")]
            else:
                results = [f for f in all_files if nd.is_book_file(f["server_filename"])]
    except Exception as e:
        print(f"搜索失败: {e}")
        return

    if not results:
        print("未找到匹配的书籍。")
        return

    # 显示结果
    print(f"\n找到 {len(results)} 本匹配的书籍:\n")
    for i, f in enumerate(results, 1):
        name = f["server_filename"]
        size = nd.format_size(int(f.get("size", 0)))
        print(f"  {i}. {name} ({size})")

    # 选择下载
    print("\n输入序号下载（多个用逗号分隔，如 1,3,5），输入 a 全部下载，0 返回")
    sel = input("请选择: ").strip()

    if sel == "0":
        return

    if sel.lower() == "a":
        selected = list(range(len(results)))
    else:
        try:
            selected = [int(x.strip()) - 1 for x in sel.split(",")]
        except ValueError:
            print("无效输入。")
            return

    # 准备下载列表
    download_list = []
    for idx in selected:
        if 0 <= idx < len(results):
            f = results[idx]
            download_list.append((
                f.get("path", f"{remote_path}/{f['server_filename']}"),
                f.get("fs_id"),
                f["server_filename"],
            ))

    if not download_list:
        print("没有选中任何文件。")
        return

    print(f"\n准备下载 {len(download_list)} 本书...")
    print("（普通用户下载限速约 50-100KB/s，大文件请耐心等待）\n")

    success, failed = nd.download_batch(download_list, local_dir)

    print(f"\n下载完成: 成功 {len(success)} 本, 失败 {len(failed)} 本")
    if failed:
        for _, name, err in failed:
            print(f"  失败: {name} — {err}")

    # 询问是否自动分类
    if success:
        auto = input("\n是否立即整理分类？(y/n): ").strip().lower()
        if auto == "y":
            classifier = BookClassifier()
            results = classifier.classify_all()
            classifier.print_summary(results)


def menu_classify():
    """整理本地书籍"""
    print("\n正在扫描书籍并分类整理...")
    classifier = BookClassifier()
    results = classifier.classify_all()
    classifier.print_summary(results)


def menu_recommend():
    """书籍推荐"""
    print("\n========== 书籍推荐 ==========")
    print("1. 基于本地偏好推荐经典书籍")
    print("2. 从网盘文件库中发现新书")
    print("3. 按学科浏览经典推荐")
    print("0. 返回")

    choice = input("请选择: ").strip()
    recommender = BookRecommender()

    if choice == "0":
        return

    if choice == "1":
        pref, total = recommender.analyze_preferences()
        print(f"\n当前书架共 {total} 本书")
        if pref:
            print("\n阅读偏好分布：")
            for cat, info in pref.items():
                bar = "█" * int(info["percent"] / 5)
                print(f"  {cat:8s} {info['count']:3d}本 ({info['percent']:5.1f}%) {bar}")

        print("\n基于你的偏好推荐以下经典书籍：")
        recs = recommender.recommend_classic()
        recommender.print_recommendations(recs)

    elif choice == "2":
        nd = get_netdisk()
        if not nd:
            return
        config = load_config()
        remote_path = config["remote"]["shared_folder"]

        print("\n正在分析网盘文件库...")
        candidates = recommender.recommend_from_netdisk(nd, remote_path)

        if not candidates:
            print("未发现新书推荐。")
            return

        print(f"\n发现 {len(candidates)} 本可能感兴趣的书：\n")
        for i, c in enumerate(candidates[:30], 1):
            print(f"  {i:2d}. [{c['category']}] {c['name']} ({c['size']})")

        if len(candidates) > 30:
            print(f"  ...还有 {len(candidates) - 30} 本")

        # 下载选择
        sel = input("\n输入序号下载（逗号分隔），0 返回: ").strip()
        if sel == "0" or not sel:
            return

        try:
            selected = [int(x.strip()) - 1 for x in sel.split(",")]
        except ValueError:
            print("无效输入。")
            return

        download_list = []
        for idx in selected:
            if 0 <= idx < len(candidates):
                c = candidates[idx]
                download_list.append((c["remote_path"], c["fs_id"], c["name"]))

        if download_list:
            local_dir = recommender.base_dir
            success, failed = nd.download_batch(download_list, local_dir)
            print(f"\n下载完成: 成功 {len(success)}, 失败 {len(failed)}")

    elif choice == "3":
        print("\n可选学科:")
        subjects = list(CLASSIC_RECOMMENDATIONS.keys())
        for i, s in enumerate(subjects, 1):
            print(f"  {i}. {s}")
        sel = input("\n请选择学科序号（回车查看全部）: ").strip()
        if sel:
            try:
                idx = int(sel) - 1
                if 0 <= idx < len(subjects):
                    recs = recommender.recommend_classic(subjects[idx])
                else:
                    recs = recommender.recommend_classic()
            except ValueError:
                recs = recommender.recommend_classic()
        else:
            recs = recommender.recommend_classic()
        recommender.print_recommendations(recs)


def menu_status():
    """查看下载/书架状态"""
    config = load_config()
    nd = get_netdisk()
    if nd:
        print("\n========== 网盘状态 ==========")
        ok, msg = nd.check_login()
        print(f"连接: {'正常' if ok else '异常'} — {msg}")
    else:
        print("\n[网盘未连接，请先配置 Cookie]")

    print("\n========== 本地书架 ==========")
    recommender = BookRecommender()
    pref, total = recommender.analyze_preferences()
    print(f"总计: {total} 本书\n")
    if pref:
        for cat, info in pref.items():
            print(f"  {cat:10s} {info['count']:3d}本")
    else:
        print("  书架空空，开始下载吧！")

    # 统计各格式数量
    ext_stats = {}
    local_dir = config["local"]["download_dir"]
    for entry in os.scandir(local_dir):
        if entry.is_file():
            ext = os.path.splitext(entry.name)[1].lower()
            if ext in BOOK_EXTS:
                ext_stats[ext] = ext_stats.get(ext, 0) + 1
    if ext_stats:
        print("\n格式分布:")
        for ext, count in sorted(ext_stats.items()):
            print(f"  {ext:8s} {count}本")


def main():
    while True:
        print("\n========================================")
        print("   百度网盘书籍下载与管理工具")
        print("========================================")
        print("1. 配置 Cookie / 设置")
        print("2. 浏览网盘文件库")
        print("3. 搜索并下载书籍")
        print("4. 自动整理本地书籍（分类）")
        print("5. 书籍推荐")
        print("6. 查看状态")
        print("0. 退出")
        print("========================================")

        choice = input("请选择: ").strip()

        if choice == "0":
            print("再见！")
            break
        elif choice == "1":
            menu_config()
        elif choice == "2":
            menu_browse()
        elif choice == "3":
            menu_search_download()
        elif choice == "4":
            menu_classify()
        elif choice == "5":
            menu_recommend()
        elif choice == "6":
            menu_status()
        else:
            print("无效选项，请重新输入。")


if __name__ == "__main__":
    main()
