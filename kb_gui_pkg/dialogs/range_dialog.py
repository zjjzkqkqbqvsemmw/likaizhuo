# -*- coding: utf-8 -*-
"""时间范围选择器

    从 [开始日期] 到 [结束日期]
    快捷：本月 / 上月 / 今年 / 近7天 / 近30天
"""
import datetime
import tkinter as tk

from ..theme import tb, F9, F10, PRIMARY, OUTLINE, label
from ..widgets import Dialog
from .date_picker import DateField


class RangeDialog(Dialog):
    """选一个日期范围。on_done(start, end)。"""

    def __init__(self, parent, theme, on_done, start=None, end=None):
        self.on_done = on_done
        today = datetime.date.today()
        start = start or today.replace(day=1)
        end = end or today
        super().__init__(parent, theme, '选择时间范围', size='440x360')
        th = theme

        box = self.body

        # 起
        row1 = tk.Frame(box, bg=th.bg)
        row1.pack(fill='x', pady=(0, 10))
        label(row1, '从', th, size=F10, bg=th.bg).pack(side='left',
                                                      padx=(0, 8))
        self.start_field = DateField(row1, th, start, quick=False)
        self.start_field.pack(side='left')

        # 止
        row2 = tk.Frame(box, bg=th.bg)
        row2.pack(fill='x', pady=(0, 16))
        label(row2, '到', th, size=F10, bg=th.bg).pack(side='left',
                                                      padx=(0, 8))
        self.end_field = DateField(row2, th, end, quick=False)
        self.end_field.pack(side='left')

        # 快捷
        label(box, '快捷', th, size=F9).pack(anchor='w', pady=(0, 6))
        quick = tk.Frame(box, bg=th.bg)
        quick.pack(fill='x', pady=(0, 16))
        for text, fn in (
                ('本月', self._this_month),
                ('上月', self._last_month),
                ('今年', self._this_year),
                ('近 7 天', lambda: self._last_days(7)),
                ('近 30 天', lambda: self._last_days(30)),
        ):
            tb.Button(quick, text=text, bootstyle=OUTLINE,
                      command=fn, cursor='hand2').pack(side='left',
                                                       padx=(0, 6))

        # 按钮
        self.add_buttons([('确定', self._ok, PRIMARY),
                          ('取消', self.close, OUTLINE)])

    # ---------- 快捷 ----------
    def _set(self, a, b):
        self.start_field.value = a
        self.start_field._set_var()
        self.end_field.value = b
        self.end_field._set_var()

    def _this_month(self):
        t = datetime.date.today()
        self._set(t.replace(day=1), t)

    def _last_month(self):
        t = datetime.date.today().replace(day=1)
        last_end = t - datetime.timedelta(days=1)
        self._set(last_end.replace(day=1), last_end)

    def _this_year(self):
        t = datetime.date.today()
        self._set(t.replace(month=1, day=1), t)

    def _last_days(self, n):
        t = datetime.date.today()
        self._set(t - datetime.timedelta(days=n - 1), t)

    def _ok(self):
        a = self.start_field.get()
        b = self.end_field.get()
        if b < a:
            a, b = b, a
        self.close()
        self.on_done(a, b)
