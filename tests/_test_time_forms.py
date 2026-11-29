# -*- coding: utf-8 -*-
"""测试日程重复截止 + 经历粒度/结束时间"""
import datetime
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg
from kb_gui_pkg.dialogs.edit_forms import open_edit_dialog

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

print('=== 日程：重复截止 ===')
d = open_edit_dialog(root, app, None, None, new_table='schedule')
for _ in range(6):
    root.update()
d.name_var.set('限时重复')
d.date_field.value = datetime.date(2026, 12, 1)
d.date_field._set_var()
d.repeat_field.kind = 'daily'
d.repeat_field._build_params()
d.until_on.set(True)
d._toggle_until()
d.until_field.value = datetime.date(2026, 12, 5)
d.until_field._set_var()
d.save()
for _ in range(6):
    root.update()

sched = [k for k, a in app.kb.assets.items() if a['name'] == '限时重复']
check('日程已保存', len(sched), 1)
if sched:
    a = app.kb.assets[sched[0]]
    check('repeat = daily', a.get('repeat'), 'daily')
    check('repeat_until = 2026-12-05', a.get('repeat_until'), '2026-12-05')

print('\n=== 经历：到月 ===')
d2 = open_edit_dialog(root, app, None, None, new_table='experience')
for _ in range(6):
    root.update()
d2.name_var.set('月度经历')
d2.date_field.value = datetime.date(2026, 3, 15)
d2.date_field._set_var()
d2.grain_var.set('到月')
d2._on_grain()
d2.save()
for _ in range(6):
    root.update()

exps = [k for k, a in app.kb.assets.items() if a['name'] == '月度经历']
check('经历已保存', len(exps), 1)
if exps:
    check('时间是 2026-03', app.kb.assets[exps[0]].get('time'), '2026-03')

print('\n=== 经历：到年 + 结束 ===')
d3 = open_edit_dialog(root, app, None, None, new_table='experience')
for _ in range(6):
    root.update()
d3.name_var.set('年度经历')
d3.date_field.value = datetime.date(2024, 5, 1)
d3.date_field._set_var()
d3.grain_var.set('到年')
d3._on_grain()
d3.has_end.set(True)
d3._toggle_end()
d3.end_field.value = datetime.date(2026, 5, 1)
d3.end_field._set_var()
d3.save()
for _ in range(6):
    root.update()

exps2 = [k for k, a in app.kb.assets.items() if a['name'] == '年度经历']
check('已保存', len(exps2), 1)
if exps2:
    a = app.kb.assets[exps2[0]]
    check('time = 2024', a.get('time'), '2024')
    check('end_time = 2026', a.get('end_time'), '2026')

# 清理
for k in sched + exps + exps2:
    tbl = k[0]
    app.kb.con.execute('DELETE FROM kb_%s WHERE id=?' % tbl, (k[1],))
app.kb.con.commit()

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
