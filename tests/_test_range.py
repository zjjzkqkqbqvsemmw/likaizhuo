# -*- coding: utf-8 -*-
"""测试范围筛选"""
import datetime
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg
from kb_gui_pkg.dialogs.range_dialog import RangeDialog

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
app = kb_gui_pkg.App(root, ask_mode=False)
root.update()
app.goto('experience')
for _ in range(8):
    root.update()

tv = app.pages['experience'].tv
tv.toggle()
for _ in range(6):
    root.update()

print('=== 范围筛选 ===')
a = datetime.date(2026, 1, 1)
b = datetime.date(2026, 12, 31)
tv.layer_bar.flt.rng = (a, b)
tv.layer_bar.refresh_labels()
tv.render()
for _ in range(6):
    root.update()

check('range 已设置', tv.layer_bar.flt.rng is not None, True)
print('  条件行:', tv.cond_lbl.cget('text'))

shown = [r for r in tv.get_records() if tv.layer_bar.matches(r[0])]
print('  范围内记录:', [str(r[0]) for r in shown])
check('2026 年的都在范围内', all(2026 == r[0].year for r in shown), True)

print('\n=== 范围外的不显示 ===')
tv.layer_bar.flt.rng = (datetime.date(2020, 1, 1), datetime.date(2020, 12, 31))
tv.layer_bar.refresh_labels()
tv.render()
for _ in range(6):
    root.update()
shown = [r for r in tv.get_records() if tv.layer_bar.matches(r[0])]
print('  2020 年范围:', len(shown), '条')
check('2020 年没有记录', len(shown), 0)

print('\n=== 快捷按钮 ===')
d = RangeDialog(root, app.theme, lambda a, b: None)
for _ in range(4):
    root.update()
d._this_month()
check('本月：起是1号', d.start_field.get().day, 1)
d._last_month()
print('  上月:', d.start_field.get(), '~', d.end_field.get())
check('上月：起止都在上月',
      d.start_field.get().month == d.end_field.get().month, True)
d._this_year()
check('今年：起是1月1日',
      (d.start_field.get().month, d.start_field.get().day), (1, 1))
d._last_days(7)
delta = (d.end_field.get() - d.start_field.get()).days
check('近7天跨度=6天', delta, 6)
d.close()

print('\n=== 起止反了自动交换 ===')
d2 = RangeDialog(root, app.theme, lambda a, b: None)
for _ in range(4):
    root.update()
d2.start_field.value = datetime.date(2026, 12, 31)
d2.start_field._set_var()
d2.end_field.value = datetime.date(2026, 1, 1)
d2.end_field._set_var()
got = []
d2.on_done = lambda x, y: got.append((x, y))
d2._ok()
check('自动交换', got and got[0][0] < got[0][1], True)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
