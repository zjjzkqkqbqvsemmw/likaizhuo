# -*- coding: utf-8 -*-
"""验证新模式管理和一级分类编辑器能正常打开"""
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg
from kb_gui_pkg.dialogs.mode_center import ModeCenter

ok = 0
bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-38s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-38s got=%r want=%r' % (label, got, want))
        bad += 1


root = kb_gui_pkg.create_root()
app = kb_gui_pkg.App(root)
root.update()

# 1. 主界面
check('主窗口标题', root.title(), '知识库')
check('一级分类有 5 个', len(app.kb.top_categories(app.s.mode_id)), 5)

# 2. 管理模式
before = len(app.kb.mode_list())
mm = ModeCenter(root, app)
root.update()
check('模式管理器打开', mm.win.winfo_exists() > 0, True)
check('列表里有两个模式', mm.listbox.size(), before)

mm.name_var.set('新模式A')
mm.do_new()
root.update()
check('新建后模式数 +1', len(app.kb.mode_list()), before + 1)
check('自动切到新模式', app.kb.mode_list()[-1]['name'], '新模式A')
new_id = app.kb.mode_list()[-1]['id']
check('新模式下沿用了原一级分类',
      [a['name'] for a in app.kb.top_categories(new_id)],
      ['食物', '动物', '物品', '电子', '家装'])

# 改名
mm.listbox.selection_clear(0, 'end')
mm.listbox.selection_set(len(app.kb.mode_list()) - 1)
mm.name_var.set('新模式B')
mm.do_rename()
root.update()
check('改名成功', app.kb.mode_list()[-1]['name'], '新模式B')

mm.win.destroy()

# 3. 一级分类编辑
te = kb_gui_pkg.TopCategoryEditor(root, app)
root.update()
check('一级分类编辑器打开', te.win.winfo_exists() > 0, True)
check('初始全选 5 个', len(te.sel_set), 5)

# 先找到"食物"的 key 并取消
food = [a for k, a in app.kb.assets.items() if a['name'] == '食物'][0]
te.toggle(food['key'])
check('取消食物后剩 4 个', len(te.sel_set), 4)
te.save()
root.update()
check('保存后一级分类只剩 4 个',
      len(app.kb.top_categories(app.s.mode_id)), 4)
check('食物已不在一级分类',
      any(a['name'] == '食物' for a in app.kb.top_categories(app.s.mode_id)),
      False)

# 4. 清理：恢复 + 删测试模式
app.kb.set_top(app.s.mode_id, [k for k in app.kb.mode_top.get(
    app.kb.mode_list()[0]['id'], [])])
for m in list(app.kb.mode_list()):
    if m['name'].startswith('新模式'):
        app.kb.delete_mode(m['id'])
app.s.switch_mode(app.kb.mode_list()[0]['id'])
app.refresh()
root.update()
print('  清理后模式:', [m['name'] for m in app.kb.mode_list()])
print('  清理后一级分类:',
      [a['name'] for a in app.kb.top_categories(app.s.mode_id)])

root.destroy()
print('结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
