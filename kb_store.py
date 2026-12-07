# -*- coding: utf-8 -*-
"""分库存储：每张表一个文件夹 + 一个 sqlite 文件

目录结构（root 是 data/ 目录）：
    root/kb/
    ├── kb_item/
    │   └── kb_item.db
    ├── kb_note/
    │   └── kb_note.db
    ├── ...
    └── kb_schema/
        └── kb_schema.db

实现方式：主连接挂在 kb_meta.db 上，其余 13 个用 ATTACH 挂进来，
这样 SQL 里直接写表名就能跨库查询，不用改原有 SQL。
"""
import os
import sqlite3

#: 14 张表（顺序 = 侧边栏/创建顺序）
ALL_DB_TABLES = (
    'kb_item',
    'kb_note',
    'kb_schedule',
    'kb_experience',
    'kb_run',
    'kb_attachment',
    'kb_relations',
    'kb_modes',
    'kb_top',
    'kb_mode_links',
    'kb_meta',
    'kb_cache',
    'kb_time',
    'kb_schema',
    'kb_backup',
)

#: 主库（连接挂在这个文件上）
MAIN_DB = 'kb_meta'

#: 附件文件目录（在 kb_attachment/ 下）
ATTACH_SUBDIR = 'files'


def tables_root(data_dir):
    """分库根目录：data/kb/"""
    return os.path.join(data_dir, 'kb')


def table_dir(data_dir, table):
    return os.path.join(tables_root(data_dir), table)


def table_file(data_dir, table):
    return os.path.join(table_dir(data_dir, table), table + '.db')


def attach_dir(data_dir):
    """附件文件存放目录：data/kb/kb_attachment/files/"""
    d = os.path.join(table_dir(data_dir, 'kb_attachment'), ATTACH_SUBDIR)
    os.makedirs(d, exist_ok=True)
    return d


# ============================================================
# 连接分组：SQLite 一个连接最多挂 10 个库，所以拆成两组。
#   A 组（10 个）：素材 + 关联 + 模式 + 设置 —— 日常都在这
#   B 组（ 4 个）：模式关联 + 缓存 + 时间索引 + 格式
# 两组之间不能直接 JOIN；需要用的时候在 Python 里合并。
# ============================================================

# 分组原则：经常一起查的表放同一组（同组内能 JOIN，跨组不能）
#   组 A（10 个）= 列表 / 筛选 / 详情 / 切模式 要用的
#   组 B（ 5 个）= 设置 / 缓存 / 时间 / 格式 / 备份
GROUP_A = (
    'kb_item',
    'kb_note',
    'kb_schedule',
    'kb_experience',
    'kb_run',
    'kb_attachment',
    'kb_relations',
    'kb_modes',
    'kb_top',
    'kb_mode_links',
)

GROUP_B = (
    'kb_meta',
    'kb_cache',
    'kb_time',
    'kb_schema',
    'kb_backup',
)


def open_group(data_dir, group, main_table=None):
    """打开一组分库，返回 (连接, 是否新建)。

    main_table 是主库（不传就用组里第一个）。
    其余库 ATTACH 进来，别名就是表名本身。
    """
    for t in group:
        os.makedirs(table_dir(data_dir, t), exist_ok=True)

    main_table = main_table or group[0]
    main_path = table_file(data_dir, main_table)
    fresh = not os.path.exists(main_path)

    con = sqlite3.connect(main_path, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("ATTACH DATABASE ? AS %s" % main_table, (main_path,))
    for t in group:
        if t == main_table:
            continue
        con.execute("ATTACH DATABASE ? AS %s" % t,
                    (table_file(data_dir, t),))
    return con, fresh


def open_split(data_dir):
    """打开两组分库，返回 ((con_a, fresh_a), (con_b, fresh_b))。"""
    a = open_group(data_dir, GROUP_A, main_table='kb_item')
    b = open_group(data_dir, GROUP_B, main_table='kb_meta')
    return a, b


def is_split_layout(data_dir):
    """判断是不是已经拆过分库了。"""
    return os.path.exists(table_file(data_dir, MAIN_DB))


def qual(table):
    """给表名加库名限定：kb_item → kb_item.kb_item

    这样建表/查询会落到该表自己的 .db 文件里，
    而不是主库的文件里。
    """
    return '%s.%s' % (table, table)
