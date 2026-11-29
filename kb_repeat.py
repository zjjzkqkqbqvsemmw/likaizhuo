# -*- coding: utf-8 -*-
"""日程重复规则

规则存在 kb_schedule.repeat 字段，格式：

    ''             不重复
    'daily'        每天
    'every:3'      每 3 天
    'weekly:1,3,5' 每周一三五（1=周一 … 7=周日）
    'monthly:15'   每月 15 号
    'yearly:12-25' 每年 12 月 25 日

对外接口：
    matches(rule, date)          这一天是否符合规则
    describe(rule)               规则的文字说明
    expand(rule, start_dt, from_date, to_date)
        把规则展开成 [from_date, to_date] 之间的所有具体日期时间
"""
import datetime
import re

WEEK_NAMES = ['一', '二', '三', '四', '五', '六', '日']


def parse(rule):
    """解析规则字符串 → (kind, args) 元组。非法规则返回 ('', None)。"""
    rule = (rule or '').strip()
    if not rule:
        return '', None
    if rule == 'daily':
        return 'daily', None

    m = re.fullmatch(r'every:(\d+)', rule)
    if m:
        n = int(m.group(1))
        return ('every', n) if n >= 1 else ('', None)

    m = re.fullmatch(r'weekly:([\d,]+)', rule)
    if m:
        days = sorted({int(x) for x in m.group(1).split(',') if x})
        days = [d for d in days if 1 <= d <= 7]
        return ('weekly', days) if days else ('', None)

    m = re.fullmatch(r'monthly:(\d+)', rule)
    if m:
        d = int(m.group(1))
        return ('monthly', d) if 1 <= d <= 31 else ('', None)

    m = re.fullmatch(r'yearly:(\d{1,2})-(\d{1,2})', rule)
    if m:
        mo, d = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return 'yearly', (mo, d)
    return '', None


def describe(rule):
    """规则的中文说明。"""
    kind, args = parse(rule)
    if kind == '':
        return '不重复'
    if kind == 'daily':
        return '每天'
    if kind == 'every':
        return '每 %d 天' % args
    if kind == 'weekly':
        if len(args) == 7:
            return '每天'
        return '每周' + '、'.join(WEEK_NAMES[d - 1] for d in args)
    if kind == 'monthly':
        return '每月 %d 号' % args
    if kind == 'yearly':
        return '每年 %d 月 %d 日' % args
    return '不重复'


def matches(rule, date, start_date=None):
    """date 是否符合规则。

    start_date 是起始日期（第一期），用来算「每 N 天」的偏移。
    """
    kind, args = parse(rule)
    if kind == '':
        return False
    if start_date is not None and date < start_date:
        return False

    if kind == 'daily':
        return True
    if kind == 'every':
        if start_date is None:
            return False
        return (date - start_date).days % args == 0
    if kind == 'weekly':
        # Python 的 weekday(): 周一=0 … 周日=6
        return (date.weekday() + 1) in args
    if kind == 'monthly':
        return date.day == args
    if kind == 'yearly':
        mo, d = args
        return date.month == mo and date.day == d
    return False


def expand(rule, base_time, from_date, to_date, limit=400):
    """把规则展开成 [from_date, to_date] 内所有发生的 datetime。

    base_time 是原始时间（datetime），提供时刻和「每 N 天」的起点。
    不重复时只返回 base_time 自己（如果在范围内）。
    返回按时间升序的 datetime 列表。
    """
    if base_time is None:
        return []
    kind, args = parse(rule)
    start_date = base_time.date()

    if kind == '':
        d = base_time
        if from_date <= d.date() <= to_date:
            return [d]
        return []

    out = []
    day = from_date
    # 「每 N 天」从起始日算；其他规则从 from_date 开始扫
    while day <= to_date and len(out) < limit:
        if matches(rule, day, start_date):
            out.append(datetime.datetime.combine(day, base_time.time()))
        day += datetime.timedelta(days=1)
    return out


def next_after(rule, base_time, after_dt):
    """下一次发生的时间（严格大于 after_dt）。没有则 None。"""
    if base_time is None:
        return None
    kind, args = parse(rule)
    if kind == '':
        return base_time if base_time > after_dt else None
    start = max(after_dt.date(), base_time.date())
    res = expand(rule, base_time, start, start + datetime.timedelta(days=400))
    for d in res:
        if d > after_dt:
            return d
    return None


def last_at_or_before(rule, base_time, now_dt):
    """最近一次已经发生的时间（<= now_dt）。没有则 None。

    重复日程的提醒用这个：找「这一期」应该提醒哪一次。
    """
    if base_time is None:
        return None
    kind, args = parse(rule)
    if kind == '':
        return base_time if base_time <= now_dt else None

    # 往前看 400 天足够覆盖所有规则（每年也够）
    start = max(base_time.date(), now_dt.date() - datetime.timedelta(days=400))
    res = expand(rule, base_time, start, now_dt.date())
    best = None
    for d in res:
        if d <= now_dt:
            best = d
    return best


# ---------- 构造规则字符串 ----------
def make_daily():
    return 'daily'


def make_every(n):
    return 'every:%d' % max(1, int(n))


def make_weekly(days):
    days = sorted({int(d) for d in days if 1 <= int(d) <= 7})
    return 'weekly:' + ','.join(str(d) for d in days) if days else ''


def make_monthly(day):
    return 'monthly:%d' % min(31, max(1, int(day)))


def make_yearly(month, day):
    return 'yearly:%d-%d' % (month, day)
