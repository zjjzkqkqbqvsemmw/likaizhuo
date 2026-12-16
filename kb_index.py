# -*- coding: utf-8 -*-
"""字段索引：按字段的值分文件夹，每个值一个 sqlite 文件

存放位置：跟着各自的素材表走
    data/kb/kb_item/
    ├── kb_item.db                主数据
    └── _idx/
        ├── updated_at/2026-11/2026-11.db     按年月
        ├── lastUsedAt/2026-11/2026-11.db     按年月
        ├── rel_names/水果/水果.db             按关联词条名
        ├── ref_to/总览/总览.db                按引用（我引用的）
        └── ref_by/知识库/知识库.db            按被引用（引用我的）

每个桶的 db 里一张表：
    idx(owner_table TEXT, owner_id INTEGER, PRIMARY KEY(...))

首字母不再单独成索引：首字母作为桶的下一级（见 FieldIndex 的 sub 参数）。
索引只是加速用：删掉也无所谓，重建即可。
"""
import json
import os
import sqlite3

#: 索引文件夹名（在每张素材表的文件夹里）
IDX_DIR = '_idx'

#: 索引建在哪几张素材表下（六类素材都有这些字段索引）
INDEXED_TABLES = ('kb_item', 'kb_note', 'kb_schedule', 'kb_experience',
                  'kb_run', 'kb_attachment')


def _safe(name):
    """把值变成合法的文件夹名。"""
    s = (name or '').strip()
    if not s:
        return '_empty'
    for ch in '<>:"/\\|?*':
        s = s.replace(ch, '_')
    if len(s) > 60:
        s = s[:60]
    return s or '_empty'


def _ym(text):
    """'2026-12-04 00:33:00' → '2026-12'。取不到返回空。"""
    s = (text or '').strip()
    if len(s) >= 7 and s[4] == '-':
        return s[:7]
    return ''


class FieldIndex:
    """一张素材表的一个字段索引。

    table_dir : 该素材表的文件夹（data/kb/kb_item/）
    field     : updated_at / lastUsedAt / rel_names / ref_to / ref_by
    by_initial: 是否在桶下再按首字母分一层（默认 True）
    """

    def __init__(self, table_dir, field, by_initial=True):
        self.field = field
        self.by_initial = by_initial
        self.root = os.path.join(table_dir, IDX_DIR, field)
        os.makedirs(self.root, exist_ok=True)
        self._cons = {}

    # ---------- 路径 ----------
    def bucket_dir(self, bucket, initial=''):
        """桶文件夹：root/<桶>/<首字母>/"""
        d = os.path.join(self.root, _safe(bucket))
        if self.by_initial:
            d = os.path.join(d, _safe(initial or '_'))
        return d

    def bucket_db(self, bucket, initial=''):
        return os.path.join(self.bucket_dir(bucket, initial),
                            _safe(bucket) + '.db')

    # ---------- 连接 ----------
    def _con(self, bucket, initial=''):
        b = _safe(bucket)
        key = (b, _safe(initial or '_'))
        if key in self._cons:
            return self._cons[key]
        d = self.bucket_dir(bucket, initial)
        os.makedirs(d, exist_ok=True)
        con = sqlite3.connect(os.path.join(d, b + '.db'),
                              check_same_thread=False)
        con.execute(
            "CREATE TABLE IF NOT EXISTS idx ("
            " owner_table TEXT NOT NULL,"
            " owner_id INTEGER NOT NULL,"
            " home_term TEXT NOT NULL DEFAULT '',"
            " data TEXT,"
            " PRIMARY KEY (owner_table, owner_id))")
        have = {r[1] for r in con.execute('PRAGMA table_info(idx)')}
        for col, ddl in (
                ('home_term', "TEXT NOT NULL DEFAULT ''"),
                ('data', 'TEXT')):
            if col not in have:
                con.execute('ALTER TABLE idx ADD COLUMN %s %s' % (col, ddl))
        con.commit()
        self._cons[key] = con
        return con

    def close(self):
        for con in self._cons.values():
            try:
                con.close()
            except Exception:
                pass
        self._cons.clear()

    # ---------- 写 ----------
    def add_many(self, key, buckets, initial='', home_term='', data_by_bucket=None):
        """一条素材加到多个桶里。

        其他索引只存编号（类型+id）和主词条（主体在哪个词条里）；
        只有主词条桶的 data 带整条记录。
        """
        bs = [b for b in (buckets or ()) if b]
        data_by_bucket = data_by_bucket or {}
        for b in bs:
            try:
                con = self._con(b, initial)
                con.execute(
                    "INSERT OR REPLACE INTO idx(owner_table, owner_id,"
                    " home_term, data) VALUES(?,?,?,?)",
                    (key[0], key[1], home_term,
                     data_by_bucket.get(b)))
            except Exception:
                pass
        for b in set(bs):
            try:
                self._con(b, initial).commit()
            except Exception:
                pass

    def remove(self, key, buckets, initial=''):
        """从这些桶里删掉。"""
        for b in (buckets or ()):
            if not b:
                continue
            try:
                con = self._con(b, initial)
                con.execute("DELETE FROM idx WHERE owner_table=? AND"
                            " owner_id=?", (key[0], key[1]))
                con.commit()
            except Exception:
                pass

    # ---------- 查 ----------
    def query(self, bucket, initial=''):
        f = self.bucket_db(bucket, initial)
        if not os.path.exists(f):
            return []
        try:
            con = self._con(bucket, initial)
            return [(r[0], r[1]) for r in con.execute(
                "SELECT owner_table, owner_id FROM idx")]
        except Exception:
            return []

    def buckets(self):
        """桶名列表（顶层）。"""
        try:
            return sorted(d for d in os.listdir(self.root)
                          if os.path.isdir(os.path.join(self.root, d)))
        except Exception:
            return []

    def initials(self, bucket):
        """某个桶下面有哪些首字母层。"""
        d = os.path.join(self.root, _safe(bucket))
        try:
            return sorted(x for x in os.listdir(d)
                          if os.path.isdir(os.path.join(d, x)))
        except Exception:
            return []

    # ---------- 重建 ----------
    def rebuild(self):
        self.close()
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)
        os.makedirs(self.root, exist_ok=True)


