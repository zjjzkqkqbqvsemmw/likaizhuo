# -*- coding: utf-8 -*-
"""运行页：左侧脚本列表 + 右侧代码编辑器 + 底部输出

交互和 Jupyter 接近：
    · 编辑代码，Ctrl+S 保存
    · Ctrl+Enter 运行
    · 变量保留，多次运行共用
    · 输出显示在下方，DataFrame 表格化
"""
import tkinter as tk

from ..theme import (tb, FONT, F9, F10, F11, OUTLINE, SUCCESS,
                     LINK, label, clear)
from ..code_editor import DARK_BG, DARK_FG
from .base import Page
from ..theme import S8, S16
from .filter_bar import FilterBar
from kb_core import T_RUN


class RunPage(Page):
    title = '运行'

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.current = None        # 当前选中的运行素材 key
        self.page_no = 1

    def build(self):
        th = self.theme
        # 可折叠筛选栏
        bar_holder = tk.Frame(self, bg=th.bg)
        bar_holder.pack(fill='x', padx=S16, pady=(S8, 0))
        self.cat_bar = FilterBar(bar_holder, self, full=False)
        self.cat_bar.pack(fill='x')

        # 左右分栏：左列表 240，右编辑区
        self.paned = tk.Frame(self, bg=th.bg)
        self.paned.pack(fill='both', expand=True, padx=16, pady=10)

        # ---------- 左：脚本列表 ----------
        left = tk.Frame(self.paned, bg=th.soft, width=220)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)

        head = tk.Frame(left, bg=th.soft)
        head.pack(fill='x', padx=12, pady=(12, 6))
        label(head, '脚本', th, bold=True, size=F10,
              bg=th.soft).pack(side='left')
        self.count_lbl = label(head, '', th, size=F9, bg=th.soft)
        self.count_lbl.pack(side='right')

        # 列表（纯分页，不用滚动）
        self.list_box = tk.Frame(left, bg=th.soft)
        self.list_box.pack(fill='both', expand=True, padx=6)

        # 「只看无关联」开关
        self.alone_only = tk.BooleanVar(value=False)
        cb = tk.Checkbutton(left, text='只看无关联', variable=self.alone_only,
                            command=self.refresh, bg=th.soft, fg=th.muted,
                            font=(FONT, 9), activebackground=th.soft,
                            selectcolor='#ffffff', bd=0, cursor='hand2')
        cb.pack(fill='x', padx=12, pady=(0, 8))

        # 分页条
        from .pager import Pager
        self.pager = Pager(left, self, on_change=self.rebuild_list)

        tk.Frame(self.paned, bg=th.line, width=1).pack(side='left', fill='y')

        # ---------- 右：预览区（只读，双击打开独立窗口） ----------
        right = tk.Frame(self.paned, bg=th.bg)
        right.pack(side='left', fill='both', expand=True, padx=(12, 0))

        # 工具条
        bar = tk.Frame(right, bg=th.bg)
        bar.pack(fill='x', pady=(0, 8))
        self.name_lbl = label(bar, '（未选择）', th, bold=True, size=F11)
        self.name_lbl.pack(side='left')
        tb.Button(bar, text='▶ 运行  Ctrl+Enter', bootstyle=SUCCESS,
                  command=self.run_current,
                  cursor='hand2').pack(side='right')
        tb.Button(bar, text='⟲ 重置变量', bootstyle=OUTLINE,
                  command=self.reset_env,
                  cursor='hand2').pack(side='right', padx=(0, 8))
        tb.Button(bar, text='✎ 打开编辑器', bootstyle=OUTLINE,
                  command=self.open_editor,
                  cursor='hand2').pack(side='right', padx=(0, 8))

        hint = label(right, '双击代码或输出可以放大 · np / pd / plt 已预导入',
                     th, size=F9)
        hint.pack(anchor='w', pady=(0, 6))

        # 代码预览
        code_card = tk.Frame(right, bg=th.soft, cursor='hand2',
                             highlightthickness=1,
                             highlightbackground=th.line)
        code_card.pack(fill='both', expand=True, pady=(0, 8))
        ch = tk.Frame(code_card, bg=th.soft)
        ch.pack(fill='x', padx=10, pady=(6, 2))
        label(ch, '代码', th, bold=True, size=F10, bg=th.soft).pack(
            side='left')
        label(ch, '双击打开编辑器', th, size=F9, bg=th.soft).pack(
            side='right')
        # 代码预览（带滚动条）
        code_box = tk.Frame(code_card, bg=th.soft)
        code_box.pack(fill='both', expand=True, padx=4, pady=(0, 4))
        self.code_preview = tk.Text(code_box, bg=th.soft, fg=th.fg,
                                    font=('Consolas', 10), relief='flat',
                                    wrap='none', height=8,
                                    padx=10, pady=6, cursor='hand2')
        csb = tb.Scrollbar(code_box, orient='vertical',
                           command=self.code_preview.yview)
        self.code_preview.configure(yscrollcommand=csb.set)
        self.code_preview.pack(side='left', fill='both', expand=True)
        csb.pack(side='right', fill='y')
        self.code_preview.configure(state='disabled')
        for w in (code_card, self.code_preview):
            w.bind('<Double-Button-1>', lambda e: self.open_editor())

        # 输出预览
        out_card = tk.Frame(right, bg=DARK_BG, cursor='hand2',
                            highlightthickness=1,
                            highlightbackground=th.line)
        out_card.pack(fill='both', expand=True)
        oh = tk.Frame(out_card, bg=DARK_BG)
        oh.pack(fill='x', padx=10, pady=(6, 2))
        tk.Label(oh, text='输出', bg=DARK_BG, fg='#c8ccd4',
                 font=(FONT, F10, 'bold')).pack(side='left')
        self.out_status = tk.Label(oh, text='', bg=DARK_BG, fg='#8a93a5',
                                   font=(FONT, F9))
        self.out_status.pack(side='left', padx=(8, 0))
        tk.Label(oh, text='双击放大', bg=DARK_BG, fg='#6b7280',
                 font=(FONT, F9)).pack(side='right')
        out_box = tk.Frame(out_card, bg=DARK_BG)
        out_box.pack(fill='both', expand=True, padx=4, pady=(0, 4))
        self.output = tk.Text(out_box, bg=DARK_BG, fg=DARK_FG,
                              font=('Consolas', 10), relief='flat',
                              wrap='word', height=8, padx=10, pady=6,
                              cursor='hand2')
        osb = tb.Scrollbar(out_box, orient='vertical',
                           command=self.output.yview)
        self.output.configure(yscrollcommand=osb.set)
        self.output.pack(side='left', fill='both', expand=True)
        osb.pack(side='right', fill='y')
        self.output.configure(state='disabled')
        for w in (out_card, self.output):
            w.bind('<Double-Button-1>', lambda e: self.open_output())

    # ---------- 列表 ----------
    def refresh(self, view=None):
        if view is not None:
            self.cat_bar.render(view)
        self.rebuild_list()

    def rebuild_list(self):
        th = self.theme

        keys = [k for k in self.kb.by_table.get(T_RUN, [])
                if self._passes(k)]
        self.count_lbl.configure(text=str(len(keys)))

        # 列表内容没变就跳过重建
        alone_mode = bool(getattr(self, 'alone_only', None)
                          and self.alone_only.get())
        sig = (self._list_sig(keys), alone_mode, len(self.kb.rel),
               self.pager.page_no if hasattr(self, 'pager') else 1)
        if not self._sig_changed('run_list', sig):
            if hasattr(self, 'pager'):
                self.pager.render(keys if not alone_mode
                                  else [k for k in keys
                                        if not self.kb.rel.get(k)])
            return

        clear(self.list_box)

        if not keys:
            label(self.list_box, '还没有运行类素材', th, size=F9,
                  bg=th.soft).pack(anchor='w', padx=6, pady=8)
            return

        # 分组：有关联 / 无关联
        linked = [k for k in keys if self.kb.rel.get(k)]
        alone = [k for k in keys if not self.kb.rel.get(k)]

        if getattr(self, 'alone_only', None) and self.alone_only.get():
            if not alone:
                label(self.list_box, '没有无关联的脚本', th, size=F9,
                      bg=th.soft).pack(anchor='w', padx=6, pady=8)
                self.pager.render([])
                return
            page = self.pager.slice(alone)
            self._group_head('无关联  %d 条' % len(alone))
            for k in page:
                self._list_item(k)
            self.pager.render(alone)
            if self.current not in page:
                self.select(page[0])
            return

        # 普通模式：整列表一起分页
        page = self.pager.slice(keys)
        page_set = set(page)
        linked_p = [k for k in page if self.kb.rel.get(k)]
        alone_p = [k for k in page if not self.kb.rel.get(k)]

        if linked_p:
            if alone_p:
                self._group_head('有关联  %d 条' % len(linked_p))
            for k in linked_p:
                self._list_item(k)
        if alone_p:
            self._group_head('无关联  %d 条' % len(alone_p))
            for k in alone_p:
                self._list_item(k)

        self.pager.render(keys)

        if self.current is None or self.current not in page_set:
            self.select(page[0])

    def _group_head(self, text):
        th = self.theme
        tk.Label(self.list_box, text=text, bg=th.soft, fg=th.muted,
                 font=(FONT, 9, 'bold'), anchor='w').pack(
            fill='x', padx=6, pady=(8, 2))

    def _list_item(self, k):
        th = self.theme
        a = self.kb.assets[k]
        on = (k == self.current)
        bg = th.accent if on else th.soft
        fg = '#ffffff' if on else th.fg
        row = tk.Frame(self.list_box, bg=bg, cursor='hand2')
        row.pack(fill='x', pady=1)
        ic = tk.Label(row, text='⚡', bg=bg,
                      fg='#dbe7ff' if on else th.muted,
                      font=(FONT, F9), cursor='hand2')
        ic.pack(side='left', padx=(8, 6), pady=6)
        nm = tk.Label(row, text=a['name'], bg=bg, fg=fg,
                      font=(FONT, F10), anchor='w', cursor='hand2')
        nm.pack(side='left', fill='x', expand=True)
        # 单击延迟执行（等双击判定），双击则取消单击
        def single(e=None, kk=k):
            self._single_after = self.after(250,
                                            lambda: self.select(kk))

        def double(e=None, kk=k):
            aid = getattr(self, '_single_after', None)
            if aid is not None:
                try:
                    self.after_cancel(aid)
                except Exception:
                    pass
                self._single_after = None
            self.app.open_edit(kk)
            return 'break'

        for w_ in (row, ic, nm):
            w_.bind('<Button-1>', single)
            w_.bind('<Double-Button-1>', double)
            # 右键 → 删除
            w_.bind('<Button-3>', lambda e, kk=k: self._row_menu(kk, e))

    def _row_menu(self, key, event):
        """脚本的右键菜单：编辑 / 删除。"""
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label='编辑…',
                         command=lambda: self.app.open_edit(key))
        menu.add_separator()
        menu.add_command(label='删除',
                         command=lambda: self.delete_script(key))
        menu.tk_popup(event.x_root, event.y_root)

    def delete_script(self, key):
        """删除这个脚本（连同关联）。"""
        from tkinter import messagebox
        a = self.kb.assets.get(key, {})
        if not messagebox.askyesno(
                '删除脚本',
                '删除「%s」？\n\n脚本和它的关联都会被删掉，不能恢复。'
                % a.get('name', ''), parent=self.app.root):
            return
        self.kb.delete_item(key)
        self.current = None
        self.app.refresh()

    def select(self, key):
        self.current = key
        a = self.kb.assets.get(key, {})
        self.name_lbl.configure(text=a.get('name', ''))
        self._show_code(a.get('content', ''))
        self.show_output(a.get('result', ''))
        self.rebuild_list()

    def _show_code(self, text):
        self.code_preview.configure(state='normal')
        self.code_preview.delete('1.0', 'end')
        self.code_preview.insert('1.0', text or '（空脚本，双击打开编辑器）')
        self.code_preview.configure(state='disabled')

    # ---------- 打开独立窗口 ----------
    def open_editor(self):
        if not self.current:
            return
        from ..dialogs.run_windows import CodeWindow
        win = getattr(self, '_code_win', None)
        if win is not None and win.win.winfo_exists():
            win.win.lift()
            return
        self._code_win = CodeWindow(self.app.root, self, self.current)

    def open_output(self):
        if not self.current:
            return
        from ..dialogs.run_windows import OutputWindow
        win = getattr(self, '_out_win', None)
        if win is not None and win.win.winfo_exists():
            win.win.lift()
            return
        self._out_win = OutputWindow(self.app.root, self, self.current)

    # ---------- 操作 ----------
    def save_current(self):
        if not self.current:
            return
        self.kb.update_item(self.current, content=self._code_text())
        self.rebuild_list()
        self.out_status.configure(text='已保存', fg=self.theme.muted)

    def _code_text(self):
        return self.code_preview.get('1.0', 'end-1c')

    def run_current(self):
        if not self.current:
            return
        ok, out = self.kb.run_code(self.current)
        self.show_output(out)
        self.out_status.configure(
            text=('成功' if ok else '出错'),
            fg='#12864a' if ok else self.theme.danger)
        a = self.kb.assets.get(self.current, {})
        self.app.after_save(silent=True)

    def reset_env(self):
        if not self.current:
            return
        self.kb.reset_namespace(self.current)
        self.show_output('（已重置，这段脚本的变量全部清空）')
        self.out_status.configure(text='已重置', fg=self.theme.muted)

    def clear_output(self):
        self.show_output('')
        self.out_status.configure(text='')

    def show_output(self, text):
        self.output.configure(state='normal')
        self.output.delete('1.0', 'end')
        self.output.insert('1.0', text or '')
        self.output.configure(state='disabled')
