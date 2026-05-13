import json
import os
from classifier import BookClassifier


# 各学科经典入门/必读书籍推荐
CLASSIC_RECOMMENDATIONS = {
    "哲学": [
        ("《西方哲学史》", "伯特兰·罗素", "哲学通史的最佳入门，文笔流畅"),
        ("《理想国》", "柏拉图", "西方哲学源头，对话体的经典"),
        ("《纯粹理性批判》", "康德", "近代哲学的高峰"),
        ("《存在与时间》", "海德格尔", "存在主义奠基之作"),
        ("《悲剧的诞生》", "尼采", "尼采思想的起点"),
        ("《哲学的故事》", "威尔·杜兰特", "哲学科普经典，适合入门"),
    ],
    "佛学": [
        ("《金刚经》", "鸠摩罗什译", "大乘佛教核心经典"),
        ("《心经》", "玄奘译", "般若智慧的精髓"),
        ("《六祖坛经》", "惠能", "禅宗根本经典"),
        ("《正见：佛陀的证悟》", "宗萨蒋扬钦哲仁波切", "现代视角理解佛法"),
        ("《思辨的禅趣》", "熊逸", "以理性思辨角度解读禅宗"),
    ],
    "逻辑学": [
        ("《逻辑学导论》", "欧文·M.柯匹", "最经典的逻辑学教材"),
        ("《批判性思维》", "布鲁克·诺埃尔·摩尔", "实用批判性思维训练"),
        ("《如何阅读一本书》", "莫提默·J.艾德勒", "阅读方法论经典"),
        ("《简单的逻辑学》", "D.Q.麦克伦尼", "逻辑学入门小册子"),
    ],
    "心理学": [
        ("《思考，快与慢》", "丹尼尔·卡尼曼", "行为经济学/认知心理学经典"),
        ("《社会性动物》", "阿伦森", "社会心理学最佳入门"),
        ("《自卑与超越》", "阿德勒", "个体心理学经典"),
        ("《心流》", "米哈里·契克森米哈赖", "最优体验心理学"),
    ],
    "计算机科学": [
        ("《深入理解计算机系统》", "Randal E. Bryant", "CS经典教材 CSAPP"),
        ("《算法导论》", "CLRS", "算法圣经"),
        ("《Python编程：从入门到实践》", "Eric Matthes", "Python最佳入门"),
    ],
    "历史": [
        ("《人类简史》", "尤瓦尔·赫拉利", "大历史视角的畅销书"),
        ("《万历十五年》", "黄仁宇", "大历史观的经典之作"),
        ("《枪炮、病菌与钢铁》", "贾雷德·戴蒙德", "人类社会发展史"),
    ],
    "文学": [
        ("《百年孤独》", "加西亚·马尔克斯", "魔幻现实主义巅峰"),
        ("《1984》", "乔治·奥威尔", "反乌托邦经典"),
        ("《围城》", "钱钟书", "中国现代文学经典"),
    ],
    "自然科学": [
        ("《时间简史》", "霍金", "宇宙学科普经典"),
        ("《自私的基因》", "理查德·道金斯", "演化生物学经典"),
        ("《从一到无穷大》", "G.伽莫夫", "科学思维经典科普"),
    ],
}


class BookRecommender:
    """书籍推荐系统"""

    def __init__(self, config_path=None):
        if config_path is None:
            config_path = os.path.join(os.path.dirname(__file__), "config.json")
        self.classifier = BookClassifier(config_path)
        self.base_dir = self.classifier.base_dir

    def _iter_books(self):
        """递归遍历所有书籍文件"""
        for root, dirs, files in os.walk(self.base_dir):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for name in files:
                ext = os.path.splitext(name)[1].lower()
                if ext in (".pdf", ".epub", ".mobi", ".azw3", ".djvu", ".azw"):
                    yield os.path.join(root, name)

    def analyze_preferences(self):
        """分析本地书籍偏好，返回各分类占比"""
        stats = {}
        total = 0
        for filepath in self._iter_books():
            cat = self.classifier.classify_one(filepath)
            stats[cat] = stats.get(cat, 0) + 1
            total += 1

        # 计算占比
        preference = {}
        for cat, count in sorted(stats.items(), key=lambda x: -x[1]):
            preference[cat] = {"count": count, "percent": count / total * 100 if total else 0}

        return preference, total

    def recommend_from_netdisk(self, netdisk, remote_path):
        """从网盘文件库中推荐未下载的书"""
        preference, _ = self.analyze_preferences()

        # 获取已下载的书名关键词
        local_titles = set()
        for filepath in self._iter_books():
            name = os.path.splitext(os.path.basename(filepath))[0].lower()
            local_titles.add(name[:20])

        # 列出网盘中的书籍
        try:
            all_files = netdisk.list_all_files(remote_path)
        except Exception as e:
            print(f"无法访问网盘: {e}")
            return []

        # 筛选书籍文件，排除已下载的
        candidates = []
        for f in all_files:
            name = f.get("server_filename", "")
            if not netdisk.is_book_file(name):
                continue
            name_key = os.path.splitext(name)[0].lower()[:20]
            if name_key not in local_titles:
                cat = self.classifier.classify_one(name)
                candidates.append({
                    "name": name,
                    "fs_id": f.get("fs_id"),
                    "remote_path": f.get("path", ""),
                    "size": netdisk.format_size(int(f.get("size", 0))),
                    "category": cat,
                })

        # 按偏好排序：用户偏好的分类排在前面
        pref_order = list(preference.keys())
        if "未分类" not in pref_order:
            pref_order.append("未分类")

        def sort_key(item):
            cat = item["category"]
            try:
                return pref_order.index(cat)
            except ValueError:
                return len(pref_order)

        candidates.sort(key=sort_key)
        return candidates

    def recommend_classic(self, subject=None):
        """推荐经典书籍，可指定学科或全部推荐"""
        if subject and subject in CLASSIC_RECOMMENDATIONS:
            return {subject: CLASSIC_RECOMMENDATIONS[subject]}

        # 基于用户偏好排序推荐
        preference, _ = self.analyze_preferences()
        result = {}
        if "未分类" in preference:
            del preference["未分类"]

        # 先推荐用户已有偏好的领域
        for cat in preference:
            if cat in CLASSIC_RECOMMENDATIONS:
                result[cat] = CLASSIC_RECOMMENDATIONS[cat]

        # 再补上没有偏好的领域
        for cat in CLASSIC_RECOMMENDATIONS:
            if cat not in result:
                result[cat] = CLASSIC_RECOMMENDATIONS[cat]

        return result

    def print_recommendations(self, recommendations):
        """格式化打印推荐结果"""
        print("\n========== 书籍推荐 ==========\n")
        for subject, books in recommendations.items():
            print(f"【{subject}】")
            for title, author, desc in books:
                print(f"  {title} — {author}")
                print(f"    {desc}")
            print()


if __name__ == "__main__":
    r = BookRecommender()

    # 分析偏好
    pref, total = r.analyze_preferences()
    print(f"当前共有 {total} 本书\n")
    print("阅读偏好分布：")
    for cat, info in pref.items():
        print(f"  {cat}: {info['count']}本 ({info['percent']:.0f}%)")

    # 经典推荐
    recs = r.recommend_classic()
    r.print_recommendations(recs)
