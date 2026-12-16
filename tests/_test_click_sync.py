# -*- coding: utf-8 -*-
"""测试：窗口内点胶囊后，展开行立刻同步"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg
from kb_gui_pkg.dialogs.mode_center import ModeCenter, _ModeChip

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-46s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-46s got=%r want=%r' % (label, got, want))
        bad += 1


def chips_of(w, out):
    for c in w.winfo_children():
        if isinstance(c, _ModeChip):
            out.append(c)
        chips_of(c, out)


import shutil
_tmp = os.path.join(HERE, '_kb_tmp', 'click_sync')
shutil.rmtree(_tmp, ignore_errors=True)
os.makedirs(_tmp, exist_ok=True)

root = kb_gui_pkg.create_root()
app = kb_gui_pkg.App(root, _tmp, ask_mode=False)
import kb_seed
kb_seed.bootstrap(app.kb)
app.kb.reload()
app.s.switch_mode(app.kb.mode_list()[0]['id'])
app.refresh()
_modes = app.kb.mode_list()
if len(_modes) > 1:
    app.kb.link_modes(_modes[0]['id'], _modes[1]['id'])
root.update()

cur = app.s.mode_id
linked = list(app.kb.mode_links.get(cur, set()))
names = {m['id']: m['name'] for m in app.kb.mode_list()}
print('当前模式:', names.get(cur))
print('已关联:', [names.get(i) for i in linked])

d = ModeCenter(root, app)
for _ in range(4):
    root.update()
d.do_add_related()
for _ in range(10):
    root.update()

tops = [w for w in d.win.winfo_children()
        if isinstance(w, tk.Toplevel) and w.winfo_exists()]
if not tops:
    print('窗口没打开')
    root.destroy()
    sys.exit(1)
dlg = tops[0]

chips = []
chips_of(dlg, chips)
print('\n初始胶囊:', [(c.text, '蓝' if c.on else '灰') for c in chips])

if linked:
    target = linked[0]
    tn = names.get(target)
    print('\n点掉:', tn)

    # 模拟真实点击：找到那个胶囊并触发它的点击回调
    hit = None
    for c in chips:
        if c.text == tn and c.on:
            hit = c
            break
    if hit:
        hit.event_generate('<Button-1>')
        for _ in range(6):
            root.update()
        # 重画后重新收集
        chips2 = []
        chips_of(dlg, chips2)
        print('   点完后胶囊:', [(c.text, '蓝' if c.on else '灰')
                                for c in chips2])
        texts2 = [c.text for c in chips2]
        # 点掉后：它应该从「关联/展开行」消失，出现在「动态模式」区且变灰
        states = [(c.text, c.on) for c in chips2]
        print('   状态:', [(t, '蓝' if o else '灰') for t, o in states])
        blue = [(t, o) for t, o in states if t == tn and o]
        gray = [(t, o) for t, o in states if t == tn and not o]
        check('%s 不再是蓝色' % tn, len(blue), 0)
        check('%s 出现在动态区（灰）' % tn, len(gray) >= 1, True)
    else:
        print('   没找到可点的胶囊')

d.close()
root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
