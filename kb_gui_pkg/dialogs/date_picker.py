# -*- coding: utf-8 -*-
"""日期选择器：点开弹出月历，选一个日期"""
import calendar
import datetime
import tkinter as tk

from ..theme import tb, FONT, OUTLINE, LINK, clear

WEEK_LABEL = ['一', '二', '三', '四', '五', '六', '日']


class DatePicker(tk.Toplevel):
    """弹出式月历。选完调用 on_pick(date)。"""

    def __init__(self, master, initial, on_pick):
        super().__init__(master)
        self.on_pick = on_pick
        self.sel = initial or datetime.date.today()
        self.year, self.month = self.sel.year, self.sel.month

        self.title('选择日期')
        self.geometry('320x330')
        self.resizable(False, False)
        self.transient(master.winfo_toplevel())
        self.attributes('-topmost', True)
        self.configure(bg='#ffffff')

        th = type('T', (), {'bg': '#ffffff', 'fg': '#1a1f2b',
                            'muted': '#8b94a3', 'accent': '#2f6fed',
                            'line': '#e3e8ef', 'soft': '#f2f5f9'})()
        self.th = th

        # 头部：‹ 年 月 ›
        head = tk.Frame(self, bg='#ffffff')
        head.pack(fill='x', padx=10, pady=(10, 4))
        tb.Button(head, text='‹', bootstyle=OUTLINE, width=2,
                  command=lambda: self.shift(-1)).pack(side='left')

        # 年份直接选（不用一月一月翻）
        self.year_var = tk.StringVar(value=str(self.year))
        self.year_box = tb.Combobox(
            head, textvariable=self.year_var, width=6, font=(FONT, 9),
            values=[str(y) for y in range(self.year - 10, self.year + 11)],
            state='readonly')
        self.year_box.pack(side='left', padx=(6, 2))
        self.year_box.bind('<<ComboboxSelected>>', self._on_year)

        # 月份直接选
        self.month_var = tk.StringVar(value='%d' % self.month)
        self.month_box = tb.Combobox(
            head, textvariable=self.month_var, width=4, font=(FONT, 9),
            values=['%d' % m for m in range(1, 13)], state='readonly')
        self.month_box.pack(side='left')
        self.month_box.bind('<<ComboboxSelected>>', self._on_month)
        tk.Label(head, text='月', bg='#ffffff', fg=th.muted,
                 font=(FONT, 9)).pack(side='left', padx=(2, 0))

        self.month_lbl = tk.Label(head, text='', bg='#ffffff', fg=th.fg,
                                  font=(FONT, 10, 'bold'))
        tb.Button(head, text='›', bootstyle=OUTLINE, width=2,
                  command=lambda: self.shift(1)).pack(side='right')

        # 星期表头
        wh = tk.Frame(self, bg='#ffffff')
        wh.pack(fill='x', padx=10)
        for i, w in enumerate(WEEK_LABEL):
            wh.columnconfigure(i, weight=1, uniform='d')
            tk.Label(wh, text=w, bg='#ffffff', fg=th.muted,
                     font=(FONT, 8)).grid(row=0, column=i)

        # 日期格子
        self.grid = tk.Frame(self, bg='#ffffff')
        self.grid.pack(fill='both', expand=True, padx=10, pady=4)
        for i in range(7):
            self.grid.columnconfigure(i, weight=1, uniform='d')
        for i in range(6):
            self.grid.rowconfigure(i, weight=1, uniform='d')

        # 底部快捷
        foot = tk.Frame(self, bg='#ffffff')
        foot.pack(fill='x', padx=10, pady=(0, 10))
        tb.Button(foot, text='今天', bootstyle=OUTLINE,
                  command=self.go_today).pack(side='left')
        tb.Button(foot, text='取消', bootstyle=OUTLINE,
                  command=self.destroy).pack(side='right')

        self.render()

    def _on_year(self, _e=None):
        try:
            self.year = int(self.year_var.get())
        except ValueError:
            return
        self.render()

    def _on_month(self, _e=None):
        try:
            self.month = int(self.month_var.get())
        except ValueError:
            return
        self.render()

    def shift(self, delta):
        m = self.month + delta
        y = self.year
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

    def render(self):
        clear(self.grid)
        self.month_lbl.configure(text='%d 年 %d 月' % (self.year, self.month))
        # 同步下拉框
        try:
            self.year_var.set(str(self.year))
            self.month_var.set('%d' % self.month)
            # 年份超出范围时扩展
            vals = [str(y) for y in range(self.year - 10, self.year + 11)]
            self.year_box.configure(values=vals)
        except Exception:
            pass
        th = self.th
        today = datetime.date.today()

        weeks = calendar.Calendar(firstweekday=0).monthdatescalendar(
            self.year, self.month)
        for r, week in enumerate(weeks[:6]):
            for c, day in enumerate(week):
                in_month = day.month == self.month
                is_sel = day == self.sel
                is_today = day == today
                bg = '#2f6fed' if is_sel else '#ffffff'
                fg = '#ffffff' if is_sel else (th.fg if in_month else '#c3c9d4')
                cell = tk.Label(self.grid, text=str(day.day), bg=bg, fg=fg,
                                font=(FONT, 9, 'bold' if is_today else 'normal'),
                                cursor='hand2')
                cell.grid(row=r, column=c, sticky='nsew', padx=1, pady=1)
                cell.bind('<Button-1>', lambda e, d=day: self.pick(d))
                if is_today and not is_sel:
                    cell.configure(fg='#2f6fed')

    def pick(self, day):
        self.destroy()
        self.on_pick(day)


