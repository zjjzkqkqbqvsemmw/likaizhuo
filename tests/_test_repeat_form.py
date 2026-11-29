# -*- coding: utf-8 -*-
"""测试日程表单的重复规则"""
import datetime
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg
from kb_gui_pkg.dialogs import open_edit_dialog

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-42s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-42s got=%r want=%r' % (label, got, want))
        bad += 1


root = kb_gui_pkg.create_root()
app = kb_gui_pkg.App(root, ask_mode=False)
root.update()

# ---------- 新建日程，检查重复选择器 ----------
d = open_edit_dialog(root, app, None, None, new_table='schedule')
for _ in range(6):
    root.update()

check('有 repeat_field', hasattr(d, 'repeat_field'), True)
rf = d.repeat_field
check('默认不重复', rf.get(), '')

# 每天
rf.kind = 'daily'
rf._build_params()
check('每天', rf.get(), 'daily')

# 每 N 天
rf.kind = 'every'
rf.args = 3
rf._build_params()
check('每 3 天', rf.get(), 'every:3')

# 每周一三五
rf.kind = 'weekly'
rf.args = [1, 3, 5]
rf._build_params()
check('每周一三五', rf.get(), 'weekly:1,3,5')
check('描述正确', rf.describe(), '每周一、三、五')

# 每月 15
rf.kind = 'monthly'
rf.args = 15
rf._build_params()
check('每月 15 号', rf.get(), 'monthly:15')

# 每年 12-25
rf.kind = 'yearly'
rf.args = (12, 25)
rf._build_params()
check('每年 12-25', rf.get(), 'yearly:12-25')

# 回到不重复
rf.kind = ''
rf._build_params()
check('改回不重复', rf.get(), '')

d.close()

# ---------- 保存后能读回来 ----------
d2 = open_edit_dialog(root, app, None, None, new_table='schedule')
for _ in range(4):
    root.update()
d2.name_var.set('每周例会')
d2.repeat_field.kind = 'weekly'
d2.repeat_field.args = [1]
d2.repeat_field._build_params()
d2.save()
for _ in range(6):
    root.update()

found = [k for k, a in app.kb.assets.items()
         if a['name'] == '每周例会' and a['table'] == 'schedule']
check('日程已保存', len(found), 1)
if found:
    a = app.kb.assets[found[0]]
    check('repeat 已存库', a.get('repeat'), 'weekly:1')
    # 清理
    app.kb.con.execute('DELETE FROM kb_schedule WHERE id=?',
                       (found[0][1],))
    app.kb.con.commit()
    app.kb.reload()

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
