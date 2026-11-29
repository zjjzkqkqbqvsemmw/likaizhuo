# -*- coding: utf-8 -*-
"""测试重复规则引擎"""
import datetime
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_repeat as R

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-44s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-44s got=%r want=%r' % (label, got, want))
        bad += 1


D = datetime.date


def dt(y, m, d, h=9, mi=0):
    return datetime.datetime(y, m, d, h, mi)


print('=== 解析 ===')
check('空规则', R.parse(''), ('', None))
check('daily', R.parse('daily'), ('daily', None))
check('every:3', R.parse('every:3'), ('every', 3))
check('weekly:1,3', R.parse('weekly:1,3'), ('weekly', [1, 3]))
check('weekly 排序去重', R.parse('weekly:3,1,3'), ('weekly', [1, 3]))
check('monthly:15', R.parse('monthly:15'), ('monthly', 15))
check('yearly:12-25', R.parse('yearly:12-25'), ('yearly', (12, 25)))
check('非法规则', R.parse('abc'), ('', None))
check('monthly:99 非法', R.parse('monthly:99'), ('', None))

print('\n=== 描述 ===')
for rule, want in (('', '不重复'), ('daily', '每天'), ('every:3', '每 3 天'),
                   ('weekly:1,3,5', '每周一、三、五'),
                   ('monthly:15', '每月 15 号'),
                   ('yearly:12-25', '每年 12 月 25 日')):
    check('describe(%r)' % rule, R.describe(rule), want)

print('\n=== 匹配 ===')
base = dt(2026, 11, 1)      # 2026-11-01 是周日
check('daily 任意天', R.matches('daily', D(2026, 12, 25)), True)
check('every:3 第0天', R.matches('every:3', D(2026, 11, 1), D(2026, 11, 1)),
      True)
check('every:3 第3天', R.matches('every:3', D(2026, 11, 4), D(2026, 11, 1)),
      True)
check('every:3 第1天', R.matches('every:3', D(2026, 11, 2), D(2026, 11, 1)),
      False)
# 2026-11-02 是周一
check('weekly:1 周一', R.matches('weekly:1', D(2026, 11, 2)), True)
check('weekly:1 周二', R.matches('weekly:1', D(2026, 11, 3)), False)
check('weekly:1,3 周三', R.matches('weekly:1,3', D(2026, 11, 4)), True)
check('monthly:15', R.matches('monthly:15', D(2026, 11, 15)), True)
check('monthly:15 其他天', R.matches('monthly:15', D(2026, 11, 16)), False)
check('yearly:12-25', R.matches('yearly:12-25', D(2026, 12, 25)), True)
check('yearly:12-25 其他天', R.matches('yearly:12-25', D(2026, 12, 26)),
      False)

print('\n=== 展开 ===')
# 每天：11-01 到 11-05 应该 5 个
res = R.expand('daily', dt(2026, 11, 1), D(2026, 11, 1), D(2026, 11, 5))
check('每天 5 天', len(res), 5)
check('第一个是 11-01', res[0].date(), D(2026, 11, 1))
check('时刻保留', res[0].hour, 9)

# 每周一：11 月的周一是 2,9,16,23,30
res = R.expand('weekly:1', dt(2026, 11, 1), D(2026, 11, 1), D(2026, 11, 30))
check('每周一 5 次', len(res), 5)
print('   日期:', [x.strftime('%m-%d') for x in res])

# 每月 15 号：11、12 月共 2 次
res = R.expand('monthly:15', dt(2026, 11, 1), D(2026, 11, 1),
               D(2026, 12, 31))
check('每月15号 2 次', len(res), 2)

# 每年 12-25：只 1 次
res = R.expand('yearly:12-25', dt(2026, 1, 1), D(2026, 1, 1),
               D(2026, 12, 31))
check('每年 1 次', len(res), 1)

# 每 3 天
res = R.expand('every:3', dt(2026, 11, 1), D(2026, 11, 1), D(2026, 11, 10))
check('每3天 4 次', len(res), 4)
print('   日期:', [x.strftime('%m-%d') for x in res])

print('\n=== 下一次 ===')
n = R.next_after('weekly:1', dt(2026, 11, 1), dt(2026, 11, 2))
check('周一之后的下一次', n.date() if n else None, D(2026, 11, 9))

print('\n=== 构造 ===')
check('make_every', R.make_every(3), 'every:3')
check('make_weekly', R.make_weekly([3, 1]), 'weekly:1,3')
check('make_monthly', R.make_monthly(15), 'monthly:15')
check('make_yearly', R.make_yearly(12, 25), 'yearly:12-25')

print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
