# -*- coding: utf-8 -*-
"""管理模式：新建 / 改名 / 删除 / 设置模式之间的关联"""
import tkinter as tk

from ..theme import (tb, FONT, F9, F10, F11, PRIMARY, OUTLINE, LINK,
                     label, clear, S4, S8, S12, S16)
from ..widgets import Dialog


class ModeDialog(Dialog):
    """模式管理：列表 + 新建 + 每个模式可设关联。"""

    def __init__(self, parent, app):
        self.app, self.kb = app, app.kb
        super().__init__(parent, app.theme, '管理模式', size='680x640')
        th = app.theme

        label(self.body, '每个模式有自己的一套一级分类；模式之间可以互相关联',
              th, size=F9).pack(anchor='w', pady=(0, 10))

        # 新建
        form = tk.Frame(self.body, bg=th.bg)
        form.pack(fill='x', pady=(0, 12))
        self.name = tk.StringVar()
        ent = tk.Entry(form, textvariable=self.name, font=(FONT, 10))
        ent.pack(side='left', fill='x', expand=True, ipady=3)
        ent.bind('<Return>', lambda e: self.do_new())
        tb.Button(form, text='新建模式', bootstyle=PRIMARY,
                  command=self.do_new).pack(side='left', padx=(8, 0))

        # 列表
        self.canvas = tk.Canvas(self.body, bg=th.bg, highlightthickness=0,
                                bd=0)
        vsb = tb.Scrollbar(self.body, orient='vertical',
                           command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')

        self.list_area = tk.Frame(self.canvas, bg=th.bg)
        win = self.canvas.create_window((0, 0), window=self.list_area,
                                        anchor='nw')
        self.list_area.bind('<Configure>', lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>', lambda e: self.canvas.itemconfigure(
            win, width=e.width))
        # 模式列表行 / 列表本身上的滚轮都能滚（全局滚轮路由）。
        self.canvas._wheel_canvas = self.canvas
        self.list_area._wheel_canvas = self.canvas

        self.add_buttons([('关闭', self.close, OUTLINE)])
        self.refresh_list()

    # ---------- 列表 ----------
    def refresh_list(self):
        th = self.app.theme
        clear(self.list_area)
        modes = self.kb.mode_list()

        for m in modes:
            self._row(m)
        self.canvas.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))

    def _row(self, m):
        th = self.app.theme
        cur = (m['id'] == self.app.s.mode_id)
        bg = '#eef4ff' if cur else th.soft

        card = tk.Frame(self.list_area, bg=bg)
        card.pack(fill='x', pady=(0, 6))

        inner = tk.Frame(card, bg=bg)
        inner.pack(fill='x', padx=14, pady=10)

        # 第一行：名字 + 当前标记 + 操作
        head = tk.Frame(inner, bg=bg)
        head.pack(fill='x')
        tk.Label(head, text=m['name'], bg=bg, fg=th.fg,
                 font=(FONT, F11, 'bold')).pack(side='left')
        if cur:
            tk.Label(head, text='（当前）', bg=bg, fg=th.accent,
                     font=(FONT, 9)).pack(side='left', padx=(6, 0))

        tb.Button(head, text='删除', bootstyle=LINK,
                  command=lambda mm=m: self.do_delete(mm)).pack(side='right')
        tb.Button(head, text='改名', bootstyle=LINK,
                  command=lambda mm=m: self.do_rename(mm)).pack(
            side='right', padx=(0, 4))

        # 第二行：关联
        rel = self.kb.related_modes(m['id'])
        row = tk.Frame(inner, bg=bg)
        row.pack(fill='x', pady=(6, 0))
        tk.Label(row, text='相关', bg=bg, fg=th.muted,
                 font=(FONT, 9)).pack(side='left', padx=(0, 8))
        if rel:
            for r in rel:
                chip = tk.Frame(row, bg='#ffffff')
                chip.pack(side='left', padx=(0, 6))
                tk.Label(chip, text=r['name'], bg='#ffffff', fg=th.accent,
                         font=(FONT, 9)).pack(side='left', padx=(8, 2),
                                              pady=2)
                x = tk.Label(chip, text='×', bg='#ffffff', fg=th.muted,
                             font=(FONT, 9), cursor='hand2')
                x.pack(side='left', padx=(0, 6))
                x.bind('<Button-1>',
                       lambda e, a=m['id'], b=r['id']: self.do_unlink(a, b))
        else:
            label(row, '（无）', th, size=F9, bg=bg).pack(side='left')
        tb.Button(row, text='+ 设置', bootstyle=LINK,
                  command=lambda mm=m: self.open_link_editor(mm)).pack(
            side='left', padx=(8, 0))

    # ---------- 操作 ----------
    def do_new(self):
        name = self.name.get().strip()
        if not name:
            return
        from tkinter import messagebox
        new_id = self.kb.add_mode(name, copy_top_from=self.app.s.mode_id)
        if not new_id:
            messagebox.showinfo('提示', '已经有同名模式了', parent=self.win)
            return
        self.name.set('')
        self.refresh_list()
        self.app.refresh()

    def do_rename(self, m):
        from tkinter import simpledialog
        name = simpledialog.askstring('改名', '新模式名：',
                                      initialvalue=m['name'],
                                      parent=self.win)
        if not name or not name.strip():
            return
        okd = self.kb.rename_mode(m['id'], name.strip())
        if not okd:
            from tkinter import messagebox
            messagebox.showinfo('提示', '改名失败（可能重名）', parent=self.win)
            return
        self.refresh_list()
        self.app.refresh()

    def do_delete(self, m):
        from tkinter import messagebox
        if len(self.kb.mode_list()) <= 1:
            messagebox.showinfo('提示', '至少要保留一个模式', parent=self.win)
            return
        if not messagebox.askyesno(
                '确认删除',
                '删除模式「%s」？\n\n素材本身不会删，只删这个模式的分类设置。'
                % m['name'], parent=self.win):
            return
        self.kb.delete_mode(m['id'])
        self.refresh_list()
        self.app.refresh()

    def do_unlink(self, a, b):
        self.kb.unlink_modes(a, b)
        self.refresh_list()

    def open_link_editor(self, m):
        """勾选和这个模式相关的其他模式。"""
        th = self.app.theme
        others = [x for x in self.kb.mode_list() if x['id'] != m['id']]
        cur = set(self.kb.mode_links.get(m['id'], set()))

        dlg = Dialog(self.win, th, '设置「%s」的相关模式' % m['name'],
                     size='420x460')
        label(dlg.body, '勾选和「%s」相关的模式：' % m['name'],
              th, size=F10).pack(anchor='w', pady=(0, 10))

        vars_ = {}
        for x in others:
            v = tk.BooleanVar(value=x['id'] in cur)
            tb.Checkbutton(dlg.body, text=x['name'], variable=v,
                           bootstyle='round-toggle').pack(anchor='w',
                                                          pady=3)
            vars_[x['id']] = v

        if not others:
            label(dlg.body, '（只有一个模式，没有可以关联的对象）',
                  th, size=F9).pack(anchor='w')

        def save():
            chosen = [k for k, v in vars_.items() if v.get()]
            self.kb.set_mode_links(m['id'], chosen)
            dlg.close()
            self.refresh_list()

        dlg.add_buttons([('保存', save, PRIMARY), ('取消', dlg.close,
                                                  OUTLINE)])