def _split_csv(s):
    return [x.strip() for x in (s or '').split(',') if x.strip()]


class TableIndex:
    """一张素材表的字段索引。"""

    def __init__(self, data_dir, table):
        self.table = table
        tdir = os.path.join(data_dir, 'kb', 'kb_' + table)
        self.tdir = tdir
        os.makedirs(tdir, exist_ok=True)
        # 首字母不再是独立索引；它是桶的下一级
        self.updated_at = FieldIndex(tdir, 'updated_at')
        self.lastUsedAt = FieldIndex(tdir, 'lastUsedAt')
        self.rel_names = FieldIndex(tdir, 'rel_names')
        self.ref_to = FieldIndex(tdir, '我引用的')
        self.ref_by = FieldIndex(tdir, '引用我的')

    # ---------- 各字段的桶 ----------
    def buckets_for(self, asset):
        """一条素材在每个字段上落在哪些桶里。"""
        return {
            'updated_at': [_ym(asset.get('updated_at'))]
            if _ym(asset.get('updated_at')) else [],
            'lastUsedAt': [_ym(asset.get('lastUsedAt'))]
            if _ym(asset.get('lastUsedAt')) else [],
            'rel_names': _split_csv(asset.get('rel_names')),
            'ref_to': _split_csv(asset.get('ref_to')),
            'ref_by': _split_csv(asset.get('ref_by')),
        }

    @staticmethod
    def _initial(asset):
        return (asset.get('initial') or '')[:1]

    @staticmethod
    def _home_term(asset):
        """记录主体放在哪个关联词条桶：有关联词条时取排序后的第一个。"""
        names = sorted(set(_split_csv(asset.get('rel_names'))))
        return names[0] if names else ''

    # ---------- 增删改 ----------
    def on_add(self, key, asset):
        if not asset:
            return
        b = self.buckets_for(asset)
        ini = self._initial(asset)
        home = self._home_term(asset)
        payload = {k: v for k, v in asset.items() if k not in ('key', 'home_term')}
        payload['home_term'] = home
        record = json.dumps(payload, ensure_ascii=False, default=str)
        for f in ('updated_at', 'lastUsedAt', 'rel_names',
                  'ref_to', 'ref_by'):
            if not b[f]:
                continue
            # 只有 rel_names 里的主词条桶存整条记录；其余桶只存编号和主词条。
            data_map = {k: record for k in b[f]
                        if f == 'rel_names' and k == home}
            getattr(self, f).add_many(key, b[f], ini, home_term=home,
                                      data_by_bucket=data_map)

    def on_delete(self, key, asset):
        if not asset:
            return
        b = self.buckets_for(asset)
        ini = self._initial(asset)
        for f in ('updated_at', 'lastUsedAt', 'rel_names',
                  'ref_to', 'ref_by'):
            if b[f]:
                getattr(self, f).remove(key, b[f], ini)

    def on_update(self, key, old, new):
        if new is None:
            return
        # 主体词条/首字母可能变，统一去掉旧索引再按新记录写一遍。
        if old:
            self.on_delete(key, old)
        self.on_add(key, new)

    def rebuild(self):
        for f in ('updated_at', 'lastUsedAt', 'rel_names',
                  'ref_to', 'ref_by'):
            getattr(self, f).rebuild()

    def close(self):
        for f in ('updated_at', 'lastUsedAt', 'rel_names',
                  'ref_to', 'ref_by'):
            getattr(self, f).close()


