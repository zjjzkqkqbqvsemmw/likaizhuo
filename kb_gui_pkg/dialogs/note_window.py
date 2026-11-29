# -*- coding: utf-8 -*-
"""独立的笔记阅读窗口

点 [[引用]] 时打开，不影响主界面当前选中的笔记。
"""
import tkinter as tk

from ..theme import tb, FONT, F9, F10, F11, OUTLINE, label
from ..widgets import Dialog


class NoteWindow(Dialog):
    def __init__(self, parent, app, key):
        self.app = app
        self.kb = app.kb
        self.key = key
        a = self.kb.assets.get(key, {})
        super().__init__(parent, app.theme,
                         '笔记 · %s' % a.get('name', ''), size='760x720',
                         scroll=True)
        th = app.theme

        # 标题栏
        head = tk.Frame(self.body, bg=th.bg)
        head.pack(fill='x', pady=(0, 10))
        tk.Label(head, text=a.get('name', ''), bg=th.bg, fg=th.fg,
                 font=(FONT, 14, 'bold'), anchor='w').pack(side='left')
        tb.Button(head, text='编辑', bootstyle=OUTLINE,
                  command=self.do_edit,
                  cursor='hand2').pack(side='right')

        # 正文（复用主页面渲染）
        self.body_box = tk.Frame(self.body, bg=th.bg)
        self.body_box.pack(fill='both', expand=True)
        self._render(a.get('content', ''))

        # 附件
        atts = self.kb.attachments(key)
        if atts:
            self._render_attachments(atts)

        # 关联
        rels = [self.kb.assets[r] for r in self.kb.rel.get(key, ())
                if r in self.kb.assets]
        if rels:
            self._render_relations(rels)

        self.add_buttons([('关闭', self.close, OUTLINE)])

    def _render_relations(self, rels):
        """关联列表：点一下打开它的详情。"""
        th = self.app.theme
        tk.Frame(self.body, bg=th.line, height=1).pack(
            fill='x', pady=(16, 8))
        tk.Label(self.body, text='关联（%d）' % len(rels), bg=th.bg,
                 fg=th.muted, font=(FONT, F9, 'bold'),
                 anchor='w').pack(fill='x', pady=(0, 6))

        # 关联：一行排开，放不下横向滚动
        holder = tk.Frame(self.body, bg=th.bg)
        holder.pack(fill='x')
        canvas = tk.Canvas(holder, bg=th.bg, highlightthickness=0, bd=0,
                           height=32)
        hsb = tb.Scrollbar(holder, orient='horizontal',
                           command=canvas.xview)
        canvas.configure(xscrollcommand=self._auto_sb(hsb, canvas))
        canvas.pack(fill='x')

        inner = tk.Frame(canvas, bg=th.bg)
        canvas.create_window((0, 0), window=inner, anchor='nw')

        def sync(_e=None):
            canvas.configure(scrollregion=canvas.bbox('all'))
        inner.bind('<Configure>', sync)

        seen = set()
        for r in rels:
            if r['key'] in seen:
                continue
            seen.add(r['key'])
            chip = tk.Label(inner, text=r['name'], bg='#eef4ff',
                            fg=th.accent, font=(FONT, F9), padx=8,
                            pady=2, cursor='hand2')
            chip.pack(side='left', padx=(0, 6), pady=2)
            chip.bind('<Button-1>',
                      lambda e, kk=r['key']: self._open_related(kk))

        def wheel(e):
            canvas.xview_scroll(int(-e.delta / 120), 'units')
            return 'break'

        def bind_wheel(w):
            w.bind('<MouseWheel>', wheel)
            w.bind('<Shift-MouseWheel>', wheel)
            for c in w.winfo_children():
                bind_wheel(c)

        canvas.bind('<MouseWheel>', wheel)
        inner.bind('<MouseWheel>', wheel)
        bind_wheel(inner)

    def _auto_sb(self, sb, canvas):
        """内容不够宽时自动隐藏滚动条。"""
        def cb(first, last):
            sb.set(first, last)
            need = not (float(first) <= 0.0 and float(last) >= 1.0)
            if need:
                sb.pack(side='bottom', fill='x')
            else:
                sb.pack_forget()
        return cb

    def _open_related(self, key):
        self.close()
        self.app.open_detail(key)

    def _render_attachments(self, atts):
        """附件列表：点一下用系统默认程序打开。"""
        th = self.app.theme
        tk.Frame(self.body, bg=th.line, height=1).pack(
            fill='x', pady=(16, 8))
        tk.Label(self.body, text='附件（%d）' % len(atts), bg=th.bg,
                 fg=th.muted, font=(FONT, F9, 'bold'),
                 anchor='w').pack(fill='x', pady=(0, 6))

        for a in atts:
            row = tk.Frame(self.body, bg='#fff4e6', cursor='hand2')
            row.pack(fill='x', pady=1)
            icon = '🖼' if self._is_image(a['name']) else '📎'
            tk.Label(row, text=icon, bg='#fff4e6', fg='#b45309',
                     font=(FONT, F10)).pack(side='left', padx=(10, 6),
                                            pady=4)
            tk.Label(row, text=a['name'], bg='#fff4e6', fg='#b45309',
                     font=(FONT, F10), anchor='w').pack(
                side='left', fill='x', expand=True)
            tk.Label(row, text=self._fmt_size(a['size']), bg='#fff4e6',
                     fg='#c2843c', font=(FONT, F9)).pack(
                side='right', padx=(0, 10))
            for w in (row,) + tuple(row.winfo_children()):
                w.bind('<Button-1>',
                       lambda e, full=a['full']: self._open_attachment(full))

    @staticmethod
    def _is_image(name):
        return (name or '').lower().endswith(
            ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'))

    @staticmethod
    def _fmt_size(n):
        n = int(n or 0)
        if n < 1024:
            return '%d B' % n
        if n < 1024 * 1024:
            return '%.1f KB' % (n / 1024)
        return '%.1f MB' % (n / 1024 / 1024)

    def _open_attachment(self, full):
        """用系统默认程序打开附件。"""
        from tkinter import messagebox
        import os
        if not os.path.isfile(full):
            messagebox.showinfo('文件不见了',
                                '附件文件找不到：\n%s' % full,
                                parent=self.win)
            return
        try:
            os.startfile(full)
        except Exception as e:
            messagebox.showwarning('打不开这个文件', str(e),
                                   parent=self.win)

    def _render(self, content):
        """用 NotePage 的渲染器画正文，这样格式一致。"""
        page = self.app.pages.get('note')
        if page is None:
            tk.Label(self.body_box, text=content, bg=self.app.theme.bg,
                     fg=self.app.theme.fg, font=(FONT, F10),
                     justify='left', anchor='w',
                     wraplength=660).pack(fill='x')
            return
        # 临时把渲染目标指到本窗口，画完再换回来
        old = page.read_box
        page.read_box = self.body_box
        try:
            if (content or '').strip():
                page.render_markdown(content)
            else:
                tk.Label(self.body_box, text='（这条笔记还没有内容）',
                         bg=self.app.theme.bg, fg=self.app.theme.muted,
                         font=(FONT, F10)).pack(anchor='w', pady=10)
        finally:
            page.read_box = old

    def do_edit(self):
        self.close()
        self.app.open_edit(self.key)
