# -*- coding: utf-8 -*-
"""测试日程完成 → 转为经历"""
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


tmp = os.path.join(HERE, '_kb_tmp', 'complete')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')
kb = kb_core.KB(db)

food = kb.add_item('食物', 'item')
place_txt = '市第一医院'
k = kb.add_item('周三体检', 'schedule', '空腹，带体检表',
               '2026-12-09 08:00', place_txt)
kb.add_relation(k, food)
kb.reload()

before_exp = len(kb.by_table.get('experience', []))
print('完成前经历数:', before_exp)

print('\n=== 标记完成 ===')
exp_key = kb.complete_schedule(k)
kb.reload()
print('返回的经历 key:', exp_key)
check('返回了经历 key', exp_key is not None, True)
check('日程已标完成', kb.assets[k]['done'], 1)
check('经历数 +1', len(kb.by_table.get('experience', [])), before_exp + 1)

if exp_key:
    e = kb.assets[exp_key]
    print('\n生成的新经历:')
    print('  名字:', e['name'])
    print('  时间:', e['time'])
    print('  地点:', e['place'])
    print('  正文:', e['content'])
    check('名字一致', e['name'], '周三体检')
    check('时间取日期', e['time'], '2026-12-09')
    check('地点一致', e['place'], '市第一医院')
    check('正文一致', e['content'], '空腹，带体检表')
    # 关联
    rels = kb.rel.get(exp_key, set())
    check('关联已带过来', food in rels, True)

print('\n=== 完成的不再提醒 ===')
due = kb.due_schedules(now=datetime.datetime(2026, 12, 9, 9, 0))
check('已完成不提醒', len(due), 0)

print('\n=== 改回未完成 ===')
okd = kb.reopen_schedule(k)
kb.reload()
check('改回成功', okd, True)
check('done=0', kb.assets[k]['done'], 0)

print('\n=== 完成但不转经历 ===')
k2 = kb.add_item('普通日程', 'schedule', '', '2026-12-10 10:00', '')
kb.reload()
n_before = len(kb.by_table.get('experience', []))
kb.complete_schedule(k2, make_experience=False)
kb.reload()
check('经历数不变', len(kb.by_table.get('experience', [])), n_before)
check('日程已完成', kb.assets[k2]['done'], 1)

kb.close()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
