# -*- coding: utf-8 -*-
"""关于窗口：版本、数据位置、统计"""
import os
import sys
import tkinter as tk

from ..theme import (tb, FONT, F9, F10, OUTLINE,
                     ALL_TABLES, TABLE_LABEL, TYPE_ICON, label)
from ..widgets import Dialog
import kb_backup

VERSION = '1.0.0'
BUILD = '2026-11-28 15:35'
APP_NAME = '知识库'


class AboutDialog(Dialog):
    def __init__(self, parent, app):
        self.app, self.kb = app, app.kb
        super().__init__(parent, app.theme, '关于', size='580x580')
        th = app.theme

        # 标题区
        head = tk.Frame(self.body, bg=th.bg)
        head.pack(fill='x', pady=(4, 16))
        tk.Label(head, text='📚', bg=th.bg, font=(FONT, 28)).pack(side='left',
                                                                 padx=(0, 14))
        txt = tk.Frame(head, bg=th.bg)
        txt.pack(side='left')
        tk.Label(txt, text=APP_NAME, bg=th.bg, fg=th.fg,
                 font=(FONT, 18, 'bold')).pack(anchor='w')
        tk.Label(txt, text='用标签筛选的素材工作台', bg=th.bg, fg=th.muted,
                 font=(FONT, F9)).pack(anchor='w', pady=(2, 0))
        tk.Label(txt, text='版本 %s  ·  构建 %s' % (VERSION, BUILD),
                 bg=th.bg, fg=th.muted, font=(FONT, F9)).pack(anchor='w')

        self._sep()

        # 统计
        label(self.body, '数据统计', th, bold=True, size=F10).pack(anchor='w',
                                                                 pady=(0, 6))
        stat = tk.Frame(self.body, bg=th.soft)
        stat.pack(fill='x')
        inner = tk.Frame(stat, bg=th.soft)
        inner.pack(fill='x', padx=12, pady=10)
        for t in ALL_TABLES:
            row = tk.Frame(inner, bg=th.soft)
            row.pack(fill='x', pady=1)
            tk.Label(row, text=TYPE_ICON[t], bg=th.soft, width=2,
                     font=(FONT, F9)).pack(side='left')
            tk.Label(row, text=TABLE_LABEL[t], bg=th.soft, fg=th.fg,
                     font=(FONT, F9), width=8,
                     anchor='w').pack(side='left')
            tk.Label(row, text=str(len(self.kb.by_table.get(t, []))),
                     bg=th.soft, fg=th.fg,
                     font=(FONT, F9, 'bold')).pack(side='right')
        self._line(inner, '关联', '%d 条' % len(self.kb._rel_rows))

        self._sep()

        # 数据位置
        label(self.body, '数据文件', th, bold=True, size=F10).pack(anchor='w',
                                                                pady=(0, 6))
        path_box = tk.Frame(self.body, bg=th.soft)
        path_box.pack(fill='x')
        tk.Label(path_box, text=self.kb.path, bg=th.soft, fg=th.fg,
                 font=(FONT, F9), anchor='w', justify='left',
                 wraplength=520).pack(fill='x', padx=12, pady=8)
        size = kb_backup.db_size(self.kb)
        tk.Label(self.body, text='大小 %.1f KB' % (size / 1024), bg=th.bg,
                 fg=th.muted, font=(FONT, F9)).pack(anchor='w', pady=(4, 0))

        btn = tk.Frame(self.body, bg=th.bg)
        btn.pack(fill='x', pady=(8, 0))
        tb.Button(btn, text='打开数据文件夹', bootstyle=OUTLINE,
                  command=self.open_folder).pack(side='left')
        tb.Button(btn, text='打开备份文件夹', bootstyle=OUTLINE,
                  command=self.open_backup).pack(side='left', padx=(8, 0))

        self._sep()

        # 运行环境
        label(self.body, '运行环境', th, bold=True, size=F10).pack(anchor='w',
                                                                pady=(0, 6))
        env = tk.Frame(self.body, bg=th.soft)
        env.pack(fill='x')
        ei = tk.Frame(env, bg=th.soft)
        ei.pack(fill='x', padx=12, pady=8)
        self._line(ei, 'Python', sys.version.split()[0])
        self._line(ei, '打包', '已打包' if getattr(sys, 'frozen', False)
                   else '源码运行')
        try:
            import pandas
            self._line(ei, 'pandas', pandas.__version__)
        except Exception:
            self._line(ei, 'pandas', '未安装')
        try:
            import pygments
            self._line(ei, 'Pygments', pygments.__version__)
        except Exception:
            self._line(ei, 'Pygments', '未安装')

        self.add_buttons([('关闭', self.close, OUTLINE)])

    def _sep(self):
        tk.Frame(self.body, bg=self.app.theme.line,
                 height=1).pack(fill='x', pady=12)

    def _line(self, parent, k, v):
        th = self.app.theme
        row = tk.Frame(parent, bg=parent.cget('bg'))
        row.pack(fill='x', pady=1)
        tk.Label(row, text=k, bg=parent.cget('bg'), fg=th.muted,
                 font=(FONT, F9), width=10,
                 anchor='w').pack(side='left')
        tk.Label(row, text=v, bg=parent.cget('bg'), fg=th.fg,
                 font=(FONT, F9)).pack(side='left')

    def open_folder(self):
        self._open(os.path.dirname(self.kb.path))

    def open_backup(self):
        self._open(kb_backup.default_backup_dir(self.kb))

    def _open(self, path):
        try:
            if not os.path.isdir(path):
                os.makedirs(path, exist_ok=True)
            os.startfile(path)
        except Exception:
            pass
