# -*- coding: utf-8 -*-
"""运行结果"""
import tkinter as tk

from ..theme import (tb, FONT,
                     OUTLINE, LINK, ALL_TABLES, TABLE_LABEL,
                     T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN,
                     label, badge, clear, make_row)
from ..widgets import Dialog


class RunResultDialog(Dialog):
    """运行结果：显示代码执行输出，等宽字体、深色底。"""

    def __init__(self, parent, app, name, ok, out):
        super().__init__(parent, app.theme,
                         '运行结果 · %s' % name, size='640x480')
        th = app.theme
        tk.Label(self.head, text=('✅ 执行成功' if ok else '❌ 执行出错'),
                 bg=th.bg, fg=('#12864a' if ok else th.danger),
                 font=(FONT, 11, 'bold')).pack(side='left')

        for w in self.win.grid_slaves(row=2):
            w.destroy()
        bar = tk.Frame(self.win, bg=th.bg)
        bar.grid(row=2, column=0, sticky='ew', padx=16, pady=12)
        tb.Button(bar, text='关闭', bootstyle=OUTLINE,
                  command=self.close).pack(side='right')

        box = tk.Frame(self.body, bg='#10131a')
        box.pack(fill='both', expand=True, pady=(4, 0))
        txt = tk.Text(box, bg='#10131a', fg='#d6e4ff', font=('Consolas', 10),
                      relief='flat', wrap='word', padx=10, pady=8)
        sb = tb.Scrollbar(box, orient='vertical', command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        txt.insert('1.0', out)
        txt.configure(state='disabled')
