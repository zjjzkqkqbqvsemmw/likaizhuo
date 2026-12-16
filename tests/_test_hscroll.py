# -*- coding: utf-8 -*-
"""验证横向滚动：内容超宽时出现滚动条，滚轮能左右移动"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import (EditDialog, TopEditorDialog, RelationDialog, RunResultDialog, ModeDialog)
from kb_gui_pkg.dnd import HAS_DND

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-44s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-44s got=%r want=%r' % (label, got, want))
        bad += 1


class Wheel:
    def __init__(self, delta):
        self.delta = delta


root = kb_gui.create_root()
_fixture = os.path.join(HERE, '_kb_tmp', 'fixture_data')
shutil.rmtree(_fixture, ignore_errors=True)
os.makedirs(_fixture, exist_ok=True)
import kb_seed as _seed_mod
app = kb_gui.App(root, _fixture, ask_mode=False)
_seed_mod.bootstrap(app.kb)
app.kb.reload()
app.s.switch_mode(app.kb.mode_list()[0]['id'])
app.refresh()

root.update()
root.minsize(600, 400)
root.geometry('620x900')     # App 建完再改尺寸（侧边栏占 150，主区约 470）
root.update()
for _ in range(3):
    root.update()

# 选一个关联多的词条，让展开行内容超宽
fruit = [k for k, a in app.kb.assets.items() if a['name'] == '水果'][0]
app.goto('item')
root.update()
app.on_click(fruit)
root.update()
for _ in range(3):
    root.update()

bars = getattr(app.pages['item'].cat_bar, 'exp_bars', [])
check('展开行条数', len(bars) > 0, True)
if bars:
    b = bars[0]
    bb = b.canvas.bbox('all')
    content_w = (bb[2] - bb[0]) if bb else 0
    canvas_w = b.canvas.winfo_width()
    print('  内容宽 %d / 画布宽 %d' % (content_w, canvas_w))
    # 滚动条只在内容超宽时出现（自动隐藏）
    need = content_w > canvas_w
    check('滚动条按需显示', bool(b._sb_visible), need)

    before = b.canvas.xview()
    b._wheel(Wheel(-120))          # 向下滚 = 向右移
    b.canvas.update_idletasks()
    after = b.canvas.xview()
    # 只有超宽时才真的能动
    moved = after[0] != before[0]
    check('滚轮能横向移动（超宽时才需要）', moved, need)
    print('  xview: %s → %s' % (before, after))

    # 反向滚回去
    b._wheel(Wheel(120))
    b.canvas.update_idletasks()
    back = b.canvas.xview()
    check('反向滚回', abs(back[0] - before[0]) < 0.05, True)

# 动态标签区
app.on_clear()
root.update()
for _ in range(3):
    root.update()
dyn = getattr(app.pages['item'].cat_bar, 'dyn_bar', None)
check('动态标签条存在', dyn is not None, True)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
