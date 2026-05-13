# Read Book — 百度网盘书籍自动获取与整理

从百度网盘自动获取书籍，智能去重、规范命名、按学科分类整理。

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置 Cookie
cp config.example.json config.json
# 编辑 config.json，填入你的 BDUSS 和 STOKEN（从浏览器 F12 → Cookies 获取）

# 3. 从网盘搜索/下载书籍
python main.py

# 4. 也可用百度网盘客户端下载后一键整理
python organize.py
```

## 功能

| 模块 | 功能 |
|------|------|
| `netdisk.py` | 百度网盘 API（列表/搜索/下载） |
| `organize.py` | 一键整理：去重 + 选格式 + 分类 + 命名 |
| `classifier.py` | 按学科自动分类（哲学/佛学/逻辑学/心理学等） |
| `recommender.py` | 基于阅读偏好推荐经典书籍 |
| `main.py` | 交互式 CLI |

## 整理规范

- **格式优先级**：epub > mobi > pdf（布局类如计算机/绘本除外）
- **智能去重**：同书多格式保留最佳版本，保留卷号区分多卷本
- **规范命名**：自动清理广告标签、统一作者格式
- **自动分类**：按 8 个学科分类（哲学/佛学/逻辑学/心理学/历史/文学/CS/自然科学）

## 注意事项

- 百度网盘普通用户下载限速约 50-400KB/s
- Cookie 有效期约 1-2 周，过期需重新获取
- 网盘内无法程序化移动/删除文件（百度限制），整理在本地完成
