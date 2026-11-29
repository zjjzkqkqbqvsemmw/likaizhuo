# -*- coding: utf-8 -*-
"""日程页：时间视图（日/月/季/年） + 日程列表

日历折叠，默认直接看列表；展开后可按日、月、季、年筛选。
重复日程会展开到每个发生的日期上。
"""
import datetime
import tkinter as tk

from ..theme import (tb, FONT, F9, F10, LINK, label, S8,
                     S12, S16, S24)
from .base import Page
from .filter_bar import FilterBar
from .time_view import TimeView
from kb_core import T_SCHEDULE, _parse_dt
import kb_repeat


class SchedulePage(Page):
    title = '日程'

    def build(self):
        th = self.theme
        bar_holder = tk.Frame(self, bg=th.bg)
        bar_holder.pack(fill='x', padx=S16, pady=(S8, 0))
        self.cat_bar = FilterBar(bar_holder, self, full=False)
        self.cat_bar.pack(fill='x')

        wrap = tk.Frame(self, bg=th.bg)
        wrap.pack(fill='both', expand=True, padx=S16, pady=(S8, S8))

        # 日程特有的三个筛选项
        extra = tk.Frame(wrap, bg=th.bg)
        extra.pack(fill='x', pady=(0, 6))
        label(extra, '日程', th, size=F9).pack(side='left')
        self.done_only = tk.BooleanVar(value=False)
        self.repeat_only = tk.BooleanVar(value=False)
        self.undated_only = tk.BooleanVar(value=False)
        for var, text in ((self.done_only, '只看已完成'),
                          (self.repeat_only, '只看重复'),
                          (self.undated_only, '只看未排期')):
            tb.Checkbutton(extra, text=text, variable=var,
                           bootstyle='round-toggle',
                           command=self.refresh).pack(side='left', padx=(10, 0))

        self.tv = TimeView(wrap, self, self._records,
                           self._render_row,
                           empty_text='这个时间段没有日程',
                           id_key=lambda p: p[0], scroll=False)
        self.tv.pack(fill='both', expand=True)

    # ---------- 数据 ----------
    def _records(self):
        """返回 [(date, payload), ...]

        重复日程展开到每个发生的日期；
        没有时间的日程用 None 作日期（在列表里单列，不进日历统计）。
        """
        import datetime as _dt
        out = []
        tv = self.tv
        first = _dt.date(tv.year, tv.month, 1)
        last = (_dt.date(tv.year + (tv.month == 12),
                         1 if tv.month == 12 else tv.month + 1, 1)
                - _dt.timedelta(days=1))
        from_d = first - _dt.timedelta(days=10)
        to_d = last + _dt.timedelta(days=10)

        for k in self.kb.by_table.get(T_SCHEDULE, []):
            if not self._passes(k):
                continue
            a = self.kb.assets[k]
            # 日程特有的三个筛选
            if getattr(self, 'done_only', None) and self.done_only.get() \
                    and not a.get('done'):
                continue
            if getattr(self, 'repeat_only', None) and self.repeat_only.get() \
                    and not (a.get('repeat') or ''):
                continue
            dt = _parse_dt(a.get('time', ''))
            if getattr(self, 'undated_only', None) and self.undated_only.get() \
                    and dt is not None:
                continue
            if dt is None:
                out.append((None, (k, a, None, True)))
                continue
            rule = a.get('repeat', '') or ''
            if rule:
                # 重复的截止日期（空 = 无限）
                until = _parse_dt(a.get('repeat_until', ''))
                for occ in kb_repeat.expand(rule, dt, from_d, to_d):
                    if until is not None and occ.date() > until.date():
                        continue
                    out.append((occ.date(), (k, a, occ, False)))
            else:
                out.append((dt.date(), (k, a, dt, False)))
        return out

    def refresh(self, view=None):
        if view is not None:
            self.cat_bar.render(view)
        self.tv.render()

    # ---------- 一行日程 ----------
    def _render_row(self, parent, date, payload):
        key, a, dt, undated = payload
        th = self.theme
        done = bool(a.get('done'))

        row = tk.Frame(parent, bg=th.soft, cursor='hand2')
        row.pack(fill='x', pady=2)

        # 完成标记
        tk.Label(row, text='✓' if done else '○', bg=th.soft,
                 fg='#12864a' if done else th.muted,
                 font=(FONT, F10), width=2).pack(side='left', padx=(6, 0))

        # 时间
        if undated:
            when = '—'
        else:
            when = dt.strftime('%H:%M') if dt else ''

        tk.Label(row, text=when, bg=th.soft, fg=th.accent,
                 font=(FONT, F10, 'bold'), width=6,
                 anchor='w').pack(side='left', padx=(0, 8), pady=6)

        # 名字 + 重复 + 地点
        tk.Label(row, text=a['name'], bg=th.soft,
                 fg=th.muted if done else th.fg,
                 font=(FONT, F10), anchor='w').pack(side='left')
        rule = a.get('repeat', '') or ''
        if rule:
            label(row, '⟳ ' + kb_repeat.describe(rule), th, size=F9,
                  bg=th.soft).pack(side='left', padx=(8, 0))
        if a.get('place'):
            label(row, '· ' + a['place'], th, size=F9, bg=th.soft).pack(
                side='left', padx=(8, 0))

        # 操作
        if done:
            tb.Button(row, text='撤销完成', bootstyle=LINK,
                      command=lambda k=key: self.on_reopen(k),
                      cursor='hand2').pack(side='right', padx=(0, 10))
        else:
            tb.Button(row, text='完成', bootstyle=LINK,
                      command=lambda k=key: self.on_complete(k),
                      cursor='hand2').pack(side='right', padx=(0, 10))

        # 点行 → 编辑（按钮除外）
        for w in (row,) + tuple(row.winfo_children()):
            try:
                if 'Button' in w.winfo_class():
                    continue
            except tk.TclError:
                continue
            # 日程：双击 → 先看详情（只读），详情里点「编辑」
            w.bind('<Double-Button-1>',
                   lambda e, k=key: self.app.open_detail(k))

    # ---------- 完成 / 撤销 ----------
    def on_complete(self, key):
        from tkinter import messagebox
        a = self.kb.assets.get(key, {})
        ask = messagebox.askyesno(
            '完成任务',
            '把「%s」标记为完成？\n\n'
            '是否同时转成一条经历留档？\n\n'
            '（选「是」会生成经历，选「否」只标记完成）' % a.get('name', ''),
            parent=self.app.root)
        self.kb.complete_schedule(key, make_experience=ask)
        self.app.refresh()

    def on_reopen(self, key):
        self.kb.reopen_schedule(key)
        self.app.refresh()
