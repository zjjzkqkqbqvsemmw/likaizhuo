# -*- coding: utf-8 -*-
"""选附件页面：从已有附件里勾选，也能加新文件

外观照附件页：标题 + 筛选 + 列表（每项带勾选框）
底部「确定 / 取消」

用法：
    dlg = AttachPicker(parent, app, selected_keys, on_done)
"""
import os
import tkinter as tk

from ..theme import (tb, FONT, F9, F10, F11, OUTLINE, PRIMARY, S8, S16,
                     S24, label, clear)
from ..widgets import Dialog
from ..pages.filter_bar import FilterBar


class AttachPicker(Dialog):
    """选附件：勾选后点确定，on_done(keys) 会收到选中的 key 列表。"""

    def __init__(self, parent, app, selected, on_done, on_close=None,
                 only='attach', title='选择附件'):
        self.app = app
        self.kb = app.kb
        self.on_done = on_done
        self.on_close = on_close
        self.only = only            # 'attach' 选附件 / 'note' 选笔记
        # 防止重复触发（点确定后又点取消）
        self._finished = False
        self.chosen = set(selected or ())
        super().__init__(parent, app.theme, title,
                         size='820x640')
        th = app.theme

        # 筛选栏
        bar_holder = tk.Frame(self.body, bg=th.bg)
        bar_holder.pack(fill='x', pady=(0, S8))
        self.cat_bar = FilterBar(bar_holder, self, full=False)
        self.cat_bar.pack(fill='x')

        # 标题行
        head = tk.Frame(self.body, bg=th.bg)
        head.pack(fill='x')
        label(head, '笔记' if self.only == 'note' else '附件', th,
              bold=True, size=F11).pack(side='left')
        self.count_lbl = label(head, '', th, size=F9)
        self.count_lbl.pack(side='left', padx=(10, 0))
        if self.only != 'note':
            tb.Button(head, text='+ 选文件添加', bootstyle=OUTLINE,
                      command=self._add_files,
                      cursor='hand2').pack(side='right')

        label(self.body, '勾选要引用到正文里的笔记。' if self.only == 'note'
              else '勾选要关联到这条素材的附件。',
              th, size=F9).pack(anchor='w', pady=(4, S8))

        # 列表区域（可滚动）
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

        def wheel(e):
            self.canvas.yview_scroll(int(-e.delta / 120), 'units')
            return 'break'
        self.canvas.bind('<MouseWheel>', wheel)
        self.list_box.bind('<MouseWheel>', wheel)

        self.add_buttons([
            ('确定', self._ok, PRIMARY),
            ('取消', self.close, OUTLINE),
        ])

        self._render()

    # ---------- 添加新文件 ----------
    def _add_files(self):
        from tkinter import filedialog
        files = filedialog.askopenfilenames(
            parent=self.win, title='选择要添加的附件')
        if not files:
            return
        new_keys = []
        for f in files:
            k = self.kb.add_attachment(None, f)
            if k:
                new_keys.append(k)
        if new_keys:
            self.kb.reload()
            # 新加的默认勾上
            for k in new_keys:
                self.chosen.add(k)
            self._render()

    # ---------- 渲染列表 ----------
    def _render(self):
        th = self.theme
        clear(self.list_box)

        try:
            view = self.app.s.view()
            self.cat_bar.render(view)
        except Exception:
            pass

        if self.only == 'note':
            # 选笔记：列出所有笔记
            items = []
            for k in self.kb.by_table.get('note', []):
                a = self.kb.assets.get(k)
                if a:
                    items.append({'key': k, 'name': a.get('name', ''),
                                  'size': len(a.get('content') or ''),
                                  'owners': [], 'full': ''})
        else:
            items = self.kb.all_attachments()
        # 筛选
        items = [a for a in items if self._passes(a['key'])]

        self.count_lbl.configure(
            text='%d 个（已选 %d）' % (len(items), len(self.chosen)))

        if not items:
            label(self.list_box,
                  '还没有笔记' if self.only == 'note' else '还没有附件',
                  th, size=F10).pack(anchor='w', pady=S16)
            if self.only != 'note':
                label(self.list_box, '点右上角「+ 选文件添加」。',
                      th, size=F9).pack(anchor='w')
            return

        is_note = (self.only == 'note')
        # 记下来，勾选时只改外观、不重建列表
        self._items = items
        self._rows = {}
        for a in items:
            k = a['key']
            on = k in self.chosen
            bg = '#eef4ff' if on else th.soft
            row = tk.Frame(self.list_box, bg=bg, cursor='hand2')
            row.pack(fill='x', pady=1)
            self._rows[k] = row

            var = tk.BooleanVar(value=on)
            cb = tk.Checkbutton(
                row, variable=var, bg=bg, activebackground=bg,
                selectcolor='#ffffff', bd=0, cursor='hand2',
                command=lambda kk=k, v=var: self._toggle(kk, v))
            cb.pack(side='left', padx=(8, 0))

            icon = '📝' if is_note else (
                '🖼' if self._is_image(a['name']) else '📎')
            tk.Label(row, text=icon, bg=bg, fg='#b45309',
                     font=(FONT, F10)).pack(side='left', padx=(2, 6),
                                            pady=6)
            tk.Label(row, text=a['name'], bg=bg, fg=th.fg,
                     font=(FONT, F10), anchor='w').pack(
                side='left', fill='x', expand=True)

            # 已经关联了谁
            owners = a.get('owners') or []
            if owners:
                tk.Label(row, text='· ' + '、'.join(owners[:2]),
                         bg=bg, fg=th.muted,
                         font=(FONT, F9)).pack(side='left', padx=(6, 0))

            if not is_note:
                tk.Label(row, text=self._fmt_size(a['size']), bg=bg,
                         fg=th.muted, font=(FONT, F9)).pack(
                    side='right', padx=(0, 10))

            # 点整行也能勾
            for w in (row,) + tuple(row.winfo_children()):
                if isinstance(w, tk.Checkbutton):
                    continue
                w.bind('<Button-1>',
                       lambda e, kk=k, v=var: self._toggle(kk, v, cb))

    def _toggle(self, key, var, cb=None):
        """勾选/取消：只更新状态和这一行的外观，不重建整个列表。"""
        if var.get():
            self.chosen.add(key)
        else:
            self.chosen.discard(key)
        # 更新这一行的底色
        row = getattr(self, '_rows', {}).get(key)
        if row is not None:
            on = key in self.chosen
            bg = '#eef4ff' if on else self.theme.soft
            try:
                row.configure(bg=bg)
                for c in row.winfo_children():
                    try:
                        c.configure(bg=bg, activebackground=bg)
                    except Exception:
                        pass
            except Exception:
                pass
        # 只更新计数
        try:
            total = len(getattr(self, '_items', []))
            self.count_lbl.configure(
                text='%d 个（已选 %d）' % (total, len(self.chosen)))
        except Exception:
            pass

    # ---------- 确定 ----------
    def _ok(self):
        if self._finished:
            return
        self._finished = True
        keys = list(self.chosen)
        self.close()
        if self.on_done:
            self.on_done(keys)

    def close(self):
        """关闭时通知父窗口（恢复模态之类）。"""
        if not getattr(self, '_finished', False):
            self._finished = True
            try:
                super().close()
            except Exception:
                pass
            if self.on_close:
                self.on_close()
            return
        try:
            super().close()
        except Exception:
            pass

    # ---------- 工具 ----------
    def _passes(self, key):
        """这条附件是否通过当前的标签筛选。"""
        try:
            states = getattr(self.app.s, 'states', None) or {}
            if not states:
                return True
            res, _info = self.kb.filter_items(states)
            return key in res
        except Exception:
            return True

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
