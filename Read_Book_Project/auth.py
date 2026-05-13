import json
import os
import requests

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")


def load_config():
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_config(config):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def print_cookie_guide():
    print("""
╔══════════════════════════════════════════════════════════════╗
║          如何获取百度网盘 Cookie（BDUSS 和 STOKEN）           ║
╠══════════════════════════════════════════════════════════════╣
║                                                            ║
║  1. 打开浏览器，访问 pan.baidu.com 并登录你的百度账号         ║
║                                                            ║
║  2. 按 F12 打开开发者工具                                    ║
║                                                            ║
║  3. 点击 "Application"（应用程序）标签                        ║
║     - 左侧找到 "Cookies" → 点击 "https://pan.baidu.com"     ║
║                                                            ║
║  4. 在右侧列表中找到 BDUSS，双击 Value 列复制其值              ║
║     - BDUSS 是一长串以特定字符开头的字符串                     ║
║                                                            ║
║  5. 同样找到 STOKEN，复制其值                                 ║
║     - STOKEN 是一串 32 位的十六进制字符                       ║
║                                                            ║
║  注意：Cookie 约 1-2 周后会过期，需要重新获取                   ║
║                                                            ║
╚══════════════════════════════════════════════════════════════╝
""")


def validate_cookies(bduss, stoken):
    """验证 Cookie 是否有效，返回 (是否有效, 用户名或错误信息)"""
    try:
        cookies = {"BDUSS": bduss, "STOKEN": stoken}
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        resp = requests.get(
            "https://pan.baidu.com/api/quota",
            cookies=cookies,
            headers=headers,
            params={"bdstoken": stoken},
            timeout=15,
        )
        data = resp.json()
        if data.get("errno") == 0:
            used = int(data.get("used", 0)) / (1024**3)
            total = int(data.get("total", 0)) / (1024**3)
            return True, f"已用 {used:.1f}G / 总共 {total:.1f}G"
        else:
            return False, f"API 返回错误: errno={data.get('errno')}"
    except requests.RequestException as e:
        return False, f"网络请求失败: {e}"
    except json.JSONDecodeError:
        return False, "响应解析失败，Cookie 可能已失效"


def setup_auth():
    """交互式配置 Cookie"""
    config = load_config()
    current_bduss = config.get("cookies", {}).get("BDUSS", "")
    current_stoken = config.get("cookies", {}).get("STOKEN", "")

    if current_bduss and current_stoken:
        print("当前已有 Cookie 配置")
        valid, msg = validate_cookies(current_bduss, current_stoken)
        if valid:
            print(f"  [有效] {msg}")
            choice = input("是否重新配置？(y/n): ").strip().lower()
            if choice != "y":
                return True
        else:
            print(f"  [无效] {msg}")
            print("需要重新配置。")

    print_cookie_guide()

    while True:
        bduss = input("请输入 BDUSS：").strip()
        stoken = input("请输入 STOKEN：").strip()

        if not bduss or not stoken:
            print("BDUSS 和 STOKEN 不能为空，请重新输入。")
            continue

        print("正在验证 Cookie...")
        valid, msg = validate_cookies(bduss, stoken)
        if valid:
            print(f"验证成功！网盘信息: {msg}")
            config["cookies"]["BDUSS"] = bduss
            config["cookies"]["STOKEN"] = stoken
            save_config(config)
            print("Cookie 已保存到 config.json")
            return True
        else:
            print(f"验证失败: {msg}")
            retry = input("是否重新输入？(y/n): ").strip().lower()
            if retry != "y":
                return False


if __name__ == "__main__":
    setup_auth()
