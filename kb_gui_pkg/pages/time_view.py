# -*- coding: utf-8 -*-
"""通用时间视图：分层筛选（年/季/月/日）+ 月历 + 列表

给日程页和经历页共用。

    · 四层筛选：年 → 季 → 月 → 日，每层可选可跳过
    · 下方月历：点日期方便选
    · 列表：只显示符合筛选的
    · 顶部显示当前筛选条件

用法：
    tv = TimeView(parent, page, get_records, render_item, id_key=...)
    tv.pack(fill='both', expand=True)
    tv.render()
"""
import calendar
import datetime
import tkinter as tk

from ..theme import tb, FONT, F9, F10, F11, label, clear
from .layer_filter import LayerBar

WEEK_LABEL = ['一', '二', '三', '四', '五', '六', '日']


class TimeView(tk.Frame):
    """分层筛选 + 月历 + 列表。"""

    def __init__(self, parent, page, get_records, render_item,
                 empty_text='（没有内容）', id_key=None, scroll=True,
                 item_h=None):
        super().__init__(parent, bg=page.theme.bg)
        self.page = page
        self.app = page.app
        self.theme = page.theme
        self.get_records = get_records
        self.render_item = render_item
        self.empty_text = empty_text
        self.id_key = id_key
        self.use_scroll = scroll
        # 每项大概多高（卡片页面比列表行高）
        self.item_h = item_h

        today = datetime.date.today()
        self.year, self.month = today.year, today.month
        self._build()

    # ================= 骨架 =================
    def _build(self):
        th = self.theme

        # 折叠头
        head = tk.Frame(self, bg=th.bg)
        head.pack(fill='x', pady=(0, 6))
        self.toggle_btn = tk.Label(head, text='▸  时间', bg=th.bg, fg=th.fg,
                                   font=(FONT, F10, 'bold'), cursor='hand2')
        self.toggle_btn.pack(side='left')
        self.count_lbl = label(head, '', th, size=F9)
        self.count_lbl.pack(side='left', padx=(10, 0))
        self.toggle_btn.bind('<Button-1>', lambda e: self.toggle())

        # 分层筛选条（始终可见）
        self.layer_bar = LayerBar(self, self.page, self._on_layer_change)
        self.layer_bar.pack(fill='x', pady=(0, 6))

        # 日历区（折叠）
        self.cal_body = tk.Frame(self, bg=th.bg)
        nav = tk.Frame(self.cal_body, bg=th.bg)
        nav.pack(fill='x', pady=(0, 6))
        tk.Button(nav, text='‹', relief='flat', bd=0, bg='#ffffff',
                  fg=th.accent, font=(FONT, 11), width=3, cursor='hand2',
                  highlightthickness=1, highlightbackground=th.line,
                  command=lambda: self.shift(-1)).pack(side='left')
        self.title_lbl = label(nav, '', th, bold=True, size=F11)
        self.title_lbl.pack(side='left', padx=12)
        tk.Button(nav, text='›', relief='flat', bd=0, bg='#ffffff',
                  fg=th.accent, font=(FONT, 11), width=3, cursor='hand2',
                  highlightthickness=1, highlightbackground=th.line,
                  command=lambda: self.shift(+1)).pack(side='left')
        tk.Button(nav, text='今天', relief='flat', bd=0, bg=th.bg,
                  fg=th.accent, font=(FONT, 9), cursor='hand2',
                  command=self.go_today).pack(side='left', padx=(10, 0))

        self.grid = tk.Frame(self.cal_body, bg=th.line)
        self.grid.pack(fill='x')

        # 条件行
        self.cond_row = tk.Frame(self, bg=th.soft)
        self.cond_row.pack(fill='x', pady=(6, 0))
        self.cond_lbl = tk.Label(self.cond_row, text='', bg=th.soft,
                                 fg=th.fg, font=(FONT, F10, 'bold'),
                                 anchor='w')
        self.cond_lbl.pack(side='left', padx=10, pady=5, fill='x',
                           expand=True)

        # 统计行
        self.stats_row = tk.Frame(self, bg=th.bg)

        # 列表：scroll=True 用滚动容器，否则直接放（只靠分页）
        if self.use_scroll:
            self.canvas, self.list_box = self._scroll_area(self)
        else:
            self.canvas = None
            holder = tk.Frame(self, bg=th.bg)
            holder.pack(fill='both', expand=True)
            self.list_box = tk.Frame(holder, bg=th.bg)
            self.list_box.pack(fill='both', expand=True)
            self._list_holder = holder

        # 分页条
        self.page_no = 1
        from .pager import Pager
        self.pager = Pager(self, self, on_change=self.render,
                           item_h=getattr(self, 'item_h', 0) or None)

    def _scroll_area(self, parent):
        th = self.theme
        holder = tk.Frame(parent, bg=th.bg)
        holder.pack(fill='both', expand=True)
        canvas = tk.Canvas(holder, bg=th.bg, highlightthickness=0, bd=0)
        vsb = tb.Scrollbar(holder, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')
        frame = tk.Frame(canvas, bg=th.bg)
        win = canvas.create_window((0, 0), window=frame, anchor='nw')
        frame.bind('<Configure>', lambda e: canvas.configure(
            scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda e: canvas.itemconfigure(
            win, width=e.width))
        for w in (canvas, frame):
            w.bind('<MouseWheel>', lambda e: canvas.yview_scroll(
                int(-e.delta / 120), 'units'))
        return canvas, frame

    # ================= 折叠 =================
    def toggle(self):
        self.open = not getattr(self, 'open', False)
        if self.open:
            self.toggle_btn.configure(text='▾  时间')
            self.cal_body.pack(fill='x', pady=(0, 8),
                               before=self.cond_row)
            self.render()
        else:
            self.toggle_btn.configure(text='▸  时间')
            self.cal_body.pack_forget()

    def _on_layer_change(self):
        self.render()

    # ================= 导航 =================
    def shift(self, delta):
        y, m = self.year, self.month + delta
        if m < 1:
            y, m = y - 1, 12
        elif m > 12:
            y, m = y + 1, 1
        self.year, self.month = y, m
        self.render()

    def go_today(self):
        t = datetime.date.today()
        self.year, self.month = t.year, t.month
        self.render()

    # ================= 渲染 =================
    def render(self):
        records = self.get_records() or []
        self._render_count(records)
        if getattr(self, 'open', False):
            self._render_calendar(records)
        self._render_list(records)

    def _render_count(self, records):
        self.count_lbl.configure(text='共 %d 条' % len(records))

    # ---------- 月历 ----------
    def _render_calendar(self, records):
        th = self.theme
        clear(self.grid)
        self.title_lbl.configure(text='%d 年 %d 月' % (self.year, self.month))

        for i in range(7):
            self.grid.columnconfigure(i, weight=1, uniform='tv')
            self.grid.rowconfigure(i, weight=1, minsize=44 if i else 24)

        counts = {}
        for d, payload in records:
            if d is None:
                continue
            counts[d] = counts.get(d, 0) + 1

        for i, wd in enumerate(WEEK_LABEL):
            cell = tk.Frame(self.grid, bg=th.soft)
            cell.grid(row=0, column=i, sticky='nsew', padx=(0, 1),
                      pady=(0, 1))
            label(cell, wd, th, size=F9, bg=th.soft).pack(pady=3)

        weeks = calendar.Calendar(firstweekday=0).monthdatescalendar(
            self.year, self.month)
        today = datetime.date.today()
        for r, week in enumerate(weeks[:6], start=1):
            for c, day in enumerate(week):
                in_month = day.month == self.month
                n = counts.get(day, 0)
                is_today = (day == today)
                bg = th.bg if in_month else '#fafbfd'
                cell = tk.Frame(self.grid, bg=bg, cursor='hand2')
                cell.grid(row=r, column=c, sticky='nsew', padx=(0, 1),
                          pady=(0, 1))
                fg = th.accent if is_today else (th.fg if in_month
                                                 else '#c3c9d4')
                num = tk.Label(cell, text=str(day.day), bg=bg, fg=fg,
                               font=(FONT, F9,
                                     'bold' if is_today else 'normal'),
                               cursor='hand2')
                num.pack(anchor='nw', padx=6, pady=(2, 0))
                if n:
                    dot = tk.Label(cell, text='● %d' % n, bg=bg,
                                   fg=th.accent if in_month else '#b6becc',
                                   font=(FONT, 8), cursor='hand2')
                    dot.pack(anchor='nw', padx=6)
                for w in (cell, num) + tuple(cell.winfo_children()):
                    w.bind('<Button-1>',
                           lambda e, d=day: self.pick_day(d))

    def pick_day(self, day):
        """点月历某天：设置「日」这一层。"""
        cur = self.layer_bar.flt
        # 再点同一天取消
        if (cur.day == day.day and cur.month == day.month
                and cur.year == day.year):
            cur.day = cur.month = cur.year = None
        else:
            cur.year, cur.month, cur.day = day.year, day.month, day.day
        self.layer_bar.refresh_labels()
        self.render()

    # ---------- 列表 ----------
    def _render_list(self, records):
        th = self.theme
        clear(self.list_box)

        shown = [r for r in records if self.layer_bar.matches(r[0])]
        dated = [r for r in shown if r[0] is not None]
        undated = [r for r in shown if r[0] is None]
        dated.sort(key=lambda r: r[0], reverse=True)

        # 去重（重复日程展开后同一素材只留一条）
        seen = set()
        deduped = []
        for d, payload in dated:
            ident = self.id_key(payload) if self.id_key else id(payload)
            if ident in seen:
                continue
            seen.add(ident)
            deduped.append((d, payload))
        shown = undated + deduped

        # 条件行
        desc = self.layer_bar.describe()
        if self.layer_bar.any_filter():
            self.cond_lbl.configure(text='%s  ·  %d 条' % (desc, len(shown)),
                                    fg=th.accent)
        else:
            self.cond_lbl.configure(text='全部  ·  %d 条' % len(shown),
                                    fg=th.fg)

        # 统计
        clear(self.stats_row)
        if self.layer_bar.any_filter() and len(shown) > 1:
            self._render_stats(shown)

        # 分组渲染：未填时间的在上，有时间的在下
        if not deduped and not undated:
            tk.Label(self.list_box, text=self.empty_text, bg=th.bg,
                     fg=th.muted, font=(FONT, F10)).pack(pady=40)
            self.pager.render([])
            return

        # 分页：把两组拼起来一起切页
        merged = undated + deduped
        page = self.pager.slice(merged)
        page_set = set()
        for d, payload in page:
            ident = self.id_key(payload) if self.id_key else id(payload)
            page_set.add((ident, d))

        page_undated = [r for r in page if r[0] is None]
        page_dated = [r for r in page if r[0] is not None]

        if page_undated:
            self._group_head('未填时间  %d 条' % len(undated))
            for d, payload in page_undated:
                self.render_item(self.list_box, d, payload)

        if page_dated:
            if undated:
                self._group_head('有时间的  %d 条' % len(deduped))
            for d, payload in page_dated:
                self.render_item(self.list_box, d, payload)

        self.pager.render(merged)

    def _group_head(self, text):
        th = self.theme
        row = tk.Frame(self.list_box, bg=th.bg)
        row.pack(fill='x', pady=(8, 2))
        tk.Label(row, text=text, bg=th.bg, fg=th.muted,
                 font=(FONT, F9, 'bold'), anchor='w').pack(side='left')

    def _render_stats(self, shown):
        """范围内按年月分布。"""
        th = self.theme
        by_month = {}
        for d, payload in shown:
            key = (d.year, d.month)
            by_month[key] = by_month.get(key, 0) + 1
        parts = ['%d-%02d:%d' % (y, m, c) for (y, m), c in sorted(
            by_month.items())]
        self.stats_row.pack(fill='x', pady=(2, 2),
                            before=self.canvas.master)
        tk.Label(self.stats_row, text='按月分布  ' + '   '.join(parts),
                 bg=th.bg, fg=th.muted, font=(FONT, F9),
                 anchor='w').pack(fill='x')
