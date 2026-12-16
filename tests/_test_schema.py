# -*- coding: utf-8 -*-
"""确认模式关联表存在，并且老库能自动升级"""
import os
import shutil
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_seed

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-44s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-44s got=%r want=%r' % (label, got, want))
        bad += 1


tmp = os.path.join(HERE, '_kb_tmp', 'schemachk')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')

# ---------- 新库 ----------
kb = kb_core.KB(db)
kb_seed.bootstrap(kb)
print('=== 新库表结构 ===')
# 分库后要用 KB 自己的连接（它挂着全部库）
con = kb.con
tables = [r[0] for r in con.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
for t in tables:
    print('  ' + t)
# 模式关联表在 A 组（不是连接的主库，要直接查这张表）
try:
    kb.con.execute('SELECT 1 FROM kb_mode_links.kb_mode_links LIMIT 1')
    has_links = True
except Exception:
    has_links = False
check('有 kb_mode_links 表', has_links, True)

cols = [r[1] for r in kb.con.execute(
    'PRAGMA kb_mode_links.table_info(kb_mode_links)')]
print('  kb_mode_links 列:', cols)
check('有 a_mode 列', 'a_mode' in cols, True)
check('有 b_mode 列', 'b_mode' in cols, True)

ver = kb._meta_con().execute(
    "SELECT v FROM kb_meta.kb_meta WHERE k='schema_version'").fetchone()[0]
check('结构版本是 11', ver, str(kb_core.KB.SCHEMA_VERSION))
kb.close()

# ---------- 模拟老库（版本 1，没有关联表）----------
print('\n=== 老库升级 ===')
# 分库结构下：把版本号改成 1，并删掉 mode_links 表，模拟老库
kb_old = kb_core.KB(db)
kb_old._meta_con().execute(
    "UPDATE kb_meta.kb_meta SET v='1' WHERE k='schema_version'")
kb_old._meta_con().commit()
try:
    kb_old.con.execute('DROP TABLE kb_mode_links.kb_mode_links')
    kb_old.con.commit()
except Exception:
    pass
kb_old.close()

kb2 = kb_core.KB(db)
try:
    kb2.con.execute('SELECT 1 FROM kb_mode_links.kb_mode_links LIMIT 1')
    has_links2 = True
except Exception:
    has_links2 = False
check('升级后有了关联表', has_links2, True)
ver = kb2._meta_con().execute(
    "SELECT v FROM kb_meta.kb_meta WHERE k='schema_version'").fetchone()[0]
check('版本升到当前', ver, str(kb_core.KB.SCHEMA_VERSION))
print('  升级后素材数:', len(kb2.assets))
check('数据没丢', len(kb2.assets) > 0, True)

# 能正常用
m = kb2.mode_list()
if len(m) >= 2:
    kb2.link_modes(m[0]['id'], m[1]['id'])
    check('升级后能建关联', len(kb2.related_modes(m[0]['id'])), 1)

kb2.close()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
