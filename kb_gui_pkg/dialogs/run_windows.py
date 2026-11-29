# -*- coding: utf-8 -*-
"""运行页的两个独立窗口

    CodeWindow    代码编辑器 + 输出 + 运行按钮
    OutputWindow  完整输出（大窗口、只读、可复制）
"""
import tkinter as tk

from ..theme import tb, FONT, F9, F10, F11, OUTLINE, LINK, SUCCESS, label
from ..widgets import Dialog
from ..code_editor import CodeEditor

DARK_BG = '#1e1f22'
DARK_FG = '#d4d7dd'


class CodeWindow(Dialog):
    """双击代码预览打开：大编辑器 + 输出 + 运行。"""

    def __init__(self, parent, page, key):
        self.page = page
        self.key = key
        a = page.kb.assets.get(key, {})
        super().__init__(parent, page.theme, '编辑 · %s' % a.get('name', ''),
                         size='980x760')
        th = page.theme

        # 工具条
        bar = tk.Frame(self.body, bg=th.bg)
        bar.pack(fill='x', pady=(0, 8))
        label(bar, '代码', th, bold=True, size=F11).pack(side='left')
        label(bar, '  np / pd / plt 已预导入，多次运行共用变量', th,
              size=F9).pack(side='left')
        self.status = tk.Label(bar, text='', bg=th.bg, fg=th.muted,
                               font=(FONT, F9))
        self.status.pack(side='right', padx=(10, 0))
        tb.Button(bar, text='▶ 运行  Ctrl+Enter', bootstyle=SUCCESS,
                  command=self.do_run, cursor='hand2').pack(side='right')
        tb.Button(bar, text='⟲ 重置变量', bootstyle=OUTLINE,
                  command=self.do_reset, cursor='hand2').pack(
            side='right', padx=(0, 8))
        tb.Button(bar, text='保存', bootstyle=OUTLINE,
                  command=self.do_save, cursor='hand2').pack(
            side='right', padx=(0, 8))

        # 上下分：代码 / 输出
        vsplit = tk.PanedWindow(self.body, orient='vertical', bg=th.line,
                                sashwidth=5, bd=0)
        vsplit.pack(fill='both', expand=True)

        code_holder = tk.Frame(vsplit, bg=th.bg)
        vsplit.add(code_holder, minsize=200, stretch='always')
        self.editor = CodeEditor(code_holder, th, height=18, lang='python',
                                 on_save=lambda s: self.do_save())
        self.editor.pack(fill='both', expand=True)
        self.editor.text.bind('<Control-Return>',
                              lambda e: (self.do_run(), 'break')[1])

        out_holder = tk.Frame(vsplit, bg=th.bg)
        vsplit.add(out_holder, minsize=140, stretch='always')
        oh = tk.Frame(out_holder, bg=th.bg)
        oh.pack(fill='x')
        label(oh, '输出', th, bold=True, size=F10).pack(side='left')
        tb.Button(oh, text='清空', bootstyle=LINK,
                  command=self.do_clear, cursor='hand2').pack(side='right')

        box = tk.Frame(out_holder, bg=DARK_BG)
        box.pack(fill='both', expand=True, pady=(4, 0))
        self.output = tk.Text(box, bg=DARK_BG, fg=DARK_FG,
                              font=('Consolas', 10), relief='flat',
                              wrap='word', padx=10, pady=8)
        sb = tb.Scrollbar(box, orient='vertical', command=self.output.yview)
        self.output.configure(yscrollcommand=sb.set)
        self.output.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        self.output.configure(state='disabled')

        self.add_buttons([('关闭', self.close, OUTLINE)])

        # 初始内容
        self.editor.set_text(a.get('content', ''))
        self._show_output(a.get('result', ''))

    # ---------- 操作 ----------
    def do_save(self):
        text = self.editor.get_text()
        self.page.kb.update_item(self.key, content=text)
        self.status.configure(text='已保存', fg=self.page.theme.muted)
        self.page.select(self.key)

    def do_run(self):
        self.do_save()
        ok, out = self.page.kb.run_code(self.key)
        self._show_output(out)
        th = self.page.theme
        self.status.configure(text=('执行成功' if ok else '执行出错'),
                              fg='#12864a' if ok else th.danger)
        self.page.select(self.key)

    def do_reset(self):
        self.page.kb.reset_namespace(self.key)
        self._show_output('（已重置，这段脚本的变量全部清空）')
        self.status.configure(text='已重置', fg=self.page.theme.muted)

    def do_clear(self):
        self._show_output('')
        self.status.configure(text='')

    def _show_output(self, text):
        self.output.configure(state='normal')
        self.output.delete('1.0', 'end')
        self.output.insert('1.0', text or '')
        self.output.configure(state='disabled')


class OutputWindow(Dialog):
    """双击输出预览打开：大窗口看完整输出。"""

    def __init__(self, parent, page, key):
        a = page.kb.assets.get(key, {})
        super().__init__(parent, page.theme,
                         '输出 · %s' % a.get('name', ''), size='860x620')
        th = page.theme
        self.page = page
        self.key = key

        bar = tk.Frame(self.body, bg=th.bg)
        bar.pack(fill='x', pady=(0, 8))
        label(bar, '输出内容', th, bold=True, size=F11).pack(side='left')
        tb.Button(bar, text='复制全部', bootstyle=LINK,
                  command=self.copy_all, cursor='hand2').pack(side='right')

        box = tk.Frame(self.body, bg=DARK_BG)
        box.pack(fill='both', expand=True)
        self.text = tk.Text(box, bg=DARK_BG, fg=DARK_FG,
                            font=('Consolas', 10), relief='flat',
                            wrap='word', padx=12, pady=10)
        sb = tb.Scrollbar(box, orient='vertical', command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        self.text.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')

        content = a.get('result', '') or '（还没有输出）'
        self.text.insert('1.0', content)

        self.add_buttons([('关闭', self.close, OUTLINE)])

    def copy_all(self):
        content = self.text.get('1.0', 'end-1c')
        self.win.clipboard_clear()
        self.win.clipboard_append(content)
        self.page.app.toast('已复制')
