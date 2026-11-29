# -*- coding: utf-8 -*-
"""测试结构迁移：新库建版本、老库补版本、数据不丢"""
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-40s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-40s got=%r want=%r' % (label, got, want))
        bad += 1


def version(kb):
    row = kb.con.execute(
        "SELECT v FROM kb_meta WHERE k='schema_version'").fetchone()
    return int(row[0]) if row else None


p = os.path.join(HERE, '_kb_tmp', 'mig_test.db')
if os.path.exists(p):
    os.remove(p)

# 1. 新库
kb = kb_core.KB(p)
check('新库版本号', version(kb), kb_core.KB.SCHEMA_VERSION)
tables = sorted(r[0] for r in kb.con.execute(
    "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'kb_%'"))
check('建了 11 张表（5素材+关联+模式+一级+模式关联+meta+附件）', len(tables), 11)

kb.add_mode('测试模式')
kb.add_item('苹果', 'item', '红富士', '2026-11-27', '超市')
kb.reload()
check('加了一条素材', len(kb.assets), 1)
kb.close()

# 2. 模拟老库：删掉 meta 表（相当于从没版本号）
con = sqlite3.connect(p)
con.execute('DROP TABLE kb_meta')
con.commit()
con.close()

kb2 = kb_core.KB(p)
check('老库被补上版本号', version(kb2), kb_core.KB.SCHEMA_VERSION)
check('数据没丢', len(kb2.assets), 1)
check('内容还在', list(kb2.assets.values())[0]['content'], '红富士')

# 3. 模拟更老的库：删掉一个列（reminded）
kb2.close()
con = sqlite3.connect(p)
con.execute('ALTER TABLE kb_schedule DROP COLUMN reminded')
con.execute('DELETE FROM kb_meta')
con.commit()
con.close()

kb3 = kb_core.KB(p)
cols = {r[1] for r in kb3.con.execute('PRAGMA table_info(kb_schedule)')}
check('缺的列被补回', 'reminded' in cols, True)
check('补列后版本号正确', version(kb3), kb_core.KB.SCHEMA_VERSION)

# 4. 迁移可重复执行（幂等）
kb3.close()
kb4 = kb_core.KB(p)
check('再开一次不报错', version(kb4), kb_core.KB.SCHEMA_VERSION)
check('数据仍完整', len(kb4.assets), 1)
kb4.close()

print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
