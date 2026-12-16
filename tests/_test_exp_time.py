# -*- coding: utf-8 -*-
"""经历的时间编辑：只在临时库中验证，不读写用户的真实经历。"""
import datetime
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_gui_pkg
from kb_gui_pkg.dialogs import open_edit_dialog

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK  ', label)
        ok += 1
    else:
        print('  FAIL', label, 'got=%r want=%r' % (got, want))
        bad += 1


tmp = os.path.join(HERE, '_kb_tmp', 'exp_time')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp)
root = None
try:
    kb = kb_core.KB(os.path.join(tmp, 'kb.db'))
    old_time = '2026-11-10'
    target = '2026-11-28'
    key = kb.add_item('临时经历', 'experience', '正文', old_time)
    kb.close()

    root = kb_gui_pkg.create_root()
    app = kb_gui_pkg.App(root, tmp, ask_mode=False)
    root.update()
    d2 = open_edit_dialog(root, app, key, app.kb.assets[key])
    for _ in range(4):
        root.update()
    before = str(d2.date_field.get())
    d2.date_field.value = datetime.date(2026, 11, 28)
    d2.date_field._set_var()
    d2.save()
    for _ in range(6):
        root.update()
    kb2 = kb_core.KB(tmp)
    saved = kb2.assets[key]['time']
    kb2.close()
    check('时间已保存', saved, target)
    check('编辑日期与结果一致', before, old_time)
    if saved != target:
        print('  saved=', repr(saved))
finally:
    if root is not None:
        root.destroy()
    shutil.rmtree(tmp, ignore_errors=True)
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
