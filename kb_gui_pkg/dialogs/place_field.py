# -*- coding: utf-8 -*-
"""地点输入框：可手输，也可从历史地点里选

下拉候选来自库里已有的地点（日程 + 经历），按出现次数排序。
"""
import tkinter as tk

from ..theme import tb, FONT, F10, OUTLINE, label


def known_places(kb, limit=30):
    """收集库里出现过的地点，按频次排序。"""
    from kb_core import T_SCHEDULE, T_EXPERIENCE
    counter = {}
    for table in (T_SCHEDULE, T_EXPERIENCE):
        for k in kb.by_table.get(table, []):
            p = (kb.assets[k].get('place') or '').strip()
            if p:
                counter[p] = counter.get(p, 0) + 1
    items = sorted(counter.items(), key=lambda x: (-x[1], x[0]))
    return [p for p, _c in items[:limit]]


class PlaceField(tk.Frame):
    """地点输入：Entry + 下拉候选按钮。

    点下拉箭头展开历史地点，选中就填进输入框，仍可手工修改。
    """

    def __init__(self, parent, kb, theme, value=''):
        super().__init__(parent, bg=theme.bg)
        self.kb, self.theme = kb, theme

        self.var = tk.StringVar(value=value or '')
        self.entry = tk.Entry(self, textvariable=self.var, font=(FONT, F10))
        self.entry.pack(side='left', fill='x', expand=True, ipady=3)

        self.btn = tb.Button(self, text='▾', bootstyle=OUTLINE, width=3,
                             command=self.open_menu, cursor='hand2')
        self.btn.pack(side='left', padx=(4, 0))

        self.menu = tk.Menu(self, tearoff=0, font=(FONT, F10))

    def open_menu(self):
        places = known_places(self.kb)
        self.menu.delete(0, 'end')
        if not places:
            self.menu.add_command(label='（还没有用过地点）', state='disabled')
        else:
            self.menu.add_command(label='选择地点…', state='disabled')
            self.menu.add_separator()
            for p in places:
                self.menu.add_command(
                    label=p, command=lambda v=p: self.set(v))
            if self.var.get().strip():
                self.menu.add_separator()
                self.menu.add_command(label='清除', command=lambda: self.set(''))

        # 贴按钮下方展开
        x = self.btn.winfo_rootx()
        y = self.btn.winfo_rooty() + self.btn.winfo_height()
        try:
            self.menu.tk_popup(x, y)
        finally:
            self.menu.grab_release()

    def set(self, value):
        self.var.set(value)

    def get(self):
        return self.var.get().strip()
