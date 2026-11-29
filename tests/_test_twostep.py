# -*- coding: utf-8 -*-
"""测试两步式模式选择"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_seed
import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import ModeChooser

tmp = os.path.join(HERE, '_kb_tmp', 'twostep')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')

kb = kb_core.KB(db)
kb_seed.bootstrap(kb)
m1 = kb.mode_list()[0]['id']
m2 = kb.add_mode('学习')
m3 = kb.add_mode('项目')
kb.link_modes(m1, m2)
kb.link_modes(m1, m3)
kb.close()

root = kb_gui.create_root()
app = kb_gui.App(root, db, ask_mode=False)
root.update()

entered = []
d = ModeChooser(root, app, lambda m: entered.append(m))
for _ in range(4):
    root.update()

print('=== 第一步 ===')
print('  selected:', d.selected)
print('  全部模式:', [m['name'] for m in app.kb.mode_list()])
print('  搜到:', d._filtered() and [m['name'] for m in d._filtered()])

# 点第一个
d.select(m1)
for _ in range(4):
    root.update()

print('\n=== 第二步 ===')
print('  selected:', d.selected, '(%s)' % app.kb.assets.get(
    next((c for c in app.kb.mode_top.get(m1, [])), None), {}).get('name', ''))
print('  相关模式:', [x['name'] for x in app.kb.related_modes(m1)])

# 点相关模式切换
rel = app.kb.related_modes(m1)
if rel:
    d.select(rel[0]['id'])
    for _ in range(4):
        root.update()
    print('\n  切到相关模式后 selected:', d.selected)
    print('  它的相关模式:', [x['name'] for x in
                            app.kb.related_modes(d.selected)])

# 重新选择
d.reselect()
for _ in range(4):
    root.update()
print('\n  重新选择后 selected:', d.selected)

# 进入
d.select(m1)
for _ in range(4):
    root.update()
d.enter(m1)
for _ in range(4):
    root.update()
print('\n  点进入后回调:', entered)
print('  选择器已关:', d.win.winfo_exists() == 0)

root.destroy()
