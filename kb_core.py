# -*- coding: utf-8 -*-
"""知识库底座 · 数据访问层（纯逻辑，无界面）

数据层：五种素材 + 关联表 + 模式

  素材（五张表，地位平等，都能在展示区出现）
    item      词条     id、name
    note      笔记     id、title
    schedule  日程     id、title
    experience 经历    id、title
    run       运行     id、title

  关联表 relations
    a_table / a_id / b_table / b_id，双向平等、只存一行、只读一级、不递归。
    加「来源表」字段区分跨表关联：a_id=3 到底是词条的 3 还是笔记的 3。

  模式
    kb_modes     日常 / 工作
    kb_top       某模式点名的一级分类（只能是词条）

核心口径：
  1. 分类栏（一级分类 / 展开行 / 动态标签）**只放词条**（table='item'）。
  2. S(C) 与权重、结果集：**五种素材都算**。
  3. 结果列表每行显示：名字 + 类型 + 权重（不带时间）。
  4. 集合严格一级关联，不递归、不下钻：S(C) 不含 C 自己。
  5. 模式隔离只作用于「一级分类成员资格」；素材与关联全部模式共享。
  6. 权重只管排序，不管过滤。
  7. lastUsedAt 在五张素材表各存一列（当前不参与排序，保留字段）。
"""
import os
import re
import sqlite3
import sys
from datetime import datetime

import kb_store
import kb_initial
import kb_index


_DATA_VERSION = 0


def _next_data_version():
    """进程内的数据版本号：每次写入/重载都前进，缓存据此失效。"""
    global _DATA_VERSION
    _DATA_VERSION += 1
    return _DATA_VERSION


def _app_dir():
    """程序所在目录。

    源码运行时 = 脚本目录；
    打包成 exe 后 = exe 所在目录（不是 PyInstaller 的临时解压目录），
    这样 data 才会跟着 exe 走，重装也不会丢。
    """
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


# 数据库：data/kb/ 下每张表一个文件夹（见 kb_store.py）
APP_DIR = _app_dir()
DATA_DIR = os.path.join(APP_DIR, 'data')
# 旧的单文件库位置（用于首次迁移）
DB_PATH = os.path.join(DATA_DIR, 'kb.db')

# 五张素材表
T_ITEM = 'item'
T_NOTE = 'note'
T_SCHEDULE = 'schedule'
T_EXPERIENCE = 'experience'
T_RUN = 'run'
T_ATTACH = 'attach'
TABLES = (T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN, T_ATTACH)

TABLE_LABEL = {
    T_ITEM: '词条',
    T_NOTE: '笔记',
    T_SCHEDULE: '日程',
    T_EXPERIENCE: '经历',
    T_RUN: '运行',
    T_ATTACH: '附件',
}

# 能进分类栏的只有词条
TAGGABLE = (T_ITEM,)

# 四态（界面会话态，不落库）
ST_NONE = 0      # 未选中
ST_INTER = 1     # 交集 ∩
ST_UNION = 2     # 并集 ∪
ST_EXCL = 3      # 补集 −
STATE_LABEL = {ST_NONE: '', ST_INTER: '∩', ST_UNION: '∪', ST_EXCL: '−'}

PAGE_SIZE = 15
DYN_SCAN_N = 150
DYN_RENDER_INIT = 15
DYN_RENDER_STEP = 15


def _next_state(st: int) -> int:
    return (st + 1) % 4


def _sort_key(table: str, rid: int):
    """关联表「只存一行」用的规范序：(表, id) 小者在前。"""
    return (TABLES.index(table) if table in TABLES else 99, rid)


_DT_CACHE = {}

#: 素材类型 → 真正的表名（多数是 kb_类型，附件是 kb_attachment）
_SQL_TABLE = {
    T_ITEM: 'kb_item',
    T_NOTE: 'kb_note',
    T_SCHEDULE: 'kb_schedule',
    T_EXPERIENCE: 'kb_experience',
    T_RUN: 'kb_run',
    T_ATTACH: 'kb_attachment',
}


def _table_sql(table, qualified=True):
    """素材类型 → 表名。

    qualified=True 时带库名限定（kb_item.kb_item），
    这样会落到该表自己的 .db 文件里。
    """
    name = _SQL_TABLE.get(table, 'kb_' + table)
    if not qualified:
        return name
    return '%s.%s' % (name, name)


def _rel_sql():
    """关联表的限定名（它在 A 组）。"""
    return 'kb_relations.kb_relations'


def _parse_dt(text, now=None):
    """把日程的 time 文本解析成 datetime，认不出来返回 None。

    支持：YYYY-MM-DD HH:MM[:SS]、YYYY/M/D HH:MM、HH:MM（按今天）。
    结果按字符串缓存：同一个时间文本只解析一次（strptime 很慢）。
    """
    import datetime
    key = (text or '')
    if not now and key in _DT_CACHE:
        return _DT_CACHE[key]

    now = now or datetime.datetime.now()
    s = key.strip().replace('/', '-').replace('T', ' ')
    if not s:
        return None
    result = None
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d'):
        try:
            result = datetime.datetime.strptime(s, fmt)
            break
        except ValueError:
            pass
    if result is None:
        for fmt in ('%H:%M:%S', '%H:%M'):
            try:
                t = datetime.datetime.strptime(s, fmt).time()
                result = datetime.datetime.combine(now.date(), t)
                break
            except ValueError:
                pass
    # 只有「不带 now」的情况才缓存（带 now 的结果依赖当天日期）
    if not now:
        if len(_DT_CACHE) > 5000:
            _DT_CACHE.clear()
        _DT_CACHE[key] = result
    return result


