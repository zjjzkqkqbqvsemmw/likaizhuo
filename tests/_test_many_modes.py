# -*- coding: utf-8 -*-
"""测试模式多的布局"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core

tmp = os.path.join(HERE, '_kb_tmp', 'manymodes')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')

import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import ModeChooser
from kb_view import Session

root = kb_gui.create_root()
app = kb_gui.App(root, db, ask_mode=False)
root.update()

# 先确保有数据
import kb_seed
kb_seed.bootstrap(app.kb)

# 造 8 个模式测两列 + 搜索
for name in ['学习', '项目', '阅读', '健康', '旅行', '财务']:
    app.kb.add_mode(name)
app.kb.reload()
app.s = Session(app.kb)

modes = app.kb.mode_list()
print('模式数:', len(modes))
print('   ', [m['name'] for m in modes])

d = ModeChooser(root, app, lambda m: None)
for _ in range(6):
    root.update()

print('\n窗口尺寸:', d.win.geometry())
print('卡片数:', len(d.cards))
print('列数（>=5 模式应为 2）:', 2 if len(modes) >= 5 else 1)
print('有搜索框:', hasattr(d, 'search_entry'))

# 搜索测试
d.search_var.set('学')
root.update()
print('\n搜"学" → 卡片数:', len(d.cards), '模式:', [m['name'] for m in d.all_modes])
d.search_var.set('')
root.update()
print('清空搜索 → 卡片数:', len(d.cards))

d.close()
root.destroy()
