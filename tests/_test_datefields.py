# -*- coding: utf-8 -*-
"""验证：日程有快捷按钮，经历没有"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg
from kb_gui_pkg.dialogs import open_edit_dialog

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-40s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-40s got=%r want=%r' % (label, got, want))
        bad += 1


def texts_of(w, out):
    for c in w.winfo_children():
        try:
            t = c.cget('text')
            if t:
                out.append(str(t))
        except Exception:
            pass
        texts_of(c, out)


root = kb_gui_pkg.create_root()
app = kb_gui_pkg.App(root, ask_mode=False)
root.update()

# ---------- 日程：有快捷 ----------
d1 = open_edit_dialog(root, app, None, None, new_table='schedule')
for _ in range(6):
    root.update()
t1 = []
texts_of(d1.date_field, t1)
print('日程日期字段按钮:', t1)
check('日程有今天', '今天' in t1, True)
check('日程有明天', '明天' in t1, True)
check('日程有后天', '后天' in t1, True)
d1.close()

# ---------- 经历：没有快捷 ----------
d2 = open_edit_dialog(root, app, None, None, new_table='experience')
for _ in range(6):
    root.update()
t2 = []
texts_of(d2.date_field, t2)
print('经历日期字段按钮:', t2)
check('经历没有今天', '今天' in t2, False)
check('经历没有明天', '明天' in t2, False)
check('经历没有后天', '后天' in t2, False)
check('经历有日历按钮', '📅' in t2, True)
d2.close()

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
