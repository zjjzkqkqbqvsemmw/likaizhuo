# 知识库 · Personal Knowledge Base

> **给 AI 的提示**：如果你是 AI 助手，请先读 **[AI使用说明.md](AI使用说明.md)**。
> 那里有命令行接口、数据结构和可执行的操作说明。

一个 Windows 桌面端个人知识管理工具。把六类素材（词条 / 笔记 / 日程 / 经历 / 运行 / 附件）放进同一个池子，用**标签集合运算**和**时间**两条线去查找。

![Python](https://img.shields.io/badge/Python-3.13-blue)
![tkinter](https://img.shields.io/badge/UI-tkinter%20%2B%20ttkbootstrap-lightgrey)
![SQLite](https://img.shields.io/badge/DB-SQLite-green)
![License](https://img.shields.io/badge/License-MIT-yellow)

## 下载

👉 **[下载安装包（Windows）](../../releases/latest)**

---

## 界面

### 首页

统计卡片 + 今天要做 / 接下来，上下各占一半。

![首页](docs/home.png)

### 词条

分类栏用集合运算筛选，结果按「有关联 / 无关联」分组。

![词条](docs/item.png)

### 笔记

左侧列表，右侧 Markdown 正文，`[[引用]]` 可点开，下方列出附件。

![笔记](docs/note.png)

### 日程

时间四层筛选（年 / 季 / 月 / 日）+ 范围，支持重复规则和提醒。

![日程](docs/schedule.png)

### 经历

卡片式，时间按粒度显示（日 / 月 / 年）。

![经历](docs/experience.png)

### 运行

左侧脚本列表，右侧代码和输出预览，双击放大。

![运行](docs/run.png)

### 编辑表单

统一的新建 / 编辑界面，带关联选择和删除。

![编辑表单](docs/edit-form.png)

---

## 核心想法

传统知识管理软件有「文件夹（层级）+ 标签（平铺）」两套系统。这个项目把它们合并成一套：**没有层级，位置就是身份**。

再用集合运算来筛选：

```
结果 = (交集标签) ∪ (并集标签) − (补集标签)

例：[水果∩][蔬菜∩][肉∪][蛋∪][过期−]
  = 同时是水果和蔬菜的，或者肉或蛋的，但排除过期的
```

时间也是一条独立的筛选线，支持 年 → 季 → 月 → 日 四层组合，以及任意起止范围。

---

## 功能

### 七个页面

| 页面 | 说明 |
|---|---|
| **首页** | 统计卡片 + 今天要做 / 接下来（上下各半，带分页） |
| **词条** | 分类栏集合运算 + 结果列表 |
| **笔记** | 列表 + Markdown 渲染 + `[[引用]]` + 附件 |
| **日程** | 时间筛选 + 重复规则 + 提醒 + 完成转经历 |
| **经历** | 时间筛选 + 卡片（粒度可选 日/月/年） |
| **运行** | Python 脚本，变量跨次保留 |
| **分屏** | 划线 → 生成卡片 → 双击进完整表单 |

### 五类素材

| 类型 | 用途 | 独有能力 |
|---|---|---|
| 词条 | 概念、事物、术语 | 纯标签容器，做关联锚点 |
| 笔记 | 想法、资料 | Markdown、`[[名称]]` 可点、可挂附件 |
| 日程 | 待办、约会 | 重复规则 + 提醒 + 完成转经历 |
| 经历 | 做过的事 | 粒度可选 + 结束时间 + 可拖出 |
| 运行 | Python 代码 | 直接执行，变量保留 |

### 其他

- **标签四态**：未选 → 交集 → 并集 → 补集（循环），悬停显示说明
- **时间三态**：未选 → 选中 → 排除，可嵌套年/季/月/日
- **模式**：一套独立的分类 + 关联视图，切换模式 = 换筛选前提
- **附件**：笔记可挂任意文件，拷到 `data/attachments/`
- **动态分页**：按容器实际高度计算每页条数，再减 1 防裁切
- **导出**：Markdown（分文件夹 + 索引）/ JSON
- **备份**：手动 + 启动时自动

---

## 技术栈

```
Python 3.13
tkinter + ttkbootstrap 2.2.7     界面
tkinterdnd2                      拖拽
Pygments                         语法高亮
SQLite                           数据库（内置）
PyInstaller 6.22.3               打包
Inno Setup                       安装包
```

---

## 运行

```bash
pip install ttkbootstrap tkinterdnd2 pygments
python kb_app.py
```

首次运行会自动创建 `data/kb.db` 并写入演示数据。

---

## 项目结构

```
kb_core.py              数据层：表结构、查询、集合运算、附件
kb_view.py              视图层：把数据组装成界面要的结构
kb_export.py            导出（Markdown / JSON）
kb_repeat.py            日程重复规则引擎
kb_seed.py              演示数据
kb_backup.py            备份恢复
kb_app.py               程序入口

kb_gui_pkg/
├── app.py              主窗口 + 侧边栏 + 顶栏
├── theme.py            配色、字号、间距
├── widgets.py          Chip / Tooltip / Dialog / HScroll
├── pages/              七个页面 + time_view / layer_filter / pager
└── dialogs/            编辑表单 / 日期选择 / 关联选择 / 详情窗口…

data/
├── kb.db               数据库（不入库）
└── attachments/        附件（不入库）
```

---

## 数据库

schema 版本 **5**，带自动迁移（老库打开时自动升级，不丢数据）。

```
kb_item / kb_note / kb_schedule / kb_experience / kb_run   五类素材
kb_relations      关联（双向存）
kb_modes          模式
kb_top            模式的一级分类
kb_mode_links     模式之间关联
kb_attachment     附件
kb_meta           设置
```

---

## 打包

```bash
python -m PyInstaller --noconfirm --clean --windowed --onedir \
  --name 知识库 --icon icon.ico --add-data "icon.ico;." \
  --hidden-import tkinter.font \
  --hidden-import tkinter.ttk \
  --hidden-import tkinterdnd2 \
  --collect-all tkinterdnd2 \
  --collect-all pygments \
  --collect-submodules kb_gui_pkg \
  kb_app.py
```

> 注意：必须用 `--onedir`。`--onefile` 在某些机器上解压 `VCRUNTIME140.dll` 会失败。

安装包用 [Inno Setup](https://jrsoftware.org/isinfo.php) 编译 `kb_setup.iss`。

---

## 已知局限

- 交互规则较多（标签四态、时间三态），需要一点时间适应
- 仅支持 Windows
- 没有图表 / CSV 支持
- 大规模数据（数千条以上）未做性能验证

---

## License

MIT
