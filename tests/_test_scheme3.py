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
app = kb_gui_pkg.App(root)
root.update()

check('顶栏有模式按钮 + 新建素材',
      app.mode_btn.winfo_exists() > 0, True)
check('模式菜单里有模式项',
      app.mode_menu.index('end') >= 3, True)
tops = [w.cget('text') for w in app.top_wrap.winfo_children()
        if hasattr(w, 'cget')]
check('一级分类末尾有 + 编辑', tops[-1], '+ 编辑')
check('一级分类 5 个', len(tops) - 1, 5)

# 直接调用新建模式的数据层路径
before = len(app.kb.mode_list())
new_id = app.kb.add_mode('方案3测试', copy_top_from=app.s.mode_id)
check('新建模式数 +1', len(app.kb.mode_list()), before + 1)
check('沿用了当前一级分类',
      [a['name'] for a in app.kb.top_categories(new_id)],
      ['食物', '动物', '物品', '电子', '家装'])

app.s.switch_mode(new_id)
app.refresh()
root.update()
check('切到新模式下标题正确', app.mode_btn.cget('text').strip().rstrip('▾').strip(),
      '方案3测试')
check('新模式下也显示 + 编辑',
      [w.cget('text') for w in app.top_wrap.winfo_children()
       if hasattr(w, 'cget')][-1], '+ 编辑')

# 一级分类编辑器打开
ed = kb_gui_pkg.TopCategoryEditor(root, app)
root.update()
check('一级分类编辑器打开', ed.win.winfo_exists() > 0, True)
check('初始全选 5 个', len(ed.sel_set), 5)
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
