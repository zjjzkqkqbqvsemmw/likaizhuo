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
import sqlite3
import sys
from datetime import datetime


def _app_dir():
    """程序所在目录。

    源码运行时 = 脚本目录；
    打包成 exe 后 = exe 所在目录（不是 PyInstaller 的临时解压目录），
    这样 data 才会跟着 exe 走，重装也不会丢。
    """
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


# 数据库存放在程序同目录下的 data\kb.db
APP_DIR = _app_dir()
DATA_DIR = os.path.join(APP_DIR, 'data')
DB_PATH = os.path.join(DATA_DIR, 'kb.db')

# 五张素材表
T_ITEM = 'item'
T_NOTE = 'note'
T_SCHEDULE = 'schedule'
T_EXPERIENCE = 'experience'
T_RUN = 'run'
TABLES = (T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN)

TABLE_LABEL = {
    T_ITEM: '词条',
    T_NOTE: '笔记',
    T_SCHEDULE: '日程',
    T_EXPERIENCE: '经历',
    T_RUN: '运行',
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


def _parse_dt(text, now=None):
    """把日程的 time 文本解析成 datetime，认不出来返回 None。

    支持：YYYY-MM-DD HH:MM[:SS]、YYYY/M/D HH:MM、HH:MM（按今天）。
    """
    import datetime
    now = now or datetime.datetime.now()
    s = (text or '').strip().replace('/', '-').replace('T', ' ')
    if not s:
        return None
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d'):
        try:
            return datetime.datetime.strptime(s, fmt)
        except ValueError:
            pass
    for fmt in ('%H:%M:%S', '%H:%M'):
        try:
            t = datetime.datetime.strptime(s, fmt).time()
            return datetime.datetime.combine(now.date(), t)
        except ValueError:
            pass
    return None


class KB:
    def __init__(self, path: str = None):
        self.path = path or DB_PATH
        d = os.path.dirname(os.path.abspath(self.path))
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        self.con = sqlite3.connect(self.path)
        self.con.row_factory = sqlite3.Row
        self._ensure_schema()

        self.invalid_relations = []   # [{a_table,a_id,b_table,b_id,reason}]
        self._load()

    # ================= 建表 + 迁移 =================
    # 五张表共同的附加列：content（正文）、time（时间/日期）、place（地点）
    # reminded：日程提醒过没有（0/1），避免重复弹窗
    # result：运行类素材最近一次执行的输出
    EXTRA_COLS = ('content', 'time', 'place', 'reminded', 'result')

    # 当前结构版本。改表结构时 +1，并在 _MIGRATIONS 里加一段。
    SCHEMA_VERSION = 5

    def _ensure_schema(self):
        cur = self.con.cursor()
        self._create_meta(cur)
        old = self._schema_version()

        self._create_base_tables(cur)
        self._migrate(old)
        self._set_schema_version(self.SCHEMA_VERSION)
        self.con.commit()

    @staticmethod
    def _create_meta(cur):
        """元信息表：记结构版本，以后改表全靠它。"""
        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_meta ("
            " k TEXT PRIMARY KEY, v TEXT)")

    def _schema_version(self):
        row = self.con.execute(
            "SELECT v FROM kb_meta WHERE k='schema_version'").fetchone()
        if not row:
            return 0
        try:
            return int(row[0])
        except (TypeError, ValueError):
            return 0

    def _set_schema_version(self, v):
        self.con.execute(
            "INSERT INTO kb_meta(k, v) VALUES('schema_version', ?)"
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
            self._add_missing_cols(cur, 'kb_' + t,
                                   (name_col, 'content', 'time', 'place',
                                    'reminded', 'result', 'lastUsedAt'))

    def _mig_1_to_2(self):
        """1 → 2：加模式关联表。"""
        self.con.execute(
            "CREATE TABLE IF NOT EXISTS kb_mode_links ("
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
        """4 → 5：加附件表（记录哪个素材挂了哪个文件）。"""
        self.con.execute(
            "CREATE TABLE IF NOT EXISTS kb_attachment ("
            " id INTEGER PRIMARY KEY,"
            " owner_table TEXT NOT NULL,"
            " owner_id INTEGER NOT NULL,"
            " name TEXT NOT NULL DEFAULT '',"      # 原始文件名
            " path TEXT NOT NULL DEFAULT '',"      # 相对 data/ 的路径
            " size INTEGER NOT NULL DEFAULT 0,"
            " addedAt TEXT NOT NULL DEFAULT '')")
        self.con.execute(
            "CREATE INDEX IF NOT EXISTS idx_kb_attach_owner"
            " ON kb_attachment(owner_table, owner_id)")
        self.con.commit()

    def _create_base_tables(self, cur):
        for t, name_col in ((T_ITEM, 'name'), (T_NOTE, 'title'),
                            (T_SCHEDULE, 'title'), (T_EXPERIENCE, 'title'),
                            (T_RUN, 'title')):
            if t == T_SCHEDULE:
                extra = (" repeat TEXT NOT NULL DEFAULT '',"
                         " done INTEGER NOT NULL DEFAULT 0,"
                         " repeat_until TEXT NOT NULL DEFAULT '',"
                         " end_time TEXT NOT NULL DEFAULT '',")
            elif t == T_EXPERIENCE:
                extra = " end_time TEXT NOT NULL DEFAULT '',"
            else:
                extra = ''
            cur.execute(
                "CREATE TABLE IF NOT EXISTS kb_%s ("
                " id INTEGER PRIMARY KEY,"
                " %s TEXT NOT NULL DEFAULT '',"
                " content TEXT NOT NULL DEFAULT '',"
                " time TEXT NOT NULL DEFAULT '',"
                " place TEXT NOT NULL DEFAULT '',"
                " reminded INTEGER NOT NULL DEFAULT 0,"
                " result TEXT NOT NULL DEFAULT '',"
                "%s"
                " lastUsedAt TEXT)" % (t, name_col, extra))
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_kb_%s_%s ON kb_%s(%s)"
                % (t, name_col, t, name_col))

        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_relations ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " a_table TEXT NOT NULL,"
            " a_id INTEGER NOT NULL,"
            " b_table TEXT NOT NULL,"
            " b_id INTEGER NOT NULL,"
            " created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),"
            " UNIQUE(a_table, a_id, b_table, b_id))")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_kb_rel_a"
                    " ON kb_relations(a_table, a_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_kb_rel_b"
                    " ON kb_relations(b_table, b_id)")

        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_modes ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " name TEXT NOT NULL UNIQUE,"
            " sort_no INTEGER NOT NULL DEFAULT 0)")
        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_top ("
            " mode_id INTEGER NOT NULL,"
            " item_id INTEGER NOT NULL,"
            " sort_no INTEGER NOT NULL DEFAULT 0,"
            " PRIMARY KEY (mode_id, item_id))")
        cur.execute(
            "CREATE TABLE IF NOT EXISTS kb_mode_links ("
            " a_mode INTEGER NOT NULL,"
            " b_mode INTEGER NOT NULL,"
            " PRIMARY KEY (a_mode, b_mode))")
        self.con.commit()

    @staticmethod
    def _add_missing_cols(cur, table, cols):
        """给老库补列（幂等）。reminded 是整数，lastUsedAt 可空，其余是文本。"""
        have = {r[1] for r in cur.execute("PRAGMA table_info(%s)" % table)}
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
    def _load(self):
        cur = self.con.cursor()

        self.assets = {}     # (table, id) -> {key, table, id, name, content, ...}
        self.by_table = {t: [] for t in TABLES}
        for t in TABLES:
            col = 'name' if t == T_ITEM else 'title'
            is_sched = (t == T_SCHEDULE)
            is_exp = (t == T_EXPERIENCE)
            if is_sched:
                extra_cols = ', repeat, done, repeat_until, end_time'
            elif is_exp:
                extra_cols = ', end_time'
            else:
                extra_cols = ''
            for r in cur.execute(
                    "SELECT id, %s AS nm, content, time, place, reminded,"
                    " result, lastUsedAt%s FROM kb_%s ORDER BY id"
                    % (col, extra_cols, t)):
                key = (t, r['id'])
                self.assets[key] = {
                    'key': key, 'table': t, 'id': r['id'],
                    'name': r['nm'] or '', 'type_label': TABLE_LABEL[t],
                    'content': r['content'] or '',
                    'time': r['time'] or '',
                    'place': r['place'] or '',
                    'reminded': int(r['reminded'] or 0),
                    'result': r['result'] or '',
                    'lastUsedAt': r['lastUsedAt'] or '',
                    'repeat': (r['repeat'] or '') if is_sched else '',
                    'done': int(r['done'] or 0) if is_sched else 0,
                    'repeat_until': (r['repeat_until'] or '') if is_sched
                                    else '',
                    'end_time': (r['end_time'] or '') if (is_sched or is_exp)
                                else '',
                }
                self.by_table[t].append(key)

        # 关联：对称展开，只读一级
        self.rel = {}        # (table, id) -> set((table, id))
        self._rel_rows = []
        for r in cur.execute(
                "SELECT a_table,a_id,b_table,b_id FROM kb_relations ORDER BY id"):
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
            "SELECT id,name,sort_no FROM kb_modes ORDER BY sort_no,id")]
        self.mode_top = {}
        for r in cur.execute(
                "SELECT mode_id,item_id FROM kb_top ORDER BY mode_id,sort_no,item_id"):
            key = (T_ITEM, r['item_id'])
            if key not in self.assets:
                continue
            self.mode_top.setdefault(r['mode_id'], []).append(key)

        # 模式之间的关联（双向）
        self.mode_links = {}
        try:
            for r in cur.execute("SELECT a_mode,b_mode FROM kb_mode_links"):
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
        self.__init__(self.path)
        if ns is not None:
            self._ns = ns

    # ================= 写关联 =================
    def add_relation(self, a, b, commit=True):
        """加一条双向平等关联。a/b 是 (table, id)。只存一行。"""
        if a == b:
            return False
        lo, hi = (a, b) if _sort_key(*a) <= _sort_key(*b) else (b, a)
        self.con.execute(
            "INSERT OR IGNORE INTO kb_relations"
            "(a_table,a_id,b_table,b_id) VALUES(?,?,?,?)",
            (lo[0], lo[1], hi[0], hi[1]))
        if commit:
            self.con.commit()
        return True

    def add_item(self, name, table=T_ITEM, content='', time='', place='',
                 commit=True):
        col = 'name' if table == T_ITEM else 'title'
        cur = self.con.execute(
            "INSERT INTO kb_%s(%s, content, time, place) VALUES(?,?,?,?)"
            % (table, col), (name, content, time, place))
        if commit:
            self.con.commit()
        key = (table, cur.lastrowid)
        # 同步内存缓存，紧接着读也能读到
        self.assets[key] = {
            'key': key, 'table': table, 'id': key[1],
            'name': name, 'type_label': TABLE_LABEL[table],
            'content': content, 'time': time, 'place': place,
            'reminded': 0, 'result': '',
            'lastUsedAt': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        }
        self.by_table.setdefault(table, []).append(key)
        if key not in self.order_index:
            self.order_index[key] = len(self.order)
            self.order.append(key)
        return key

    def update_item(self, key, name=None, content=None, time=None,
                    place=None, result=None, reminded=None, repeat=None,
                    done=None, end_time=None, repeat_until=None,
                    commit=True):
        """改名字 / 正文 / 时间 / 地点 / 运行输出 / 提醒状态 / 重复 / 完成。

        repeat / done / repeat_until 只对日程有效；
        end_time 对日程和经历有效（结束时间）。
        写库的同时同步内存缓存，避免之后读到旧值。
        """
        table, rid = key
        col = 'name' if table == T_ITEM else 'title'
        is_sched = (table == T_SCHEDULE)
        is_exp = (table == T_EXPERIENCE)
        sets, args = [], []
        for c, v in ((col, name), ('content', content), ('time', time),
                     ('place', place), ('result', result),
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
        if not sets:
            return False
        args.append(rid)
        self.con.execute("UPDATE kb_%s SET %s WHERE id=?"
                         % (table, ', '.join(sets)), args)
        # 记下最后修改时间（首页「最近动过」用）
        try:
            self.con.execute(
                "UPDATE kb_%s SET lastUsedAt=datetime('now','localtime')"
                " WHERE id=?" % table, (rid,))
        except Exception:
            pass
        if commit:
            self.con.commit()
        # 改了时间就把提醒标记复位，允许再次提醒
        if time is not None:
            self.con.execute(
                "UPDATE kb_%s SET reminded=0 WHERE id=?" % table, (rid,))
            if commit:
                self.con.commit()

        # ---- 同步内存缓存 ----
        a = self.assets.get(key)
        if a is not None:
            if name is not None:
                a['name'] = name
            if content is not None:
                a['content'] = content
            if time is not None:
                a['time'] = time
                a['reminded'] = 0
            if place is not None:
                a['place'] = place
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
        self.con.execute("UPDATE kb_%s SET reminded=? WHERE id=?" % table,
                         (val, rid))
        if commit:
            self.con.commit()
        a = self.assets.get(key)
        if a:
            a['reminded'] = val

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

        self.con.execute("UPDATE kb_schedule SET done=1, reminded=1"
                         " WHERE id=?", (rid,))
        if commit:
            self.con.commit()

        exp_key = None
        if make_experience:
            # 名字前面加「完成：」便于区分
            name = a['name']
            exp_key = self.add_item(
                name, T_EXPERIENCE,
                a.get('content', ''),
                (a.get('time', '') or '')[:10],   # 经历只取日期
                a.get('place', ''))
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
        self.con.execute("UPDATE kb_schedule SET done=0, reminded=0"
                         " WHERE id=?", (rid,))
        if commit:
            self.con.commit()
        a = self.assets.get(key)
        if a:
            a['done'] = 0
            a['reminded'] = 0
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
            "DELETE FROM kb_relations WHERE (a_table=? AND a_id=?)"
            " OR (b_table=? AND b_id=?)", (table, rid, table, rid))
        # 删附件（文件和记录）
        for att in self.attachments(key):
            self.delete_attachment(att['id'], commit=False)
        # 再删素材本身
        self.con.execute("DELETE FROM kb_%s WHERE id=?" % table, (rid,))
        if commit:
            self.con.commit()
        self.reload()
        return True

    # ================= 附件 =================
    def attachments_dir(self):
        """附件存放目录：和数据库同级的 attachments/。"""
        d = os.path.join(os.path.dirname(os.path.abspath(self.path)),
                         'attachments')
        os.makedirs(d, exist_ok=True)
        return d

    def attachments(self, key):
        """某个素材的所有附件：[{id,name,path,size,addedAt,full}]。"""
        if key is None:
            return []
        table, rid = key
        base = os.path.dirname(os.path.abspath(self.path))
        out = []
        for r in self.con.execute(
                "SELECT id,name,path,size,addedAt FROM kb_attachment"
                " WHERE owner_table=? AND owner_id=? ORDER BY id",
                (table, rid)):
            out.append({
                'id': r['id'], 'name': r['name'], 'path': r['path'],
                'size': r['size'] or 0, 'addedAt': r['addedAt'] or '',
                'full': os.path.join(base, r['path']),
            })
        return out

    def add_attachment(self, key, src_path, commit=True):
        """把一个文件拷进 attachments/，并记到素材上。

        返回附件记录（dict）；失败返回 None。
        """
        import shutil
        if key is None or not os.path.isfile(src_path):
            return None
        table, rid = key
        folder = self.attachments_dir()
        name = os.path.basename(src_path)
        # 防止重名：同目录下已有同名就加序号
        base, ext = os.path.splitext(name)
        dest_name = name
        n = 2
        while os.path.exists(os.path.join(folder, dest_name)):
            dest_name = '%s_%d%s' % (base, n, ext)
            n += 1
        dest = os.path.join(folder, dest_name)
        try:
            shutil.copy2(src_path, dest)
        except Exception:
            return None

        rel = os.path.join('attachments', dest_name)
        size = os.path.getsize(dest)
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        cur = self.con.execute(
            "INSERT INTO kb_attachment(owner_table,owner_id,name,path,size,"
            "addedAt) VALUES(?,?,?,?,?,?)",
            (table, rid, name, rel, size, now))
        if commit:
            self.con.commit()
        return {'id': cur.lastrowid, 'name': name, 'path': rel,
                'size': size, 'addedAt': now, 'full': dest}

    def delete_attachment(self, att_id, commit=True):
        """删掉一个附件（记录 + 文件）。"""
        r = self.con.execute(
            "SELECT path FROM kb_attachment WHERE id=?",
            (att_id,)).fetchone()
        if r is None:
            return False
        base = os.path.dirname(os.path.abspath(self.path))
        full = os.path.join(base, r['path'])
        try:
            if os.path.isfile(full):
                os.remove(full)
        except Exception:
            pass
        self.con.execute("DELETE FROM kb_attachment WHERE id=?", (att_id,))
        if commit:
            self.con.commit()
        return True

    def delete_relation(self, a, b, commit=True):
        if a == b:
            return False
        lo, hi = (a, b) if _sort_key(*a) <= _sort_key(*b) else (b, a)
        self.con.execute(
            "DELETE FROM kb_relations WHERE a_table=? AND a_id=?"
            " AND b_table=? AND b_id=?",
            (lo[0], lo[1], hi[0], hi[1]))
        if commit:
            self.con.commit()
        return True

    def set_relations(self, key, targets, commit=True):
        """把 key 的关联整体替换成 targets（一组 (table,id)）。"""
        table, rid = key
        self.con.execute(
            "DELETE FROM kb_relations WHERE (a_table=? AND a_id=?)"
            " OR (b_table=? AND b_id=?)", (table, rid, table, rid))
        for t in targets:
            if t != key:
                lo, hi = ((key, t) if _sort_key(*key) <= _sort_key(*t)
                          else (t, key))
                self.con.execute(
                    "INSERT OR IGNORE INTO kb_relations"
                    "(a_table,a_id,b_table,b_id) VALUES(?,?,?,?)",
                    (lo[0], lo[1], hi[0], hi[1]))
        if commit:
            self.con.commit()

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
        cur.execute("DELETE FROM kb_top WHERE mode_id=?", (mode_id,))
        cur.executemany(
            "INSERT OR IGNORE INTO kb_top(mode_id,item_id,sort_no) VALUES(?,?,?)",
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
        """建立双向关联。"""
        if a == b:
            return False
        self.con.execute(
            "INSERT OR IGNORE INTO kb_mode_links(a_mode,b_mode) VALUES(?,?)",
            (a, b))
        self.con.execute(
            "INSERT OR IGNORE INTO kb_mode_links(a_mode,b_mode) VALUES(?,?)",
            (b, a))
        if commit:
            self.con.commit()
        # 同步内存
        self.mode_links.setdefault(a, set()).add(b)
        self.mode_links.setdefault(b, set()).add(a)
        return True

    def unlink_modes(self, a, b, commit=True):
        self.con.execute(
            "DELETE FROM kb_mode_links WHERE (a_mode=? AND b_mode=?)"
            " OR (a_mode=? AND b_mode=?)", (a, b, b, a))
        if commit:
            self.con.commit()
        self.mode_links.get(a, set()).discard(b)
        self.mode_links.get(b, set()).discard(a)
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
            "SELECT id FROM kb_modes WHERE name=?", (name,)).fetchone()
        if row:
            return row[0]
        sort_no = self.con.execute(
            "SELECT COALESCE(MAX(sort_no),-1)+1 FROM kb_modes").fetchone()[0]
        cur = self.con.execute(
            "INSERT INTO kb_modes(name,sort_no) VALUES(?,?)", (name, sort_no))
        new_id = cur.lastrowid
        # 没有指定来源时，默认沿用当前第一个模式的一级分类
        if copy_top_from is None and self.modes:
            copy_top_from = self.modes[0]['id']
        if copy_top_from is not None:
            src = self.mode_top.get(copy_top_from, [])
            if src:
                self.con.executemany(
                    "INSERT OR IGNORE INTO kb_top(mode_id,item_id,sort_no)"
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
            self.con.execute("UPDATE kb_modes SET name=? WHERE id=?",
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
        self.con.execute("DELETE FROM kb_top WHERE mode_id=?", (mode_id,))
        self.con.execute("DELETE FROM kb_modes WHERE id=?", (mode_id,))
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
                        a.get('time', ''), a.get('place', ''))).lower()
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
