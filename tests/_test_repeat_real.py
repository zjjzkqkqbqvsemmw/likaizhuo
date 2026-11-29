# -*- coding: utf-8 -*-
"""实测：重复规则的每个选项是否真能选、能生效"""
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
        print('  OK   %-46s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-46s got=%r want=%r' % (label, got, want))
        bad += 1


root = kb_gui_pkg.create_root()
app = kb_gui_pkg.App(root, ask_mode=False)
root.update()

d = open_edit_dialog(root, app, None, None, new_table='schedule')
for _ in range(6):
    root.update()
rf = d.repeat_field

print('=== 下拉框里有哪些选项 ===')
options = list(rf.box.cget('values'))
for o in options:
    print('   ', o)
check('不重复可选', '不重复' in options, True)
check('每天可选', '每天' in options, True)
check('每 N 天可选', '每 N 天' in options, True)
check('每周可选', '每周' in options, True)
check('每月可选', '每月' in options, True)
check('每年可选', '每年' in options, True)

print('\n=== 模拟真实操作：从下拉框选 ===')


def pick(label):
    """模拟用户在下拉框里选某一项。"""
    rf.kind_var.set(label)
    rf._on_kind()
    for _ in range(3):
        root.update()
    return rf.get()


check('选「不重复」', pick('不重复'), '')
check('选「每天」', pick('每天'), 'daily')
print('选「每 N 天」→', pick('每 N 天'))

# 每 N 天要能改数字
rf.kind_var.set('每 N 天')
rf._on_kind()
root.update()
if hasattr(rf, 'n_var'):
    rf.n_var.set('5')
    root.update()
    check('每 N 天可改数字', rf.get(), 'every:5')
else:
    check('有数字输入框', False, True)

# 每周要能勾周几
rf.kind_var.set('每周')
rf._on_kind()
root.update()
if hasattr(rf, 'day_vars'):
    print('  周几复选框:', list(rf.day_vars.keys()))
    # 全不选
    for v in rf.day_vars.values():
        v.set(False)
    rf._on_days()
    root.update()
    check('全不选时规则为空', rf.get(), '')
    # 选周一和周五
    rf.day_vars[1].set(True)
    rf.day_vars[5].set(True)
    rf._on_days()
    root.update()
    check('选周一五', rf.get(), 'weekly:1,5')
else:
    check('有周几复选框', False, True)

# 每月要能改日
rf.kind_var.set('每月')
rf._on_kind()
root.update()
if hasattr(rf, 'd_var'):
    rf.d_var.set('20')
    root.update()
    check('每月可改日', rf.get(), 'monthly:20')
else:
    check('有日下拉', False, True)

# 每年要能改月日
rf.kind_var.set('每年')
rf._on_kind()
root.update()
if hasattr(rf, 'mo_var'):
    rf.mo_var.set('6')
    rf.yd_var.set('1')
    root.update()
    check('每年可改月日', rf.get(), 'yearly:6-1')
else:
    check('有月/日下拉', False, True)

d.close()
root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
