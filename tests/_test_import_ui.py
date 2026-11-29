# -*- coding: utf-8 -*-
"""测试导入对话框接入"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import ImportDialog

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-40s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-40s got=%r want=%r' % (label, got, want))
        bad += 1


root = kb_gui.create_root()
app = kb_gui.App(root)
root.update()

# 顶部有导入按钮
check('顶栏有导入入口', hasattr(app, 'open_import'), True)

d = ImportDialog(root, app)
root.update()
check('导入弹窗打开', d.win.winfo_exists() > 0, True)
check('有文件夹输入框', hasattr(d, 'folder_var'), True)
check('有开始按钮', hasattr(d, 'run_btn'), True)

# 预览一个文件夹
src = os.path.join(HERE, '_kb_tmp', 'import_src')
if os.path.isdir(src):
    d.folder_var.set(src)
    d.preview()
    root.update()
    body = d.text.get('1.0', 'end')
    check('预览列出文件', 'backup.py' in body, True)
    print('    预览内容前两行:', body.strip().split('\n')[:2])

# 实际导入
before = len(app.kb.assets)
d.kb = app.kb
import kb_import
res = kb_import.import_folder(app.kb, src)
d._done(res)
root.update()
check('导入后条目增加', len(app.kb.assets) > before, True)
print('   ', res.summary().replace('\n', '\n    '))

d.close()

# 清掉导入的数据，恢复原状
kb = app.kb
for t, i, n in res.created:
    kb.con.execute('DELETE FROM kb_%s WHERE id=?' % t, (i,))
kb.con.commit()
kb.reload()
check('清理后恢复原状', len(kb.assets), before)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
