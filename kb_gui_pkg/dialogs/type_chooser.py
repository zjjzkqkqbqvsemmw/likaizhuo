# -*- coding: utf-8 -*-
"""新建素材：先选类型，再填内容"""
import tkinter as tk

from ..theme import (FONT, F9, F11, OUTLINE,
                     TYPE_ICON, TYPE_SOFT, TYPE_TEXT, ALL_TABLES,
                     TABLE_LABEL, label)
from ..widgets import Dialog

# 每类的说明，帮用户选对类型
TYPE_HINT = {
    'item': '概念、事物、术语\n能当标签点，用来筛选',
    'note': '想法、资料、教程要点\n支持 Markdown，能被引用',
    'schedule': '待办、约会、ddl\n填了时间会到点提醒',
    'experience': '做过的事、踩过的坑\n按时间线看，能拖到外面',
    'run': 'Python 代码\n点一下就执行，变量保留',
}


class TypeChooser(Dialog):
    """新建第一步：选类型。

    选中后调用 on_pick(table)，由调用方打开编辑窗口。
    """

    def __init__(self, parent, app, on_pick):
        self.app = app
        self.on_pick = on_pick
        super().__init__(parent, app.theme, '新建素材 · 先选类型',
                         size='660x560')
        th = app.theme

        label(self.body, '要新建哪一类？', th, bold=True,
              size=F11).pack(anchor='w', pady=(0, 12))

        box = tk.Frame(self.body, bg=th.bg)
        box.pack(fill='both', expand=True)

        # 五个类型，一行两个，最后一个占一行
        for i, t in enumerate(ALL_TABLES):
            r, c = divmod(i, 2)
            self._card(box, t, r, c)

        box.columnconfigure(0, weight=1, uniform='t')
        box.columnconfigure(1, weight=1, uniform='t')
        for r in range(3):
            box.rowconfigure(r, weight=1, uniform='t')

        self.add_buttons([('取消', self.close, OUTLINE)])

    def _card(self, parent, table, r, c):
        th = self.app.theme
        soft = TYPE_SOFT.get(table, '#eef1f5')
        fg = TYPE_TEXT.get(table, th.fg)

        card = tk.Frame(parent, bg=soft, cursor='hand2')
        card.grid(row=r, column=c, sticky='nsew',
                  padx=(0, 8) if c == 0 else (0, 0), pady=(0, 8))

        inner = tk.Frame(card, bg=soft)
        inner.pack(fill='both', expand=True, padx=14, pady=12)

        icon = tk.Label(inner, text=TYPE_ICON[table], bg=soft, fg=fg,
                        font=(FONT, 16), cursor='hand2')
        icon.pack(anchor='w')
        name = tk.Label(inner, text=TABLE_LABEL[table], bg=soft, fg=th.fg,
                        font=(FONT, F11, 'bold'), cursor='hand2')
        name.pack(anchor='w', pady=(4, 2))
        hint = tk.Label(inner, text=TYPE_HINT.get(table, ''), bg=soft,
                        fg=th.muted, font=(FONT, F9), justify='left',
                        anchor='w', wraplength=260, cursor='hand2')
        hint.pack(anchor='w', fill='x')

        for w in (card, inner, icon, name, hint):
            w.bind('<Button-1>', lambda e, t=table: self.pick(t))

        # 悬停高亮
        def enter(_e):
            for w in (card, inner, icon, name, hint):
                w.configure(bg='#ffffff')

        def leave(_e):
            for w in (card, inner, icon, name, hint):
                w.configure(bg=soft)

        for w in (card, inner, icon, name, hint):
            w.bind('<Enter>', enter)
            w.bind('<Leave>', leave)

    def pick(self, table):
        self.close()
        self.root_after = self.on_pick(table)