class IndexManager:
    """管理六张素材表 × 各字段的索引。"""

    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.tables = {}
        for t in ('item', 'note', 'schedule', 'experience', 'run', 'attach'):
            self.tables[t] = TableIndex(data_dir, t)
        self._ready = False

    def table_of(self, key):
        t = key[0] if key else None
        return self.tables.get(t)

    def start(self):
        self._ready = True

    def on_add(self, key, asset):
        if not self._ready:
            return
        ti = self.table_of(key)
        if ti:
            ti.on_add(key, asset)
            self._touch_data()

    def on_delete(self, key, asset):
        if not self._ready or not asset:
            return
        ti = self.table_of(key)
        if ti:
            ti.on_delete(key, asset)
            self._touch_data()

    def on_update(self, key, old, new):
        if not self._ready or new is None:
            return
        ti = self.table_of(key)
        if ti:
            ti.on_update(key, old, new)
            self._touch_data()

    def on_relations_changed(self, key, old_names, new_names):
        """关联变了（rel_names 是别处算出来的）。"""
        if not self._ready:
            return
        ti = self.table_of(key)
        if not ti:
            return
        orb = set(x.strip() for x in (old_names or '').split(',')
                  if x.strip())
        nrb = set(x.strip() for x in (new_names or '').split(',')
                  if x.strip())
        if orb == nrb:
            return
        kb = getattr(self, '_kb', None)
        asset = kb.assets.get(key) if kb is not None else None
        if asset is None:
            return
        # rel_names 桶决定主体记录放哪儿，关联一变就重写这套索引（含其他定位信息）。
        old = dict(asset, rel_names=old_names)
        new = dict(asset, rel_names=new_names)
        ti.on_update(key, old, new)
        self._touch_data()

    def _touch_data(self):
        kb = getattr(self, '_kb', None)
        if kb is not None:
            try:
                kb._touch_data()
            except Exception:
                pass

    def _table_initial(self, ti, key):
        """取素材的首字母（从 kb 那里拿，或者留空）。"""
        try:
            kb = getattr(self, '_kb', None)
            if kb is not None:
                a = kb.assets.get(key) or {}
                return (a.get('initial') or '')[:1]
        except Exception:
            pass
        return ''

    def rebuild(self, assets):
        """全部重建。"""
        for ti in self.tables.values():
            ti.rebuild()
        total = 0
        for key, a in assets.items():
            self.on_add(key, a)
            total += 1
        self.close()
        return total

    def close(self):
        for ti in self.tables.values():
            ti.close()
