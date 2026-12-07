# -*- coding: utf-8 -*-
"""数据表页（占位）

把素材按表格看：一行一条，字段对齐的列。
配合「格式」概念，这里是其中一种显示方式。
"""
import tkinter as tk

from ..theme import FONT, F9, F10, F11, S16, S24, label
from .base import Page


class TablePage(Page):
    title = '数据表'

    def build(self):
        th = self.theme
        wrap = tk.Frame(self, bg=th.bg)
        wrap.pack(fill='both', expand=True, padx=S24, pady=S16)

        label(wrap, '数据表', th, bold=True, size=F11).pack(anchor='w')
        label(wrap, '把五类素材按表格对齐查看，之后可以导出给数据科学用。',
              th, size=F10).pack(anchor='w', pady=(4, S16))

        box = tk.Frame(wrap, bg=th.soft, padx=20, pady=20)
        box.pack(fill='x')

        label(box, '还没有做', th, size=F10).pack(anchor='w')
        label(box, '计划做成：一行一条素材，列可以选（名称 / 类型 / 时间 / '
                  '地点 / 关联数 / 附件数），支持导出 CSV。',
              th, size=F9).pack(anchor='w', pady=(6, 0))

    def refresh(self, view=None):
        pass
