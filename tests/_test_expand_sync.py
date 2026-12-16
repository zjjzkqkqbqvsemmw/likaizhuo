# -*- coding: utf-8 -*-
"""测试：相关模式窗口的两个区块"""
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
_tmp = os.path.join(HERE, '_kb_tmp', 'expand_sync')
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
names = {m['id']: m['name'] for m in app.kb.mode_list()}
linked = list(app.kb.mode_links.get(cur, set()))
print('当前模式: %s  已关联: %s' % (names.get(cur),
                                [names.get(i) for i in linked]))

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

# 已关联的应该是蓝色
for i in linked:
    nm = names.get(i)
    blue = [c for c in chips if c.text == nm and c.on]
    check('%s 是蓝色' % nm, len(blue) >= 1, True)

# 未关联的应该都在动态区（灰）
unlinked = [m for m in app.kb.mode_list()
            if m['id'] != cur and m['id'] not in linked]
for m in unlinked:
    gray = [c for c in chips if c.text == m['name'] and not c.on]
    check('%s 在动态区（灰）' % m['name'], len(gray) >= 1, True)

# 点掉一个已关联的
if linked:
    target = linked[0]
    tn = names.get(target)
    print('\n点掉:', tn)
    hit = next(c for c in chips if c.text == tn and c.on)
    hit.event_generate('<Button-1>')
    for _ in range(8):
        root.update()

    chips2 = []
    chips_of(dlg, chips2)
    print('点完后:', [(c.text, '蓝' if c.on else '灰') for c in chips2])
    blue = [c for c in chips2 if c.text == tn and c.on]
    gray = [c for c in chips2 if c.text == tn and not c.on]
    check('%s 不再是蓝色' % tn, len(blue), 0)
    check('%s 出现在动态区' % tn, len(gray) >= 1, True)

d.close()
root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
