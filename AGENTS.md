# AGENTS.md

如果你是 AI 助手，在修改这个项目之前，请先读：

- **[AI使用说明.md](AI使用说明.md)** — 命令行接口、数据结构、可执行的操作
- **[README.md](README.md)** — 项目概述、技术栈、如何运行

## 一句话说明

个人素材管理系统。六类素材（词条 / 笔记 / 日程 / 经历 / 运行 / 附件）放在同一个池子里，用标签集合运算和时间筛选。

## 关键约定

- 数据在 `data/kb/`，每张表一个文件夹，里面有 `.db`
- 界面版 `知识库.exe`，命令行版 `知识库_cli.exe`，共用同一份数据
- 六类素材之间名字不能重复
- 关联是双向的，存在 `kb_relations`
- 每次修改/删除前会自动存快照到 `kb_backup`

## 改代码前

```bash
python tests/_test_xxx.py     # 跑对应测试
```

全量测试：遍历 `tests/_test_*.py`。

## 打包

```bash
# 界面版
python -m PyInstaller --noconfirm --clean --windowed --onedir \
  --name 知识库 --icon icon.ico --add-data "icon.ico;." \
  --hidden-import tkinter.font --hidden-import tkinter.ttk \
  --hidden-import tkinterdnd2 --collect-all tkinterdnd2 \
  --collect-all pygments --collect-submodules kb_gui_pkg kb_app.py

# 命令行版
python -m PyInstaller --noconfirm --clean --console --onedir \
  --name 知识库_cli --icon icon.ico \
  --collect-submodules kb_gui_pkg kb_cli_app.py
```
