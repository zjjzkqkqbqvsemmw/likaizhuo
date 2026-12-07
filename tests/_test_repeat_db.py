# -*- coding: utf-8 -*-
"""验证 repeat/done 字段读写"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core

tmp = os.path.join(HERE, '_kb_tmp', 'repeatdb')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')
kb = kb_core.KB(db)

print('表结构:')
import sqlite3
con = kb.con
cols = [r[1] for r in con.execute('PRAGMA kb_schedule.table_info(kb_schedule)')]
print('  kb_schedule:', cols)
print('  schema_version:',
      kb._meta_con().execute(
    "SELECT v FROM kb_meta.kb_meta WHERE k='schema_version'").fetchone())

k = kb.add_item('测试日程', 'schedule', '内容', '2026-12-05 09:30', '办公室')
kb.reload()
a = kb.assets[k]
print('\n新建后:')
print('  repeat=%r done=%r' % (a.get('repeat'), a.get('done')))

kb.update_item(k, repeat='weekly:1,3')
kb.reload()
a = kb.assets[k]
print('设置 repeat 后: repeat=%r' % a.get('repeat'))

kb.update_item(k, done=1)
kb.reload()
a = kb.assets[k]
print('设置 done 后: done=%r' % a.get('done'))

# 非日程写 repeat 应被忽略
n = kb.add_item('测试笔记', 'note', '')
kb.update_item(n, repeat='daily')
kb.reload()
print('\n笔记写 repeat: repeat=%r（应为空）' % kb.assets[n].get('repeat'))

kb.close()
print('\n（数据层冒烟测试，无计数）')
