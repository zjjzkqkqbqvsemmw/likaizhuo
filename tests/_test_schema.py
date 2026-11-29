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
con = sqlite3.connect(db)
tables = [r[0] for r in con.execute(
    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
for t in tables:
    print('  ' + t)
check('有 kb_mode_links 表', 'kb_mode_links' in tables, True)

cols = [r[1] for r in con.execute('PRAGMA table_info(kb_mode_links)')]
print('  kb_mode_links 列:', cols)
check('有 a_mode 列', 'a_mode' in cols, True)
check('有 b_mode 列', 'b_mode' in cols, True)

ver = con.execute(
    "SELECT v FROM kb_meta WHERE k='schema_version'").fetchone()[0]
check('结构版本是 5', ver, '5')
con.close()
kb.close()

# ---------- 模拟老库（版本1，没有关联表）----------
print('\n=== 老库升级 ===')
db2 = os.path.join(tmp, 'old.db')
shutil.copyfile(db, db2)
con = sqlite3.connect(db2)
con.execute('DROP TABLE kb_mode_links')
con.execute("UPDATE kb_meta SET v='1' WHERE k='schema_version'")
con.commit()
tables = [r[0] for r in con.execute(
    "SELECT name FROM sqlite_master WHERE type='table'")]
check('老库没有关联表', 'kb_mode_links' not in tables, True)
con.close()

kb2 = kb_core.KB(db2)
con = sqlite3.connect(db2)
tables = [r[0] for r in con.execute(
    "SELECT name FROM sqlite_master WHERE type='table'")]
check('升级后有了关联表', 'kb_mode_links' in tables, True)
ver = con.execute(
    "SELECT v FROM kb_meta WHERE k='schema_version'").fetchone()[0]
check('版本升到 5', ver, '5')
print('  升级后素材数:', len(kb2.assets))
check('数据没丢', len(kb2.assets) > 0, True)
con.close()

# 能正常用
m = kb2.mode_list()
if len(m) >= 2:
    kb2.link_modes(m[0]['id'], m[1]['id'])
    check('升级后能建关联', len(kb2.related_modes(m[0]['id'])), 1)

kb2.close()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
