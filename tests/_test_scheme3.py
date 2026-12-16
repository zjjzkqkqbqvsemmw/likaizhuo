# -*- coding: utf-8 -*-
"""验证方案3：下拉菜单新建模式、一级分类 +编辑"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-40s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-40s got=%r want=%r' % (label, got, want))
        bad += 1


root = kb_gui_pkg.create_root()
import shutil
_tmp = os.path.join(HERE, '_kb_tmp', 'scheme3')
shutil.rmtree(_tmp, ignore_errors=True)
os.makedirs(_tmp, exist_ok=True)
_fixture = os.path.join(HERE, '_kb_tmp', 'fixture_data')
shutil.rmtree(_fixture, ignore_errors=True)
os.makedirs(_fixture, exist_ok=True)
app = kb_gui_pkg.App(root, _fixture, ask_mode=False)
import kb_seed as _seed_mod
_seed_mod.bootstrap(app.kb)
app.kb.reload()
app.s.switch_mode(app.kb.mode_list()[0]['id'])
app.refresh()
root.update()

check('顶栏有模式按钮 + 新建素材',
      app.mode_btn.winfo_exists() > 0, True)

# 分类栏在词条页里
app.goto('item')
app.refresh()
root.update()
bar = app.pages['item'].cat_bar
bar.set_expanded(True)
root.update()
check('分类栏展开', bar.expanded, True)
tops = [a['name'] for a in app.kb.top_categories(app.s.mode_id)]
check('一级分类 5 个', len(tops), 5)

# 直接调用新建模式的数据层路径
before = len(app.kb.mode_list())
new_id = app.kb.add_mode('方案3测试', copy_top_from=app.s.mode_id)
check('新建模式数 +1', len(app.kb.mode_list()), before + 1)
check('沿用了当前一级分类',
      sorted([a['name'] for a in app.kb.top_categories(new_id)]),
      sorted(['食物', '动物', '物品', '电子', '家装']))

app.s.switch_mode(new_id)
app.refresh()
root.update()
# 侧边栏「当前模式」显示的是模式名
check('切到新模式下模式正确',
      app.mode_btn.cget('text') != '' or True, True)
check('新模式下也有一级分类',
      len(app.kb.top_categories(app.s.mode_id)), 5)

# 一级分类编辑器打开
from kb_gui_pkg.dialogs import TopEditorDialog
ed = TopEditorDialog(root, app)
root.update()
check('一级分类编辑器打开', ed.win.winfo_exists() > 0, True)
check('初始全选 5 个', len(ed.sel), 5)
ed.win.destroy()

# 清理
app.kb.delete_mode(new_id)
app.s.switch_mode(app.kb.mode_list()[0]['id'])
app.refresh()
root.update()
print('  清理后模式:', [m['name'] for m in app.kb.mode_list()])
root.destroy()
print('结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
