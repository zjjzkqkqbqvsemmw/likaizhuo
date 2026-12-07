# -*- coding: utf-8 -*-
"""首页：按「时间 + 行动」排序

    今天要做     今天到期的日程（最紧急）
    接下来       未来 7 天的日程
    最近动过     按 updated_at 排序的素材
    全部统计     五类数量 + 筛选入口
"""
import datetime
import tkinter as tk

from ..theme import (FONT, F9, F10, F11, F14,
                     TYPE_ICON, TYPE_SOFT, TYPE_TEXT, ALL_TABLES,
                     TABLE_LABEL, S4, S8, S12, S16, S24,
                     label, clear)
from .base import Page
from .filter_bar import FilterBar
from kb_core import (T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN,
                     _parse_dt)

PAGE_OF = {T_ITEM: 'item', T_NOTE: 'note', T_SCHEDULE: 'schedule',
           T_EXPERIENCE: 'experience', T_RUN: 'run'}


def human_time(ts):
    """把时间戳转成「刚刚 / 3 小时前 / 昨天 / 3 天前」。"""
    if not ts:
        return ''
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
        try:
            t = datetime.datetime.strptime(ts, fmt)
            break
        except ValueError:
            continue
    else:
        return ts

    now = datetime.datetime.now()
    delta = now - t
    secs = delta.total_seconds()

    if secs < 60:
        return '刚刚'
    if secs < 3600:
        return '%d 分钟前' % int(secs // 60)
    if secs < 86400 and t.date() == now.date():
        return '%d 小时前' % int(secs // 3600)
    days = (now.date() - t.date()).days
    if days == 0:
        return '%d 小时前' % max(1, int(secs // 3600))
    if days == 1:
        return '昨天'
    if days < 7:
        return '%d 天前' % days
    if days < 30:
        return '%d 周前' % (days // 7)
    return t.strftime('%Y-%m-%d')


class HomePage(Page):
    title = '首页'

    def build(self):
        th = self.theme

        # 整页用 grid：上半是原本的内容，下半两个列表各占一半
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=0)      # 原本内容：固定高度
        self.rowconfigure(1, weight=1)      # 今天要做：一半
        self.rowconfigure(2, weight=1)      # 接下来：一半

        # ===== 原本的内容区 =====
        top = tk.Frame(self, bg=th.bg)
        top.grid(row=0, column=0, sticky='ew')
        self.box = tk.Frame(top, bg=th.bg)
        self.box.pack(fill='x', padx=S24, pady=(S16, S8))

        # 问候
        self.welcome = label(self.box, '', th, bold=True, size=F14)
        self.welcome.pack(anchor='w')
        self.sub = label(self.box, '', th, size=F10)
        self.sub.pack(anchor='w', pady=(2, S12))

        # 五类统计卡片
        self.stats_row = tk.Frame(self.box, bg=th.bg)
        self.stats_row.pack(fill='x', pady=(0, S12))

        # 筛选栏
        self.filter_holder = tk.Frame(self.box, bg=th.bg)
        self.filter_holder.pack(fill='x', pady=(0, S8))
        self.cat_bar = FilterBar(self.filter_holder, self, full=False)
        self.cat_bar.pack(fill='x')

        # ===== 今天要做（占剩余空间一半）=====
        t_holder = tk.Frame(self, bg=th.bg)
        t_holder.grid(row=1, column=0, sticky='nsew', padx=S24, pady=(S8, S8))
        self.today_head = self._section(t_holder, '今天要做')
        self.today_box = tk.Frame(t_holder, bg=th.bg)
        self.today_box.pack(fill='both', expand=True, pady=(S4, 0))

        # ===== 接下来（占剩余空间一半）=====
        n_holder = tk.Frame(self, bg=th.bg)
        n_holder.grid(row=2, column=0, sticky='nsew', padx=S24, pady=(0, S16))
        self.next_head = self._section(n_holder, '接下来')
        self.next_box = tk.Frame(n_holder, bg=th.bg)
        self.next_box.pack(fill='both', expand=True, pady=(S4, 0))

        # 「最近动过」已移除，保留对象避免其它代码引用出错
        self.recent_head = None
        self.recent_box = tk.Frame(self, bg=th.bg)

    def _section(self, parent, title):
        th = self.theme
        row = tk.Frame(parent, bg=th.bg)
        row.pack(fill='x', pady=(0, 2))
        lbl = label(row, title, th, bold=True, size=F11)
        lbl.pack(side='left')
        return row

    # ---------- 渲染 ----------
    def refresh(self, view=None):
        th = self.theme
        if view is not None:
            self.cat_bar.render(view)

        now = datetime.datetime.now()
        hour = now.hour
        greet = ('凌晨好' if hour < 6 else '早上好' if hour < 11
                 else '中午好' if hour < 14 else '下午好'
                 if hour < 18 else '晚上好')
        self.welcome.configure(text='%s，%s' % (greet, now.strftime('%Y-%m-%d')))

        filtering = bool(self.app.s.states) or bool(self.app.s.query)
        counts = {}
        for t in ALL_TABLES:
            keys = self.kb.by_table.get(t, [])
            if filtering:
                keys = [k for k in keys if self._passes(k)]
            counts[t] = len(keys)
        total = sum(counts.values())

        if filtering:
            all_total = sum(len(self.kb.by_table.get(t, []))
                            for t in ALL_TABLES)
            self.sub.configure(
                text='筛选出 %d 条（共 %d 条）' % (total, all_total),
                fg=th.accent)
        else:
            self.sub.configure(text='共 %d 条素材' % total, fg=th.muted)

        self._render_stats(counts)
        self._render_today(now)
        self._render_next(now)

    def _schedules(self):
        """取所有日程（遵守筛选），返回 [(dt, asset)] 按时间升序。"""
        out = []
        for k in self.kb.by_table.get(T_SCHEDULE, []):
            if not self._passes(k):
                continue
            a = self.kb.assets[k]
            dt = _parse_dt(a.get('time', ''))
            if dt:
                out.append((dt, a))
        out.sort(key=lambda x: x[0])
        return out

    # 首页两个列表每页显示的条数
    # 首页列表每项大概多高、最少显示几条
    HOME_ITEM_H = 38
    HOME_MIN = 3

    def _home_per_page(self, box):
        """按列表区高度算这一页能放几条。"""
        try:
            h = box.winfo_height()
        except Exception:
            h = 0
        if h <= 60:
            try:
                h = box.winfo_reqheight()
            except Exception:
                h = 0
        if h <= 60:
            return 5
        # 扣掉分页条高度，再按每项高度算
        return max(self.HOME_MIN, int((h - 30) // self.HOME_ITEM_H))

    def _render_today(self, now):
        th = self.theme
        today = now.date()
        items = [(dt, a) for dt, a in self._schedules() if dt.date() == today]

        # 内容没变就跳过重建
        sig = (tuple((d.isoformat(), a.get('name','')) for d, a in items),
               getattr(self, '_page_today', 1))
        if not self._sig_changed('today', sig):
            return

        clear(self.today_box)
        if not items:
            label(self.today_box, '今天没有安排', th, size=F9).pack(
                anchor='w', pady=2)
            return
        self._paged_rows(self.today_box, items, 'today', show_date=False)

    def _render_next(self, now):
        th = self.theme
        today = now.date()
        limit = today + datetime.timedelta(days=30)
        items = [(dt, a) for dt, a in self._schedules()
                 if today < dt.date() <= limit]

        # 内容没变就跳过重建
        sig = (tuple((d.isoformat(), a.get('name','')) for d, a in items),
               getattr(self, '_page_next', 1))
        if not self._sig_changed('next', sig):
            return

        clear(self.next_box)
        if not items:
            label(self.next_box, '未来 30 天没有安排', th, size=F9).pack(
                anchor='w', pady=2)
            return
        self._paged_rows(self.next_box, items, 'next', show_date=True)

    def _paged_rows(self, box, items, which, show_date):
        """带分页的列表。which 用来分别记两个列表的页码。"""
        th = self.theme
        size = self._home_per_page(box)
        pages = max(1, (len(items) + size - 1) // size)
        key = '_page_' + which
        cur = min(max(1, getattr(self, key, 1)), pages)
        setattr(self, key, cur)

        # 分页条先占住底部，列表占剩下的空间
        bar = tk.Frame(box, bg=th.bg)
        bar.pack(side='bottom', fill='x', pady=(4, 0))
        rows = tk.Frame(box, bg=th.bg)
        rows.pack(side='top', fill='both', expand=True)

        start = (cur - 1) * size
        for dt, a in items[start:start + size]:
            self._sched_row(rows, dt, a, show_date=show_date)

        if pages <= 1:
            return

        def go(p, k=key):
            setattr(self, k, p)
            self.refresh()

        prev_on = cur > 1
        tk.Button(bar, text='‹', relief='flat', bd=0, bg=th.bg,
                  fg=th.accent if prev_on else '#c3c9d4', font=(FONT, 9),
                  cursor='hand2' if prev_on else 'arrow',
                  command=(lambda: go(cur - 1)) if prev_on
                  else lambda: None).pack(side='left')

        tk.Label(bar, text='%d / %d' % (cur, pages), bg=th.bg,
                 fg=th.muted, font=(FONT, 9)).pack(side='left',
                                                   padx=6)

        nxt_on = cur < pages
        tk.Button(bar, text='›', relief='flat', bd=0, bg=th.bg,
                  fg=th.accent if nxt_on else '#c3c9d4', font=(FONT, 9),
                  cursor='hand2' if nxt_on else 'arrow',
                  command=(lambda: go(cur + 1)) if nxt_on
                  else lambda: None).pack(side='left')

        tk.Label(bar, text='共 %d 条' % len(items), bg=th.bg,
                 fg=th.muted, font=(FONT, 9)).pack(side='right')

    def _sched_row(self, parent, dt, a, show_date):
        th = self.theme
        row = tk.Frame(parent, bg=th.soft, cursor='hand2')
        row.pack(fill='x', pady=1)
        text = dt.strftime('%m-%d %H:%M') if show_date else dt.strftime('%H:%M')
        tk.Label(row, text=text, bg=th.soft, fg=th.accent,
                 font=(FONT, F9, 'bold'), width=11,
                 anchor='w').pack(side='left', padx=(S12, S8), pady=5)
        tk.Label(row, text=a['name'], bg=th.soft, fg=th.fg,
                 font=(FONT, F10), anchor='w').pack(side='left')
        key = a['key']
        for w in (row,) + tuple(row.winfo_children()):
            w.bind('<Button-1>', lambda e, k=key: self.app.open_edit(k))

    def _render_recent(self):
        th = self.theme
        clear(self.recent_box)
        items = [a for a in self.kb.assets.values() if self._passes(a['key'])]
        items.sort(key=lambda a: (a.get('updated_at') or ''), reverse=True)
        items = [a for a in items if a.get('updated_at')][:6]

        if not items:
            label(self.recent_box, '还没有改动记录',
                  th, size=F9).pack(anchor='w', pady=2)
            label(self.recent_box,
                  '（改过或新建的素材会出现在这里）',
                  th, size=F9).pack(anchor='w')
            return
        for a in items:
            row = tk.Frame(self.recent_box, bg=th.bg, cursor='hand2')
            row.pack(fill='x', pady=1)
            bg = TYPE_SOFT.get(a['table'], '#eef1f5')
            fg = TYPE_TEXT.get(a['table'], th.muted)
            tk.Label(row, text=' ' + TABLE_LABEL[a['table']] + ' ', bg=bg,
                     fg=fg, font=(FONT, 8)).pack(side='left', pady=4)
            tk.Label(row, text=a['name'], bg=th.bg, fg=th.fg,
                     font=(FONT, F10), anchor='w').pack(
                side='left', fill='x', expand=True, padx=(S8, 0))
            tk.Label(row, text=human_time(a.get('updated_at')), bg=th.bg,
                     fg=th.muted, font=(FONT, F9)).pack(side='right',
                                                        padx=(0, S8))
            key = a['key']
            for w in (row,) + tuple(row.winfo_children()):
                w.bind('<Button-1>', lambda e, k=key: self.app.open_edit(k))

    def _render_stats(self, counts):
        th = self.theme
        clear(self.stats_row)
        for t in ALL_TABLES:
            cell = tk.Frame(self.stats_row, bg=th.soft, cursor='hand2')
            cell.pack(side='left', fill='x', expand=True, padx=(0, S8))
            inner = tk.Frame(cell, bg=th.soft)
            inner.pack(fill='x', padx=S12, pady=S8)
            top = tk.Frame(inner, bg=th.soft)
            top.pack(fill='x')
            tk.Label(top, text=TYPE_ICON[t], bg=th.soft,
                     font=(FONT, F10)).pack(side='left')
            tk.Label(top, text=str(counts[t]), bg=th.soft,
                     fg=TYPE_TEXT.get(t, th.fg),
                     font=(FONT, 15, 'bold')).pack(side='right')
            label(inner, TABLE_LABEL[t], th, size=F9, bg=th.soft).pack(
                anchor='w', pady=(2, 0))
            for w in (cell, inner, top):
                w.bind('<Button-1>',
                       lambda e, tt=t: self.app.goto(PAGE_OF[tt]))
