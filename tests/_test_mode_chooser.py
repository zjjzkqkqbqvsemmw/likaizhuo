# -*- coding: utf-8 -*-
"""测试模式选择器"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import ModeChooser

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-42s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-42s got=%r want=%r' % (label, got, want))
        bad += 1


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

picked = []
d = ModeChooser(root, app, lambda m: picked.append(m))
root.update()

check('选择器打开', d.win.winfo_exists() > 0, True)
check('标题是选择模式', d.win.title(), '选择模式')
modes = app.kb.mode_list()
print('    模式列表:', [m['name'] for m in modes])
check('列出所有模式', len(d.cards), len(modes))
check('有卡片', len(d.cards) > 0, True)

# 每个模式的分类数
for m in modes:
    c = d._counts(m['id'])
    print('    %-6s 素材 %d · 一级分类 %d' % (m['name'], c['total'],
                                              c['top']))

# 选第一个
first = modes[0]['id']
d.pick(first)
root.update()
check('选择后关闭', d.win.winfo_exists() == 0, True)
check('回调收到模式', picked, [first])

# 记住上次选择
row = app.kb._meta_con().execute(
            "SELECT v FROM kb_meta.kb_meta WHERE k='last_mode'").fetchone()
check('记下上次模式', int(row[0]) if row else None, first)

# 再开一次，应该能读到上次
d2 = ModeChooser(root, app, lambda m: None)
root.update()
check('能读到上次模式', d2._last_mode_id(), first)
d2.close()

# 键盘选择
d3 = ModeChooser(root, app, lambda m: picked.append(m))
root.update()


class Ev:
    keysym = '2'
    char = '2'


d3._on_key(Ev())
root.update()
if len(modes) >= 2:
    check('键盘数字选中', d3.selected, modes[1]['id'])

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
