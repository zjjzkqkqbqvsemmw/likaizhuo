# 知识库 · AI 使用说明

> 给 AI 或脚本看的文档。说明这个软件能做什么、怎么调用、数据长什么样。

---

## 一、这是什么

一个本地的个人素材管理系统。六类素材放在一个池子里，用标签集合运算和时间去筛选。

```
界面版    知识库.exe        人用
命令行版  知识库_cli.exe    AI / 脚本用
```

两种版本共用同一份数据（`data/kb/`）。

---

## 二、命令行接口

### 调用方式

```bash
知识库_cli.exe <命令> [参数] [--json]
```

> **重要（本机路径）**：要读写正式库，必须用已安装的程序：
> `%LOCALAPPDATA%\Programs\知识库\知识库_cli.exe`
> 程序会读自己所在目录的 `data/`。**不要**运行源码工作区里的
> `发行版\知识库_cli.exe`、`dist\知识库_cli\知识库_cli.exe` 或 `build\...` 副本——
> 它们各自带一份空 `data/`，读出来是 0 条素材、0 个模式。

`--json` 让输出变成标准 JSON，方便程序解析。

### 命令一览

| 命令 | 作用 | 例子 |
|---|---|---|
| `--stats` | 统计各类型数量 | `知识库_cli.exe --stats --json` |
| `--query "关键词"` | 搜索（名称/正文/时间） | `--query "装修"` |
| `--list <类型>` | 列出某类全部素材 | `--list item` |
| `--get <key>` | 看一条的完整信息 | `--get item:1` |
| `--add-<类型> "名称" "正文"` | 新增 | `--add-note "标题" "内容"` |
| `--edit <key> --name "新名"` | 修改（也可 --content / --time） | `--edit item:1 --name "水果类"` |
| `--delete <key>` | 删除 | `--delete item:1` |
| `--link <key1> <key2>` | 建立关联 | `--link item:1 note:2` |
| `--unlink <key1> <key2>` | 解除关联 | `--unlink item:1 note:2` |
| `--help` | 看帮助 | |

**`--add-` 后面的类型可以是：**

```
item（词条） / note（笔记） / schedule（日程）
experience（经历） / run（运行） / attach（附件）
也可以用中文：词条 / 笔记 / 日程 / 经历 / 运行 / 附件
```

### key 的格式

```
item:1      第 1 个词条
note:3      第 3 条笔记
schedule:2  第 2 个日程
```

**类型:编号**

### 输出示例

```bash
$ 知识库_cli.exe --get item:2 --json
{
  "key": "item:2",
  "type": "词条",
  "name": "水果",
  "content": "",
  "time": "",
  "relations": "甜,苹果,葡萄,食物,香蕉",
  "updated_at": "2026-12-07 10:00:00",
  "initial": "sg"
}
```

**字段说明：**

```
key         唯一标识
type        素材类型（中文）
name        名称
content     正文
time        时间
relations   关联的词条名（逗号分隔，只记词条）
updated_at  编辑时间
initial     首字母（拼音缩写）
```

---

## 三、数据长什么样

### 位置

```
data/kb/
├── kb_item/kb_item.db          词条
├── kb_note/kb_note.db          笔记
├── kb_schedule/kb_schedule.db  日程
├── kb_experience/              经历
├── kb_run/                     运行
├── kb_attachment/              附件
│   ├── kb_attachment.db
│   └── files/                  附件文件本身
├── kb_attach/_idx/             附件的字段索引
├── kb_relations/               关联
├── kb_modes/                   模式
├── kb_top/                     模式的一级分类
├── kb_mode_links/              模式之间的关联
├── kb_meta/                    设置
├── kb_cache/                   缓存（预留）
├── kb_time/                    时间表（预留）
├── kb_schema/                  格式定义（预留）
└── kb_backup/                  历史快照
```

**每张表一个文件夹，里面一个 `.db` 文件。**

### 素材表的字段

**六类共有：**

```sql
id            INTEGER PRIMARY KEY
name/title    TEXT      名称（词条用 name，其余用 title）
content       TEXT      正文
time          TEXT      时间
rel_names     TEXT      关联的词条名（逗号分隔）
updated_at    TEXT      编辑时间
lastUsedAt    TEXT      上次使用
initial       TEXT      首字母
reminded      INTEGER   提醒过没有
result        TEXT      运行结果
```

**各类型特有：**

