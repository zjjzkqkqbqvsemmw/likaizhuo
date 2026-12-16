# -*- coding: utf-8 -*-
"""引用素材：先选类型，再选条目

    ReferencePicker(parent, app, on_done)
      on_done(keys)  收到选中的 (table, id) 列表

第一步：六张卡片选类型（照新建素材的样子）
第二步：从那一类里勾选条目
"""
import tkinter as tk

from ..theme import (tb, FONT, F9, F10, F11, OUTLINE, PRIMARY,
                     TYPE_ICON, TYPE_SOFT, TYPE_TEXT, ALL_TABLES,
                     TABLE_LABEL, S8, S16, label, clear)
from ..widgets import Dialog


class TypeStep(Dialog):
    """第一步：选类型。"""

    def __init__(self, parent, app, on_pick):
        self.app = app
        self.on_pick = on_pick
        super().__init__(parent, app.theme, '引用 · 先选类型',
                         size='660x560')
        th = app.theme

        label(self.body, '要引用哪一类？', th, bold=True,
              size=F11).pack(anchor='w', pady=(0, 12))

        box = tk.Frame(self.body, bg=th.bg)
        box.pack(fill='both', expand=True)

        # 引用是六类：五类素材 + 附件
        tables = tuple(ALL_TABLES) + ('attach',)
        for i, t in enumerate(tables):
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
        card.grid(row=r, column=c, sticky='nsew', padx=(0, 8), pady=(0, 8))

        inner = tk.Frame(card, bg=soft)
        inner.pack(fill='both', expand=True, padx=14, pady=12)

        icon = tk.Label(inner, text=TYPE_ICON[table], bg=soft, fg=fg,
                        font=(FONT, 16), cursor='hand2')
        icon.pack(anchor='w')
        name = tk.Label(inner, text=TABLE_LABEL[table], bg=soft, fg=th.fg,
                        font=(FONT, F11, 'bold'), cursor='hand2')
        name.pack(anchor='w', pady=(4, 2))

        n = len(self.app.kb.by_table.get(table, []))
        hint = tk.Label(inner, text='共 %d 条' % n, bg=soft,
                        fg=th.muted, font=(FONT, F9), cursor='hand2')
        hint.pack(anchor='w')

        ws = (card, inner, icon, name, hint)
        for w in ws:
            w.bind('<Button-1>', lambda e, t=table: self.pick(t))
            w.bind('<Enter>', lambda e, ws=ws: [x.configure(bg='#ffffff')
                                                for x in ws])
            w.bind('<Leave>', lambda e, ws=ws, s=soft: [
                x.configure(bg=s) for x in ws])

    def pick(self, table):
        self.close()
        if self.on_pick:
            self.on_pick(table)


class ItemStep(Dialog):
    """第二步：从某一类里勾选条目。"""

    def __init__(self, parent, app, table, on_done):
        self.app = app
        self.kb = app.kb
        self.table = table
        self.on_done = on_done
        self.chosen = set()
        super().__init__(parent, app.theme,
                         '引用 · 选择%s' % TABLE_LABEL.get(table, ''),
                         size='760x600')
        th = app.theme

        head = tk.Frame(self.body, bg=th.bg)
        head.pack(fill='x')
        label(head, TABLE_LABEL.get(table, ''), th, bold=True,
              size=F11).pack(side='left')
        self.count_lbl = label(head, '', th, size=F9)
        self.count_lbl.pack(side='left', padx=(10, 0))
        tb.Button(head, text='返回', bootstyle=OUTLINE,
                  command=self._back, cursor='hand2').pack(side='right')

        label(self.body, '勾选要引用的条目，点确定插入正文。',
              th, size=F9).pack(anchor='w', pady=(4, S8))

        holder = tk.Frame(self.body, bg=th.bg)
        holder.pack(fill='both', expand=True)
        self.canvas = tk.Canvas(holder, bg=th.bg, highlightthickness=0, bd=0)
        vsb = tb.Scrollbar(holder, orient='vertical',
                           command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')
        self.list_box = tk.Frame(self.canvas, bg=th.bg)
        win = self.canvas.create_window((0, 0), window=self.list_box,
                                        anchor='nw')
        self.list_box.bind('<Configure>', lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>', lambda e: self.canvas.itemconfigure(
            win, width=e.width))
        self.canvas._wheel_canvas = self.canvas
        self.list_box._wheel_canvas = self.canvas

        self.add_buttons([
            ('确定', self._ok, PRIMARY),
            ('取消', self.close, OUTLINE),
        ])
        self._render()

    def _back(self):
        self.close()
        TypeStep(self.app.root, self.app,
                 lambda t: ItemStep(self.app.root, self.app, t,
                                    self.on_done))

    def _render(self):
        th = self.theme
        clear(self.list_box)
        keys = list(self.kb.by_table.get(self.table, []))
        self._rows = {}
        if not keys:
            label(self.list_box, '这一类还没有内容', th, size=F10).pack(
                anchor='w', pady=S16)
            self.count_lbl.configure(text='共 0 条')
            return
        for k in keys:
            a = self.kb.assets.get(k)
            if not a:
                continue
            on = k in self.chosen
            bg = '#eef4ff' if on else th.soft
            row = tk.Frame(self.list_box, bg=bg, cursor='hand2')
            row.pack(fill='x', pady=1)
            var = tk.BooleanVar(value=on)
            tk.Checkbutton(row, variable=var, bg=bg, activebackground=bg,
                           selectcolor='#ffffff', bd=0, cursor='hand2',
                           command=lambda kk=k, v=var: self._toggle(kk, v)
                           ).pack(side='left', padx=(6, 0))
            tk.Label(row, text=a.get('name', ''), bg=bg, fg=th.fg,
                     font=(FONT, F10), anchor='w').pack(
                side='left', fill='x', expand=True, pady=6)
            self._rows[k] = (row, var)
            row.bind('<Button-1>',
                     lambda e, kk=k, v=var: self._toggle(kk, v))
        self.count_lbl.configure(
            text='共 %d 条，已选 %d' % (len(keys), len(self.chosen)))

    def _toggle(self, key, var):
        if var.get():
            self.chosen.add(key)
        else:
            self.chosen.discard(key)
        row, _v = self._rows.get(key, (None, None))
        if row is not None:
            bg = '#eef4ff' if key in self.chosen else self.theme.soft
            try:
                row.configure(bg=bg)
                for c in row.winfo_children():
                    try:
                        c.configure(bg=bg, activebackground=bg)
                    except Exception:
                        pass
            except Exception:
                pass
        n = len(self.kb.by_table.get(self.table, []))
        self.count_lbl.configure(
            text='共 %d 条，已选 %d' % (n, len(self.chosen)))

    def _ok(self):
        keys = list(self.chosen)
        self.close()
        if self.on_done:
            self.on_done(keys)


def open_reference_picker(parent, app, on_done):
    """打开引用流程：先选类型，再选条目。"""
    TypeStep(parent, app,
             lambda t: ItemStep(parent, app, t, on_done))
