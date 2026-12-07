# -*- coding: utf-8 -*-
"""测试数据管理与关于窗口"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import DataDialog, AboutDialog
from kb_gui_pkg.dialogs.about import VERSION

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-42s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-42s got=%r want=%r' % (label, got, want))
        bad += 1


# 用临时库，不动真实数据
tmp = os.path.join(HERE, '_kb_tmp', 'ui_data_test')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')
_src = os.path.join(kb_core.DATA_DIR, 'kb')
if os.path.isdir(_src):
    shutil.copytree(_src, os.path.join(tmp, 'kb'))

root = kb_gui.create_root()
app = kb_gui.App(root, db)
root.update()

# ---------- 设置菜单 ----------
check('有数据管理入口', hasattr(app, 'open_data'), True)
check('有关于入口', hasattr(app, 'open_about'), True)
check('设置菜单项数', app.file_menu.index('end') + 1, 5)

# ---------- 数据弹窗 ----------
d = DataDialog(root, app)
root.update()
check('数据弹窗打开', d.win.winfo_exists() > 0, True)
check('有备份目录', os.path.basename(d.bk_dir), 'backups')
check('列表已初始化', hasattr(d, '_backups'), True)

# 立即自动备份
before_names = {b['name'] for b in d._backups}
d.do_auto()
root.update()
after_names = {b['name'] for b in d._backups}
new_names = after_names - before_names
check('自动备份产生了新文件', len(new_names) >= 1, True)
check('备份文件真的存在',
      all(os.path.exists(b['path']) for b in d._backups
          if b['name'] in new_names), True)
check('保留数量不超上限', len(d._backups) <= 10, True)

# 自动备份开关
d.auto_var.set(True)
d.toggle_auto()
row = app.kb._meta_con().execute(
            "SELECT v FROM kb_meta.kb_meta WHERE k='auto_backup'").fetchone()
check('自动备份设置已存库', row[0] if row else None, '1')

d.close()

# ---------- 关于弹窗 ----------
a = AboutDialog(root, app)
root.update()
check('关于弹窗打开', a.win.winfo_exists() > 0, True)
check('版本号非空', VERSION, '1.0.0')
a.close()

# ---------- 恢复流程 ----------
import kb_backup
d2 = DataDialog(root, app)
root.update()
origin = len(app.kb.assets)
app.kb.add_item('临时条目XYZ', 'note', '')
app.kb.reload()
check('加了一条', len(app.kb.assets), origin + 1)

bp = d2._backups[0]['path']
d2._restore(bp)
root.update()
check('恢复后条目数复原', len(app.kb.assets), origin)
check('临时条目消失',
      any(x['name'] == '临时条目XYZ' for x in app.kb.assets.values()), False)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
