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

        # 「只看无关联」开关
        self.alone_only = tk.BooleanVar(value=False)
        self.alone_btn = tk.Checkbutton(
            hdr, text='只看无关联', variable=self.alone_only,
            command=self._on_alone_toggle, bg=th.soft, fg=th.muted,
            font=(FONT, F9), activebackground=th.soft,
            selectcolor='#ffffff', bd=0, cursor='hand2')
        self.alone_btn.pack(side='left', padx=(0, S12))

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
        tk.Label(self.pager, text='共 %d 条' % total, bg=th.bg,
                 fg=th.muted, font=(FONT, 9)).pack(side='right',
                                                   padx=(0, 12))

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
        from kb_view import build_view
        view = build_view(self.kb, self.app.s.mode_id,
                          self.app.s.states, self.app.s.page_no,
                          self.app.s.dyn_shown, self.app.s.dyn_folded,
                          tables=[T_ITEM], query=self.app.s.query,
                          per_page=self._per_page())
        self.cat_bar.render(view)
        self._render_hdr(view)
        self._render_rows(view)
        self._render_pager(view)

    def _on_alone_toggle(self):
        self.refresh()

    def _render_hdr(self, v):
        """表头显示结果条数。"""
        R = v['result']
        n = R['total']
        all_keys = R.get('all_keys') or []
        n_alone = len([k for k in all_keys if not self.kb.rel.get(k)])
        if self.alone_only.get():
            self.hdr_lbl.configure(text='只看无关联  ·  全库 %d 条' % n_alone)
        else:
            self.hdr_lbl.configure(text='结果  %d 条' % n)

    def _render_rows(self, v):
        th = self.theme
        clear(self.rows_frame)
        R = v['result']
        if not R['rows']:
            self.empty_state(self.rows_frame, '没有符合条件的素材',
                             '换个标签，或点「清空」看全部')
            return

        # 用完整结果统计「无关联」有多少
        all_keys = R.get('all_keys') or [r['key'] for r in R['rows']]
        alone_keys = [k for k in all_keys if not self.kb.rel.get(k)]

        # 「只看无关联」开关：在全库里筛，不受分页限制
        if getattr(self, 'alone_only', None) and self.alone_only.get():
            weight_of = {r['key']: r.get('weight', 0) for r in R['rows']}
            rows = []
            for k in all_keys:
                if self.kb.rel.get(k):
                    continue
                a = self.kb.assets.get(k)
                if not a:
                    continue
                rows.append({'key': k, 'name': a['name'],
                             'type_label': a['type_label'],
                             'weight': weight_of.get(k, 0)})
            if not rows:
                self.empty_state(self.rows_frame, '没有无关联的素材',
                                 '所有素材都分配了关联')
                self._update_scroll()
                return
            self._group_head('无关联  %d 条' % len(rows))
            for i, r in enumerate(rows):
                self._row(i + 1, i % 2 == 0, r)
            self._update_scroll()
            return

        # 普通模式：本页按「有关联 / 无关联」分组
        linked, alone = [], []
        for r in R['rows']:
            (linked if self.kb.rel.get(r['key']) else alone).append(r)

        idx = 0
        if linked:
            if alone:
                self._group_head('有关联  %d 条' % len(linked))
            for r in linked:
                idx += 1
                self._row(idx, idx % 2 == 0, r)

        if alone:
            self._group_head('无关联  %d 条' % len(alone))
            for r in alone:
                idx += 1
                self._row(idx, idx % 2 == 0, r)

        self._update_scroll()

    def _update_scroll(self):
        """不滚动了，留个空方法兼容旧调用。"""
        pass

    def _group_head(self, text):
        th = self.theme
        row = tk.Frame(self.rows_frame, bg=th.bg)
        row.pack(fill='x', pady=(8, 2))
        tk.Label(row, text=text, bg=th.bg, fg=th.muted,
                 font=(FONT, F9, 'bold'), anchor='w').pack(
            side='left', padx=S12)

    def _row(self, idx, zebra, r):
        th = self.theme
        bg = th.odd if zebra else th.bg
        line = tk.Frame(self.rows_frame, bg=bg, height=36)
        line.pack(fill='x')
        line.pack_propagate(False)
        tk.Label(line, text=str(idx), bg=bg, fg='#b6becc', font=(FONT, F9),
                 width=4, anchor='e').pack(side='left', padx=(14, 12))
        left = tk.Frame(line, bg=bg)
        left.pack(side='left', fill='x', expand=True)
        tk.Label(left, text=r['name'], bg=bg, fg=th.fg, font=(FONT, F10),
                 anchor='w').pack(side='left')
        badge(left, r['type_label'], r['key'][0], th).pack(side='left',
                                                           padx=(10, 0))
        w = r['weight']
        tk.Label(line, text=('%+d' % w) if w else '0', bg=bg,
                 fg=th.muted if w >= 0 else th.danger,
                 font=(FONT, F10), width=6, anchor='e').pack(
            side='right', padx=(0, 14))

        # 双击行 → 详情窗口；单击不做事（本来也没有行内展开）
        key = r['key']
        for child in (line, left) + tuple(left.winfo_children()) + tuple(
                line.winfo_children()):
            child.bind('<Double-Button-1>',
                       lambda e, k=key: self.app.open_detail(k))
            try:
                child.configure(cursor='hand2')
            except tk.TclError:
                pass

    # ---------- 交互 ----------
    def on_clear(self):
        self.app.s.clear()
        self.app.refresh()
