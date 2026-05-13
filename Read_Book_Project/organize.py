"""
一键整理脚本：去重 + 选最佳格式 + 规范命名 + 自动分类
用法：把百度网盘客户端下载的整个 /图书 文件夹拖到 Read_Book 目录后运行
    python organize.py
"""
import os
import re
import json
import shutil
from collections import defaultdict

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")

with open(CONFIG_FILE, "r", encoding="utf-8") as f:
    config = json.load(f)

CATEGORIES = config.get("categories", {})

# 格式优先级（按分类不同）
# 默认：epub > mobi > azw3 > pdf
# 理工科/工具书：pdf > epub
TEXT_FIRST = {"epub", "mobi", "azw3"}
LAYOUT_FIRST = {"计算机科学", "自然科学", "词典工具书", "绘本"}

BOOK_EXTS = {".pdf", ".epub", ".mobi", ".azw3", ".djvu", ".azw"}

# ---- 规范命名 ----
def normalize_name(filename):
    """清理文件名：去广告标签、去重复作者、规范格式"""
    name, ext = os.path.splitext(filename)
    if ext.lower() not in BOOK_EXTS:
        return filename

    n = name
    # 去前缀分类标签
    n = re.sub(r'^(个人提升|科技科普|沟通表达|管理励志)\s*★.*?[—《]', '', n)
    # 去【】标签
    n = re.sub(r'【[^】]+】', '', n)
    # 去冗余括号
    n = re.sub(r'\([^)]{30,}\)', '', n)
    n = re.sub(r'（[^）]{30,}）', '', n)
    # 去 [美][英] 等国籍标记后再接作者
    n = re.sub(r'\[[美英法德日俄意加澳荷以印瑞芬挪丹西葡波捷土阿巴墨智]+?\]\s*', '', n)
    # 去文件名中的路径分隔符风险字符
    n = n.replace('/', '_').replace('\\', '_').replace(':', '：').replace('*', '')
    n = re.sub(r'\s+', ' ', n).strip()

    return (n + ext) if n else filename


# ---- 书名去重key ----
def book_key(name):
    """提取核心书名+卷号用于去重"""
    n = os.path.splitext(name)[0]
    n = re.sub(r'\s*[-–—].+$', '', n)
    n = re.sub(r'^\[.+?\]\s*', '', n)
    vols = re.findall(r'[第][\d一二三四五六七八九十]+[册卷集部]', n)
    vol_str = ''.join(vols) if vols else ''
    core = n[:30].strip().strip('—《》""'' ')
    return (core, vol_str)


# ---- 分类 ----
def classify(name):
    for cat, keywords in CATEGORIES.items():
        for kw in keywords:
            if kw.lower() in name.lower():
                return cat
    return "未分类"


# ---- 选最佳格式 ----
def pick_best(files, category):
    """同书多格式时选最佳版本"""
    if category in LAYOUT_FIRST:
        priority = {'.pdf': 4, '.djvu': 3, '.epub': 2, '.mobi': 1, '.azw3': 1, '.azw': 1}
    else:
        priority = {'.epub': 4, '.azw3': 3, '.mobi': 2, '.pdf': 1, '.djvu': 1, '.azw': 1}
    return max(files, key=lambda f: (priority.get(os.path.splitext(f)[1].lower(), 0), os.path.getsize(f)))


def main():
    # ---- 收集所有书籍文件 ----
    all_files = []
    for root, dirs, filenames in os.walk(BASE_DIR):
        # 跳过特殊目录
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('__pycache__',)]
        for f in filenames:
            ext = os.path.splitext(f)[1].lower()
            if ext in BOOK_EXTS:
                all_files.append(os.path.join(root, f))

    print(f"扫描到 {len(all_files)} 个书籍文件")

    # ---- 去重分组 ----
    groups = defaultdict(list)
    for filepath in all_files:
        fname = os.path.basename(filepath)
        key = book_key(fname)
        groups[key].append(filepath)

    keep = []
    remove = []
    for key, files in groups.items():
        if len(files) == 1:
            keep.append(files[0])
        else:
            # 用文件名判断分类（因为还没移）
            cat = classify(os.path.basename(files[0]))
            best = pick_best(files, cat)
            keep.append(best)
            for f in files:
                if f != best:
                    remove.append(f)

    print(f"去重后保留: {len(keep)} 本")
    print(f"删除重复: {len(remove)} 本")

    # ---- 删除重复 ----
    for f in remove:
        try:
            os.remove(f)
            # 清理空目录
            d = os.path.dirname(f)
            if d != BASE_DIR and not os.listdir(d):
                os.rmdir(d)
        except OSError:
            pass

    # ---- 分类 + 规范命名 + 移动 ----
    stats = defaultdict(int)
    for filepath in keep:
        fname = os.path.basename(filepath)
        new_name = normalize_name(fname)
        cat = classify(new_name)

        # 目标目录
        target_dir = os.path.join(BASE_DIR, cat)
        os.makedirs(target_dir, exist_ok=True)

        # 处理同名冲突
        target_path = os.path.join(target_dir, new_name)
        if os.path.abspath(filepath) == os.path.abspath(target_path):
            stats[cat] += 1
            continue

        counter = 1
        while os.path.exists(target_path):
            name, ext = os.path.splitext(new_name)
            target_path = os.path.join(target_dir, f"{name}_{counter}{ext}")
            counter += 1

        shutil.move(filepath, target_path)
        stats[cat] += 1

    # ---- 清理空目录 ----
    for root, dirs, files in os.walk(BASE_DIR, topdown=False):
        if root == BASE_DIR:
            continue
        if not os.listdir(root):
            try:
                os.rmdir(root)
            except OSError:
                pass

    # ---- 结果汇总 ----
    print(f"\n========== 整理完成 ==========")
    total = 0
    for cat in sorted(stats.keys(), key=lambda c: -stats[c]):
        count = stats[cat]
        total += count
        print(f"  {cat:10s} {count:4d} 本")
    print(f"  {'─' * 20}")
    print(f"  合计      {total:4d} 本")

    # 更新目录
    catalog = {"total": total, "by_category": {}}
    for cat in sorted(stats.keys()):
        cat_dir = os.path.join(BASE_DIR, cat)
        books = []
        if os.path.isdir(cat_dir):
            for f in sorted(os.listdir(cat_dir)):
                if os.path.splitext(f)[1].lower() in BOOK_EXTS:
                    size = os.path.getsize(os.path.join(cat_dir, f))
                    books.append({"name": f, "size": f"{size/1024/1024:.1f} MB"})
        catalog["by_category"][cat] = books

    catalog_path = os.path.join(BASE_DIR, "书架目录.json")
    with open(catalog_path, "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)
    print(f"\n书架目录已保存: 书架目录.json")


if __name__ == "__main__":
    main()
