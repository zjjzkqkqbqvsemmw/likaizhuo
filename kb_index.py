# -*- coding: utf-8 -*-
"""字段索引：按字段的值分文件夹，每个值一个 sqlite 文件

存放位置：跟着各自的素材表走
    data/kb/kb_item/
    ├── kb_item.db                主数据
    └── _idx/
        ├── initial/s/s.db        按首字母
        ├── updated_at/2026-11/   按年月
        └── rel_names/水果/       按关联名

每个 s.db 里一张表：
    idx(owner_table TEXT, owner_id INTEGER, PRIMARY KEY(...))

索引只是加速用：删掉也无所谓，重建即可。
"""
import os
import sqlite3

#: 索引文件夹名（在每张素材表的文件夹里）
IDX_DIR = '_idx'

#: 索引建在哪几张素材表下（六类素材都有这四个字段索引）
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
    field     : initial / updated_at / lastUsedAt / rel_names
    """

    def __init__(self, table_dir, field):
        self.field = field
        self.root = os.path.join(table_dir, IDX_DIR, field)
        os.makedirs(self.root, exist_ok=True)
        self._cons = {}

    # ---------- 连接 ----------
    def _con(self, bucket):
        b = _safe(bucket)
        if b in self._cons:
            return self._cons[b]
        d = os.path.join(self.root, b)
        os.makedirs(d, exist_ok=True)
        con = sqlite3.connect(os.path.join(d, b + '.db'),
                              check_same_thread=False)
        con.execute(
            "CREATE TABLE IF NOT EXISTS idx ("
            " owner_table TEXT NOT NULL,"
            " owner_id INTEGER NOT NULL,"
            " PRIMARY KEY (owner_table, owner_id))")
        con.commit()
        self._cons[b] = con
        return con

    def close(self):
        for con in self._cons.values():
            try:
                con.close()
            except Exception:
                pass
        self._cons.clear()

    # ---------- 写 ----------
    def add_many(self, key, buckets):
        """一条素材加到多个桶里。"""
        bs = [b for b in (buckets or ()) if b]
        for b in bs:
            try:
                con = self._con(b)
                con.execute("INSERT OR REPLACE INTO idx(owner_table,"
                            " owner_id) VALUES(?,?)", (key[0], key[1]))
            except Exception:
                pass
        for b in set(bs):
            try:
                self._con(b).commit()
            except Exception:
                pass

    def remove(self, key, buckets):
        """从这些桶里删掉。"""
        for b in (buckets or ()):
            if not b:
                continue
            try:
                con = self._con(b)
                con.execute("DELETE FROM idx WHERE owner_table=? AND"
                            " owner_id=?", (key[0], key[1]))
                con.commit()
            except Exception:
                pass

    # ---------- 查 ----------
    def query(self, bucket):
        b = _safe(bucket)
        f = os.path.join(self.root, b, b + '.db')
        if not os.path.exists(f):
            return []
        try:
            con = self._con(bucket)
            return [(r[0], r[1]) for r in con.execute(
                "SELECT owner_table, owner_id FROM idx")]
        except Exception:
            return []

    def buckets(self):
        try:
            return sorted(d for d in os.listdir(self.root)
                          if os.path.isdir(os.path.join(self.root, d)))
        except Exception:
            return []

    # ---------- 重建 ----------
    def rebuild(self):
        self.close()
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)
        os.makedirs(self.root, exist_ok=True)


class TableIndex:
    """一张素材表的四个字段索引。"""

    def __init__(self, data_dir, table):
        self.table = table
        tdir = os.path.join(data_dir, 'kb', 'kb_' + table)
        self.tdir = tdir
        os.makedirs(tdir, exist_ok=True)
        self.initial = FieldIndex(tdir, 'initial')
        self.updated_at = FieldIndex(tdir, 'updated_at')
        self.lastUsedAt = FieldIndex(tdir, 'lastUsedAt')
        self.rel_names = FieldIndex(tdir, 'rel_names')

    # ---------- 各字段的桶 ----------
    @staticmethod
    def _rel_buckets(asset):
        s = (asset.get('rel_names') or '').strip()
        if not s:
            return []
        return [x.strip() for x in s.split(',') if x.strip()]

    def buckets_for(self, asset):
        """一条素材在每个字段上落在哪些桶里。"""
        return {
            'initial': [(asset.get('initial') or '')[:1]] or [],
            'updated_at': [_ym(asset.get('updated_at'))] if _ym(
                asset.get('updated_at')) else [],
            'lastUsedAt': [_ym(asset.get('lastUsedAt'))] if _ym(
                asset.get('lastUsedAt')) else [],
            'rel_names': self._rel_buckets(asset),
        }

    # ---------- 增删改 ----------
    def on_add(self, key, asset):
        if not asset:
            return
        b = self.buckets_for(asset)
        self.initial.add_many(key, b['initial'])
        self.updated_at.add_many(key, b['updated_at'])
        self.lastUsedAt.add_many(key, b['lastUsedAt'])
        self.rel_names.add_many(key, b['rel_names'])

    def on_delete(self, key, asset):
        if not asset:
            return
        b = self.buckets_for(asset)
        if b['initial']:
            self.initial.remove(key, b['initial'])
        if b['updated_at']:
            self.updated_at.remove(key, b['updated_at'])
        if b['lastUsedAt']:
            self.lastUsedAt.remove(key, b['lastUsedAt'])
        if b['rel_names']:
            self.rel_names.remove(key, b['rel_names'])

    def on_update(self, key, old, new):
        if new is None:
            return
        old = old or {}
        ob = self.buckets_for(old)
        nb = self.buckets_for(new)
        for field in ('initial', 'updated_at', 'lastUsedAt', 'rel_names'):
            o = set(ob[field])
            n = set(nb[field])
            if o == n:
                continue
            gone, came = o - n, n - o
            if gone:
                getattr(self, field).remove(key, gone)
            if came:
                getattr(self, field).add_many(key, came)

    def rebuild(self):
        for f in ('initial', 'updated_at', 'lastUsedAt', 'rel_names'):
            getattr(self, f).rebuild()

    def close(self):
        for f in ('initial', 'updated_at', 'lastUsedAt', 'rel_names'):
            getattr(self, f).close()


class IndexManager:
    """管理六张素材表 × 四个字段的索引。"""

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

    def on_delete(self, key, asset):
        if not self._ready or not asset:
            return
        ti = self.table_of(key)
        if ti:
            ti.on_delete(key, asset)

    def on_update(self, key, old, new):
        if not self._ready or new is None:
            return
        ti = self.table_of(key)
        if ti:
            ti.on_update(key, old, new)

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
        gone, came = orb - nrb, nrb - orb
        if gone:
            ti.rel_names.remove(key, gone)
        if came:
            ti.rel_names.add_many(key, came)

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
