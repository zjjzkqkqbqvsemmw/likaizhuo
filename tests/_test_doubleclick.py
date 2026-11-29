# -*- coding: utf-8 -*-
"""测试：外面点一下切状态、再点一下进窗口；里面 3 状态"""
import datetime
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg
from kb_gui_pkg.pages.layer_filter import (STATE_NONE, STATE_AND,
                                           STATE_OR, STATE_NOT)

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
lb = tv.layer_bar
today = datetime.date.today()
year = today.year

print('=== 第 1 下：切状态 ===')
check('初始未选', lb.flt.state_of('year', year), STATE_NONE)
lb.on_layer_click('year')
for _ in range(3):
    root.update()
check('第1下 → 并集(绿)', lb.flt.state_of('year', year), STATE_OR)
print('   摘要:', lb.flt.summary('year'))

print('\n=== 第 2 下：进窗口 ===')
count_before = len([w for w in app.root.winfo_children()
                    if isinstance(w, tk.Toplevel)])
lb.on_layer_click('year')
for _ in range(6):
    root.update()
tops = [w for w in app.root.winfo_children()
        if isinstance(w, tk.Toplevel) and w.winfo_exists()]
check('打开了窗口', len(tops) > count_before, True)
if tops:
    print('   窗口:', tops[-1].title())
    tops[-1].destroy()

print('\n=== 窗口内 3 状态 ===')
import kb_gui_pkg.pages.layer_filter as LF
lb.flt.clear()
d = LF._PickDialog(app.root, app.theme, '选年份', 'year', lb.flt,
                   lb._changed, year)
for _ in range(6):
    root.update()
vals = [year]
# 未选 → 选中
d._toggle(year)
check('点1下 → 并集(∪)', lb.flt.state_of('year', year), STATE_OR)
# 选中 → 排除
d._toggle(year)
check('点2下 → 排除(−)', lb.flt.state_of('year', year), STATE_NOT)
# 排除 → 未选
d._toggle(year)
check('点3下 → 未选', lb.flt.state_of('year', year), STATE_NONE)
check('不出现并集', lb.flt.state_of('year', year) != STATE_OR, True)
d.close()

print('\n=== 外面 4 状态循环 ===')
lb.flt.clear()
lb._last_click = {}
lb.on_layer_click('month')
check('第1下 ∪', lb.flt.state_of('month', today.month), STATE_OR)
# 手动再点一次会进窗口，所以直接调 cycle
lb.flt.cycle('month', today.month)
lb.flt.cycle('month', today.month)
lb.flt.cycle('month', today.month)
check('cycle 回到 ∪', lb.flt.state_of('month', today.month), STATE_OR)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