```
kb_schedule    repeat（重复规则）/ done（完成）/ repeat_until（重复到）/ end_time（结束时间）
kb_experience  end_time（结束时间）
kb_attachment  path（文件路径）/ size（文件大小）
```

### 其他表

```sql
kb_relations      id, a_table, a_id, b_table, b_id, created_at
                  关联是双向的，只存一行
kb_modes          id, name, sort_no
kb_top            mode_id, item_id, sort_no
                  某个模式下，哪些词条是一级分类
kb_mode_links     a_mode, b_mode
kb_meta           k, v
kb_backup         id, owner_table, owner_id, data(JSON), created_at
```

### 字段索引

**每类素材下有一个 `_idx/`，现行是五套字段索引：**

```
_idx/updated_at/2026-12/s/2026-12.db    12 月改过、首字母是 s 的素材
_idx/lastUsedAt/2026-12/s/2026-12.db    12 月用过、首字母是 s 的素材
_idx/rel_names/水果/s/水果.db            关联了「水果」、首字母是 s 的素材
_idx/我引用的/<被引用素材名>/<首字母>/<名字>.db
_idx/引用我的/<引用者名>/<首字母>/<名字>.db
```

层级是：**类型 → 五套字段索引 → 各自属性（月份 / 词条名 / 素材名）→ 首字母 → 小库**。
`initial` 已取消，不再是一级索引；首字母只作为桶下面的子层。附件索引沿用在 `kb_attach/_idx/`。

**每个索引库里的表：**

```sql
idx(owner_table TEXT, owner_id INTEGER,
    home_term TEXT, data TEXT)
```

- `home_term`：主词条——整条完整记录放在哪个词条桶。有关联词条时取排序后的第一个。
- `data`：**只有主词条桶的那一条非空**，存整条素材（JSON）；`updated_at`、`lastUsedAt`、`我引用的`、`引用我的` 以及同一素材的其他词条桶，只存编号（`owner_table` + `owner_id`）和主词条两样用于定位，`data` 为空。
- 没有关联词条的素材不能录入，没有兜底桶。
- 读取素材从 `_idx/rel_names` 里 `data` 非空的主记录读；素材主表停用（待清理）。

---

## 四、连接分组（重要）

SQLite 一个连接最多挂 10 个库，所以开了两组：

```
A 组（10）：素材6 + 关联 + 模式 + 一级分类 + 模式关联
B 组（5）： 设置 + 缓存 + 时间 + 格式 + 备份
```

**跨组不能 JOIN。**

**A 组内的表可以一起查，B 组内的表可以一起查。**

---

## 五、规则

### 名字不能重复

```
六类素材之间全局唯一
新建/改名时会检查
```

### 关联是双向的

```
A 关联 B 等价于 B 关联 A
存一行，查询时两个方向都能查到
```

### 关联名只记词条

```
rel_names 里只有词条名
笔记、日程等其他类型不写进去
完整关联仍在 kb_relations 里
```

### 删除素材

```
删除素材 → 关联一起删
         附件不删（附件是独立素材，只断开关联）
         删之前自动存一份快照到 kb_backup
```

### 修改素材

```
每次修改前，旧数据自动存一份到 kb_backup
可以随时查历史
```

---

## 六、AI 常见任务

### 查东西

```bash
知识库_cli.exe --query "装修" --json
```

### 统计

```bash
知识库_cli.exe --stats --json
```

### 往库里加东西

```bash
知识库_cli.exe --add-note "新的想法" "具体内容"
```

**会返回新素材的 key。**

### 整理关联

```bash
# 先找到两条素材的 key
知识库_cli.exe --query "水果" --json
知识库_cli.exe --query "苹果" --json

# 建立关联
知识库_cli.exe --link item:2 item:7
```

### 批量读取

```bash
# 列出所有词条
知识库_cli.exe --list item --json > items.json

# 再用程序处理这个 JSON
```

---

## 七、注意事项

```
① 界面版和命令行版不要同时写
   一边写一边读可能锁冲突

② 删除是不可逆的（但有 kb_backup 快照兜底）

③ 数据在本地，不会上传

④ 备份：backups/ 目录里保存 zip
```

---

## 八、快速开始

```bash
# 看有什么
知识库_cli.exe --stats

# 找东西
知识库_cli.exe --query "关键词"

# 加东西
知识库_cli.exe --add-note "标题" "正文"

# 全部用 JSON
知识库_cli.exe --stats --json
```
