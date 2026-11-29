# -*- coding: utf-8 -*-
"""模式中心：看当前模式、相关模式、切换、管理

从右上角的模式按钮打开，是一个独立窗口，不只是下拉菜单。
"""
import tkinter as tk

from ..theme import (tb, FONT, F9, F10, F11, PRIMARY, OUTLINE, LINK,
                     label, clear, S4, S8, S12, S16)
from ..widgets import Dialog


class _ModeChip(tk.Canvas):
    """圆角胶囊：蓝色=已选，灰色=未选。"""

    def __init__(self, parent, text, on, on_click):
        import tkinter.font as tkfont
        f = tkfont.Font(root=parent, family=FONT, size=10,
                        weight='bold' if on else 'normal')
        w = f.measure(text) + 24
        h = f.metrics('linespace') + 12
        super().__init__(parent, width=w, height=h,
                         bg=parent.cget('bg'),
                         highlightthickness=0, bd=0, cursor='hand2')
        self._cwidth = w
        self._cheight = h
        self.text = text
        self.on = on
        self._draw()
        self.bind('<Button-1>', lambda e: on_click())
        self.bind('<Enter>', lambda e: self._draw(hover=True))
        self.bind('<Leave>', lambda e: self._draw(hover=False))

    def _draw(self, hover=False):
        w, h = self._cwidth, self._cheight
        try:
            bg = self.master.cget('bg')
        except Exception:
            bg = '#ffffff'
        self.configure(bg=bg)
        self.delete('all')
        if self.on:
            fill, fg, line = '#37a5f0', '#ffffff', '#37a5f0'
        elif hover:
            fill, fg, line = '#eaf0fb', '#1a1f2b', '#c7d5ee'
        else:
            fill, fg, line = '#9a9a9a', '#ffffff', '#9a9a9a'
        r = h / 2
        pts = [r, 0.5, w - r, 0.5, w - 0.5, 0.5, w - 0.5, r,
               w - 0.5, h - r, w - 0.5, h - 0.5, w - r, h - 0.5,
               r, h - 0.5, 0.5, h - 0.5, 0.5, h - r, 0.5, r, 0.5, 0.5]
        self.create_polygon(pts, smooth=True, fill=fill, outline=line,
                            width=1)
        self.create_text(w / 2, h / 2, text=self.text,
                         font=(FONT, 10,
                               'bold' if self.on else 'normal'),
                         fill=fg)


