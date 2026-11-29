# -*- coding: utf-8 -*-
"""验证：模式中心的「选择模式」→ 全屏选择器 → 选完切换"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs.mode_center import ModeCenter

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-44s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-44s got=%r want=%r' % (label, got, want))
        bad += 1


def top_levels(root):
    return [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)
            and w.winfo_exists()]


root = kb_gui.create_root()
app = kb_gui.App(root, ask_mode=False)
root.geometry('1280x860')
root.update()

old = app.s.mode_id
print('当前模式:', old)

d = ModeCenter(root, app)
for _ in range(4):
    root.update()
check('模式中心打开', d.win.winfo_exists() > 0, True)

# 点「选择模式」
d.go_pick()
for _ in range(8):
    root.update()

check('模式中心关闭', d.win.winfo_exists() == 0, True)
tops = top_levels(root)
check('打开了 1 个新窗口', len(tops), 1)
if tops:
    check('新窗口是全屏选择器', tops[0].title(), '选择模式')
    chooser = tops[0]

    # 找第二个模式
    modes = app.kb.mode_list()
    target = next((m for m in modes if m['id'] != old), None)
    if target:
        # 找到 ModeChooser 实例并操作
        import gc
        found = None
        for o in gc.get_objects():
            if type(o).__name__ == 'ModeChooser':
                found = o
                break
        if found:
            found.select(target['id'])
            for _ in range(4):
                root.update()
            found.enter(target['id'])
            for _ in range(6):
                root.update()
            check('选完后模式已切换', app.s.mode_id, target['id'])
            print('    切到:', target['name'])
        else:
            print('    找不到 ModeChooser 实例，跳过')

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
