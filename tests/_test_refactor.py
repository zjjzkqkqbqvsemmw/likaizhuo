# -*- coding: utf-8 -*-
"""精简重构后的完整回归测试"""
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

# ---------- 主窗口 ----------
check('主窗口标题带版本', root.title().startswith('知识库'), True)
check('模式按钮有文字', '模式中心' in app.mode_btn.cget('text'), True)
check('侧边栏显示当前模式', app.mode_name.cget('text'), '日常')

# ---------- 四态切换 ----------
food = [k for k, a in app.kb.assets.items() if a['name'] == '食物'][0]
app.goto('item')
root.update()
app.on_click(food)
root.update()
check('点食物 → ∩', app.s.states.get(food), 1)
check('展开行出现 1 行', len(app.pages['item'].cat_bar.exp_wrap.winfo_children()), 1)
app.on_click(food); app.on_click(food); root.update()
check('三次点击 → −', app.s.states.get(food), 3)
app.on_click(food); root.update()
check('四次点击 → 未选', food in app.s.states, False)

# ---------- 详情展开 ----------
app.goto('item'); root.update()
app.on_click(food); root.update()
# 结果里不含「食物」自己（集合不含自己），取结果第一行来测
first_row = app.s.view()['result']['rows'][0]['key']
app.on_toggle_detail(first_row); root.update()
check('详情已展开', first_row in app._open_details, True)
# 详情数据现在由视图层给出
check('详情有数据',
      bool(app.s.view().get('details', {}).get(first_row)), True)
app.on_toggle_detail(first_row); root.update()
check('详情已收起', first_row in app._open_details, False)
app.on_clear(); root.update()

# ---------- 编辑素材弹窗 ----------
key = [k for k, a in app.kb.assets.items() if a['name'] == '苹果'][0]
d1 = EditDialog(root, app, key, app.kb.assets[key])
root.update()
check('编辑弹窗打开', d1.win.winfo_exists() > 0, True)
check('名称已填入', d1.name_var.get(), '苹果')
d1.close()
check('编辑弹窗关闭', d1.win.winfo_exists() == 0, True)

# ---------- 新建弹窗 ----------
d2 = EditDialog(root, app, None, None)
root.update()
check('新建弹窗打开', d2.win.winfo_exists() > 0, True)
check('新建时为空', d2.name_var.get(), '')
d2.close()

# ---------- 一级分类编辑 ----------
d3 = TopEditorDialog(root, app)
root.update(); root.update()
check('一级分类弹窗打开', d3.win.winfo_exists() > 0, True)
n_top = len(d3.sel)
print('    当前一级分类 %d 个' % n_top)
check('有已选分类', n_top > 0, True)

# 如果食物已在一级分类里，先取消再恢复；否则反过来
in_top = food in d3.sel
d3.toggle(food)
check('切换后数量变化', len(d3.sel), n_top - 1 if in_top else n_top + 1)
d3.toggle(food)
check('再切回来恢复', len(d3.sel), n_top)
d3.close()

# ---------- 编辑关联 ----------
d4 = RelationDialog(root, app, food)
root.update(); root.update()
check('关联弹窗打开', d4.win.winfo_exists() > 0, True)
check('关联已选中若干', len(d4.sel) > 0, True)
d4.close()

# ---------- 模式管理 ----------
d5 = ModeDialog(root, app)
root.update()
check('模式弹窗打开', d5.win.winfo_exists() > 0, True)
n_rows = len(d5.list_area.winfo_children())
check('模式列表项数与库一致', n_rows, len(app.kb.mode_list()))
d5.close()

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
