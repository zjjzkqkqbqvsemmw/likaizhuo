# -*- coding: utf-8 -*-
"""验证：真实点击下拉框时，文字与参数同步"""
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
        print('  OK   %-42s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-42s got=%r want=%r' % (label, got, want))
        bad += 1


root = kb_gui_pkg.create_root()
app = kb_gui_pkg.App(root, ask_mode=False)
root.update()

d = open_edit_dialog(root, app, None, None, new_table='schedule')
for _ in range(6):
    root.update()
rf = d.repeat_field

print('=== 真实点击路径：先设下拉框文字，再触发 _on_kind ===')


def click(label):
    """模拟用户在下拉框里点选某一项。"""
    rf.kind_var.set(label)
    rf._on_kind()          # 和 ComboboxSelected 走同一条路
    for _ in range(3):
        root.update()
    return rf.kind_var.get(), rf.get()


for label, want_kind, want_rule in (
        ('每天', 'daily', 'daily'),
        ('每 N 天', 'every', 'every:2'),
        ('每周', 'weekly', 'weekly:%d' % (rf.base_date.weekday() + 1)),
        ('每月', 'monthly', 'monthly:%d' % rf.base_date.day),
        ('不重复', '', ''),
):
    shown, rule = click(label)
    check('点「%s」下拉显示' % label, shown, label)
    check('点「%s」规则' % label, rule, want_rule)
    print('    kind=%r rule=%r' % (rf.kind, rule))

print('\n=== 参数区跟着变 ===')
click('每 N 天')
check('出现数字下拉', hasattr(rf, 'n_var'), True)
click('每周')
check('出现周几按钮', hasattr(rf, 'day_vars'), True)
click('每月')
check('出现日下拉', hasattr(rf, 'd_var'), True)
click('每年')
check('出现月下拉', hasattr(rf, 'mo_var'), True)

d.close()
root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