class DateField(tk.Frame):
    """日期输入框 + 选择按钮。值是一个 datetime.date。

    quick=True  额外给「今天 / 明天 / 后天」快捷按钮（日程用）
    grain       'day'/'month'/'year'，决定显示和保存的精度
                   day   2026-03-15
                   month 2026-03
                   year  2026
    """

    FORMATS = {'day': '%Y-%m-%d', 'month': '%Y-%m', 'year': '%Y'}

    def __init__(self, parent, theme, value=None, quick=True, grain='day'):
        super().__init__(parent, bg=theme.bg)
        self.theme = theme
        self.grain = grain
        self.var = tk.StringVar()
        self.value = value or datetime.date.today()
        self._set_var()

        width = {'day': 12, 'month': 9, 'year': 6}.get(grain, 12)
        self.entry = tk.Entry(self, textvariable=self.var, font=(FONT, 10),
                              width=width, relief='flat',
                              highlightthickness=1,
                              highlightbackground=theme.line,
                              highlightcolor=theme.accent)
        self.entry.pack(side='left', ipady=3)
        # 手动输入也认，失焦时解析
        self.entry.bind('<FocusOut>', lambda e: self._parse_typed())
        self.entry.bind('<Return>', lambda e: self._parse_typed())

        tb.Button(self, text='📅', bootstyle=OUTLINE, width=3,
                  command=self.open_picker, cursor='hand2').pack(
            side='left', padx=(4, 0))

        # 快捷（只有日程需要）
        if quick:
            for text, delta in (('今天', 0), ('明天', 1), ('后天', 2)):
                tb.Button(self, text=text, bootstyle=LINK,
                          command=lambda d=delta: self.set_today(d),
                          cursor='hand2').pack(side='left', padx=(2, 0))

    def set_grain(self, grain):
        """切换精度：改显示格式，宽度也跟着变。"""
        self.grain = grain
        width = {'day': 12, 'month': 9, 'year': 6}.get(grain, 12)
        try:
            self.entry.configure(width=width)
        except Exception:
            pass
        self._set_var()

    def _set_var(self):
        self.var.set(self.value.strftime(self.FORMATS.get(self.grain,
                                                          '%Y-%m-%d')))

    def open_picker(self):
        DatePicker(self, self.value, self._picked)

    def _picked(self, day):
        self.value = day
        self._set_var()

    def set_today(self, delta=0):
        self.value = datetime.date.today() + datetime.timedelta(days=delta)
        self._set_var()

    def _parse_typed(self):
        s = self.var.get().strip()
        for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y.%m.%d', '%Y%m%d',
                    '%Y-%m', '%Y/%m', '%Y'):
            try:
                self.value = datetime.datetime.strptime(s, fmt).date()
                self._set_var()
                return
            except ValueError:
                continue
        self._set_var()      # 解析失败，恢复原值

    def get(self):
        return self.value


class TimeField(tk.Frame):
    """时间下拉：小时 + 分钟。"""

    def __init__(self, parent, theme, value=None):
        super().__init__(parent, bg=theme.bg)
        self.theme = theme
        h, m = 9, 0
        if value:
            h, m = value.hour, value.minute

        self.hour_var = tk.StringVar(value='%02d' % h)
        self.min_var = tk.StringVar(value='%02d' % m)

        tb.Combobox(self, textvariable=self.hour_var, width=4,
                    values=['%02d' % i for i in range(24)],
                    state='readonly', font=(FONT, 10)).pack(side='left')
        tk.Label(self, text=':', bg=theme.bg, fg=theme.fg,
                 font=(FONT, 10)).pack(side='left', padx=2)
        tb.Combobox(self, textvariable=self.min_var, width=4,
                    values=['%02d' % i for i in range(0, 60, 5)],
                    state='readonly', font=(FONT, 10)).pack(side='left')

        for text, hh, mm in (('09:00', 9, 0), ('12:00', 12, 0),
                             ('18:00', 18, 0), ('20:00', 20, 0)):
            tb.Button(self, text=text, bootstyle=LINK,
                      command=lambda a=hh, b=mm: self.set(a, b),
                      cursor='hand2').pack(side='left', padx=(2, 0))

    def set(self, h, m):
        self.hour_var.set('%02d' % h)
        self.min_var.set('%02d' % m)

    def get(self):
        try:
            h = int(self.hour_var.get())
            m = int(self.min_var.get())
        except ValueError:
            h, m = 9, 0
        return datetime.time(h, m)
