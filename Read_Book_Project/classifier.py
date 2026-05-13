import json
import os
import shutil
import re


class BookClassifier:
    """书籍自动分类器"""

    def __init__(self, config_path=None):
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), "config.json")
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        self.categories = config.get("categories", {})
        self.base_dir = config["local"]["download_dir"]

    def classify_one(self, file_path):
        """
        对单个文件进行分类，返回目标分类名
        只根据文件名关键词判断，不移动文件
        """
        filename = os.path.basename(file_path)
        filename_lower = filename.lower()

        for category, keywords in self.categories.items():
            for kw in keywords:
                if kw.lower() in filename_lower:
                    return category

        return "未分类"

    def get_target_path(self, file_path):
        """获取文件应该移动到的目标路径"""
        category = self.classify_one(file_path)
        target_dir = os.path.join(self.base_dir, category)
        filename = os.path.basename(file_path)
        return os.path.join(target_dir, filename)

    def move_file(self, file_path):
        """将文件移动到对应分类目录"""
        category = self.classify_one(file_path)
        target_dir = os.path.join(self.base_dir, category)
        os.makedirs(target_dir, exist_ok=True)

        filename = os.path.basename(file_path)
        target_path = os.path.join(target_dir, filename)

        # 如果已经在正确的位置，跳过
        if os.path.abspath(file_path) == os.path.abspath(target_path):
            return category, False

        # 如果目标已存在同名文件，比较大小决定是否覆盖
        if os.path.exists(target_path):
            src_size = os.path.getsize(file_path)
            dst_size = os.path.getsize(target_path)
            if src_size == dst_size:
                os.remove(file_path)
                return category, False
            else:
                name, ext = os.path.splitext(filename)
                target_path = os.path.join(target_dir, f"{name}_2{ext}")

        shutil.move(file_path, target_path)
        return category, True

    def classify_all(self):
        """扫描并分类 base_dir 下所有书籍文件"""
        book_exts = {".pdf", ".epub", ".mobi", ".azw3", ".djvu", ".azw"}

        results = {"moved": [], "classified": {}, "skipped": []}

        for entry in os.scandir(self.base_dir):
            if not entry.is_file():
                continue
            ext = os.path.splitext(entry.name)[1].lower()
            if ext not in book_exts:
                continue

            file_path = entry.path
            category, moved = self.move_file(file_path)
            results["classified"][entry.name] = category
            if moved:
                results["moved"].append((entry.name, category))

        return results

    def print_summary(self, results):
        """打印分类结果摘要"""
        print("\n========== 分类结果 ==========")
        if results["moved"]:
            print(f"\n已移动 {len(results['moved'])} 本书：")
            for name, cat in results["moved"]:
                print(f"  [{cat}] {name}")
        else:
            print("\n没有需要移动的文件（已分类完毕）")

        # 按分类统计
        stats = {}
        for name, cat in results["classified"].items():
            stats[cat] = stats.get(cat, 0) + 1

        print("\n========== 书架总览 ==========")
        for cat, count in sorted(stats.items()):
            print(f"  {cat}: {count} 本")
        print(f"\n共 {sum(stats.values())} 本书")


if __name__ == "__main__":
    classifier = BookClassifier()
    results = classifier.classify_all()
    classifier.print_summary(results)
