# -*- coding: utf-8 -*-
"""测试圆角标签组件"""
import os
import sys
import tkinter as tk

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from kb_gui_pkg.widgets import Chip
from kb_gui_pkg.theme import Theme
from kb_core import ST_NONE, ST_INTER, ST_UNION, ST_EXCL

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-38s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-38s got=%r want=%r' % (label, got, want))
        bad += 1


root = tk.Tk()
root.withdraw()
th = Theme()
frame = tk.Frame(root, bg=th.bg)
frame.pack()

clicked = []
c1 = Chip(frame, '食物', ST_NONE, lambda: clicked.append('food'), th.bg)
c1.pack()
root.update()
check('未选中标签创建成功', c1.winfo_exists() > 0, True)
check('标签有尺寸', c1.winfo_reqwidth() > 20, True)

c2 = Chip(frame, '水果', ST_INTER, lambda: None, th.bg, badge='∩')
root.update()
check('带徽章标签', '∩' in c2.text, True)

c3 = Chip(frame, '猫', ST_UNION, lambda: None, th.bg, size='sm')
root.update()
check('小标签更矮', c3._ch < c1._ch, True)

# 点击
c1.on_click()
check('点击触发回调', clicked, ['food'])

# 三种状态配色不同
colors = {}
for st, name in ((ST_NONE, 'none'), (ST_INTER, 'inter'),
                 (ST_UNION, 'union'), (ST_EXCL, 'excl')):
    fill, fg, line = Chip._colors(type('X', (), {'state': st})(), hover=False)
    colors[name] = fill
    print('    %-6s fill=%s' % (name, fill))
check('四态配色各不相同', len(set(colors.values())), 4)

# 悬停变色
none_chip = Chip(frame, '测试', ST_NONE, lambda: None, th.bg)
root.update()
f1, _, _ = none_chip._colors(hover=False)
f2, _, _ = none_chip._colors(hover=True)
check('悬停会变色', f1 != f2, True)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
