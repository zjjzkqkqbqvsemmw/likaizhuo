# -*- coding: utf-8 -*-
"""测试日程提醒 + 运行代码两个新功能"""
import datetime
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import (EditDialog, TopEditorDialog, RelationDialog, RunResultDialog, ModeDialog)
from kb_gui_pkg.dnd import HAS_DND
from kb_core import T_RUN, T_SCHEDULE

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-40s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-40s got=%r want=%r' % (label, got, want))
        bad += 1


# 用数据库副本，避免污染真实数据（分库结构：复制整个 kb/ 目录）
import shutil
import kb_core
SRC = os.path.join(os.path.dirname(kb_core.DATA_DIR), 'data', 'kb')
if not os.path.isdir(SRC):
    SRC = os.path.join(kb_core.DATA_DIR, 'kb')
TMPDIR = os.path.join(HERE, '_kb_tmp', 'remind_test')
shutil.rmtree(TMPDIR, ignore_errors=True)
os.makedirs(TMPDIR, exist_ok=True)
if os.path.isdir(SRC):
    shutil.copytree(SRC, os.path.join(TMPDIR, 'kb'))
TMPDB = os.path.join(TMPDIR, 'kb.db')

root = kb_gui.create_root()
app = kb_gui.App(root, TMPDIR)
root.update()

# ---------- 运行代码 ----------
runs = {app.kb.assets[k]['name']: k for k in app.kb.by_table[T_RUN]}
k = runs['每日整理']
# 自己设一段确定的代码，不依赖副本里的内容
app.kb.update_item(k, content=(
    "items = ['苹果', '白菜', '鸡蛋']\n"
    "print('今天要整理：')\n"
    "for i, x in enumerate(items, 1):\n"
    "    print('  %d. %s' % (i, x))\n"
    "print('共 %d 项' % len(items))\n"), reminded=0)
app.kb.reset_namespace(k)
ok1, out = app.kb.run_code(k)
check('运行成功', ok1, True)
check('有输出', '今天要整理' in out, True)
check('输出已存库', bool(app.kb.assets[k]['result']), True)

# 坏代码：用一个独立的运行素材
all_runs = list(app.kb.by_table[T_RUN])
check('至少有两个运行素材', len(all_runs) >= 2, True)
bad_k = next(x for x in all_runs if x != k)
old = app.kb.assets[bad_k]['content']
app.kb.update_item(bad_k, content='print(1/0)')
app.kb.reload()
ok2, out2 = app.kb.run_code(bad_k)
check('出错时 ok=False', ok2, False)
check('错误有 traceback', 'ZeroDivisionError' in out2, True)
app.kb.update_item(bad_k, content=old)
app.kb.reload()

# 词条不能运行
item = app.kb.by_table['item'][0]
ok3, out3 = app.kb.run_code(item)
check('词条不允许运行', ok3, False)
check('提示正确', out3, '只有「运行」类素材可以执行')

# ---------- 日程提醒 ----------
sched = {app.kb.assets[k]['name']: k for k in app.kb.by_table[T_SCHEDULE]}
past = (datetime.datetime.now() - datetime.timedelta(minutes=5)
        ).strftime('%Y-%m-%d %H:%M')
future = (datetime.datetime.now() + datetime.timedelta(days=2)
          ).strftime('%Y-%m-%d %H:%M')

k1, k2 = sched['周三体检'], sched['周末买菜']
app.kb.update_item(k1, time=past)
app.kb.update_item(k2, time=future)
app.kb.reload()

due = app.kb.due_schedules()
names = [a['name'] for a in due]
check('过期的被识别', '周三体检' in names, True)
check('未到点的不提醒', '周末买菜' in names, False)

# 标记后不再提醒
app.kb.mark_reminded(k1)
app.kb.reload()
due2 = [a['name'] for a in app.kb.due_schedules()]
check('提醒过的不再出现', '周三体检' in due2, False)

# 改时间后可以再次提醒
app.kb.update_item(k1, time=past)
app.kb.reload()
due3 = [a['name'] for a in app.kb.due_schedules()]
check('改时间后可再提醒', '周三体检' in due3, True)

# 只写 HH:MM 也能解析
app.kb.update_item(k2, time='09:30')
app.kb.reload()
check('HH:MM 能解析', app.kb.assets[k2]['time'], '09:30')

# 弹窗方法可调用
try:
    app._check_reminders()
    root.update()
    ok_ui = True
except Exception as e:
    ok_ui = False
    print('    弹窗异常:', e)
check('提醒弹窗可弹出', ok_ui, True)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
