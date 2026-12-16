# -*- coding: utf-8 -*-
"""测试代码高亮接入界面：编辑弹窗 + 详情显示"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import EditDialog
from kb_gui_pkg.code_editor import HAS_PYGMENTS
from kb_core import T_RUN, T_NOTE, T_ITEM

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

check('Pygments 可用', HAS_PYGMENTS, True)

# ---------- 运行类：打开编辑弹窗，应该是代码编辑器 ----------
run_key = app.kb.by_table[T_RUN][0]
d = EditDialog(root, app, run_key, app.kb.assets[run_key])
root.update()
check('运行类用代码编辑器', hasattr(d, 'code'), True)
check('运行类没有普通文本框', hasattr(d, 'text'), False)
code = d.code.get_text()
check('代码内容已载入', len(code) > 0, True)
print('    代码前两行:', repr(code.split(chr(10))[:2]))

tags = [t for t in d.code.text.tag_names() if t.startswith('tok_')]
painted = [t for t in tags if d.code.text.tag_ranges(t)]
check('代码有高亮着色', len(painted) > 0, True)
print('    着色标签:', painted)

# Ctrl+S 能保存
d.save()
root.update()
check('保存后弹窗关闭', d.win.winfo_exists() == 0, True)

# ---------- 笔记：普通文本框 ----------
note_key = app.kb.by_table[T_NOTE][0]
d2 = EditDialog(root, app, note_key, app.kb.assets[note_key])
root.update()
check('笔记用普通文本框', hasattr(d2, 'text'), True)
check('笔记没有代码编辑器', hasattr(d2, 'code'), False)
d2.close()

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
