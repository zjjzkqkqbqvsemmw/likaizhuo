# -*- coding: utf-8 -*-
"""导出窗口：选格式、范围、目录"""
import os
import tkinter as tk
from tkinter import filedialog

from ..theme import tb, FONT, F9, F10, F11, PRIMARY, OUTLINE, label
from ..widgets import Dialog
import kb_export


class ExportDialog(Dialog):
    def __init__(self, parent, app, filtered_keys=None):
        self.app = app
        self.kb = app.kb
        self.filtered_keys = filtered_keys
        super().__init__(parent, app.theme, '导出数据', size='560x520')
        th = app.theme
        b = self.body

        total = sum(len(self.kb.by_table.get(t, [])) for t in
                    __import__('kb_core').TABLES)
        n_filtered = len(filtered_keys) if filtered_keys is not None else 0

        label(b, '选择要导出的内容', th, bold=True, size=F11).pack(
            anchor='w', pady=(0, 10))

        # ---- 范围 ----
        label(b, '范围', th, size=F10).pack(anchor='w', pady=(0, 4))
        self.scope = tk.StringVar(value='all')
        tk.Radiobutton(b, text='全部素材（%d 条）' % total,
                       variable=self.scope, value='all', bg=th.bg,
                       font=(FONT, F10), anchor='w').pack(
            fill='x', padx=(12, 0))
        if n_filtered:
            tk.Radiobutton(b, text='当前筛选结果（%d 条）' % n_filtered,
                           variable=self.scope, value='filtered', bg=th.bg,
                           font=(FONT, F10), anchor='w').pack(
                fill='x', padx=(12, 0))
        else:
            tk.Radiobutton(b, text='当前筛选结果（没有筛选）',
                           variable=self.scope, value='filtered',
                           bg=th.bg, font=(FONT, F10), state='disabled',
                           anchor='w').pack(fill='x', padx=(12, 0))

        # ---- 格式 ----
        label(b, '格式', th, size=F10).pack(anchor='w', pady=(14, 4))
        self.fmt_md = tk.BooleanVar(value=True)
        self.fmt_json = tk.BooleanVar(value=True)
        tk.Checkbutton(b, text='Markdown（每类一个文件夹，每个素材一个 .md，带索引）',
                       variable=self.fmt_md, bg=th.bg,
                       font=(FONT, F10), anchor='w').pack(
            fill='x', padx=(12, 0))
        tk.Checkbutton(b, text='JSON（一个文件，含全部字段和关联，可再处理）',
                       variable=self.fmt_json, bg=th.bg,
                       font=(FONT, F10), anchor='w').pack(
            fill='x', padx=(12, 0))

        # ---- 目录 ----
        label(b, '保存到', th, size=F10).pack(anchor='w', pady=(14, 4))
        row = tk.Frame(b, bg=th.bg)
        row.pack(fill='x')
        self.dir_var = tk.StringVar(value=self._default_dir())
        tk.Entry(row, textvariable=self.dir_var, font=(FONT, F10)).pack(
            side='left', fill='x', expand=True)
        tb.Button(row, text='浏览…', bootstyle=OUTLINE,
                  command=self._browse, cursor='hand2').pack(
            side='left', padx=(6, 0))

        self.status = label(b, '', th, size=F9)
        self.status.pack(anchor='w', pady=(10, 0))

        self.add_buttons([('开始导出', self.do_export, PRIMARY),
                          ('取消', self.close, OUTLINE)])

    def _default_dir(self):
        base = os.path.join(os.path.dirname(self.kb.path), '导出')
        return base

    def _browse(self):
        d = filedialog.askdirectory(parent=self.win,
                                    title='选择导出目录',
                                    initialdir=os.path.dirname(
                                        self.dir_var.get()) or os.getcwd())
        if d:
            self.dir_var.set(d)

    def do_export(self):
        want_md = self.fmt_md.get()
        want_json = self.fmt_json.get()
        if not want_md and not want_json:
            self.status.configure(text='至少选一种格式', fg='#c92a2a')
            return

        base = self.dir_var.get().strip()
        if not base:
            self.status.configure(text='请选保存目录', fg='#c92a2a')
            return

        keys = None
        if self.scope.get() == 'filtered':
            if not self.filtered_keys:
                self.status.configure(text='当前没有筛选结果',
                                      fg='#c92a2a')
                return
            keys = self.filtered_keys

        try:
            md_n, js_n, out_dir = kb_export.export_bundle(
                self.kb, keys, base, want_md=want_md, want_json=want_json)
        except Exception as e:
            self.status.configure(text='导出失败：%s' % e, fg='#c92a2a')
            return

        parts = []
        if md_n:
            parts.append('Markdown %d 个文件' % md_n)
        if js_n:
            parts.append('JSON %d 条' % js_n)
        self.status.configure(
            text='导出完成：' + '、'.join(parts), fg='#12864a')

        # 打开目录
        try:
            os.startfile(out_dir)
        except Exception:
            pass
