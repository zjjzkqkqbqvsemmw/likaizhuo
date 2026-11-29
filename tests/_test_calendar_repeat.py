# -*- coding: utf-8 -*-
"""测试月历展开重复日程"""
import datetime
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_core
import kb_gui_pkg

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-44s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-44s got=%r want=%r' % (label, got, want))
        bad += 1


tmp = os.path.join(HERE, '_kb_tmp', 'calendar')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')

kb = kb_core.KB(db)
import kb_seed
kb_seed.bootstrap(kb)

# 造三条日程：普通 / 每周一 / 每天
k1 = kb.add_item('普通日程', 'schedule', '', '2026-12-05 09:00', '')
k2 = kb.add_item('每周一例会', 'schedule', '', '2026-12-07 10:00', '')
kb.update_item(k2, repeat='weekly:1')
k3 = kb.add_item('每天喝水', 'schedule', '', '2026-12-01 08:00', '')
kb.update_item(k3, repeat='daily')
kb.reload()
kb.close()

root = kb_gui_pkg.create_root()
app = kb_gui_pkg.App(root, db, ask_mode=False)
root.update()
app.goto('schedule')
root.update()

page = app.pages['schedule']
page.tv.year, page.tv.month = 2026, 12
page.refresh()
root.update()

recs = page._records()
by_date = {}
undated = []
for d_, p_ in recs:
    if d_ is None:
        undated.append(p_)
    else:
        by_date.setdefault(d_, []).append(p_)
print('=== 2026 年 12 月的日程分布 ===')
for d in sorted(by_date):
    names = [x[1]['name'] for x in by_date[d]]
    print('  %s: %s' % (d, names))

# 普通日程只在 12-05
d5 = datetime.date(2026, 12, 5)
check('12-05 有普通日程',
      any(x[1]['name'] == '普通日程' for x in by_date.get(d5, [])), True)

# 每周一：12 月的周一是 7,14,21,28（月历还会带上下月格子，1-04 也正常）
mondays = [d for d in sorted(by_date)
           if any(x[1]['name'] == '每周一例会' for x in by_date[d])]
print('\n每周一例会出现日期:', [str(d) for d in mondays])
dec_mondays = [d for d in mondays if d.month == 12]
check('12 月每周一 4 次', len(dec_mondays), 4)
check('都是周一', all(d.weekday() == 0 for d in mondays), True)

# 每天：12 月应该有 31 次（可能因范围前后多显示）
daily_days = [d for d in sorted(by_date)
              if any(x[1]['name'] == '每天喝水' for x in by_date[d])]
print('每天喝水出现天数:', len(daily_days))
check('每天 >= 28 天', len(daily_days) >= 28, True)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
