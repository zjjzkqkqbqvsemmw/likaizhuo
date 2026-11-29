# -*- coding: utf-8 -*-
"""导入对话框：选文件夹 / 选文件，显示结果"""
import os
import threading
import tkinter as tk
from tkinter import filedialog

from ..theme import tb, FONT, PRIMARY, OUTLINE, label
from ..widgets import Dialog
import kb_import


class ImportDialog(Dialog):
    """导入素材：选文件夹递归导入，或选单个/多个文件导入。"""

    def __init__(self, parent, app):
        self.app, self.kb = app, app.kb
        super().__init__(parent, app.theme, '导入素材', size='720x560')
        th = app.theme

        # 说明
        info = (
            '支持自动识别下列文件：\n'
            '  · .md / .txt          → 笔记；md 里的 ``` 代码块各拆成一条「运行」\n'
            '  · .py .js .sh .sql 等 → 运行（可直接执行）\n'
            '  · .code-snippets      → VS Code 代码片段，一条拆成一条\n'
            '  · .json               → 能当 snippet 就当，否则当文本\n\n'
            '不自动建立关联，导入的都是独立条目。'
        )
        label(self.body, info, th, size=9).pack(anchor='w', pady=(0, 10))

        # 目标文件夹
        row = tk.Frame(self.body, bg=th.bg)
        row.pack(fill='x', pady=2)
        label(row, '文件夹', th, size=9).pack(side='left')
        self.folder_var = tk.StringVar()
        tk.Entry(row, textvariable=self.folder_var, font=(FONT, 9)).pack(
            side='left', fill='x', expand=True, padx=(8, 6))
        tb.Button(row, text='选择…', bootstyle=OUTLINE,
                  command=self.pick_folder).pack(side='left')

        btn_row = tk.Frame(self.body, bg=th.bg)
        btn_row.pack(fill='x', pady=(8, 4))
        self.run_btn = tb.Button(btn_row, text='开始导入文件夹',
                                 bootstyle=PRIMARY, command=self.do_folder)
        self.run_btn.pack(side='left')
        tb.Button(btn_row, text='选文件导入…', bootstyle=OUTLINE,
                  command=self.do_files).pack(side='left', padx=(8, 0))
        self.status = label(btn_row, '', th, size=9)
        self.status.pack(side='left', padx=(12, 0))

        # 预览 / 结果区
        box = tk.Frame(self.body, bg=th.soft)
        box.pack(fill='both', expand=True, pady=(6, 0))
        self.text = tk.Text(box, bg=th.soft, fg=th.fg, font=(FONT, 9),
                            relief='flat', wrap='word', padx=10, pady=8)
        sb = tb.Scrollbar(box, orient='vertical', command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        self.text.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')

        self.add_buttons([('关闭', self.close, OUTLINE)])
        self._write('选一个文件夹，可以先点「预览」看会导入什么。')

    # ---------- 工具 ----------
    def _write(self, s):
        self.text.configure(state='normal')
        self.text.delete('1.0', 'end')
        self.text.insert('1.0', s)
        self.text.configure(state='disabled')

    def _append(self, s):
        self.text.configure(state='normal')
        self.text.insert('end', s)
        self.text.see('end')
        self.text.configure(state='disabled')

    def pick_folder(self):
        d = filedialog.askdirectory(parent=self.win, title='选择要导入的文件夹')
        if d:
            self.folder_var.set(d)
            self.preview()

    def preview(self):
        folder = self.folder_var.get().strip()
        if not os.path.isdir(folder):
            return
        files = kb_import.preview_folder(folder)
        lines = ['将处理 %d 个文件：' % len(files), '']
        for path, kind in files[:60]:
            rel = os.path.relpath(path, folder)
            lines.append('  %-52s  %s' % (rel, kind))
        if len(files) > 60:
            lines.append('  …还有 %d 个' % (len(files) - 60))
        self._write('\n'.join(lines))

    # ---------- 导入 ----------
    def do_folder(self):
        folder = self.folder_var.get().strip()
        if not os.path.isdir(folder):
            self._write('请先选择一个文件夹。')
            return
        self.run_btn.configure(state='disabled')
        self.status.configure(text='导入中…')
        self._write('')

        def work():
            def progress(done, total, path):
                if done % 5 == 0 or done == total:
                    self.win.after(0, self._append,
                                   '\r处理 %d/%d …' % (done, total))
            result = kb_import.import_folder(self.kb, folder,
                                             progress=progress)
            self.win.after(0, self._done, result)

        threading.Thread(target=work, daemon=True).start()

    def do_files(self):
        paths = filedialog.askopenfilenames(
            parent=self.win, title='选择要导入的文件',
            filetypes=[
                ('全部支持', '*.md *.markdown *.txt *.py *.js *.ts *.sh '
                           '*.sql *.json *.code-snippets'),
                ('Markdown', '*.md *.markdown'),
                ('代码', '*.py *.js *.ts *.sh *.sql'),
                ('代码片段', '*.code-snippets'),
                ('全部文件', '*.*'),
            ])
        if not paths:
            return
        result = kb_import.ImportResult()
        for p in paths:
            try:
                kb_import.import_file(self.kb, p, result)
            except Exception as e:
                result.skipped.append((p, str(e)))
        self.kb.reload()
        self._done(result)

    def _done(self, result):
        self.run_btn.configure(state='normal')
        self.status.configure(text='完成')
        self._write(result.summary())
        self.app.after_save()