class KB:
    def __init__(self, path: str = None):
        """path 可以是：
        · None              → 用默认 data/ 目录
        · data 目录路径      → 分库放在 <path>/kb/ 下
        · 旧的 *.db 文件     → 取它的父目录做 data 目录
        """
        if path is None:
            data_dir = DATA_DIR
        elif path.lower().endswith('.db'):
            data_dir = os.path.dirname(os.path.abspath(path))
        else:
            data_dir = path
        self.data_dir = data_dir
        self.path = os.path.join(data_dir, 'kb')   # 分库根目录
        self.data_version = _next_data_version()
        os.makedirs(self.path, exist_ok=True)

        # 旧单文件库：如果存在且还没拆过，先迁移
        legacy = os.path.join(data_dir, 'kb.db')
        if (os.path.exists(legacy)
                and not kb_store.is_split_layout(data_dir)):
            self._migrate_legacy(legacy)

        # 两组连接（SQLite 一个连接最多挂 10 个库）
        (self.con, fresh_a), (self.con_b, fresh_b) = kb_store.open_split(
            data_dir)
        self._ensure_schema()
        if fresh_a or fresh_b:
            self._seed_meta()

        self.invalid_relations = []   # [{a_table,a_id,b_table,b_id,reason}]
        self._load()

        # 字段索引（按首字母分文件夹，用于快速查找）
        self.idx = kb_index.IndexManager(data_dir)
        # 关系变化时索引需要取到素材当前的 initial；不接 KB 会落到 '_' 桶。
        self.idx._kb = self
        self.idx.start()
        if fresh_a and fresh_b:
            self.idx.rebuild(self.assets)

    def _touch_data(self):
        """写入后调用：换一个数据版本号，所有缓存据此失效。"""
        self.data_version = _next_data_version()

    def _migrate_legacy(self, legacy_path):
        """把旧的单文件 kb.db 拆到分库结构里。"""
        old = sqlite3.connect(legacy_path)
        old.row_factory = sqlite3.Row
        (con, _fa), (con_b, _fb) = kb_store.open_split(self.data_dir)
        try:
            # 先在两组里都建好表结构
            self.con, self.con_b = con, con_b
            self._ensure_schema()
            names = {r[0] for r in old.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            for t in kb_store.ALL_DB_TABLES:
                if t not in names:
                    continue
                try:
                    rows = old.execute('SELECT * FROM %s' % t).fetchall()
                except Exception:
                    continue
                if not rows:
                    continue
                # 表在哪一组就连哪一组
                target = (con if t in kb_store.GROUP_A else con_b)
                cols = rows[0].keys()
                ph = ','.join('?' * len(cols))
                collist = ','.join(cols)
                try:
                    target.executemany(
                        'INSERT OR REPLACE INTO %s(%s) VALUES(%s)'
                        % (t, collist, ph),
                        [tuple(r) for r in rows])
                except Exception:
                    pass
            con.commit()
            con_b.commit()
        finally:
            old.close()
        # 备份旧库
        try:
            import shutil
            shutil.copy2(legacy_path, legacy_path + '.bak_split')
        except Exception:
            pass

    def _seed_meta(self):
        """新库：写 schema 版本。"""
        try:
            self.con.execute(
                "INSERT INTO kb_meta.kb_meta(k, v) VALUES('schema_version', ?)"
                " ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                (str(self.SCHEMA_VERSION),))
            self.con.commit()
        except Exception:
            pass

    # ================= 建表 + 迁移 =================
    # 五张表共同的附加列：content（正文）、time（时间/日期）
    # reminded：日程提醒过没有（0/1），避免重复弹窗
    # result：运行类素材最近一次执行的输出
    EXTRA_COLS = ('content', 'time', 'reminded', 'result')

    # 当前结构版本。改表结构时 +1，并在 _migrate 里加一段。
    SCHEMA_VERSION = 11

    def _ensure_schema(self):
        cur = self.con.cursor()
        # kb_meta 在 B 组
        if getattr(self, 'con_b', None) is not None:
            self._create_meta(self.con_b.cursor())
        else:
            self._create_meta(cur)
        old = self._schema_version()

        self._create_base_tables(cur)
        # 模式关联表也在 A 组
        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_mode_links.kb_mode_links ("
            " a_mode INTEGER NOT NULL,"
            " b_mode INTEGER NOT NULL,"
            " PRIMARY KEY (a_mode, b_mode))")
        # B 组的那几张表在另一个连接上建
        if getattr(self, 'con_b', None) is not None:
            self._create_b_tables(self.con_b.cursor())
        self._migrate(old)
        self._ensure_indexes(cur)
        self._set_schema_version(self.SCHEMA_VERSION)
        self.con.commit()
        if getattr(self, 'con_b', None) is not None:
            self.con_b.commit()

    def _mig_8_to_9(self):
        """8 → 9：去掉 created_at 和 lastUsedAt，只留 updated_at。

        旧数据：lastUsedAt 的值搬到 updated_at（如果 updated_at 还空着）。
        列本身保留不删（SQLite 删列麻烦），代码里不再使用。
        """
        cur = self.con.cursor()
        for t in (T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN, T_ATTACH):
            tbl = _SQL_TABLE.get(t, 'kb_' + t)
            try:
                have = {r[1] for r in cur.execute(
                    "PRAGMA %s.table_info(%s)" % (tbl, tbl))}
            except Exception:
                continue
            try:
                if 'lastUsedAt' in have:
                    cur.execute(
                        "UPDATE %s.%s SET updated_at=lastUsedAt"
                        " WHERE updated_at='' AND lastUsedAt IS NOT NULL"
                        " AND lastUsedAt != ''" % (tbl, tbl))
            except Exception:
                pass
        self.con.commit()

    def _mig_9_to_10(self):
        """9 → 10：素材表加 ref_to / ref_by（引用关系）。"""
        cur = self.con.cursor()
        for t in (T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN, T_ATTACH):
            tbl = _SQL_TABLE.get(t, 'kb_' + t)
            try:
                have = {r[1] for r in cur.execute(
                    "PRAGMA %s.table_info(%s)" % (tbl, tbl))}
            except Exception:
                continue
            for col, default in (('ref_to', "''"), ('ref_by', "''")):
                if col not in have:
                    try:
                        cur.execute(
                            "ALTER TABLE %s.%s ADD COLUMN %s TEXT NOT NULL"
                            " DEFAULT %s" % (tbl, tbl, col, default))
                    except Exception:
                        pass
        self.con.commit()

    def _mig_10_to_11(self):
        """10 → 11：笔记单独加挂载（附件素材名）；旧关联中的附件迁入挂载。"""
        cols = {r[1] for r in self.con.execute(
            "PRAGMA kb_note.table_info(kb_note)")}
        if '挂载' not in cols:
            self.con.execute("ALTER TABLE kb_note.kb_note"
                             " ADD COLUMN \"挂载\" TEXT NOT NULL DEFAULT ''")
        # 历史版本的附件曾借用关联表，迁移后由笔记自己的挂载保存。
        # 只转换附件，不触碰词条或其他素材的关联。
        old_rel_rows = self.con.execute(
            "SELECT a_table, a_id, b_table, b_id"
            " FROM kb_relations.kb_relations"
            " WHERE a_table=? OR b_table=?",
            (T_ATTACH, T_ATTACH)).fetchall()
        names = {'kb_note': {}, 'kb_attachment': {}}
        for tbl in names:
            for r in self.con.execute(
                    "SELECT id, title FROM %s.%s" % (tbl, tbl)):
                names[tbl][r[0]] = r[1] or ''
        mounted = {}
        for row in self.con.execute("SELECT id, \"挂载\" FROM kb_note.kb_note"):
            mounted[row[0]] = [n for n in (row[1] or '').split(',') if n]
        for r in old_rel_rows:
            a, b = (r[0], r[1]), (r[2], r[3])
            for owner, att in ((a, b), (b, a)):
                if owner[0] != T_NOTE or att[0] != T_ATTACH:
                    continue
                name = names['kb_attachment'].get(att[1])
                if name is None:
                    continue
                cur = mounted.setdefault(owner[1], [])
                if name not in cur:
                    cur.append(name)
        for rid, names_list in mounted.items():
            self.con.execute('UPDATE kb_note.kb_note SET "挂载"=? WHERE id=?',
                             (','.join(names_list), rid))
        self.con.commit()
        # 仅在该附件完整迁进笔记挂载后才清理；无主的文件仍保留在附件库。
        converted = set()
        for r in old_rel_rows:
            a, b = (r[0], r[1]), (r[2], r[3])
            for owner, att in ((a, b), (b, a)):
                if owner[0] == T_NOTE and names['kb_attachment'].get(att[1]) in mounted.get(owner[1], []):
                    converted.add(tuple(r))
        for r in converted:
            self.con.execute(
                "DELETE FROM kb_relations.kb_relations WHERE a_table=? AND a_id=?"
                " AND b_table=? AND b_id=?", (r[0], r[1], r[2], r[3]))
        if converted:
            self.con.commit()

    @staticmethod
    def _ensure_indexes(cur):
        """迁移之后补建索引（老库补完列才能建）。"""
        for t in (T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN, T_ATTACH):
            tbl = _SQL_TABLE.get(t, 'kb_' + t)
            try:
                cur.execute(
                    "CREATE INDEX IF NOT EXISTS %s.idx_kb_%s_initial"
                    " ON %s(initial)" % (tbl, t, tbl))
            except sqlite3.OperationalError:
                pass

    @staticmethod
    def _create_b_tables(cur):
        """B 组：辅助表（缓存 / 时间索引 / 格式 / 备份）。"""
        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_cache.kb_cache ("
            " kind TEXT NOT NULL,"          # filter / search
            " key TEXT NOT NULL,"           # 状态哈希 / 搜索词
            " result TEXT NOT NULL DEFAULT '',"   # JSON 数组
            " created_at TEXT NOT NULL DEFAULT '',"
            " PRIMARY KEY (kind, key))")
        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_time.kb_time ("
            " owner_table TEXT NOT NULL,"
            " owner_id INTEGER NOT NULL,"
            " raw TEXT NOT NULL DEFAULT '',"
            " sort_key INTEGER NOT NULL DEFAULT 0,"
            " year INTEGER NOT NULL DEFAULT 0,"
            " month INTEGER NOT NULL DEFAULT 0,"
            " day INTEGER NOT NULL DEFAULT 0,"
            " PRIMARY KEY (owner_table, owner_id))")
        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_schema.kb_schema ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " name TEXT NOT NULL DEFAULT '',"
            " applies_to TEXT NOT NULL DEFAULT '',"
            " config TEXT NOT NULL DEFAULT '')")
        # 逐条快照：每次修改前把旧数据存一份
        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_backup.kb_backup ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " owner_table TEXT NOT NULL,"
            " owner_id INTEGER NOT NULL,"
            " data TEXT NOT NULL DEFAULT '',"      # 完整数据的 JSON
            " created_at TEXT NOT NULL DEFAULT '')")
        cur.execute(
            "CREATE INDEX IF NOT EXISTS kb_backup.idx_kb_backup_owner"
            " ON kb_backup(owner_table, owner_id, created_at)")

    @staticmethod
    def _create_meta(cur):
        """元信息表：记结构版本，以后改表全靠它。"""
        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_meta.kb_meta ("
            " k TEXT PRIMARY KEY, v TEXT)")

    def _meta_con(self):
        """kb_meta 在 B 组连接上（没有 B 连接就退回 A）。"""
        return getattr(self, 'con_b', None) or self.con

    def _schema_version(self):
        row = self._meta_con().execute(
            "SELECT v FROM kb_meta.kb_meta WHERE k='schema_version'").fetchone()
        if not row:
            return 0
        try:
            return int(row[0])
        except (TypeError, ValueError):
            return 0

    def _set_schema_version(self, v):
        self._meta_con().execute(
            "INSERT INTO kb_meta.kb_meta(k, v) VALUES('schema_version', ?)"
            " ON CONFLICT(k) DO UPDATE SET v=excluded.v", (str(v),))

    def _migrate(self, old):
        """把老库逐级升到当前版本。每段只做一次。"""
        steps = {
            # 版本 0 → 1：把老库补列到能用的状态（已经用 ADD COLUMN 做过的事）
            1: self._mig_0_to_1,
            # 版本 1 → 2：加模式关联表（老库没有，建一下就行）
            2: self._mig_1_to_2,
            # 版本 2 → 3：日程加 repeat 字段（重复规则）
            3: self._mig_2_to_3,
            # 版本 3 → 4：日程加 repeat_until，经历/日程加 end_time
            4: self._mig_3_to_4,
            # 版本 4 → 5：加附件表
            5: self._mig_4_to_5,
            # 版本 5 → 6：附件升级成第六类素材
             6: self._mig_5_to_6,
             # 版本 6 → 7：素材加 rel_names（关联名字快照）
              7: self._mig_6_to_7,
              # 版本 7 → 8：素材加 created_at / updated_at / initial
               8: self._mig_7_to_8,
               # 版本 8 → 9：去掉 created_at / lastUsedAt，只留 updated_at
               9: self._mig_8_to_9,
                # 版本 9 → 10：加 ref_to / ref_by（引用关系）
               10: self._mig_9_to_10,
               # 版本 10 → 11：笔记挂载附件，位于笔记表自身
               11: self._mig_10_to_11,
        }
        for v in range(old + 1, self.SCHEMA_VERSION + 1):
            fn = steps.get(v)
            if fn:
                fn()

    def _mig_0_to_1(self):
        """0 → 1：五张表补齐标准列。

        第一次运行的库会直接建好，这里的 ADD COLUMN 对它是空操作；
        对早期版本留下的库，把缺的列补上。
        """
        cur = self.con.cursor()
        for t, name_col in ((T_ITEM, 'name'), (T_NOTE, 'title'),
                            (T_SCHEDULE, 'title'), (T_EXPERIENCE, 'title'),
                            (T_RUN, 'title')):
            tbl = _SQL_TABLE.get(t, 'kb_' + t)
            self._add_missing_cols(cur, '%s.%s' % (tbl, tbl),
                                   (name_col, 'content', 'time',
                                    'reminded', 'result', 'lastUsedAt'))

    def _mig_1_to_2(self):
        """1 → 2：加模式关联表。（建表已统一在 _create_b_tables 里做）"""
        self.con.execute(
            "CREATE TABLE IF NOT EXISTS kb_mode_links.kb_mode_links ("
            " a_mode INTEGER NOT NULL,"
            " b_mode INTEGER NOT NULL,"
            " PRIMARY KEY (a_mode, b_mode))")
        self.con.commit()

    def _mig_2_to_3(self):
        """2 → 3：日程加 repeat（重复规则）和 done（完成状态）。"""
        cur = self.con.cursor()
        have = {r[1] for r in cur.execute("PRAGMA table_info(kb_schedule)")}
        if 'repeat' not in have:
            cur.execute("ALTER TABLE kb_schedule ADD COLUMN repeat TEXT"
                        " NOT NULL DEFAULT ''")
        if 'done' not in have:
            cur.execute("ALTER TABLE kb_schedule ADD COLUMN done INTEGER"
                        " NOT NULL DEFAULT 0")
        self.con.commit()

    def _mig_3_to_4(self):
        """3 → 4：日程加 repeat_until（重复到哪天），日程和经历加 end_time。"""
        cur = self.con.cursor()
        # 日程
        have = {r[1] for r in cur.execute("PRAGMA table_info(kb_schedule)")}
        if 'repeat_until' not in have:
            cur.execute("ALTER TABLE kb_schedule ADD COLUMN repeat_until TEXT"
                        " NOT NULL DEFAULT ''")
        if 'end_time' not in have:
            cur.execute("ALTER TABLE kb_schedule ADD COLUMN end_time TEXT"
                        " NOT NULL DEFAULT ''")
        # 经历
        have_e = {r[1] for r in cur.execute("PRAGMA table_info(kb_experience)")}
        if 'end_time' not in have_e:
            cur.execute("ALTER TABLE kb_experience ADD COLUMN end_time TEXT"
                        " NOT NULL DEFAULT ''")
        self.con.commit()

    def _mig_4_to_5(self):
        """4 → 5：加附件表。

        建表已统一在 _create_base_tables 里做（带库名限定），
        这里只做旧列转换，没有就不动。
        """
        pass

    def _mig_5_to_6(self):
        """5 → 6：附件升级成第六类素材。

        旧表：owner_table/owner_id 记录归属
        新表：和五类素材一样的结构 + path/size
        旧的归属关系转成「关联」。
        """
        cur = self.con.cursor()
        cols = [r[1] for r in cur.execute("PRAGMA table_info(kb_attachment)")]
        if not cols:
            # 表不存在，直接建新结构
            self._create_base_tables(cur)
            self.con.commit()
            return
        if 'content' in cols and 'owner_table' not in cols:
            # 已经是新结构
            return

        # 1. 建新表
        cur.execute("ALTER TABLE kb_attachment RENAME TO kb_attachment_old")
        cur.execute(
            "CREATE TABLE kb_attachment ("
            " id INTEGER PRIMARY KEY,"
            " title TEXT NOT NULL DEFAULT '',"
            " content TEXT NOT NULL DEFAULT '',"
            " time TEXT NOT NULL DEFAULT '',"
            " reminded INTEGER NOT NULL DEFAULT 0,"
            " result TEXT NOT NULL DEFAULT '',"
            " path TEXT NOT NULL DEFAULT '',"
            " size INTEGER NOT NULL DEFAULT 0,"
            " lastUsedAt TEXT)")

        # 2. 搬数据
        old_cols = set(cols)
        has_owner = ('owner_table' in old_cols and 'owner_id' in old_cols)
        for r in cur.execute(
                "SELECT id, name, path, size, addedAt FROM kb_attachment_old"
                " ORDER BY id"):
            cur.execute(
                "INSERT INTO kb_attachment.kb_attachment(id, title, content, path, size,"
                " lastUsedAt) VALUES(?,?,?,?,?,?)",
                (r[0], r[1] or '', '', r[2] or '', r[3] or 0,
                 r[4] or ''))

        # 3. 旧的归属 → 关联
        if has_owner:
            for r in cur.execute(
                    "SELECT id, owner_table, owner_id FROM kb_attachment_old"
                    " WHERE owner_table != ''"):
                aid, otable, oid = r[0], r[1], r[2]
                if not otable or not oid:
                    continue
                lo, hi = self._rel_order((T_ATTACH, aid), (otable, oid))
                try:
                    cur.execute(
                        "INSERT OR IGNORE INTO kb_relations.kb_relations"
                        "(a_table,a_id,b_table,b_id) VALUES(?,?,?,?)",
                        (lo[0], lo[1], hi[0], hi[1]))
                except Exception:
                    pass

        cur.execute("DROP TABLE kb_attachment_old")
        cur.execute(
            "CREATE INDEX IF NOT EXISTS idx_kb_attachment_title"
            " ON kb_attachment(title)")
        self.con.commit()

    @staticmethod
    def _rel_order(a, b):
        """关联表只存一行：(表, id) 小者在前。"""
        return (a, b) if _sort_key(*a) <= _sort_key(*b) else (b, a)

    def _mig_6_to_7(self):
        """6 → 7：素材加 rel_names（关联的名字快照，逗号分隔）。

        和 kb_relations 双写：kb_relations 用于查询，rel_names 用于快速读取。
        """
        cur = self.con.cursor()
        for t in (T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN, T_ATTACH):
            tbl = _SQL_TABLE.get(t, 'kb_' + t)
            db, _, tn = ('%s.%s' % (tbl, tbl)).partition('.')
            try:
                have = {r[1] for r in cur.execute(
                    "PRAGMA %s.table_info(%s)" % (db, tn))}
            except Exception:
                have = set()
            if 'rel_names' not in have:
                try:
                    cur.execute(
                        "ALTER TABLE %s.%s ADD COLUMN rel_names TEXT"
                        " NOT NULL DEFAULT ''" % (tbl, tbl))
                except Exception:
                    pass
        self.con.commit()

    def _mig_7_to_8(self):
        """7 → 8：素材加 created_at / updated_at / initial 三列。"""
        cur = self.con.cursor()
        for t in (T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN, T_ATTACH):
            tbl = _SQL_TABLE.get(t, 'kb_' + t)
            try:
                have = {r[1] for r in cur.execute(
                    "PRAGMA %s.table_info(%s)" % (tbl, tbl))}
            except Exception:
                have = set()
            for c in ('created_at', 'updated_at', 'initial'):
                if c in have:
                    continue
                try:
                    cur.execute(
                        "ALTER TABLE %s.%s ADD COLUMN %s TEXT"
                        " NOT NULL DEFAULT ''" % (tbl, tbl, c))
                except Exception:
                    pass
        self.con.commit()

    def _create_base_tables(self, cur):
        for t, name_col in ((T_ITEM, 'name'), (T_NOTE, 'title'),
                            (T_SCHEDULE, 'title'), (T_EXPERIENCE, 'title'),
                            (T_RUN, 'title'), (T_ATTACH, 'title')):
            if t == T_SCHEDULE:
                extra = (" repeat TEXT NOT NULL DEFAULT '',"
                         " done INTEGER NOT NULL DEFAULT 0,"
                         " repeat_until TEXT NOT NULL DEFAULT '',"
                         " end_time TEXT NOT NULL DEFAULT '',")
            elif t == T_NOTE:
                extra = " \"挂载\" TEXT NOT NULL DEFAULT '',"
            elif t == T_EXPERIENCE:
                extra = " end_time TEXT NOT NULL DEFAULT '',"
            elif t == T_ATTACH:
                extra = (" path TEXT NOT NULL DEFAULT '',"
                         " size INTEGER NOT NULL DEFAULT 0,")
            else:
                extra = ''
            tbl = _SQL_TABLE.get(t, 'kb_' + t)
            db = tbl            # 库名和表名一致，属主就是自己
            cur.execute(
                "CREATE TABLE IF NOT EXISTS %s.%s ("
                " id INTEGER PRIMARY KEY,"
                " %s TEXT NOT NULL DEFAULT '',"
                " content TEXT NOT NULL DEFAULT '',"
                " time TEXT NOT NULL DEFAULT '',"
                " reminded INTEGER NOT NULL DEFAULT 0,"
                " result TEXT NOT NULL DEFAULT '',"
                " rel_names TEXT NOT NULL DEFAULT '',"
                " ref_to TEXT NOT NULL DEFAULT '',"
                " ref_by TEXT NOT NULL DEFAULT '',"
                " updated_at TEXT NOT NULL DEFAULT '',"
                " lastUsedAt TEXT,"
                " initial TEXT NOT NULL DEFAULT ''%s)"
                % (db, tbl, name_col, extra and (',' + extra.rstrip(','))))
            cur.execute(
                "CREATE INDEX IF NOT EXISTS %s.idx_kb_%s_%s ON %s(%s)"
                % (db, t, name_col, tbl, name_col))
            # 首字母索引：老库还没这列时会失败，交给迁移后再建
            try:
                cur.execute(
                    "CREATE INDEX IF NOT EXISTS %s.idx_kb_%s_initial"
                    " ON %s(initial)" % (db, t, tbl))
            except sqlite3.OperationalError:
                pass

        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_relations.kb_relations ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " a_table TEXT NOT NULL,"
            " a_id INTEGER NOT NULL,"
            " b_table TEXT NOT NULL,"
            " b_id INTEGER NOT NULL,"
            " created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),"
            " UNIQUE(a_table, a_id, b_table, b_id))")
        cur.execute("CREATE INDEX IF NOT EXISTS"
                    " kb_relations.idx_kb_rel_a"
                    " ON kb_relations(a_table, a_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS"
                    " kb_relations.idx_kb_rel_b"
                    " ON kb_relations(b_table, b_id)")

        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_modes.kb_modes ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " name TEXT NOT NULL UNIQUE,"
            " sort_no INTEGER NOT NULL DEFAULT 0)")
        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_top.kb_top ("
            " mode_id INTEGER NOT NULL,"
            " item_id INTEGER NOT NULL,"
            " sort_no INTEGER NOT NULL DEFAULT 0,"
            " PRIMARY KEY (mode_id, item_id))")
        self.con.commit()

    @staticmethod
    def _add_missing_cols(cur, table, cols):
        """给老库补列（幂等）。table 形如 'kb_item.kb_item'。"""
        db, _, tname = table.partition('.')
        try:
            have = {r[1] for r in cur.execute(
                "PRAGMA %s.table_info(%s)" % (db, tname))}
        except Exception:
            have = {r[1] for r in cur.execute(
                "PRAGMA table_info(%s)" % tname)}
        for c in cols:
            if c in have:
                continue
            if c == 'reminded':
                cur.execute("ALTER TABLE %s ADD COLUMN reminded INTEGER"
                            " NOT NULL DEFAULT 0" % table)
            elif c == 'lastUsedAt':
                cur.execute("ALTER TABLE %s ADD COLUMN lastUsedAt TEXT"
                            % table)
            else:
                cur.execute("ALTER TABLE %s ADD COLUMN %s TEXT NOT NULL"
                            " DEFAULT ''" % (table, c))

    # ================= 加载 =================
    def _load_assets_from_index(self):
        """从 rel_names 索引里带 data 的主词条记录读取素材（不读素材主表）。"""
        import json
        found = {}
        for t in TABLES:
            tdir = os.path.join(self.path, 'kb_' + t, '_idx', 'rel_names')
            if not os.path.isdir(tdir):
                continue
            for root, dirs, files in os.walk(tdir):
                for fn in files:
                    if not fn.endswith('.db'):
                        continue
                    con = None
                    try:
                        con = sqlite3.connect(os.path.join(root, fn))
                        cols = {r[1] for r in con.execute('PRAGMA table_info(idx)')}
                        if 'data' not in cols:
                            continue
                        for ot, oi, home, data in con.execute(
                                'SELECT owner_table, owner_id, home_term, data '
                                'FROM idx WHERE data IS NOT NULL'):
                            d = json.loads(data)
                            key = (ot, int(oi))
                            d['key'] = key
                            d['table'] = ot
                            d['id'] = int(oi)
                            d['home_term'] = home or ''
                            d.setdefault('type_label', TABLE_LABEL.get(ot, ''))
                            found[key] = d
                    except Exception:
                        pass
                    finally:
                        if con is not None:
                            con.close()
        if not found:
            return False
        for k in found:
            self.assets[k] = found[k]
        for t in TABLES:
            self.by_table[t] = sorted([k for k in found if k[0] == t],
                                      key=lambda x: x[1])
        return True

    def _load_assets_from_main(self, cur):
        """把旧素材主表读入内存：仅用于索引尚无主记录时的过渡/迁移。"""
        for t in TABLES:
            col = 'name' if t == T_ITEM else 'title'
            tbl = _table_sql(t)
            is_sched = (t == T_SCHEDULE)
            is_exp = (t == T_EXPERIENCE)
            is_note = (t == T_NOTE)
            if is_sched:
                extra_cols = ', repeat, done, repeat_until, end_time'
            elif is_note:
                extra_cols = ', "挂载"'
            elif is_exp:
                extra_cols = ', end_time'
            elif t == T_ATTACH:
                extra_cols = ', path, size'
            else:
                extra_cols = ''
            for r in cur.execute(
                    "SELECT id, %s AS nm, content, time, reminded,"
                    " result, rel_names, ref_to, ref_by, updated_at,"
                    " lastUsedAt, initial%s"
                    " FROM %s ORDER BY id"
                    % (col, extra_cols, tbl)):
                key = (t, r['id'])
                is_att = (t == T_ATTACH)
                self.assets[key] = {
                    'key': key, 'table': t, 'id': r['id'],
                    'name': r['nm'] or '', 'type_label': TABLE_LABEL[t],
                    'content': r['content'] or '',
                    'time': r['time'] or '',
                    'reminded': int(r['reminded'] or 0),
                    'result': r['result'] or '',
                    'rel_names': r['rel_names'] or '',
                    '挂载': (r['挂载'] or '') if is_note else '',
                    'ref_to': r['ref_to'] or '',
                    'ref_by': r['ref_by'] or '',
                    'updated_at': r['updated_at'] or '',
                    'lastUsedAt': r['lastUsedAt'] or '',
                    'initial': r['initial'] or '',
                    'repeat': (r['repeat'] or '') if is_sched else '',
                    'done': int(r['done'] or 0) if is_sched else 0,
                    'repeat_until': (r['repeat_until'] or '') if is_sched
                                    else '',
                    'end_time': (r['end_time'] or '') if (is_sched or is_exp)
                                else '',
                    'path': (r['path'] or '') if is_att else '',
                    'size': int(r['size'] or 0) if is_att else 0,
                }
                self.by_table[t].append(key)

    def _load(self):
        cur = self.con.cursor()

        self.assets = {}     # (table, id) -> {key, table, id, name, content, ...}
        self.by_table = {t: [] for t in TABLES}
        if not self._load_assets_from_index():
            self._load_assets_from_main(cur)

        # 关联：对称展开，只读一级
        self.rel = {}        # (table, id) -> set((table, id))
        self._rel_rows = []
        for r in cur.execute(
                "SELECT a_table,a_id,b_table,b_id FROM kb_relations.kb_relations ORDER BY id"):
            a, b = (r['a_table'], r['a_id']), (r['b_table'], r['b_id'])
            if r['a_table'] not in TABLES:
                self.invalid_relations.append(
                    {'a_table': a[0], 'a_id': a[1], 'b_table': b[0],
                     'b_id': b[1], 'reason': 'unknown_table_a'})
                continue
            if r['b_table'] not in TABLES:
                self.invalid_relations.append(
                    {'a_table': a[0], 'a_id': a[1], 'b_table': b[0],
                     'b_id': b[1], 'reason': 'unknown_table_b'})
                continue
            if a not in self.assets:
                self.invalid_relations.append(
                    {'a_table': a[0], 'a_id': a[1], 'b_table': b[0],
                     'b_id': b[1], 'reason': 'missing_item_a'})
                continue
            if b not in self.assets:
                self.invalid_relations.append(
                    {'a_table': a[0], 'a_id': a[1], 'b_table': b[0],
                     'b_id': b[1], 'reason': 'missing_item_b'})
                continue
            if a == b:
                continue
            self.rel.setdefault(a, set()).add(b)
            self.rel.setdefault(b, set()).add(a)
            self._rel_rows.append((a, b))

        self.order = list(self.assets.keys())    # 录入次序（兜底排序）
        self.order_index = {k: i for i, k in enumerate(self.order)}

        self.modes = [dict(r) for r in cur.execute(
            "SELECT id,name,sort_no FROM kb_modes.kb_modes ORDER BY sort_no,id")]
        self.mode_top = {}
        for r in cur.execute(
                "SELECT mode_id,item_id FROM kb_top.kb_top ORDER BY mode_id,sort_no,item_id"):
            key = (T_ITEM, r['item_id'])
            if key not in self.assets:
                continue
            self.mode_top.setdefault(r['mode_id'], []).append(key)

        # 模式之间的关联（双向）—— 这张表在 B 组连接上
        self.mode_links = {}
        try:
            for r in self.con.execute(
                    "SELECT a_mode,b_mode FROM kb_mode_links.kb_mode_links"):
                a, b = r['a_mode'], r['b_mode']
                self.mode_links.setdefault(a, set()).add(b)
                self.mode_links.setdefault(b, set()).add(a)
        except sqlite3.OperationalError:
            self.mode_links = {}

    def reload(self):
        """重新从库里读数据。

        运行代码的命名空间（变量）会保留，重新加载不应清掉用户跑出来的变量。
        """
        ns = getattr(self, '_ns', None)
        self.__init__(self.data_dir)
        if ns is not None:
            self._ns = ns

    # ================= 写关联 =================
    def add_relation(self, a, b, commit=True):
        """加一条双向平等关联。a/b 是 (table, id)。只存一行。

        规则：关联的一端必须是词条（item）。两端都不是词条的不允许。

        同时更新两边素材的 rel_names（名字快照），用于快速读取。
        """
        if a == b:
            return False
        # 一端必须是词条
        if a[0] != T_ITEM and b[0] != T_ITEM:
            return False
        lo, hi = (a, b) if _sort_key(*a) <= _sort_key(*b) else (b, a)
        self.con.execute(
            "INSERT OR IGNORE INTO kb_relations.kb_relations"
            "(a_table,a_id,b_table,b_id) VALUES(?,?,?,?)",
            (lo[0], lo[1], hi[0], hi[1]))
        # 同步内存里的关联（双向），否则紧接着查会查不到
        r = getattr(self, 'rel', None)
        if r is not None:
            r.setdefault(a, set()).add(b)
            r.setdefault(b, set()).add(a)
        self._refresh_rel_names(a, b)
        if commit:
            self.con.commit()
        return True

    def _index_update(self, key, old, new):
        idx = getattr(self, 'idx', None)
        if idx is not None:
            try:
                idx.on_update(key, old, new)
            except Exception:
                pass

    def _refresh_refs(self, *keys):
        """重算几个素材的 ref_to / ref_by。

        ref_to  我正文里写了哪些 [[名字]]
        ref_by  哪些素材的正文里写了我的 [[名字]]
        """
        import re
        pattern = re.compile(r'\[\[([^\[\]]+)\]\]')

        def names_of(body):
            return [m.group(1).strip() for m in pattern.finditer(body or '')
                    if m.group(1).strip()]

        # 只保留真正存在的素材名（文档里的示例 [[笔记名]] 之类不算）
        known = {a.get('name') for a in self.assets.values()
                 if a.get('name')}

        # 引用必须写成 [[ 名字 ]]（前后带空格）
        # 没空格的 [[名字]] 不算引用（文档示例那种）
        spaced = re.compile(r'\[\[\s+([^\[\]]+?)\s+\]\]')

        def valid_names(body):
            out = []
            for m in spaced.finditer(body or ''):
                n = m.group(1).strip()
                if n and n in known:
                    out.append(n)
            return out

        # 1. 重算 ref_to：传了 keys 就只算这几个，没传就算全部
        target_keys = list(keys) or list(self.assets.keys())
        changed = {}
        for k in target_keys:
            a = self.assets.get(k)
            if not a:
                continue
            to = sorted(set(valid_names(a.get('content') or '')))
            val = ','.join(to)
            if (a.get('ref_to') or '') != val:
                changed[k] = dict(a)
                a['ref_to'] = val

        # 2. 全局重算 ref_by：谁引用了谁
        by_name = {a.get('name'): k for k, a in self.assets.items()
                   if a.get('name')}
        ref_by = {k: set() for k in self.assets}
        for k, a in list(self.assets.items()):
            for nm in valid_names(a.get('content') or ''):
                target = by_name.get(nm)
                if target and target != k:
                    ref_by.setdefault(target, set()).add(a.get('name') or '')
        for k, names in ref_by.items():
            a = self.assets.get(k)
            if not a:
                continue
            val = ','.join(sorted(n for n in names if n))
            if (a.get('ref_by') or '') != val:
                changed.setdefault(k, dict(a))
                a['ref_by'] = val
        if changed:
            for k, old in changed.items():
                self._index_update(k, old, self.assets[k])

    def _replace_refs(self, old_name, new_name, attachment_key=None):
        """正文里的 [[旧名]] 引用随改名一起替换。"""
        if not old_name or not new_name or old_name == new_name:
            return
        old_tok = '[[%s]]' % old_name
        new_tok = '[[%s]]' % new_name
        for k, a in list(self.assets.items()):
            if k == attachment_key or old_tok in (a.get('name') or ''):
                continue
            body = a.get('content') or ''
            if old_tok in body:
                try:
                    ubody = body.replace(old_tok, new_tok)
                    a['content'] = ubody
                    idx = getattr(self, 'idx', None)
                    if idx is not None:
                        old = dict(a, ref_to=old_name if k[0] == 'item' else '')
                        idx.on_update(k, old, a)
                except Exception:
                    pass

    def _refresh_rel_names(self, *keys):
        """重新写这几个素材的 rel_names 快照。

        只记「关联到的词条名」——关联都以词条为中心，
        其他类型的关联不写进来（完整关联仍在 kb_relations 里）。
        """
        for key in keys:
            old = self.assets.get(key, {}).get('rel_names', '')
            # 当前关联了哪些词条（两个方向合并）
            names = set()
            for r in self.con.execute(
                    "SELECT b_table, b_id FROM kb_relations.kb_relations"
                    " WHERE a_table=? AND a_id=?"
                    " UNION ALL"
                    " SELECT a_table, a_id FROM kb_relations.kb_relations"
                    " WHERE b_table=? AND b_id=?",
                    (key[0], key[1], key[0], key[1])):
                # 只要词条
                if r[0] != T_ITEM:
                    continue
                oa = self.assets.get((r[0], r[1]))
                if oa is not None and oa.get('name'):
                    names.add(oa['name'])
            joined = ','.join(sorted(names))
            a = self.assets.get(key)
            if a is not None:
                a['rel_names'] = joined
            # 同步关联名字索引
            idx = getattr(self, 'idx', None)
            if idx is not None:
                try:
                    idx.on_relations_changed(key, old, joined)
                except Exception:
                    pass

    def name_taken(self, name, exclude=None):
        """这个名字是否已被别的素材用了（六类之间全局不重名）。

        exclude 是允许的例外（改名时是它自己）。
        """
        nm = (name or '').strip()
        if not nm:
            return None
        for k, a in self.assets.items():
            if k == exclude:
                continue
            if (a.get('name') or '').strip() == nm:
                return k
        return None

    def add_item(self, name, table=T_ITEM, content='', time='',
                 path='', size=0, commit=True, 挂载=''):
        if table not in TABLES:
            raise ValueError('未知素材类型：%s' % table)
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        ini = kb_initial.first_letters(name)
        rid = max([a.get('id', 0) for kk, a in self.assets.items()
                   if kk[0] == table] or [0]) + 1
        key = (table, rid)
        # 同步内存缓存，紧接着读也能读到
        self.assets[key] = {
            'key': key, 'table': table, 'id': key[1],
            'name': name, 'type_label': TABLE_LABEL[table],
            'content': content, 'time': time,
            'reminded': 0, 'result': '',
            'rel_names': '', 'ref_to': '', 'ref_by': '',
            '挂载': 挂载 if table == T_NOTE else '',
            'repeat': '', 'done': 0, 'repeat_until': '', 'end_time': '',
            'updated_at': now, 'lastUsedAt': now, 'initial': ini,
            'path': path if table == T_ATTACH else '',
            'size': size if table == T_ATTACH else 0,
        }
        self.by_table.setdefault(table, []).append(key)
        if key not in self.order_index:
            self.order_index[key] = len(self.order)
            self.order.append(key)
        # 更新字段索引
        idx = getattr(self, 'idx', None)
        if idx is not None:
            try:
                idx.on_add(key, self.assets[key])
            except Exception:
                pass
        # 引用关系
        try:
            self._refresh_refs(key)
            if commit:
                self.con.commit()
        except Exception:
            pass
        return key

    # ================= 快照（备份表） =================
    def _snapshot(self, key, asset, commit=False):
        """把一条素材的当前状态存进 kb_backup（逐条快照）。"""
        if not asset:
            return
        try:
            import json
            data = {k: v for k, v in asset.items()
                    if k != 'key' and not isinstance(v, (set, tuple))}
            self.con_b.execute(
                "INSERT INTO kb_backup.kb_backup"
                "(owner_table, owner_id, data, created_at)"
                " VALUES(?,?,?,?)",
                (key[0], key[1], json.dumps(data, ensure_ascii=False),
                 datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            if commit:
                self.con_b.commit()
        except Exception:
            pass

    def backup_history(self, key, limit=20):
        """某条素材的历史快照（新的在前）。"""
        import json
        out = []
        try:
            rows = self.con_b.execute(
                "SELECT id, data, created_at FROM kb_backup.kb_backup"
                " WHERE owner_table=? AND owner_id=?"
                " ORDER BY id DESC LIMIT ?",
                (key[0], key[1], limit))
            for r in rows:
                try:
                    d = json.loads(r[1]) if r[1] else {}
                except Exception:
                    d = {}
                out.append({'id': r[0], 'data': d, 'created_at': r[2]})
        except Exception:
            pass
        return out

    def update_item(self, key, name=None, content=None, time=None,
                    result=None, reminded=None, repeat=None,
                    done=None, end_time=None, repeat_until=None,
                    commit=True, 挂载=None):
        """改名字 / 正文 / 时间 / 运行输出 / 提醒状态 / 重复 / 完成。

        repeat / done / repeat_until 只对日程有效；
        end_time 对日程和经历有效（结束时间）。
        写库的同时同步内存缓存，避免之后读到旧值。
        """
        table, rid = key
        # 改之前的快照（索引对比用 + 存进备份表）
        _before = dict(self.assets.get(key, {}))
        if _before:
            self._snapshot(key, _before)
        col = 'name' if table == T_ITEM else 'title'
        is_sched = (table == T_SCHEDULE)
        is_exp = (table == T_EXPERIENCE)
        sets, args = [], []
        for c, v in ((col, name), ('content', content), ('time', time),
                     ('result', result),
                     ('reminded', reminded)):
            if v is None:
                continue
            sets.append('%s=?' % c)
            args.append(v)
        if is_sched:
            if repeat is not None:
                sets.append('repeat=?')
                args.append(repeat)
            if done is not None:
                sets.append('done=?')
                args.append(int(done))
            if repeat_until is not None:
                sets.append('repeat_until=?')
                args.append(repeat_until)
        if (is_sched or is_exp) and end_time is not None:
            sets.append('end_time=?')
            args.append(end_time)
        if table == T_NOTE and 挂载 is not None:
            sets.append('"挂载"=?')
            args.append(挂载)
        if not sets:
            return False
        # 每次修改都刷新编辑时间；改名时重算首字母
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        sets.append('updated_at=?')
        args.append(now)
        sets.append('lastUsedAt=?')
        args.append(now)
        if name is not None:
            sets.append('initial=?')
            args.append(kb_initial.first_letters(name))
        # 停止写主表：改动保存在内存里，末尾由 idx.on_update 写回索引主记录。
        # （sets 仅用于判断有没有可改的字段）

        # ---- 同步内存缓存 ----
        a = self.assets.get(key)
        if a is not None:
            a['updated_at'] = now
            a['lastUsedAt'] = now
            if name is not None:
                a['name'] = name
                a['initial'] = kb_initial.first_letters(name)
            if content is not None:
                a['content'] = content
            if time is not None:
                a['time'] = time
                a['reminded'] = 0
            if result is not None:
                a['result'] = result
            if reminded is not None:
                a['reminded'] = int(reminded)
            if repeat is not None and is_sched:
                a['repeat'] = repeat
            if repeat_until is not None and is_sched:
                a['repeat_until'] = repeat_until
            if end_time is not None and (is_sched or is_exp):
                a['end_time'] = end_time
            if done is not None and is_sched:
                a['done'] = int(done)
            if 挂载 is not None and table == T_NOTE:
                a['挂载'] = 挂载
        # 改名要同步名字快照和引用，保证内存和磁盘都是新名。
        if name is not None:
            if table == T_ATTACH and _before.get('name') != name:
                self._rename_attachment_mounts(_before.get('name') or '', name)
            others = set(self.rel.get(key, ()))
            if others:
                self._refresh_rel_names(key, *others)
                if commit:
                    self.con.commit()
            # 正文里的 [[旧名]] 引用也要跟着改
            old_name = (_before.get('name') or '').strip()
            if old_name and old_name != name:
                self._replace_refs(old_name, name, key)
                if commit:
                    self.con.commit()
                # 改完名字，全局重算引用关系
                try:
                    self._refresh_refs()
                    if commit:
                        self.con.commit()
                except Exception:
                    pass
        # 首字母变了就挪索引
        idx = getattr(self, 'idx', None)
        if idx is not None and a is not None:
            try:
                idx.on_update(key, _before, a)
            except Exception:
                pass
        # 引用关系重算（正文变了会影响）
        if content is not None or name is not None:
            try:
                self._refresh_refs(key)
                if commit:
                    self.con.commit()
            except Exception:
                pass
        return True

    # ================= 日程提醒 =================
    def due_schedules(self, now=None):
        """返回已到点、还没提醒过的日程列表。

        普通日程：时间到了就该提醒。
        重复日程：取「最近一次已发生的那一期」，
                  reminded 记的是上次提醒到哪一期（存 unix 时间戳），
                  新的一期到了就再提醒。

        time 支持 'YYYY-MM-DD HH:MM' / 'YYYY-MM-DD HH:MM:SS' / 'HH:MM'。
        只写 HH:MM 的，按今天算。
        """
        import datetime as _dt
        import kb_repeat
        now = now or _dt.datetime.now()
        out = []
        for key in self.by_table.get(T_SCHEDULE, []):
            a = self.assets[key]
            if a.get('done'):
                continue                    # 已完成的不再提醒
            dt = _parse_dt(a['time'], now)
            if dt is None:
                continue

            rule = a.get('repeat', '') or ''
            if not rule:
                if a['reminded']:
                    continue
                if dt <= now:
                    out.append(a)
                continue

            # 重复日程：找出 <= now 的最近一期
            occ = kb_repeat.last_at_or_before(rule, dt, now)
            if occ is None:
                continue
            # 超过重复截止日期就不再提醒
            until = _parse_dt(a.get('repeat_until', ''))
            if until is not None and occ.date() > until.date():
                continue
            # reminded 存的是「已提醒到哪一期」的时间戳
            last = a.get('reminded') or 0
            if last and last >= int(occ.timestamp()):
                continue
            out.append(dict(a, _occ=occ))
        return sorted(out, key=lambda a: a['_occ'] if a.get('_occ')
                      else a['time'])

    def mark_reminded(self, key, occ=None, commit=True):
        """标记已提醒。

        occ 给出时（重复日程），记下这一期的时间戳；
        否则简单记 1。
        """
        table, rid = key
        if occ is not None:
            val = int(occ.timestamp())
        else:
            val = 1
        a = self.assets.get(key)
        if a:
            old = dict(a)
            a['reminded'] = val
            self._index_update(key, old, a)

    # ================= 日程完成 =================
    def complete_schedule(self, key, make_experience=True, commit=True):
        """把日程标记完成；可选择把它转成一条经历。

        返回 (经历的 key 或 None)。
        - 日程本身保留（done=1），不再提醒，可再改回来
        - 转成经历时：名字、时间、地点、正文、关联都带上
        """
        table, rid = key
        if table != T_SCHEDULE:
            return None
        a = self.assets.get(key)
        if not a:
            return None

        old = dict(a)
        a['done'] = 1
        a['reminded'] = 1
        self._index_update(key, old, a)

        exp_key = None
        if make_experience:
            # 名字前面加「完成：」便于区分
            name = a['name']
            exp_key = self.add_item(
                name, T_EXPERIENCE,
                a.get('content', ''),
                (a.get('time', '') or '')[:10])   # 经历只取日期
            # 关联一起搬过去
            for other in list(self.rel.get(key, ())):
                self.add_relation(exp_key, other, commit=False)
            if commit:
                self.con.commit()

        self.reload()
        return exp_key

    def reopen_schedule(self, key, commit=True):
        """把已完成的日程改回未完成。"""
        table, rid = key
        if table != T_SCHEDULE:
            return False
        a = self.assets.get(key)
        if a:
            old = dict(a)
            a['done'] = 0
            a['reminded'] = 0
            self._index_update(key, old, a)
        return True

    # ================= 运行代码 =================
    def _namespace(self):
        """每个素材一个持久的命名空间：跑多段代码能共用变量。

        预导入 pandas / numpy，省得每次 import。
        """
        if not hasattr(self, '_ns'):
            self._ns = {}
        return self._ns

    def get_namespace(self, key):
        self._namespace().setdefault(key, self._fresh_ns())
        return self._namespace()[key]

    def reset_namespace(self, key):
        self._namespace()[key] = self._fresh_ns()

    @staticmethod
    def _fresh_ns():
        ns = {'__name__': '__main__'}
        # 常用库预导入，跑代码时直接能用
        for alias, mod in (('np', 'numpy'), ('pd', 'pandas')):
            try:
                ns[alias] = __import__(mod)
            except Exception:
                pass
        try:
            import matplotlib
            matplotlib.use('Agg')
            ns['plt'] = __import__('matplotlib.pyplot',
                                   fromlist=['pyplot'])
        except Exception:
            pass
        return ns

    @staticmethod
    def _format_value(v):
        """把表达式结果格式化成可读文本。

        DataFrame / Series 用 to_string，表格对齐好看。
        """
        if v is None:
            return ''
        # pandas 对象
        try:
            import pandas as pd
            if isinstance(v, pd.DataFrame):
                n = len(v)
                head = v.to_string(max_rows=40, max_cols=20)
                return head + ('\n\n[共 %d 行 × %d 列]' % (n, v.shape[1])
                               if n > 40 else '\n\n[%d 行 × %d 列]'
                               % (n, v.shape[1]))
            if isinstance(v, pd.Series):
                return v.to_string(max_rows=40) + ('\n\n[共 %d 项，名称 %s]'
                                                   % (len(v), v.name))
        except Exception:
            pass
        # numpy 数组
        try:
            import numpy as np
            if isinstance(v, np.ndarray):
                return 'array(%s)' % (np.array2string(
                    v, threshold=200, max_line_width=100))
        except Exception:
            pass
        return repr(v)

    def run_code(self, key, timeout=15):
        """执行「运行」类素材里的 Python 代码，返回 (ok, 输出文本)。

        特性：
          · 变量保留（同一素材多次运行共用命名空间）
          · 预导入 np / pd / plt
          · 最后一行如果是表达式，会打印它的值
          · DataFrame / Series 按表格输出
        """
        import ast
        import contextlib
        import io
        import traceback

        a = self.assets.get(key)
        if not a:
            return False, '素材不存在'
        if a['table'] != T_RUN:
            return False, '只有「运行」类素材可以执行'
        code = a['content'].strip()
        if not code:
            return False, '（这段运行没有代码）'

        ns = self.get_namespace(key)
        buf = io.StringIO()
        ok = True
        try:
            tree = ast.parse(code, filename='<运行:%s>' % a['name'])
        except SyntaxError:
            return False, traceback.format_exc()

        # 最后一条语句如果是表达式，单独求值并打印
        last_expr = None
        if tree.body and isinstance(tree.body[-1], ast.Expr):
            last_expr = ast.Expression(tree.body.pop().value)

        try:
            with contextlib.redirect_stdout(buf), \
                    contextlib.redirect_stderr(buf):
                if tree.body:
                    exec(compile(tree, '<运行:%s>' % a['name'], 'exec'), ns)
                if last_expr is not None:
                    val = eval(compile(last_expr, '<运行:%s>' % a['name'],
                                       'eval'), ns)
                    if val is not None:
                        txt = self._format_value(val)
                        if txt:
                            buf.write(txt + '\n')
        except Exception:
            ok = False
            buf.write(traceback.format_exc())

        out = buf.getvalue()
        if not out.strip():
            out = '（执行完成，没有输出）' if ok else '（执行失败）'
        self.update_item(key, result=out)
        return ok, out

    def delete_item(self, key, commit=True):
        """删除一条素材：连同它的所有关联一起删。

        返回是否删成功。
        """
        if key is None:
            return False
        table, rid = key
        if table not in TABLES:
            return False
        if key not in self.assets:
            return False

        # 先删关联（两个方向都删）
        self.con.execute(
            "DELETE FROM kb_relations.kb_relations WHERE (a_table=? AND a_id=?)"
            " OR (b_table=? AND b_id=?)", (table, rid, table, rid))
        # 附件是独立素材：只断开关联，不跟着删
        # 先把它从字段索引里去掉
        _gone = dict(self.assets.get(key, {}))
        if _gone:
            self._snapshot(key, _gone)      # 删除前存一份
        idx = getattr(self, 'idx', None)
        if idx is not None and _gone:
            try:
                idx.on_delete(key, _gone)
            except Exception:
                pass
        # 素材本体只在索引中；先提交关联删除，再从索引重载内存。
        if commit:
            self.con.commit()
        self.reload()
        # 删掉之后：引用了它的地方，ref_to 不变但 ref_by 要重算
        try:
            self._refresh_refs()
            if commit:
                self.con.commit()
        except Exception:
            pass
        return True

    # ================= 附件 =================
    @staticmethod
    def _mount_names(note):
        return [n for n in (note.get('挂载') or '').split(',') if n]

    def _mounted_names(self):
        names = set()
        for key in self.by_table.get(T_NOTE, ()):
            names.update(self._mount_names(self.assets.get(key, {})))
        return names
    def _set_mounts(self, note, names, commit=True):
        names = list(dict.fromkeys(n for n in names if n))
        value = ','.join(names)
        return value if self.update_item(note['key'], 挂载=value,
                                         commit=commit) else None

    def _rename_attachment_mounts(self, old, new):
        if old == new:
            return
        # 迁移原「挂载」的名字快照，保留其它挂载及快照历史。
        for k in list(self.by_table.get(T_NOTE, ())):
            a = self.assets[k]
            names = self._mount_names(a)
            if old and old in names:
                self._set_mounts(a, [new if n == old else n for n in names],
                                 commit=False)
                updated = list(dict.fromkeys(new if n == old else n
                                             for n in names))
                self._rename_attachment_path(k, new, updated, old)

    def _rename_attachment_path(self, note_key, new, mounts, old):
        """物化引用文件：重命名后仍由同一源码读到原位置与内容。"""
        body = self.assets[note_key].get('content') or ''
        old_pat = '(?:%s|%s)' % (re.escape(old), re.escape(new))
        pat = re.compile(r'(!\[[^\]]*\]\()\s*(%s)\s*(\))' % old_pat)
        lines = []
        for line in body.split('\n'):
            # 与笔记渲染器的本地图片引用规则一致。
            if pat.fullmatch(line) and new in mounts:
                line = pat.sub(lambda m: m[1] + new + m[3], line)
            lines.append(line)
        ubody = '\n'.join(lines)
        if ubody == body:
            return
        k = note_key
        old = dict(self.assets[k])
        self.assets[k]['content'] = ubody
        self._index_update(k, old, self.assets[k])
        self._refresh_refs(k)

    def mount_attachments(self, key, keys):
        """保存笔记挂载。keys 为附件素材 key；不写 kb_relations。"""
        a = self.assets.get(key)
        if not a or a.get('table') != T_NOTE:
            return False
        names = []
        for k in keys:
            if isinstance(k, str):
                if ':' not in k:
                    continue
                k = tuple(k.split(':', 1))
            if not isinstance(k, (tuple, list)) or len(k) != 2:
                continue
            try:
                ak = (k[0], int(k[1]))
            except (TypeError, ValueError):
                continue
            att = self.assets.get(ak)
            if att and att.get('table') == T_ATTACH:
                names.append(att['name'])
        previous = self._mount_names(a)
        if previous == names:
            return False
        return self._set_mounts(a, names) is not None

    def attachments_dir(self):
        """附件文件目录：data/kb/kb_attachment/files/"""
        return kb_store.attach_dir(self.data_dir)

    def attachments(self, key):
        """笔记「挂载」列引用的附件列表；不等于素材之间的关联。"""
        note = self.assets.get(key)
        if not note or note.get('table') != T_NOTE:
            return []
        base = self.attachments_dir()
        by_name = {}
        for k in self.by_table.get(T_ATTACH, ()):
            a = self.assets[k]
            by_name.setdefault(a.get('name') or '', a)
        out = []
        for name in self._mount_names(note):
            a = by_name.get(name)
            if a is None:
                continue
            rel = a.get('path') or ''
            out.append({
                'key': a['key'], 'id': a['id'], 'name': a.get('name', ''),
                'path': rel, 'size': a.get('size') or 0,
                'full': os.path.join(base, rel) if rel else '',
            })
        return out

    def all_attachments(self):
        """全部附件（不管挂在哪）。"""
        base = self.attachments_dir()
        out = []
        for k in self.by_table.get(T_ATTACH, []):
            a = self.assets.get(k)
            if a is None:
                continue
            rel = a.get('path') or ''
            owners = [self.assets[nt]['name']
                      for nt in self.by_table.get(T_NOTE, ())
                      if self.assets[nt].get('挂载') and
                      (a.get('name') in self._mount_names(self.assets[nt]) or
                       a.get('key') in [x['key'] for x in self.attachments(nt)])]
            out.append({
                'key': k, 'id': k[1], 'name': a.get('name', ''),
                'path': rel, 'size': a.get('size') or 0,
                'time': a.get('time', ''),
                'full': os.path.join(base, rel) if rel else '',
                'owners': owners,
            })
        return out

    def add_attachment(self, key, src_path, commit=True, link_keys=None):
        """上传新文件，创建附件素材；有 key 时只挂到该笔记一次。

        返回附件素材 key；重复挂载或失败返回 None，不复制文件。
        """
        import shutil
        if not os.path.isfile(src_path):
            return None
        if key is not None:
            note = self.assets.get(key)
            if not note or note.get('table') != T_NOTE:
                return None
            name = os.path.basename(src_path)
            existing = [a for a in self.attachments(key)
                        if a.get('name') == name
                        or a.get('path') == name]
            if existing:
                return None
        folder = self.attachments_dir()
        name = os.path.basename(src_path)
        # 附件也必须有关联词条才录入：优先用调用方给的，其次跟随笔记的词条，
        # 最后用现有“其他”词条；都没有就不新建附件。
        linked = []
        item_by_name = {a.get('name'): k for k, a in self.assets.items()
                        if k[0] == T_ITEM and a.get('name')}
        if link_keys:
            linked = [k for k in link_keys
                      if k[0] == T_ITEM and k in self.assets]
        elif key is not None:
            note_now = self.assets.get(key, {})
            names = [x.strip() for x in
                     (note_now.get('rel_names') or '').split(',') if x.strip()]
            linked = [item_by_name[n] for n in names if n in item_by_name]
        if not linked:
            other = item_by_name.get('其他')
            if other is not None:
                linked = [other]
        if not linked:
            return None
        # 用户取消新笔记的新增附件时，清理由这次选择创建、尚未挂载的记录。
        # 其他素材、已挂载的附件不在此回收范围内。
        for old_key in list(self.by_table.get(T_ATTACH, ())):
            old = self.assets.get(old_key, {})
            old_path = old.get('path') or ''
            if (old_path == name and old_path
                    and name not in self._mounted_names()):
                full = os.path.join(folder, old_path)
                if os.path.isfile(full) and os.path.samefile(src_path, full):
                    self.delete_attachment(old_key[1], commit=commit)
        # 不同文件同名时，文件名是素材名后缀；保留扩展名。
        asset_name = name
        dest_name = name
        n = 2
        while (os.path.exists(os.path.join(folder, dest_name))
               or self.name_taken(asset_name)):
            asset_name = '%s_%d%s' % (os.path.splitext(name)[0], n,
                                      os.path.splitext(name)[1])
            dest_name = asset_name
            n += 1
        dest = os.path.join(folder, dest_name)
        try:
            shutil.copy2(src_path, dest)
        except Exception:
            return None

        rel = dest_name
        size = os.path.getsize(dest)
        if key is not None:
            # 先把挂载写入笔记；写入失败则撤销本次新建的附件和拷贝。
            hold = self._mount_names(note)
            if asset_name not in hold:
                hold.append(asset_name)
            if not self.update_item(key, 挂载=','.join(hold)):
                try:
                    os.remove(dest)
                except OSError:
                    pass
                return None
        try:
            k = self.add_item(asset_name, T_ATTACH, '', path=rel, size=size,
                              commit=commit)
        except sqlite3.IntegrityError:
            try:
                os.remove(dest)
            except OSError:
                pass
            return None
        for lk in linked:
            try:
                self.add_relation(k, lk)
            except Exception:
                pass
        return k

    def delete_attachment(self, att_id, commit=True):
        """删掉一个附件记录，清挂载与关联；文件仅属于该记录时一起删。"""
        att = self.assets.get((T_ATTACH, att_id), {})
        if not att:
            return False
        path = att.get('path') or ''
        base = self.attachments_dir()
        full = os.path.join(base, path)
        self.con.execute("DELETE FROM kb_relations.kb_relations WHERE"
                         " (a_table=? AND a_id=?) OR (b_table=? AND b_id=?)",
                         (T_ATTACH, att_id, T_ATTACH, att_id))
        name = att.get('name', '')
        if name:
            for nt in self.by_table.get(T_NOTE, ()):
                note = self.assets[nt]
                names = self._mount_names(note)
                if name in names:
                    self._set_mounts(note, [n for n in names if n != name])
        self.assets.pop((T_ATTACH, att_id), None)
        if (T_ATTACH, att_id) in self.by_table.get(T_ATTACH, []):
            self.by_table[T_ATTACH].remove((T_ATTACH, att_id))
        idx = getattr(self, 'idx', None)
        if idx is not None and att:
            try:
                idx.on_delete((T_ATTACH, att_id), att)
            except Exception:
                pass
        if att:
            self.order = [k for k in self.order if k != (T_ATTACH, att_id)]
            self.order_index = {k: n for n, k in enumerate(self.order)}
        if commit:
            self.con.commit()
        if not any(a.get('path') == path and k != (T_ATTACH, att_id)
                   for k in self.by_table.get(T_ATTACH, ())
                   for a in [self.assets.get(k, {})]):
            try:
                if os.path.isfile(full):
                    os.remove(full)
            except OSError:
                pass
        return True

    def delete_relation(self, a, b, commit=True):
        if a == b:
            return False
        lo, hi = (a, b) if _sort_key(*a) <= _sort_key(*b) else (b, a)
        self.con.execute(
            "DELETE FROM kb_relations.kb_relations WHERE a_table=? AND a_id=?"
            " AND b_table=? AND b_id=?",
            (lo[0], lo[1], hi[0], hi[1]))
        # 同步内存
        r = getattr(self, 'rel', None)
        if r is not None:
            r.get(a, set()).discard(b)
            r.get(b, set()).discard(a)
        self._rel_rows = [row for row in getattr(self, '_rel_rows', ())
                          if row not in ((lo, hi), (hi, lo))]
        self._refresh_rel_names(a, b)
        if commit:
            self.con.commit()
        return True

    def set_relations(self, key, targets, commit=True):
        """把 key 的关联整体替换成 targets（一组 (table,id)）。"""
        table, rid = key
        self.con.execute(
            "DELETE FROM kb_relations.kb_relations WHERE (a_table=? AND a_id=?)"
            " OR (b_table=? AND b_id=?)", (table, rid, table, rid))
        for t in targets:
            if t != key:
                lo, hi = ((key, t) if _sort_key(*key) <= _sort_key(*t)
                          else (t, key))
                self.con.execute(
                    "INSERT OR IGNORE INTO kb_relations.kb_relations"
                    "(a_table,a_id,b_table,b_id) VALUES(?,?,?,?)",
                    (lo[0], lo[1], hi[0], hi[1]))
        if commit:
            self.con.commit()
        self._touch_data()

    def get_asset(self, key):
        return self.assets.get(key)

    # ================= 模式 / 一级分类 =================
    def mode_list(self):
        return list(self.modes)

    def top_categories(self, mode_id):
        return [self.assets[k] for k in self.mode_top.get(mode_id, [])
                if k in self.assets]

    def set_top(self, mode_id, keys, commit=True):
        cur = self.con.cursor()
        cur.execute("DELETE FROM kb_top.kb_top WHERE mode_id=?", (mode_id,))
        cur.executemany(
            "INSERT OR IGNORE INTO kb_top.kb_top(mode_id,item_id,sort_no) VALUES(?,?,?)",
            [(mode_id, k[1], n) for n, k in enumerate(keys)
             if k[0] == T_ITEM and k in self.assets])
        if commit:
            self.con.commit()
        self.reload()

    def is_top(self, key, mode_id):
        return key in set(self.mode_top.get(mode_id, ()))

    # ================= 模式关联 =================
    def related_modes(self, mode_id):
        """和这个模式有关联的其他模式（按名字排序）。"""
        ids = self.mode_links.get(mode_id, set())
        out = [m for m in self.modes if m['id'] in ids]
        return sorted(out, key=lambda m: m['sort_no'])

    def link_modes(self, a, b, commit=True):
        """建立双向关联（kb_mode_links 在 A 组连接上）。"""
        if a == b:
            return False
        con = self.con
        con.execute(
            "INSERT OR IGNORE INTO kb_mode_links.kb_mode_links(a_mode,b_mode) VALUES(?,?)",
            (a, b))
        con.execute(
            "INSERT OR IGNORE INTO kb_mode_links.kb_mode_links(a_mode,b_mode) VALUES(?,?)",
            (b, a))
        if commit:
            con.commit()
        # 同步内存
        self.mode_links.setdefault(a, set()).add(b)
        self.mode_links.setdefault(b, set()).add(a)
        self._touch_data()
        return True

    def unlink_modes(self, a, b, commit=True):
        con = self.con
        con.execute(
            "DELETE FROM kb_mode_links.kb_mode_links WHERE (a_mode=? AND b_mode=?)"
            " OR (a_mode=? AND b_mode=?)", (a, b, b, a))
        if commit:
            con.commit()
        self.mode_links.get(a, set()).discard(b)
        self.mode_links.get(b, set()).discard(a)
        self._touch_data()
        return True

    def set_mode_links(self, mode_id, other_ids, commit=True):
        """把 mode_id 的关联设置成 other_ids（多退少补）。"""
        current = set(self.mode_links.get(mode_id, set()))
        want = set(other_ids) - {mode_id}
        for x in current - want:
            self.unlink_modes(mode_id, x, commit=False)
        for x in want - current:
            self.link_modes(mode_id, x, commit=False)
        if commit:
            self.con.commit()
        self._touch_data()
        return True

    def add_mode(self, name, copy_top_from=None, commit=True):
        """新建模式。name 重复则返回已有模式。

        copy_top_from 给定模式 id 时，把那个模式的一级分类复制过来
        （新模式下先沿用当前模式的一级分类，之后可再改）。
        """
        name = (name or '').strip()
        if not name:
            return None
        row = self.con.execute(
            "SELECT id FROM kb_modes.kb_modes WHERE name=?", (name,)).fetchone()
        if row:
            return row[0]
        sort_no = self.con.execute(
            "SELECT COALESCE(MAX(sort_no),-1)+1 FROM kb_modes.kb_modes").fetchone()[0]
        cur = self.con.execute(
            "INSERT INTO kb_modes.kb_modes(name,sort_no) VALUES(?,?)", (name, sort_no))
        new_id = cur.lastrowid
        # 没有指定来源时，默认沿用当前第一个模式的一级分类
        if copy_top_from is None and self.modes:
            copy_top_from = self.modes[0]['id']
        if copy_top_from is not None:
            src = self.mode_top.get(copy_top_from, [])
            if src:
                self.con.executemany(
                    "INSERT OR IGNORE INTO kb_top.kb_top(mode_id,item_id,sort_no)"
                    " VALUES(?,?,?)",
                    [(new_id, k[1], n) for n, k in enumerate(src)])
        if commit:
            self.con.commit()
        self.reload()
        return new_id

    def rename_mode(self, mode_id, name, commit=True):
        name = (name or '').strip()
        if not name:
            return False
        try:
            self.con.execute("UPDATE kb_modes.kb_modes SET name=? WHERE id=?",
                             (name, mode_id))
        except sqlite3.IntegrityError:
            return False
        if commit:
            self.con.commit()
        self.reload()
        return True

    def delete_mode(self, mode_id, commit=True):
        """删模式（至少保留一个）。一级分类成员关系一并清掉，素材不受影响。"""
        if len(self.modes) <= 1:
            return False
        self.con.execute("DELETE FROM kb_top.kb_top WHERE mode_id=?", (mode_id,))
        self.con.execute("DELETE FROM kb_modes.kb_modes WHERE id=?", (mode_id,))
        if commit:
            self.con.commit()
        self.reload()
        return True

    # ================= 关联 / 展开行 =================
    def neighbors(self, key):
        return self.rel.get(key, set())

    def related_categories(self, key):
        """展开行：只列能进分类栏的（词条）。"""
        out = [self.assets[k] for k in self.rel.get(key, ())
               if k in self.assets and k[0] in TAGGABLE]
        return sorted(out, key=lambda x: self.order_index.get(x['key'], 0))

    def item_set(self, key):
        """S(C) = 和 C 有一级关联的全部素材（五种都算），不含 C 自己。"""
        s = set(self.rel.get(key, ()))
        s.discard(key)
        return s

    # ================= 集合运算 =================
    def filter_items(self, states: dict):
        inter = [c for c, s in states.items() if s == ST_INTER]
        union = [c for c, s in states.items() if s == ST_UNION]
        excl = [c for c, s in states.items() if s == ST_EXCL]

        if not inter and not union and not excl:
            return set(self.assets), {'all': True, 'empty_kind': None}

        if inter:
            result = None
            for c in inter:
                s = self.item_set(c)
                result = s if result is None else (result & s)
            if not result:
                return set(), {'all': False, 'empty_kind': 'inter'}
        elif union:
            result = set()
        else:
            result = set(self.assets)

        for c in union:
            result |= self.item_set(c)

        if excl:
            exc = set()
            for c in excl:
                exc |= self.item_set(c)
            result -= exc
            if not result:
                return set(), {'all': False, 'empty_kind': 'excl'}

        return result, {'all': False, 'empty_kind': None}

    # ================= 权重 =================
    def linked_to(self, key, cat_key) -> bool:
        """这条素材和该分类之间有没有一级关联。只查一级，自己不和自己连。"""
        if key == cat_key:
            return False
        return cat_key in self.rel.get(key, ())

    def weight(self, key, hit_cats, count_cats) -> int:
        """权重 = 命中数 − 未命中数。

        计数分类 = 处于 ∩ / ∪ 的全部分类（补集不计入）。
        某分类只要和这条素材有一级关联，就计入（命中或未命中）。
        """
        hit = miss = 0
        for c in count_cats:
            if not self.linked_to(key, c):
                continue
            if c in hit_cats:
                hit += 1
            else:
                miss += 1
        return hit - miss

    def match_query(self, key, query):
        """这条素材是否命中搜索词。

        搜名字、正文、时间、地点；多个词用空格分开，必须全部命中。
        大小写不敏感。
        """
        if not query:
            return True
        a = self.assets.get(key)
        if not a:
            return False
        hay = ' '.join((a.get('name', ''), a.get('content', ''),
                        a.get('time', ''))).lower()
        for word in query.lower().split():
            if word not in hay:
                return False
        return True

    def sorted_items(self, states: dict, tables=None, query=''):
        """排序：权重降序 → 录入次序。

        tables: 只保留这些素材类型（None 或空 = 全部五种）。
        query : 搜索词，空 = 不过滤。
        """
        res, meta = self.filter_items(states)
        if tables:
            keep = set(tables)
            res = {k for k in res if k[0] in keep}
        if query:
            res = {k for k in res if self.match_query(k, query)}
        count_cats = {c for c, s in states.items() if s in (ST_INTER, ST_UNION)}

        rows = []
        for k in res:
            a = self.assets[k]
            rows.append({
                'key': k,
                'table': a['table'],
                'id': a['id'],
                'name': a['name'],
                'type_label': a['type_label'],
                'weight': self.weight(k, count_cats, count_cats) if count_cats else 0,
                'order': self.order_index.get(k, 0),
            })
        rows.sort(key=lambda r: (-r['weight'], r['order']))
        return rows, meta

    def total_pages(self, total, per_page=None):
        n = per_page or PAGE_SIZE
        return max(0, (total + n - 1) // n)

    def page(self, states, page_no=1, tables=None, query='',
             per_page=None):
        """取一页。per_page 不给就用默认的 PAGE_SIZE。"""
        n = per_page or PAGE_SIZE
        rows, meta = self.sorted_items(states, tables, query)
        total = len(rows)
        pages = self.total_pages(total, n)
        if pages == 0:
            return {'rows': [], 'total': 0, 'pages': 0, 'page_no': 0,
                    'meta': meta, 'all_rows': rows}
        page_no = max(1, min(page_no, pages))
        start = (page_no - 1) * n
        return {'rows': rows[start:start + n], 'total': total,
                'pages': pages, 'page_no': page_no, 'meta': meta,
                'all_rows': rows}

    def type_counts(self, states: dict, query=''):
        """按素材类型统计当前筛选结果各有多少条（侧边栏显示数量用）。"""
        res, _ = self.filter_items(states)
        if query:
            res = {k for k in res if self.match_query(k, query)}
        counts = {t: 0 for t in TABLES}
        for k in res:
            if k[0] in counts:
                counts[k[0]] += 1
        return counts

    # ================= 公式 =================
    def _name(self, key):
        a = self.assets.get(key)
        return a['name'] if a else '%s#%s' % key

    def formula(self, states, mode_id=None):
        """把当前四态拼成一行可读的公式。

            结果 = (A ∩ B) ∪ (C ∪ D) − (E ∪ F)

        单个分类不加括号，多个才加；用 ∩ / ∪ / − 连接。
        """
        inter = [c for c, s in states.items() if s == ST_INTER]
        union = [c for c, s in states.items() if s == ST_UNION]
        excl = [c for c, s in states.items() if s == ST_EXCL]
        if not inter and not union and not excl:
            return '(全部)'

        def nm(c):
            return self._name(c)

        def group(items, op):
            """一组分类：单个直接用名字，多个加括号用 op 连起来。"""
            names = [nm(c) for c in items]
            if len(names) == 1:
                return names[0]
            return '(' + (' %s ' % op).join(names) + ')'

        parts = []
        if inter:
            parts.append(group(inter, '∩'))
        if union:
            parts.append(group(union, '∪'))

        s = ' ∪ '.join(parts) if parts else '(全部)'
        if excl:
            s += ' − ' + group(excl, '∪')
        return s

    def empty_hint(self, states, meta):
        if not meta.get('empty_kind'):
            return ''
        if meta['empty_kind'] == 'inter':
            inter = [self._name(c) for c, s in states.items() if s == ST_INTER]
            return ' ∩ '.join(inter) + ' ∩) → 无重叠'
        excl = [self._name(c) for c, s in states.items() if s == ST_EXCL]
        return '− (' + ' ∪ '.join(x + ' −' for x in excl) + ') → 已全部排除'

    # ================= 动态标签 =================
    def dynamic_categories(self, sorted_rows, states, mode_id=None,
                           scan_n=DYN_SCAN_N):
        """结果前 N 条里，能进分类栏的（词条），排除当前模式一级与已选中。"""
        top = set(self.mode_top.get(mode_id, ())) if mode_id is not None else set()
        picked = {c for c, s in states.items() if s != ST_NONE}
        out, seen = [], set()
        for r in sorted_rows[:scan_n]:
            k = r['key']
            if k[0] not in TAGGABLE:
                continue
            if k in top or k in picked or k in seen:
                continue
            seen.add(k)
            out.append(self.assets[k])
        return out

    # ================= 界面辅助 =================
    def next_state(self, st):
        return _next_state(st)

    def state_label(self, st):
        return STATE_LABEL.get(st, '')

    def close(self):
        self.con.close()
