# -*- coding: utf-8 -*-
"""测试重复日程的提醒：每次到点都提醒"""
import datetime
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-46s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-46s got=%r want=%r' % (label, got, want))
        bad += 1


tmp = os.path.join(HERE, '_kb_tmp', 'remind_repeat')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')
kb = kb_core.KB(db)

D = datetime.datetime
# 每天 09:00 的日程，从 12-01 开始
k = kb.add_item('每日站会', 'schedule', '', '2026-12-01 09:00', '')
kb.update_item(k, repeat='daily')
kb.reload()

print('=== 第一次检查（12-01 09:30）===')
due = kb.due_schedules(now=D(2026, 12, 1, 9, 30))
print('  到期数:', len(due))
check('第一天提醒', len(due), 1)
if due:
    print('  发生时间:', due[0]['_occ'])
    kb.mark_reminded(due[0]['key'], occ=due[0]['_occ'])

print('\n=== 同一天再检查（12-01 10:00）===')
due = kb.due_schedules(now=D(2026, 12, 1, 10, 0))
check('同一天不重复提醒', len(due), 0)

print('\n=== 第二天（12-02 09:30）===')
due = kb.due_schedules(now=D(2026, 12, 2, 9, 30))
print('  到期数:', len(due))
check('第二天再提醒', len(due), 1)
if due:
    print('  发生时间:', due[0]['_occ'])
    check('是 12-02', due[0]['_occ'].date(), datetime.date(2026, 12, 2))
    kb.mark_reminded(due[0]['key'], occ=due[0]['_occ'])

print('\n=== 跳过几天（12-05 09:30）===')
due = kb.due_schedules(now=D(2026, 12, 5, 9, 30))
check('隔了几天还是提醒', len(due), 1)
if due:
    print('  取最近一期:', due[0]['_occ'])

print('\n=== 完成的不再提醒 ===')
kb.update_item(k, done=1)
kb.reload()
due = kb.due_schedules(now=D(2026, 12, 6, 10, 0))
check('已完成不提醒', len(due), 0)

print('\n=== 没到时间不提醒 ===')
k2 = kb.add_item('未来日程', 'schedule', '', '2026-12-20 09:00', '')
kb.reload()
due = kb.due_schedules(now=D(2026, 12, 6, 10, 0))
check('未来的不提醒', len(due), 0)

kb.close()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
