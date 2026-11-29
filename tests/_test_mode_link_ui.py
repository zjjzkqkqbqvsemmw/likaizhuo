# -*- coding: utf-8 -*-
"""测试模式关联的界面"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_seed
import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import ModeChooser, ModeDialog
from kb_view import Session

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-44s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-44s got=%r want=%r' % (label, got, want))
        bad += 1


# 独立库
tmp = os.path.join(HERE, '_kb_tmp', 'linkui')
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

print('=== 数据层 ===')
m1 = app.kb.mode_list()[0]['id']
rel = app.kb.related_modes(m1)
print('  日常的相关模式:', [m['name'] for m in rel])
check('有 2 个相关模式', len(rel), 2)

print('\n=== 模式选择器显示相关 ===')
d = ModeChooser(root, app, lambda m: None)
for _ in range(6):
    root.update()
check('选择器打开', d.win.winfo_exists() > 0, True)

# 相关模式显示在「模式中心」，不在启动选择器里
from kb_gui_pkg.dialogs.mode_center import ModeCenter
mc = ModeCenter(root, app)
for _ in range(6):
    root.update()
found = []


def walk(w):
    try:
        t = w.cget('text')
        if t:
            found.append(str(t))
    except Exception:
        pass
    for c in w.winfo_children():
        walk(c)


walk(mc.outer)
print('  模式中心文字:', found[:12])
check('显示「相关模式」', '相关模式' in found, True)
check('列出学习', '学习' in found, True)
check('列出项目', '项目' in found, True)
mc.close()

# 点相关模式能跳转
picked = []
d.close()
d2 = ModeChooser(root, app, lambda m: picked.append(m))
for _ in range(6):
    root.update()
d2.pick(m2)
root.update()
check('点相关模式能跳', picked, [m2])

print('\n=== 模式管理界面 ===')
md = ModeDialog(root, app)
for _ in range(6):
    root.update()
check('管理界面打开', md.win.winfo_exists() > 0, True)
# 每行是一个 bg=th.soft 的 frame，用它来数
rows = [w for w in md.list_area.winfo_children()]
print('  列表条目数:', len(rows))
check('列出所有模式', len(rows), len(app.kb.mode_list()))

# 取消关联
md.do_unlink(m1, m2)
root.update()
check('取消后剩 1 个', len(app.kb.related_modes(m1)), 1)

md.close()
root.destroy()

print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
