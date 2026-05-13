"""批量下载脚本：下载中途可随时 Ctrl+C 中断，下次运行自动跳过已下载的"""
import json
import os
import sys
import time
import signal
from netdisk import BaiduNetdisk
from classifier import BookClassifier

CATALOG_FILE = os.path.join(os.path.dirname(__file__), "图书目录.json")
PROGRESS_FILE = os.path.join(os.path.dirname(__file__), "下载进度.json")
LOCAL_DIR = "C:/Users/23204/Desktop/Read_Book"

interrupted = False

def on_interrupt(sig, frame):
    global interrupted
    interrupted = True
    print("\n\n正在安全退出...")

signal.signal(signal.SIGINT, on_interrupt)

def load_progress():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"downloaded": [], "failed": [], "current_index": 0}

def save_progress(progress):
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(progress, f, ensure_ascii=False, indent=2)

def main():
    # 加载目录
    with open(CATALOG_FILE, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    # 加载配置
    with open(os.path.join(os.path.dirname(__file__), "config.json"), "r", encoding="utf-8") as f:
        config = json.load(f)

    nd = BaiduNetdisk(config)
    classifier = BookClassifier()
    progress = load_progress()

    # 收集所有待下载书目
    all_books = []
    for cat, books in catalog["by_category"].items():
        for b in books:
            all_books.append({**b, "category": cat})

    # 跳过已下载
    downloaded_names = set(progress["downloaded"])
    pending = [b for b in all_books if b["name"] not in downloaded_names]

    if not pending:
        print("所有书籍已下载完毕！")
        return

    print(f"待下载: {len(pending)} 本")
    print(f"已下载: {len(progress['downloaded'])} 本")
    if progress["failed"]:
        print(f"之前失败: {len(progress['failed'])} 本")

    total_size = sum(b.get("size_bytes", 0) for b in pending)
    print(f"剩余大小: {BaiduNetdisk.format_size(total_size)}")
    print(f"\n按 Ctrl+C 可随时中断，下次运行自动续传\n")

    start_time = time.time()
    downloaded_size = 0

    for i, book in enumerate(pending):
        if interrupted:
            break

        name = book["name"]
        remote_path = book["path"]
        local_path = os.path.join(LOCAL_DIR, name)
        size_str = book.get("size", "?")
        cat = book["category"]

        # 跳过已存在的文件
        if os.path.exists(local_path):
            print(f"[{i+1}/{len(pending)}] 已存在，跳过: {name[:50]}")
            progress["downloaded"].append(name)
            save_progress(progress)
            continue

        print(f"\n[{i+1}/{len(pending)}] [{cat}] {name[:60]} ({size_str})")

        try:
            # 创建临时下载目录
            tmp_dir = os.path.join(LOCAL_DIR, ".tmp")
            os.makedirs(tmp_dir, exist_ok=True)
            tmp_path = os.path.join(tmp_dir, name)

            nd.download_file(remote_path, tmp_path)

            # 移动到最终位置
            final_path = os.path.join(LOCAL_DIR, name)
            if os.path.exists(final_path):
                os.remove(final_path)
            os.rename(tmp_path, final_path)

            # 自动分类
            assigned_cat = classifier.classify_one(final_path)
            classifier.move_file(final_path)
            print(f"  -> [{assigned_cat}] 分类完成")

            progress["downloaded"].append(name)
            downloaded_size += book.get("size_bytes", 0)

        except Exception as e:
            print(f"  -> 下载失败: {e}")
            progress["failed"].append({"name": name, "error": str(e)})

        save_progress(progress)
        time.sleep(0.5)

    elapsed = time.time() - start_time
    print(f"\n========== 本次完成 ==========")
    print(f"用时: {elapsed/3600:.1f} 小时")
    print(f"本次下载: {len(progress['downloaded']) - len(downloaded_names)} 本")
    print(f"累计成功: {len(progress['downloaded'])} 本")
    if progress["failed"]:
        print(f"失败: {len(progress['failed'])} 本")

    # 最终分类整理
    print("\n最终分类整理...")
    results = classifier.classify_all()
    classifier.print_summary(results)


if __name__ == "__main__":
    main()
