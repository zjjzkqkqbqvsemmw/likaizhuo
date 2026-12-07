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

    # ---------- 避免重复重建 ----------
    def _list_sig(self, keys):
        """列表内容的「签名」：名字 + 顺序 + 选中态。

        和上次一样就说明列表没变，可以跳过销毁重建。
        """
        return tuple((k, self.kb.assets.get(k, {}).get('name', ''))
                     for k in keys)

    def _sig_changed(self, which, sig):
        """记录并比对签名。返回 True 表示内容变了，需要重建。"""
        attr = '_sig_' + which
        if getattr(self, attr, None) == sig:
            return False
        setattr(self, attr, sig)
        return True

    # ---------- 公共工具 ----------
    def _filtered_set(self):
        """当前标签状态下的结果集合（按状态缓存，避免每查一条都重算）。"""
        states = getattr(self.app.s, 'states', None) or {}
        # 缓存键里带上数据规模：数据一变（增删素材/关联），键就不同，缓存自然失效
        kw = (len(self.kb.assets), len(getattr(self.kb, '_rel_rows', ())),
              len(getattr(self.kb, 'rel', {})))
        key = (tuple(sorted(states.items())), kw)
        cache = getattr(self.app, '_filter_cache', None)
        if cache is None:
            cache = {}
            self.app._filter_cache = cache
        if key in cache:
            return cache[key]
        try:
            result_set, _info = self.kb.filter_items(states)
        except Exception:
            result_set = set(self.kb.assets)
        # 只留最近几个，别无限涨
        if len(cache) > 8:
            cache.clear()
        cache[key] = result_set
        return result_set

    def _passes(self, key):
        """这条素材是否通过当前的标签筛选和搜索。

        页面列表只显示本类素材时，也要遵守顶部分类栏设的条件。
        """
        q = getattr(self.app.s, 'query', '') or ''
        if q and not self.kb.match_query(key, q):
            return False
        return key in self._filtered_set()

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
