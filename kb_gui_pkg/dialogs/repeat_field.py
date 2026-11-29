# -*- coding: utf-8 -*-
"""重复规则选择器

    不重复 / 每天 / 每 N 天 / 每周（选周几）/ 每月（选哪天）/ 每年（月-日）
"""
import datetime
import tkinter as tk

from ..theme import tb, FONT, F10, label
import kb_repeat as R

KINDS = [
    ('', '不重复'),
    ('daily', '每天'),
    ('every', '每 N 天'),
    ('weekly', '每周'),
    ('monthly', '每月'),
    ('yearly', '每年'),
]

WEEK_SHORT = ['一', '二', '三', '四', '五', '六', '日']


class RepeatField(tk.Frame):
    """重复规则输入。

    get() 返回规则字符串（如 'weekly:1,3'）。
    """

    def __init__(self, parent, theme, value='', base_date=None):
        super().__init__(parent, bg=theme.bg)
        self.theme = theme
        self.base_date = base_date or datetime.date.today()

        kind, args = R.parse(value)
        self.kind = kind
        self.args = args

        # 第一行：类型下拉
        top = tk.Frame(self, bg=theme.bg)
        top.pack(fill='x')

        self.kind_var = tk.StringVar()
        self.box = tb.Combobox(top, textvariable=self.kind_var,
                               values=[k[1] for k in KINDS],
                               state='readonly', width=10,
                               font=(FONT, F10))
        self.box.pack(side='left')
        self.box.bind('<<ComboboxSelected>>', lambda e: self._on_kind())
        self.kind_var.set(self._kind_label())

        # 第二行：参数区（随类型变化）
        self.param_box = tk.Frame(self, bg=theme.bg)
        self.param_box.pack(fill='x', pady=(4, 0))

        self._build_params()

    # ---------- 类型 ----------
    def _kind_label(self):
        for k, name in KINDS:
            if k == self.kind:
                return name
        return '不重复'

    def _on_kind(self):
        name = self.kind_var.get()
        self.kind = next((k for k, n in KINDS if n == name), '')
        # 换类型时给个合理默认参数
        if self.kind == 'every':
            self.args = 2
        elif self.kind == 'weekly':
            self.args = [self.base_date.weekday() + 1]
        elif self.kind == 'monthly':
            self.args = self.base_date.day
        elif self.kind == 'yearly':
            self.args = (self.base_date.month, self.base_date.day)
        else:
            self.args = None
        self._build_params()

    # ---------- 参数 ----------
    def _build_params(self):
        th = self.theme
        for w in self.param_box.winfo_children():
            w.destroy()

        if self.kind in ('', 'daily'):
            return

        if self.kind == 'every':
            n = self.args if isinstance(self.args, int) else 2
            row = tk.Frame(self.param_box, bg=th.bg)
            row.pack(fill='x')
            label(row, '每', th, size=F10, bg=th.bg).pack(side='left')
            self.n_var = tk.StringVar(value=str(n))
            tb.Combobox(row, textvariable=self.n_var, width=5,
                        values=['%d' % i for i in range(1, 31)],
                        state='readonly', font=(FONT, F10)).pack(
                side='left', padx=4)
            self.n_var.trace_add('write', lambda *a: self._on_n())
            label(row, '天一次', th, size=F10, bg=th.bg).pack(side='left')
            return

        if self.kind == 'weekly':
            days = self.args if isinstance(self.args, list) else [1]
            self.day_vars = {}
            row = tk.Frame(self.param_box, bg=th.bg)
            row.pack(fill='x')
            label(row, '周', th, size=F10, bg=th.bg).pack(side='left')
            for i, short in enumerate(WEEK_SHORT, start=1):
                v = tk.BooleanVar(value=i in days)
                self.day_vars[i] = v
                tb.Checkbutton(row, text=short, variable=v,
                               bootstyle='toolbutton',
                               command=self._on_days,
                               width=3).pack(side='left', padx=1)
            return

        if self.kind == 'monthly':
            d = self.args if isinstance(self.args, int) else 1
            row = tk.Frame(self.param_box, bg=th.bg)
            row.pack(fill='x')
            label(row, '每月', th, size=F10, bg=th.bg).pack(side='left')
            self.d_var = tk.StringVar(value=str(d))
            tb.Combobox(row, textvariable=self.d_var, width=5,
                        values=['%d' % i for i in range(1, 32)],
                        state='readonly', font=(FONT, F10)).pack(
                side='left', padx=4)
            self.d_var.trace_add('write', lambda *a: self._on_dom())
            label(row, '号', th, size=F10, bg=th.bg).pack(side='left')
            return

        if self.kind == 'yearly':
            mo, d = self.args if isinstance(self.args, tuple) else (1, 1)
            row = tk.Frame(self.param_box, bg=th.bg)
            row.pack(fill='x')
            label(row, '每年', th, size=F10, bg=th.bg).pack(side='left')
            self.mo_var = tk.StringVar(value=str(mo))
            self.yd_var = tk.StringVar(value=str(d))
            tb.Combobox(row, textvariable=self.mo_var, width=4,
                        values=['%d' % i for i in range(1, 13)],
                        state='readonly', font=(FONT, F10)).pack(
                side='left', padx=(4, 0))
            label(row, '月', th, size=F10, bg=th.bg).pack(side='left')
            tb.Combobox(row, textvariable=self.yd_var, width=4,
                        values=['%d' % i for i in range(1, 32)],
                        state='readonly', font=(FONT, F10)).pack(
                side='left', padx=(4, 0))
            label(row, '日', th, size=F10, bg=th.bg).pack(side='left')
            self.mo_var.trace_add('write', lambda *a: self._on_yearly())
            self.yd_var.trace_add('write', lambda *a: self._on_yearly())

    def _on_n(self):
        try:
            n = max(1, int(self.n_var.get()))
        except (ValueError, AttributeError):
            n = 1
        self.args = n

    def _on_days(self):
        self.args = sorted(k for k, v in self.day_vars.items() if v.get())

    def _on_dom(self):
        try:
            self.args = max(1, min(31, int(self.d_var.get())))
        except (ValueError, AttributeError):
            self.args = 1

    def _on_yearly(self):
        try:
            mo = max(1, min(12, int(self.mo_var.get())))
            d = max(1, min(31, int(self.yd_var.get())))
            self.args = (mo, d)
        except (ValueError, AttributeError):
            pass

    # ---------- 取值 ----------
    def get(self):
        if self.kind == '':
            return ''
        if self.kind == 'daily':
            return 'daily'
        if self.kind == 'every':
            return R.make_every(self.args if isinstance(self.args, int) else 1)
        if self.kind == 'weekly':
            days = self.args if isinstance(self.args, list) else []
            return R.make_weekly(days) or ''
        if self.kind == 'monthly':
            return R.make_monthly(self.args
                                  if isinstance(self.args, int) else 1)
        if self.kind == 'yearly':
            mo, d = self.args if isinstance(self.args, tuple) else (1, 1)
            return R.make_yearly(mo, d)
        return ''

    def describe(self):
        return R.describe(self.get())
