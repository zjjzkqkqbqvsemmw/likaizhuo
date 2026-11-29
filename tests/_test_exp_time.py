# -*- coding: utf-8 -*-
"""测试：经历的时间能不能改"""
import datetime
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg
import kb_core
from kb_gui_pkg.dialogs import open_edit_dialog

kb = kb_core.KB()
exp = kb.by_table.get('experience', [])
if not exp:
    print('没有经历数据')
    kb.close()
    sys.exit(0)
key = exp[0]
print('测试对象:', kb.assets[key]['name'])
print('原时间:', repr(kb.assets[key]['time']))
kb.close()

root = kb_gui_pkg.create_root()
app = kb_gui_pkg.App(root, ask_mode=False)
root.update()

d = open_edit_dialog(root, app, key, app.kb.assets[key])
for _ in range(6):
    root.update()

print('\n弹窗里的字段:')
print('  time_var 存在:', hasattr(d, 'date_field'))
if hasattr(d, 'date_field'):
    print('  time_var 值:', repr(str(d.date_field.get())))
    ent_state = None
    for w in d.win.winfo_children():
        pass
    # 试着设置
    import datetime as _dt
    d.date_field.value = _dt.date(2026, 11, 28)
    d.date_field._set_var()
    root.update()
    print('  改成 2026-11-28 后:', repr(str(d.date_field.get())))

d.close()

# 实际保存测试
d2 = open_edit_dialog(root, app, key, app.kb.assets[key])
for _ in range(4):
    root.update()
d2.date_field.value = datetime.date(2026, 11, 28)
d2.date_field._set_var()
d2.save()
for _ in range(6):
    root.update()

kb2 = kb_core.KB()
print('\n保存后时间:', repr(kb2.assets[key]['time']))
kb2.close()

root.destroy()
