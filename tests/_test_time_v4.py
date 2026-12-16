# -*- coding: utf-8 -*-
"""测试 schema 4 迁移和日期选择器"""
import datetime
import os
import sqlite3
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg
import kb_core

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-46s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-46s got=%r want=%r' % (label, got, want))
        bad += 1


root = kb_gui_pkg.create_root()
_tmp = os.path.join(HERE, '_kb_tmp', 'time_v4')
shutil.rmtree(_tmp, ignore_errors=True)
app = kb_gui_pkg.App(root, _tmp, ask_mode=False)
root.update()

print('=== Schema ===')
check('版本是当前', kb_core.KB.SCHEMA_VERSION, kb_core.KB.SCHEMA_VERSION)
con = app.kb.con
scols = [r[1] for r in con.execute('PRAGMA kb_schedule.table_info(kb_schedule)')]
ecols = [r[1] for r in con.execute('PRAGMA kb_experience.table_info(kb_experience)')]
ver = app.kb._meta_con().execute(
    "SELECT v FROM kb_meta.kb_meta WHERE k='schema_version'").fetchone()
print('  kb_schedule:', scols)
check('日程有 repeat_until', 'repeat_until' in scols, True)
check('日程有 end_time', 'end_time' in scols, True)
check('经历有 end_time', 'end_time' in ecols, True)
check('库里版本当前', ver[0], str(kb_core.KB.SCHEMA_VERSION))

print('\n=== 日期选择器 ===')
from kb_gui_pkg.dialogs.date_picker import DatePicker
picked = []
d = DatePicker(root, datetime.date(2026, 11, 28), lambda x: picked.append(x))
for _ in range(8):
    root.update()
check('有年份下拉', hasattr(d, 'year_box'), True)
check('有月份下拉', hasattr(d, 'month_box'), True)

# 直接选年份
d.year_var.set('2024')
d._on_year()
for _ in range(3):
    root.update()
check('切到 2024', d.year, 2024)

# 直接选月份
d.month_var.set('6')
d._on_month()
for _ in range(3):
    root.update()
check('切到 6 月', d.month, 6)
d.destroy()

print('\n=== 重复截止 ===')
import kb_seed
k = app.kb.add_item('限时重复测试', 'schedule', '', '2026-12-01 09:00', '')
app.kb.update_item(k, repeat='daily', repeat_until='2026-12-05')
app.kb.reload()
a = app.kb.assets[k]
check('repeat 存了', a.get('repeat'), 'daily')
check('repeat_until 存了', a.get('repeat_until'), '2026-12-05')

# 清理
app.kb.con.execute('DELETE FROM kb_schedule.kb_schedule WHERE id=?', (k[1],))
app.kb.con.commit()

app.kb.close()
root.destroy()
shutil.rmtree(_tmp, ignore_errors=True)
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
