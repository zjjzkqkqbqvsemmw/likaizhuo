# -*- coding: utf-8 -*-
"""词条页：分类栏 + 集合运算 + 结果列表

这是软件的核心页：点标签做 ∩ ∪ − 运算，筛出结果。
"""
import tkinter as tk

from ..theme import (FONT, F9, F10,
                     OUTLINE, LINK, label, badge, clear, make_row)
from .base import Page
from .filter_bar import FilterBar
from ..theme import S8, S12, S16
from kb_core import T_ITEM


class ItemPage(Page):
    title = '词条'

    def build(self):
        th = self.theme
        wrap = tk.Frame(self, bg=th.bg)
        wrap.pack(fill='both', expand=True, padx=S16, pady=(S8, S12))

        # 可折叠筛选栏（完整版：含展开行）；词条页默认展开
        self.cat_bar = FilterBar(wrap, self, full=True)
        self.cat_bar.pack(fill='x')
        tk.Frame(wrap, bg=th.line, height=1).pack(fill='x', pady=(S8, S8))

        # 结果列表
        hdr = tk.Frame(wrap, bg=th.soft)
        hdr.pack(fill='x')
        self.hdr_lbl = tk.Label(hdr, text='结果', font=(FONT, F9, 'bold'),
                                bg=th.soft, fg=th.muted, anchor='w')
        self.hdr_lbl.pack(side='left', padx=S12, fill='x', expand=True,
                          pady=5)
        tk.Label(hdr, text='类型', font=(FONT, F9, 'bold'), bg=th.soft,
                 fg=th.muted, width=8, anchor='center').pack(side='left')
        tk.Label(hdr, text='权重', font=(FONT, F9, 'bold'), bg=th.soft,
                 fg=th.muted, width=8, anchor='e').pack(side='left',
                                                       padx=(0, S12))

        # 不再提供「只看无关联」开关；始终展示筛选后的完整分页结果。
        # 列表区（不滚动，只用分页）
        self.rows_frame = tk.Frame(wrap, bg=th.bg)
        self.rows_frame.pack(fill='both', expand=True)

        # 分页条（固定在底部）
        self.pager = tk.Frame(wrap, bg=th.bg)
        self.pager.pack(fill='x', pady=(S8, 0))

        # 词条页是筛选主战场，默认展开
        self.cat_bar.set_expanded(True)

    # ---------- 分页 ----------
    def _render_pager(self, v):
        th = self.theme
        clear(self.pager)
        R = v['result']
        pages = R.get('pages', 0)
        if pages <= 0:
            return

        cur = R.get('page_no', 1)
        total = R.get('total', 0)

        # 左：上一页
        prev_on = cur > 1
        tk.Button(self.pager, text='‹ 上一页', relief='flat', bd=0,
                  bg=th.bg if prev_on else th.bg,
                  fg=th.accent if prev_on else '#c3c9d4',
                  font=(FONT, 9), cursor='hand2' if prev_on else 'arrow',
                  command=(lambda: self.app.on_page(-1)) if prev_on
                  else lambda: None).pack(side='left')

        # 中：页码
        mid = tk.Frame(self.pager, bg=th.bg)
        mid.pack(side='left', expand=True)
        lo = max(1, cur - 2)
        hi = min(pages, cur + 2)
        if lo > 1:
            self._page_btn(mid, 1, cur)
            if lo > 2:
                tk.Label(mid, text='…', bg=th.bg, fg=th.muted,
                         font=(FONT, 9)).pack(side='left', padx=2)
        for p in range(lo, hi + 1):
            self._page_btn(mid, p, cur)
        if hi < pages:
            if hi < pages - 1:
                tk.Label(mid, text='…', bg=th.bg, fg=th.muted,
                         font=(FONT, 9)).pack(side='left', padx=2)
            self._page_btn(mid, pages, cur)

        # 右：下一页 + 总数
        nxt_on = cur < pages
        tk.Button(self.pager, text='下一页 ›', relief='flat', bd=0,
                  bg=th.bg,
                  fg=th.accent if nxt_on else '#c3c9d4',
                  font=(FONT, 9), cursor='hand2' if nxt_on else 'arrow',
                  command=(lambda: self.app.on_page(1)) if nxt_on
                  else lambda: None).pack(side='right')
    def _page_btn(self, parent, p, cur):
        th = self.theme
        on = (p == cur)
        tk.Button(parent, text=str(p), relief='flat', bd=0,
                  bg=th.accent if on else th.bg,
                  fg='#ffffff' if on else th.fg,
                  font=(FONT, 9, 'bold' if on else 'normal'),
                  width=3, cursor='hand2',
                  command=lambda: self._go_page(p)).pack(side='left',
                                                         padx=1)

    def _go_page(self, p):
        """跳到第 p 页。"""
        self.app.s.page_no = p
        self.app.refresh()

    # ---------- 渲染 ----------
    def _per_page(self):
        """按列表区高度算每页能放几条（算完减 1，防止裁掉最后一条）。"""
        try:
            h = self.rows_frame.winfo_height()
        except Exception:
            h = 0
        if h <= 100:
            try:
                h = self.rows_frame.winfo_reqheight()
            except Exception:
                h = 0
        if h <= 100:
            return 10
        # 每行 36px 左右，留点余量，再减 1 条
        n = max(3, int((h - 40) // 38))
        return max(2, n - 1)

    def refresh(self, view=None):
        # 词条页只显示词条类型（不受侧边栏勾选/传入 view 影响）
        view = self.app.s.view(per_page=self._per_page(), tables=[T_ITEM])
        self.cat_bar.render(view)
        self._render_hdr(view)
        self._render_rows(view)
        self._render_pager(view)

    def _render_hdr(self, v):
        """表头显示当前筛选结果的总条数。"""
        self.hdr_lbl.configure(text='结果  %d 条' % v['result']['total'])

    def _render_rows(self, v):
        th = self.theme
        self._ensure_rows_scaffold()
        R = v['result']
        if not R['rows']:
            for w in self._row_widgets.values():
                w['line'].destroy()
            self._row_widgets.clear()
            self._grp_linked.pack_forget()
            self._grp_alone.pack_forget()
            self._empty_box.pack(fill='x', pady=60)
            return
        self._empty_box.pack_forget()

        # 本页按「有关联 / 无关联」分组，不再提供只看无关联筛选项。
        linked, alone = [], []
        for r in R['rows']:
            (linked if self.kb.rel.get(r['key']) else alone).append(r)

        # 按 key 复用行控件：只销毁不在本页的行，新增的才建。
        wanted = {r['key'] for r in R['rows']}
        for k in list(self._row_widgets):
            if k not in wanted:
                try:
                    self._row_widgets.pop(k)['line'].destroy()
                except Exception:
                    pass
        for r in R['rows']:
            if r['key'] not in self._row_widgets:
                self._row_widgets[r['key']] = self._build_row(r['key'])

        # 只重排（pack_forget + pack），不重建。
        self._grp_linked.pack_forget()
        self._grp_alone.pack_forget()
        for w in self._row_widgets.values():
            w['line'].pack_forget()

        def paint(r, idx):
            w = self._row_widgets[r['key']]
            bg = th.odd if idx % 2 == 0 else th.bg
            w['line'].configure(bg=bg)
            w['num'].configure(text=str(idx), bg=bg)
            w['left'].configure(bg=bg)
            w['name'].configure(text=r['name'], bg=bg)
            w['weight'].configure(text=('%+d' % r['weight'])
                                  if r['weight'] else '0',
                                  bg=bg,
                                  fg=th.muted if r['weight'] >= 0 else th.danger)
            w['badge'].configure(text=r['type_label'])
            w['line'].pack(fill='x')

        idx = 0
        if linked:
            if alone:
                self._grp_linked.configure(text='有关联  %d 条' % len(linked))
                self._grp_linked.pack(fill='x', padx=S12, pady=(8, 2))
            for r in linked:
                idx += 1
                paint(r, idx)

        if alone:
            self._grp_alone.configure(text='无关联  %d 条' % len(alone))
            self._grp_alone.pack(fill='x', padx=S12, pady=(8, 2))
            for r in alone:
                idx += 1
                paint(r, idx)

        self._update_scroll()

    def _update_scroll(self):
        """不滚动了，留个空方法兼容旧调用。"""
        pass

    def _ensure_rows_scaffold(self):
        if hasattr(self, '_row_widgets'):
            return
        th = self.theme
        self._row_widgets = {}
        self._grp_linked = tk.Label(self.rows_frame, text='', bg=th.bg,
                                    fg=th.muted, font=(FONT, F9, 'bold'),
                                    anchor='w')
        self._grp_alone = tk.Label(self.rows_frame, text='', bg=th.bg,
                                   fg=th.muted, font=(FONT, F9, 'bold'),
                                   anchor='w')
        self._empty_box = self.empty_state(
            self.rows_frame, '没有符合条件的素材',
            '换个标签，或点「清空」看全部')
        self._empty_box.pack_forget()

    def _build_row(self, key):
        """建一行控件；以后数据变了只改这些控件的字/颜色。"""
        th = self.theme
        line = tk.Frame(self.rows_frame, bg=th.bg, height=36)
        line.pack_propagate(False)
        num = tk.Label(line, text='', bg=th.bg, fg='#b6becc',
                       font=(FONT, F9), width=4, anchor='e')
        num.pack(side='left', padx=(14, 12))
        left = tk.Frame(line, bg=th.bg)
        left.pack(side='left', fill='x', expand=True)
        name = tk.Label(left, text='', bg=th.bg, fg=th.fg,
                        font=(FONT, F10), anchor='w')
        name.pack(side='left')
        bd = badge(left, '', key[0], th)
        bd.pack(side='left', padx=(10, 0))
        weight = tk.Label(line, text='', bg=th.bg, fg=th.muted,
                          font=(FONT, F10), width=6, anchor='e')
        weight.pack(side='right', padx=(0, 14))

        # 双击行 → 详情窗口；单击不做事（本来也没有行内展开）
        for child in (line, left, name, num, bd, weight):
            child.bind('<Double-Button-1>',
                       lambda e, k=key: self.app.open_detail(k))
            try:
                child.configure(cursor='hand2')
            except tk.TclError:
                pass
        return {'line': line, 'num': num, 'left': left, 'name': name,
                'badge': bd, 'weight': weight}

    # ---------- 交互 ----------
    def on_clear(self):
        self.app.s.clear()
        self.app.refresh()