class ModeCenter(Dialog):
    """模式中心。

    左：当前模式（大字 + 统计）
    中：相关模式（可点切换）
    右：全部模式（可点切换）
    底：新建 / 管理
    """

    def __init__(self, parent, app):
        self.app, self.kb = app, app.kb
        self.mode = 'overview'      # overview（看当前）/ pick（选模式）
        super().__init__(parent, app.theme, '模式中心', size='760x660',
                         scroll=True)
        th = app.theme

        # 整个内容区（视图切换时重建）
        self.outer = tk.Frame(self.body, bg=th.bg)
        self.outer.pack(fill='both', expand=True)

        self.add_buttons([('关闭', self.close, OUTLINE)])
        self.render()

    # ================= 视图 =================
    def render(self):
        clear(self.outer)
        if self.mode == 'pick':
            self._render_pick()
        else:
            self._render_overview()

    # ---------- 看当前模式 ----------
    def _render_overview(self):
        th = self.theme
        cur = next((m for m in self.kb.mode_list()
                    if m['id'] == self.app.s.mode_id), None)

        # 当前模式
        head = tk.Frame(self.outer, bg=th.bg)
        head.pack(fill='x', pady=(0, S12))
        if cur:
            row = tk.Frame(head, bg=th.bg)
            row.pack(fill='x')
            tk.Label(row, text='现在是', bg=th.bg, fg=th.muted,
                     font=(FONT, 14)).pack(side='left')
            tk.Label(row, text=' 「%s」 ' % cur['name'], bg='#eef4ff',
                     fg=th.accent, font=(FONT, 18, 'bold'),
                     padx=10, pady=3).pack(side='left', padx=4)
            tk.Label(row, text='模式', bg=th.bg, fg=th.muted,
                     font=(FONT, 14)).pack(side='left')

            stats = self._counts(cur['id'])
            label(head, '%d 条素材 · %d 个一级分类'
                  % (stats['total'], stats['top']),
                  th, size=F10).pack(anchor='w', pady=(6, 0))

        # 操作条
        ops = tk.Frame(self.outer, bg=th.bg)
        ops.pack(fill='x', pady=(0, S16))
        tb.Button(ops, text='选择模式', bootstyle=PRIMARY,
                  command=self.go_pick, cursor='hand2').pack(side='left')
        tb.Button(ops, text='+ 新建模式', bootstyle=OUTLINE,
                  command=self.do_new, cursor='hand2').pack(
            side='left', padx=(S8, 0))
        tb.Button(ops, text='✎ 改名当前', bootstyle=OUTLINE,
                  command=lambda: self.do_rename(cur),
                  cursor='hand2').pack(side='left', padx=(S8, 0))

        # 「相关模式」本身就是按钮，点它打开独立窗口
        rel = self.kb.related_modes(self.app.s.mode_id)
        rhead = tk.Frame(self.outer, bg=th.bg)
        rhead.pack(fill='x', pady=(0, S8))
        tb.Button(rhead, text='相关模式', bootstyle=OUTLINE,
                  command=self.do_add_related, cursor='hand2').pack(
            side='left')

        rel_box = tk.Frame(self.outer, bg=th.bg)
        rel_box.pack(fill='x', pady=(0, S16))
        if rel:
            # 只显示，不带操作按钮
            for m in rel:
                stats = self._counts(m['id'])
                row = tk.Frame(rel_box, bg=th.soft)
                row.pack(fill='x', pady=(0, S4))
                tk.Label(row, text=m['name'], bg=th.soft, fg=th.fg,
                         font=(FONT, F11, 'bold')).pack(
                    side='left', padx=(S12, 0), pady=S8)
                tk.Label(row, text='%d 个分类' % stats['top'],
                         bg=th.soft, fg=th.accent,
                         font=(FONT, F9)).pack(side='right',
                                               padx=(0, S12))
        else:
            label(rel_box, '（还没有相关模式，点上面的「相关模式」设置）',
                  th, size=F9).pack(anchor='w')

        tk.Frame(self.outer, bg=th.line, height=1).pack(fill='x', pady=S8)

        # 全部模式（排除当前）
        label(self.outer, '全部模式', th, bold=True,
              size=F11).pack(anchor='w', pady=(S8, S8))
        all_box = tk.Frame(self.outer, bg=th.bg)
        all_box.pack(fill='both', expand=True)
        others = [m for m in self.kb.mode_list()
                  if m['id'] != self.app.s.mode_id]
        if others:
            for m in others:
                self._row(all_box, m, kind='other')
        else:
            label(all_box, '（只有一个模式）', th, size=F9).pack(anchor='w')

    # ---------- 模式行 ----------
    def _row(self, parent, mode, kind='other'):
        """一行：名字 + 分类数 + 操作。

        kind='rel'   相关模式（可取消关联）
        kind='other' 其他模式（可切换）
        """
        th = self.theme
        stats = self._counts(mode['id'])

        card = tk.Frame(parent, bg=th.soft, cursor='hand2')
        card.pack(fill='x', pady=(0, S8))

        inner = tk.Frame(card, bg=th.soft)
        inner.pack(fill='x', padx=S12, pady=S8)

        left = tk.Frame(inner, bg=th.soft)
        left.pack(side='left', fill='x', expand=True)
        nm = tk.Label(left, text=mode['name'], bg=th.soft, fg=th.fg,
                      font=(FONT, F11, 'bold'), cursor='hand2')
        nm.pack(side='left')
        tk.Label(left, text='  %d 个分类' % stats['top'], bg=th.soft,
                 fg=th.accent if stats['top'] else th.muted,
                 font=(FONT, F9), cursor='hand2').pack(side='left')

        # 右侧操作
        right = tk.Frame(inner, bg=th.soft)
        right.pack(side='right')
        if kind == 'rel':
            tb.Button(right, text='取消关联', bootstyle=LINK,
                      command=lambda m=mode: self.do_unlink(m),
                      cursor='hand2').pack(side='left')
        tb.Button(right, text='改名', bootstyle=LINK,
                  command=lambda m=mode: self.do_rename(m),
                  cursor='hand2').pack(side='left', padx=(4, 0))
        if kind == 'other':
            tb.Button(right, text='+ 关联', bootstyle=LINK,
                      command=lambda m=mode: self.do_link(m),
                      cursor='hand2').pack(side='left', padx=(4, 0))
            tb.Button(right, text='删除', bootstyle=LINK,
                      command=lambda m=mode: self.do_delete(m),
                      cursor='hand2').pack(side='left', padx=(4, 0))
            tb.Button(right, text='切换到', bootstyle=LINK,
                      command=lambda m=mode: self.switch(m['id']),
                      cursor='hand2').pack(side='left', padx=(4, 0))

        # 整行点击 = 切换
        for w in (card, inner, left, nm):
            w.bind('<Button-1>', lambda e, mid=mode['id']: self.switch(mid))

    # ---------- 选模式：走启动时那个全屏界面 ----------
    def _render_pick(self):
        """这里不再自己画列表，直接交给全屏的 ModeChooser。"""
        pass

    # ---------- 卡片 ----------
    def _cards(self, parent, modes, current_mark=False):
        th = self.theme
        clear(parent)
        cols = 2 if len(modes) >= 5 else 1
        for c in range(cols):
            parent.columnconfigure(c, weight=1, uniform='mc')

        for i, m in enumerate(modes):
            r, c = divmod(i, cols)
            self._card(parent, m, r, c, cols, current_mark)

    def _cards(self, parent, modes, current_mark=False):
        th = self.theme
        clear(parent)
        cols = 2 if len(modes) >= 5 else 1
        for c in range(cols):
            parent.columnconfigure(c, weight=1, uniform='mc')

        for i, m in enumerate(modes):
            r, c = divmod(i, cols)
            self._card(parent, m, r, c, cols, current_mark)

    def _card(self, parent, mode, row, col, cols, current_mark=False):
        th = self.theme
        stats = self._counts(mode['id'])
        is_cur = (mode['id'] == self.app.s.mode_id)
        pad = (0, S8) if col == 0 and cols == 2 else (0, 0)

        bg = '#eef4ff' if (current_mark and is_cur) else th.soft
        card = tk.Frame(parent, bg=bg, cursor='hand2')
        card.grid(row=row, column=col, sticky='nsew', padx=pad, pady=(0, S8))

        inner = tk.Frame(card, bg=bg)
        inner.pack(fill='x', padx=S12, pady=S8)

        head = tk.Frame(inner, bg=bg)
        head.pack(fill='x')
        tk.Label(head, text=mode['name'], bg=bg, fg=th.fg,
                 font=(FONT, F11, 'bold')).pack(side='left')
        if current_mark and is_cur:
            tk.Label(head, text='（当前）', bg=bg, fg=th.accent,
                     font=(FONT, F9)).pack(side='left', padx=(6, 0))
        tk.Label(head, text='%d 个分类' % stats['top'], bg=bg,
                 fg=th.accent if stats['top'] else th.muted,
                 font=(FONT, F9)).pack(side='right')

        widgets = []

        def walk(w):
            widgets.append(w)
            for c in w.winfo_children():
                walk(c)
        walk(card)

        for w in widgets:
            w.bind('<Button-1>', lambda e, mid=mode['id']: self.switch(mid))
            try:
                w.configure(cursor='hand2')
            except tk.TclError:
                pass

        base = bg
        def enter(_e):
            for w in widgets:
                w.configure(bg='#ffffff')
        def leave(_e):
            for w in widgets:
                w.configure(bg=base)
        for w in widgets:
            w.bind('<Enter>', enter)
            w.bind('<Leave>', leave)


    def _counts(self, mode_id):
        tops = [c for c in self.kb.mode_top.get(mode_id, ())
                if c in self.kb.assets]
        return {'total': len(self.kb.assets), 'top': len(tops)}

    # ---------- 操作 ----------
    def go_pick(self):
        """打开启动时那个全屏模式选择界面，选完直接切换。"""
        from .mode_chooser import ModeChooser
        self.close()
        ModeChooser(self.app.root, self.app, self._picked)

    def _picked(self, mode_id):
        """全屏选择器选完模式后回调。"""
        self.app.switch_mode(mode_id)

    def go_overview(self):
        """回到「看当前模式」视图。"""
        self.mode = 'overview'
        self.render()

    def switch(self, mode_id):
        """切到另一个模式，然后刷新本窗口。"""
        self.app.switch_mode(mode_id)
        self.mode = 'overview'
        self.render()

    def do_new(self):
        from tkinter import simpledialog, messagebox
        name = simpledialog.askstring(
            '新建模式', '模式名称：\n\n（会沿用当前模式的一级分类）',
            parent=self.win)
        if not name or not name.strip():
            return
        new_id = self.kb.add_mode(name.strip(),
                                  copy_top_from=self.app.s.mode_id)
        if not new_id:
            messagebox.showinfo('提示', '已经有同名模式了', parent=self.win)
            return
        self.app.switch_mode(new_id)
        self.render()

    def do_rename(self, mode):
        from tkinter import simpledialog, messagebox
        if not mode:
            return
        name = simpledialog.askstring('改名', '新模式名：',
                                      initialvalue=mode['name'],
                                      parent=self.win)
        if not name or not name.strip():
            return
        if not self.kb.rename_mode(mode['id'], name.strip()):
            messagebox.showinfo('提示', '改名失败（可能重名）',
                                parent=self.win)
            return
        self.app.refresh()
        self.render()

    def do_delete(self, mode):
        from tkinter import messagebox
        if len(self.kb.mode_list()) <= 1:
            messagebox.showinfo('提示', '至少要保留一个模式',
                                parent=self.win)
            return
        if not messagebox.askyesno(
                '确认删除',
                '删除模式「%s」？\n\n素材本身不会删，只删这个模式的分类设置。'
                % mode['name'], parent=self.win):
            return
        self.kb.delete_mode(mode['id'])
        self.app.refresh()
        self.render()

    def do_unlink(self, mode):
        self.kb.unlink_modes(self.app.s.mode_id, mode['id'])
        self.render()

    def do_link(self, mode):
        """把某个模式设成当前模式的相关模式。"""
        self.kb.link_modes(self.app.s.mode_id, mode['id'])
        self.render()

    def do_add_related(self):
        """相关模式：两个区块。

        区块1 关联模式：只显示当前模式已关联的，点一下取消
        区块2 展开行：所有模式各自关联了谁，点一下切换当前模式的该关联
        """
        from ..theme import PRIMARY, OUTLINE
        from ..widgets import Dialog
        th = self.theme
        cur_id = self.app.s.mode_id
        all_modes = self.kb.mode_list()
        cur = next((m for m in all_modes if m['id'] == cur_id), None)
        if len(all_modes) <= 1:
            from tkinter import messagebox
            messagebox.showinfo('提示', '只有一个模式，没有可关联的对象',
                                parent=self.win)
            return

        # 临时状态：改完点保存才生效
        state = set(self.kb.mode_links.get(cur_id, set()))

        dlg = Dialog(self.win, th,
                     '相关模式 · %s' % (cur['name'] if cur else ''),
                     size='720x560', scroll=True)

        def toggle(mode_id):
            if mode_id == cur_id:
                return
            if mode_id in state:
                state.discard(mode_id)
            else:
                state.add(mode_id)
            build()

        def build():
            body = dlg.body
            clear(body)
            tk.Label(body, text='模式  %s' % (cur['name'] if cur else ''),
                     bg=th.bg, fg=th.fg, font=(FONT, 14, 'bold'),
                     anchor='w').pack(fill='x', pady=(0, 16))

            # ===== 区块1：关联模式（只显示已关联的）=====
            h1 = tk.Frame(body, bg=th.bg)
            h1.pack(fill='x', pady=(0, 8))
            tk.Label(h1, text='关联模式', bg=th.bg, fg=th.fg,
                     font=(FONT, F11, 'bold')).pack(side='left')
            tk.Label(h1, text='  只显示已关联的，点一下取消',
                     bg=th.bg, fg=th.muted, font=(FONT, F9)).pack(side='left')

            b1 = tk.Frame(body, bg=th.bg)
            b1.pack(fill='x', pady=(0, 16))
            linked = [m for m in all_modes
                      if m['id'] in state and m['id'] != cur_id]
            if linked:
                from ..widgets import HScroll
                hs1 = HScroll(b1, th.bg, height=40)
                hs1.pack(fill='x')
                for m in linked:
                    c = _ModeChip(hs1.body, m['name'], True,
                                  lambda mm=m: toggle(mm['id']))
                    c.pack(side='left', padx=(0, 8), pady=2)
                hs1.finish()
            else:
                tk.Label(b1, text='（还没有关联任何模式）', bg=th.bg,
                         fg=th.muted,
                         font=(FONT, F9)).pack(anchor='w')

            tk.Frame(body, bg=th.line, height=1).pack(fill='x', pady=8)

            # ===== 区块2：展开行（只展开已关联的模式）=====
            h2 = tk.Frame(body, bg=th.bg)
            h2.pack(fill='x', pady=(8, 8))
            tk.Label(h2, text='展开行', bg=th.bg, fg=th.fg,
                     font=(FONT, F11, 'bold')).pack(side='left')
            tk.Label(h2, text='  已关联模式的关联，点一下改当前模式',
                     bg=th.bg, fg=th.muted, font=(FONT, F9)).pack(side='left')

            linked_now = [m for m in all_modes
                          if m['id'] in state and m['id'] != cur_id]
            if not linked_now:
                tk.Label(body, text='（还没有关联任何模式）', bg=th.bg,
                         fg=th.muted,
                         font=(FONT, F9)).pack(anchor='w', pady=4)

            for m in linked_now:
                row = tk.Frame(body, bg=th.bg)
                row.pack(fill='x', pady=2)
                # 左边：已关联的模式本身（蓝，点了取消）
                c_left = _ModeChip(row, m['name'], True,
                                   lambda mm=m: toggle(mm['id']))
                c_left.pack(side='left')
                tk.Label(row, text='›', bg=th.bg, fg=th.muted,
                         font=(FONT, F11)).pack(side='left', padx=8)
                # 右边：它自己关联的模式
                others = [r for r in self.kb.related_modes(m['id'])
                          if r['id'] != m['id']]
                if not others:
                    tk.Label(row, text='（无关联）', bg=th.bg,
                             fg=th.muted,
                             font=(FONT, F9)).pack(side='left')
                for r in others:
                    if r['id'] == cur_id:
                        continue
                    on = r['id'] in state
                    c = _ModeChip(row, r['name'], on,
                                  lambda mm=r: toggle(mm['id']))
                    c.pack(side='left', padx=(0, 6))

            # ===== 区块3：动态模式（全部 - 已关联）=====
            dynamic = [m for m in all_modes
                       if m['id'] != cur_id and m['id'] not in state]
            tk.Frame(body, bg=th.line, height=1).pack(fill='x', pady=8)
            h3 = tk.Frame(body, bg=th.bg)
            h3.pack(fill='x', pady=(8, 8))
            tk.Label(h3, text='动态模式', bg=th.bg, fg=th.fg,
                     font=(FONT, F11, 'bold')).pack(side='left')
            tk.Label(h3, text='  全部减去已关联的，点一下添加',
                     bg=th.bg, fg=th.muted,
                     font=(FONT, F9)).pack(side='left')

            b3 = tk.Frame(body, bg=th.bg)
            b3.pack(fill='x', pady=(0, 8))
            if dynamic:
                # 横向滚动（模式多时左右滑）
                from ..widgets import HScroll
                hs = HScroll(b3, th.bg, height=40)
                hs.pack(fill='x')
                for m in dynamic:
                    c = _ModeChip(hs.body, m['name'], False,
                                  lambda mm=m: toggle(mm['id']))
                    c.pack(side='left', padx=(0, 8), pady=2)
                hs.finish()
            else:
                tk.Label(b3, text='（所有模式都已关联）', bg=th.bg,
                         fg=th.muted,
                         font=(FONT, F9)).pack(anchor='w')

        def save():
            self.kb.set_mode_links(cur_id, list(state))
            dlg.close()
            self.render()

        build()
        dlg.add_buttons([('保存', save, PRIMARY),
                         ('取消', dlg.close, OUTLINE)])


    def do_set_links(self):
        """勾选当前模式要关联哪些模式。"""
        from ..theme import PRIMARY, OUTLINE
        from ..widgets import Dialog
        th = self.theme
        cur_id = self.app.s.mode_id
        others = [m for m in self.kb.mode_list() if m['id'] != cur_id]
        if not others:
            from tkinter import messagebox
            messagebox.showinfo('提示', '只有一个模式，没有可关联的对象',
                                parent=self.win)
            return

        cur = next((m for m in self.kb.mode_list() if m['id'] == cur_id),
                   None)
        dlg = Dialog(self.win, th,
                     '设置「%s」的相关模式' % (cur['name'] if cur else ''),
                     size='420x480')
        label(dlg.body, '勾选和这个模式相关的模式：', th,
              size=F10).pack(anchor='w', pady=(0, 12))

        have = set(self.kb.mode_links.get(cur_id, set()))
        vars_ = {}
        for x in others:
            v = tk.BooleanVar(value=x['id'] in have)
            tb.Checkbutton(dlg.body, text=x['name'], variable=v,
                           bootstyle='round-toggle').pack(anchor='w',
                                                          pady=4)
            vars_[x['id']] = v

        def save():
            chosen = [k for k, v in vars_.items() if v.get()]
            self.kb.set_mode_links(cur_id, chosen)
            dlg.close()
            self.render()

        dlg.add_buttons([('保存', save, PRIMARY),
                         ('取消', dlg.close, OUTLINE)])

    def do_manage(self):
        """保留兼容：打开旧的模式管理窗口。"""
        from .modes import ModeDialog
        self.close()
        d = ModeDialog(self.app.root, self.app)
        d.win.bind('<Destroy>', lambda e: self.app.refresh(), add='+')
