# -*- coding: utf-8 -*-
"""界面层 · 页面基类

每类素材一个页面，各自布局。共同点：
    · 接收 app（拿主题、数据、回调）
    · build(parent) 建控件
    · refresh(v) 在数据变化时刷新
"""
import tkinter as tk

from ..theme import tb, F9, F11, label


class Page(tk.Frame):
    """页面基类。"""

    #: 侧边栏上显示的标题
    title = '页面'

    def __init__(self, parent, app):
        super().__init__(parent, bg=app.theme.bg)
        self.app = app
        self.kb = app.kb
        self.theme = app.theme
        self._built = False

    def ensure(self):
        """第一次显示时才建控件，避免启动慢。"""
        if not self._built:
            self.build()
            self._built = True

    # ---------- 子类实现 ----------
    def build(self):
        raise NotImplementedError

    def refresh(self, view=None):
        """数据变化时调用。view 是 build_view 的结果（可能为 None）。"""
        pass

    # ---------- 公共工具 ----------
    def _passes(self, key):
        """这条素材是否通过当前的标签筛选和搜索。

        页面列表只显示本类素材时，也要遵守顶部分类栏设的条件。
        """
        q = getattr(self.app.s, 'query', '') or ''
        if q and not self.kb.match_query(key, q):
            return False
        try:
            result_set, _info = self.kb.filter_items(self.app.s.states)
        except Exception:
            return True
        return key in result_set

    def head(self, parent, text, sub='', right=None):
        """页面小标题行：粗体标题 + 灰色说明 + 右侧控件。"""
        th = self.theme
        row = tk.Frame(parent, bg=th.bg)
        row.pack(fill='x', pady=(0, 8))
        label(row, text, th, bold=True, size=F11).pack(side='left')
        if sub:
            label(row, sub, th, size=F9).pack(side='left', padx=(8, 0))
        if right:
            right(row)
        return row

    def scroll_area(self, parent):
        """可竖向滚动的区域，返回 (canvas, frame)。"""
        th = self.theme
        holder = tk.Frame(parent, bg=th.bg)
        holder.pack(fill='both', expand=True)
        canvas = tk.Canvas(holder, bg=th.bg, highlightthickness=0, bd=0)
        vsb = tb.Scrollbar(holder, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')
        frame = tk.Frame(canvas, bg=th.bg)
        win = canvas.create_window((0, 0), window=frame, anchor='nw')
        frame.bind('<Configure>', lambda e: canvas.configure(
            scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda e: canvas.itemconfigure(
            win, width=e.width))
        for w in (canvas, frame):
            w.bind('<MouseWheel>', lambda e: canvas.yview_scroll(
                int(-e.delta / 120), 'units'))
        return canvas, frame

    def empty_state(self, parent, title, hint=''):
        """空状态提示。"""
        th = self.theme
        box = tk.Frame(parent, bg=th.bg)
        box.pack(fill='x', pady=60)
        label(box, title, th, bold=True, size=12).pack()
        if hint:
            label(box, hint, th, size=F9).pack(pady=(8, 0))
        return box
