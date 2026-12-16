# -*- coding: utf-8 -*-
"""通用的分页条组件

用法：
    pager = Pager(parent, page_owner, on_page)
    pager.render(keys)        # keys 是完整列表，Pager 自己切页
    shown = pager.slice(keys) # 取当前页的
"""
import tkinter as tk

from ..theme import FONT


class Pager(tk.Frame):
    """底部一条：‹ 上一页  1 2 3 … 7  下一页 ›  共 N 条

    page_owner 需要有 .page_no 属性（页码，从 1 开始）
    """

    PER_PAGE = 15

    #: 固定每页条数（设了就不按高度算），None = 自动
    FIXED = None

    def __init__(self, parent, page_owner, on_change=None, item_h=None):
        self.page_owner = page_owner
        self.theme = page_owner.theme
        self.on_change = on_change
        # 每条占多高（卡片页面比列表行高，可以自己传）
        if item_h:
            self.ITEM_H = item_h
        bg = self.theme.bg
        super().__init__(parent, bg=bg)
        self._keys = []
        self._compact = None
        self.bind('<Configure>', self._on_configure)

    @property
    def page_no(self):
        return getattr(self.page_owner, 'page_no', 1)

    @page_no.setter
    def page_no(self, v):
        self.page_owner.page_no = max(1, int(v))

    #: 每个列表项大概占多高（含间距），用于按容器高度算每页条数
    ITEM_H = 38
    #: 分页条自己占的高度
    BAR_H = 40

    def per_page(self):
        """按列表容器当前可见高度算出这一页能放几条。

        · 设了 FIXED 就固定用那个数。
        · 有滚动容器（canvas）时用 canvas 的可视高度：
          list_box 在滚动容器里会被内容撑大，不能用来算每页条数。
        · 没有滚动容器时用 list_box 自己的高度。
        · 找不到容器（或还没布局好）时退回默认值。
        """
        if self.FIXED:
            return int(self.FIXED)
        owner = self.page_owner
        # 优先：滚动容器的可视高度
        canvas = getattr(owner, 'canvas', None)
        if canvas is not None:
            try:
                h = canvas.winfo_height()
            except Exception:
                h = 0
            if h > 40:
                n = max(3, (h - 40) // self.ITEM_H)
                return max(2, int(n) - 1)

        box = getattr(owner, 'list_box', None)
        if box is None:
            return self.PER_PAGE
        try:
            h = box.winfo_height()
        except Exception:
            return self.PER_PAGE
        if h <= 1:
            try:
                h = box.winfo_reqheight()
            except Exception:
                h = 0
        if h <= 40:
            return self.PER_PAGE
        # 留一点余量，再减 1 条（防止最后一条被裁掉）
        n = max(3, (h - 10) // self.ITEM_H)
        return max(2, int(n) - 1)

    def pages_of(self, total):
        per = self.per_page()
        return max(1, (total + per - 1) // per)

    def slice(self, keys):
        """按当前页切一段出来。"""
        total = len(keys)
        per = self.per_page()
        pages = max(1, (total + per - 1) // per)
        cur = min(max(1, self.page_no), pages)
        if cur != self.page_no:
            self.page_no = cur
        start = (cur - 1) * per
        return keys[start:start + per]

    def go(self, p):
        self.page_no = p
        if self.on_change:
            self.on_change()

    def render(self, keys):
        self._keys = list(keys)
        self._draw()

    def _on_configure(self, e):
        compact = e.width < self.NARROW_W
        if compact != self._compact:
            self._compact = compact
            self.after_idle(self._draw)

    def _draw(self):
        th = self.theme
        for w in self.winfo_children():
            w.destroy()
        total = len(self._keys)
        pages = self.pages_of(total)
        if pages <= 1:
            self.pack_forget()
            return
        self.pack(side='bottom', fill='x', pady=(6, 0))

        cur = min(max(1, self.page_no), pages)
        width = self.winfo_width()
        if width <= 1:
            width = self.master.winfo_width() if self.master is not None else 0
        compact = width < self.NARROW_W
        self._compact = compact

        if compact:
            # 窄栏：只留 上页 / 当前页·总页数 / 下页，保证不把按钮挤出边界。
            prev_on = cur > 1
            tk.Button(self, text='‹', relief='flat', bd=0, bg=th.bg,
                      fg=th.accent if prev_on else '#c3c9d4',
                      font=(FONT, 11), padx=4,
                      cursor='hand2' if prev_on else 'arrow',
                      command=(lambda: self.go(cur - 1)) if prev_on
                      else lambda: None).pack(side='left')
            nxt_on = cur < pages
            tk.Button(self, text='›', relief='flat', bd=0, bg=th.bg,
                      fg=th.accent if nxt_on else '#c3c9d4',
                      font=(FONT, 11), padx=4,
                      cursor='hand2' if nxt_on else 'arrow',
                      command=(lambda: self.go(cur + 1)) if nxt_on
                      else lambda: None).pack(side='right')
            tk.Label(self, text='%d / %d' % (cur, pages), bg=th.bg,
                     fg=th.fg, font=(FONT, 9)).pack(side='left', expand=True)
            return

        # 上一页
        prev_on = cur > 1
        tk.Button(self, text='‹ 上一页', relief='flat', bd=0, bg=th.bg,
                  fg=th.accent if prev_on else '#c3c9d4', font=(FONT, 9),
                  cursor='hand2' if prev_on else 'arrow',
                  command=(lambda: self.go(cur - 1)) if prev_on
                  else lambda: None).pack(side='left')

        # 下一页
        nxt_on = cur < pages
        tk.Button(self, text='下一页 ›', relief='flat', bd=0, bg=th.bg,
                  fg=th.accent if nxt_on else '#c3c9d4', font=(FONT, 9),
                  cursor='hand2' if nxt_on else 'arrow',
                  command=(lambda: self.go(cur + 1)) if nxt_on
                  else lambda: None).pack(side='right')
        # 页码
        mid = tk.Frame(self, bg=th.bg)
        mid.pack(side='left', expand=True)
        lo = max(1, cur - 2)
        hi = min(pages, cur + 2)
        if lo > 1:
            self._num(mid, 1, cur)
            if lo > 2:
                tk.Label(mid, text='…', bg=th.bg, fg=th.muted,
                         font=(FONT, 9)).pack(side='left', padx=2)
        for p in range(lo, hi + 1):
            self._num(mid, p, cur)
        if hi < pages:
            if hi < pages - 1:
                tk.Label(mid, text='…', bg=th.bg, fg=th.muted,
                         font=(FONT, 9)).pack(side='left', padx=2)
            self._num(mid, pages, cur)

    NARROW_W = 340

    def _num(self, parent, p, cur):
        th = self.theme
        on = (p == cur)
        tk.Button(parent, text=str(p), relief='flat', bd=0,
                  bg=th.accent if on else th.bg,
                  fg='#ffffff' if on else th.fg,
                  font=(FONT, 9, 'bold' if on else 'normal'), width=3,
                  cursor='hand2', command=lambda: self.go(p)).pack(
            side='left', padx=1)
