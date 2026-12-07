# -*- coding: utf-8 -*-
"""附件页：所有附件集中看

附件现在是第六类素材，自己有名称/正文/时间/关联。
这里是「全部附件」的汇总列表。
"""
import os
import tkinter as tk

from ..theme import (FONT, F9, F10, F11, OUTLINE, LINK, S16, S24, S8,
                     label, clear)
from .base import Page


class AttachPage(Page):
    title = '附件'

    def build(self):
        th = self.theme

        # 筛选栏（和其他页一致）
        from .filter_bar import FilterBar
        bar_holder = tk.Frame(self, bg=th.bg)
        bar_holder.pack(fill='x', padx=S24, pady=(S8, 0))
        self.cat_bar = FilterBar(bar_holder, self, full=False)
        self.cat_bar.pack(fill='x')

        wrap = tk.Frame(self, bg=th.bg)
        wrap.pack(fill='both', expand=True, padx=S24, pady=S16)

        # 标题行
        head = tk.Frame(wrap, bg=th.bg)
        head.pack(fill='x')
        label(head, '附件', th, bold=True, size=F11).pack(side='left')
        self.count_lbl = label(head, '', th, size=F9)
        self.count_lbl.pack(side='left', padx=(10, 0))
        tk.Button(head, text='+ 添加附件', relief='flat', bd=0, bg=th.bg,
                  fg=th.accent, font=(FONT, F10), cursor='hand2',
                  command=self._add).pack(side='right')

        label(wrap, '所有素材上挂的文件都在这里。双击打开。',
              th, size=F10).pack(anchor='w', pady=(4, 8))

        # 「只看无关联」开关
        self.alone_only = tk.BooleanVar(value=False)
        cb = tk.Checkbutton(wrap, text='只看无关联', variable=self.alone_only,
                            command=self.refresh, bg=th.bg, fg=th.muted,
                            font=(FONT, 9), activebackground=th.bg,
                            selectcolor='#ffffff', bd=0, cursor='hand2')
        cb.pack(anchor='w', pady=(0, S8))

        # 列表容器
        self.list_box = tk.Frame(wrap, bg=th.bg)
        self.list_box.pack(fill='both', expand=True)

    # ---------- 添加 ----------
    def _add(self):
        from tkinter import filedialog, messagebox
        files = filedialog.askopenfilenames(
            parent=self.app.root, title='选择要添加的文件')
        if not files:
            return
        ok = 0
        for f in files:
            if self.kb.add_attachment(None, f):
                ok += 1
        self.kb.reload()
        self.app.refresh()
        if ok < len(files):
            messagebox.showwarning('部分没加上', '成功 %d 个，失败 %d 个'
                                   % (ok, len(files) - ok),
                                   parent=self.app.root)

    # ---------- 渲染 ----------
    def refresh(self, view=None):
        th = self.theme
        # 筛选栏跟着刷新
        if view is not None and getattr(self, 'cat_bar', None) is not None:
            self.cat_bar.render(view)
        clear(self.list_box)
        items = self.kb.all_attachments()

        # 标签筛选：只留通过当前条件的
        items = [a for a in items if self._passes(a['key'])]

        # 只看无关联
        if getattr(self, 'alone_only', None) and self.alone_only.get():
            items = [a for a in items if not self.kb.rel.get(a['key'])]

        self.count_lbl.configure(text='%d 个' % len(items))

        if not items:
            label(self.list_box, '没有符合条件的附件', th, size=F10).pack(
                anchor='w', pady=S16)
            label(self.list_box, '换一下筛选条件，或者在笔记/日程等素材里'
                                 '点「+ 添加附件」。',
                  th, size=F9).pack(anchor='w')
            return

        # 有滚动容器
        for a in items:
            row = tk.Frame(self.list_box, bg=th.soft, cursor='hand2')
            row.pack(fill='x', pady=1)

            icon = '🖼' if self._is_image(a['name']) else '📎'
            tk.Label(row, text=icon, bg=th.soft, fg='#b45309',
                     font=(FONT, F10)).pack(side='left', padx=(10, 6),
                                            pady=6)
            tk.Label(row, text=a['name'], bg=th.soft, fg=th.fg,
                     font=(FONT, F10), anchor='w').pack(side='left')

            # 属于哪些素材
            if a.get('owners'):
                tk.Label(row, text='  · ' + '、'.join(a['owners'][:3]),
                         bg=th.soft, fg=th.muted,
                         font=(FONT, F9)).pack(side='left', padx=(6, 0))

            tk.Label(row, text=self._fmt_size(a['size']), bg=th.soft,
                     fg=th.muted, font=(FONT, F9)).pack(
                side='right', padx=(0, 10))

            # 打开
            for w in (row,) + tuple(row.winfo_children()):
                w.bind('<Double-Button-1>',
                       lambda e, full=a['full']: self._open(full))
                w.bind('<Button-3>',
                       lambda e, k=a['key']: self._row_menu(k, e))

    def _row_menu(self, key, event):
        th = self.theme
        m = tk.Menu(self, tearoff=0)
        m.add_command(label='打开',
                      command=lambda: self._open(
                          self.kb.assets.get(key, {}).get('full', '')))
        m.add_command(label='编辑…',
                      command=lambda: self.app.open_edit(key))
        m.add_separator()
        m.add_command(label='删除',
                      command=lambda: self._delete(key))
        try:
            m.tk_popup(event.x_root, event.y_root)
        finally:
            m.grab_release()

    def _delete(self, key):
        from tkinter import messagebox
        a = self.kb.assets.get(key, {})
        if not messagebox.askyesno(
                '删除附件', '删除「%s」？文件也会一起删掉。'
                % a.get('name', ''), parent=self.app.root):
            return
        self.kb.delete_attachment(key[1])
        self.kb.reload()
        self.app.refresh()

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

    def _open(self, full):
        from tkinter import messagebox
        if not full or not os.path.isfile(full):
            messagebox.showinfo('文件不见了',
                                '附件文件找不到：\n%s' % full,
                                parent=self.app.root)
            return
        try:
            os.startfile(full)
        except Exception as e:
            messagebox.showwarning('打不开这个文件', str(e),
                                   parent=self.app.root)
