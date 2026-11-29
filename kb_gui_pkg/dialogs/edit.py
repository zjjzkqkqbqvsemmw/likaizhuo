# -*- coding: utf-8 -*-
"""编辑 / 新建素材

运行类素材用带高亮的代码编辑器，其余用普通文本框。
"""
import tkinter as tk

from ..theme import (tb, FONT, PRIMARY, OUTLINE, ALL_TABLES, TABLE_LABEL,
                     T_ITEM, T_RUN, label)
from ..widgets import Dialog
from ..code_editor import CodeEditor, HAS_PYGMENTS


class EditDialog(Dialog):
    """编辑 / 新建素材：类型 + 名称 + 时间 + 地点 + 正文/代码。

    new_table 不为空时表示「新建」并且类型已经选好了。
    """

    def __init__(self, parent, app, key, asset, new_table=None):
        self.app, self.kb, self.key = app, app.kb, key
        self.is_new = key is None
        if asset is not None:
            table = asset['table']
        elif new_table is not None:
            table = new_table
        else:
            table = T_ITEM
        self.preset_table = new_table
        is_code = table == T_RUN

        title = ('新建%s' % TABLE_LABEL[table]) if self.is_new else '编辑素材'
        super().__init__(parent, app.theme, title,
                         size='680x740' if is_code else '620x700')
        th = app.theme

        self.add_buttons([
            ('保存', self.save, PRIMARY),
            ('取消', self.close, OUTLINE),
        ])

        b = self.body
        b.columnconfigure(1, weight=1)
        b.rowconfigure(4, weight=1)

        label(b, '类型', th).grid(row=0, column=0, sticky='w', pady=4)
        self.type_var = tk.StringVar(value=TABLE_LABEL[table])
        box = tb.Combobox(b, textvariable=self.type_var,
                          values=[TABLE_LABEL[t] for t in ALL_TABLES],
                          state='readonly' if (self.is_new and new_table is None)
                          else 'disabled',
                          width=16, font=(FONT, 10))
        box.grid(row=0, column=1, sticky='w', pady=4)
        box.bind('<<ComboboxSelected>>', lambda e: self._switch_editor())
        if new_table is not None:
            label(b, '（类型已选）', th, size=9).grid(row=0, column=2,
                                                      sticky='w',
                                                      padx=(8, 0))

        self.name_var = self._field(b, 1, '名称', asset['name'] if asset else '')
        self.time_var = self._field(
            b, 2, '时间', asset.get('time', '') if asset else '',
            hint='可填 2026-11-27 09:30 或 09:30')
        self.place_var = self._field(b, 3, '地点',
                                     asset.get('place', '') if asset else '')

        # 正文区
        self.content_row = tk.Frame(b, bg=th.bg)
        self.content_row.grid(row=4, column=0, columnspan=3, sticky='nsew',
                              pady=(6, 0))
        self.content_row.columnconfigure(0, weight=1)
        self.content_row.rowconfigure(1, weight=1)

        self.content_lbl = label(self.content_row, '正文', th)
        self.content_lbl.grid(row=0, column=0, sticky='w', pady=(0, 4))

        self.holder = tk.Frame(self.content_row, bg=th.bg)
        self.holder.grid(row=1, column=0, sticky='nsew')

        self.text = None
        self.code = None
        self._build_editor(is_code, asset)

        self.name_entry = (self._entries[0]
                           if getattr(self, '_entries', None) else None)
        if self.name_entry:
            self.name_entry.focus_set()

    # ---------- 正文区 ----------
    def _build_editor(self, is_code, asset):
        th = self.app.theme
        for w in self.holder.winfo_children():
            w.destroy()
        content = asset.get('content', '') if asset else ''

        if is_code:
            self.content_lbl.configure(
                text='代码（Python）' + ('' if HAS_PYGMENTS else '  [无高亮]'))
            self.code = CodeEditor(self.holder, th, height=16, lang='python',
                                   on_save=lambda s: self.save())
            self.code.pack(fill='both', expand=True)
            self.code.set_text(content)
            self.text = None
        else:
            self.content_lbl.configure(text='正文')
            self.text = tk.Text(self.holder, font=(FONT, 10), wrap='word',
                                height=11, relief='flat',
                                highlightthickness=1,
                                highlightbackground=th.line,
                                highlightcolor=th.accent)
            self.text.pack(fill='both', expand=True)
            if content:
                self.text.insert('1.0', content)
            self.code = None

    def _switch_editor(self):
        """切换类型时，把内容搬到对应编辑器。"""
        table = next((x for x in ALL_TABLES
                      if TABLE_LABEL[x] == self.type_var.get()), T_ITEM)
        current = self._get_content()
        self._build_editor(table == T_RUN, {'content': current})

    def _field(self, parent, row, text, value, hint=''):
        th = self.app.theme
        label(parent, text, th).grid(row=row, column=0, sticky='w', pady=4)
        var = tk.StringVar(value=value)
        holder = tk.Frame(parent, bg=th.bg)
        holder.grid(row=row, column=1, sticky='we', pady=4)
        ent = tk.Entry(holder, textvariable=var, font=(FONT, 10), width=42)
        ent.pack(side='left', fill='x', expand=True)
        if hint:
            label(holder, hint, th, size=8).pack(side='left', padx=(8, 0))
        if not hasattr(self, '_entries'):
            self._entries = []
        self._entries.append(ent)
        return var

    def _get_content(self):
        if self.code is not None:
            return self.code.get_text()
        if self.text is not None:
            return self.text.get('1.0', 'end').strip()
        return ''

    def save(self):
        name = self.name_var.get().strip()
        if not name:
            return
        content = self._get_content()
        t, p = self.time_var.get().strip(), self.place_var.get().strip()
        if self.is_new:
            table = next((x for x in ALL_TABLES
                          if TABLE_LABEL[x] == self.type_var.get()), T_ITEM)
            self.kb.add_item(name, table, content, t, p)
        else:
            self.kb.update_item(self.key, name=name, content=content,
                                time=t, place=p)
        self.close()
        self.app.after_save()
