# -*- coding: utf-8 -*-
"""启动时的模式选择（两步，原地刷新）

第一步：列出全部模式
    要进入哪个模式？
    1  日常   31 条素材 · 5 个分类
    2  工作   31 条素材 · 0 个分类
    直接进入上次的「日常」

第二步：点某个模式后，同一个界面刷新
    现在是「日常」模式
    相关模式
    1  工作
    2  学习
    [重新选择]  [进入]

模式多了自动适应：两列 / 滚动 / 搜索。
"""
import tkinter as tk

from ..theme import (tb, FONT, PRIMARY, OUTLINE, LINK,
                     label, clear)
from ..widgets import Dialog

SEARCH_THRESHOLD = 6
TWO_COL_THRESHOLD = 5


class ModeChooser(Dialog):
    """两步式模式选择。

    on_pick(mode_id) 在点「进入」时调用。
    """

    def __init__(self, parent, app, on_pick):
        self.app, self.kb = app, app.kb
        self.on_pick = on_pick
        self.all_modes = self.kb.mode_list()
        self.selected = None        # 第一步选中的模式 id
        self.q = ''

        super().__init__(parent, app.theme, '选择模式', size='820x640')
        th = app.theme

        # 盖满主窗口
        try:
            self.win.transient(parent)
            pw, ph = parent.winfo_width(), parent.winfo_height()
            px, py = parent.winfo_rootx(), parent.winfo_rooty()
            self.win.geometry('%dx%d+%d+%d' % (pw - 40, ph - 40,
                                               px + 20, py + 20))
            self.win.lift()
            self.win.focus_force()
            self.win.attributes('-topmost', True)
            self.win.after(200,
                           lambda: self.win.attributes('-topmost', False))
        except Exception:
            pass

        # 内容区（每次刷新都重建）
        self.outer = tk.Frame(self.body, bg=th.bg)
        self.outer.pack(fill='both', expand=True)

        self.render()

        self.win.bind('<Key>', self._on_key)
        self.win.focus_set()

    # ================= 渲染 =================
    def render(self):
        th = self.theme
        clear(self.outer)

        # 内容区填满窗口（不再用 place 居中，否则会溢出被裁掉）
        center = tk.Frame(self.outer, bg=th.bg)
        center.pack(fill='both', expand=True, padx=40, pady=20)

        if self.selected is None:
            self._render_pick(center)
        else:
            self._render_related(center)

    # ---------- 第一步：选模式 ----------
    def _render_pick(self, center):
        th = self.theme
        label(center, '要进入哪个模式？', th, bold=True,
              size=20).pack(anchor='w', pady=(0, 8))
        label(center, '一级分类跟着模式走，选错模式会看不到对应分类',
              th, size=11).pack(anchor='w', pady=(0, 20))

        # 搜索
        self.search_var = tk.StringVar(value=self.q)
        modes = self._filtered()
        if len(self.all_modes) >= SEARCH_THRESHOLD:
            sbox = tk.Frame(center, bg='#f4f6fa')
            sbox.pack(fill='x', pady=(0, 16))
            tk.Label(sbox, text='🔍', bg='#f4f6fa', fg=th.muted,
                     font=(FONT, 10)).pack(side='left', padx=(10, 6),
                                           pady=6)
            ent = tk.Entry(sbox, textvariable=self.search_var,
                           font=(FONT, 10), relief='flat', bd=0,
                           bg='#f4f6fa', fg=th.fg,
                           insertbackground=th.fg, highlightthickness=0)
            ent.pack(side='left', fill='x', expand=True, pady=6)
            self.search_var.trace_add('write', lambda *a: self._on_search())

        self.cards = {}
        area, canvas = self._scroll_area(center, 720, 420)
        self._render_cards(area, modes, related=False)

        # 底部
        foot = tk.Frame(center, bg=th.bg)
        foot.pack(fill='x', pady=(16, 0))
        last_id = self._last_mode_id()
        if last_id and len(self.all_modes) > 1:
            last = next((m for m in self.all_modes
                         if m['id'] == last_id), None)
            if last:
                tb.Button(foot, text='直接进入上次的「%s」' % last['name'],
                          bootstyle=LINK,
                          command=lambda: self.pick(last_id),
                          cursor='hand2').pack(side='left')
        self.add_buttons([('取消', self.close, OUTLINE)])

    # ---------- 第二步：看相关模式 ----------
    def _render_related(self, center):
        th = self.theme
        cur = self._mode_by_id(self.selected)
        if cur is None:
            self.selected = None
            self.render()
            return

        # 标题：现在是「XX」模式
        title = tk.Frame(center, bg=th.bg)
        title.pack(anchor='w', pady=(0, 6))
        tk.Label(title, text='现在是', bg=th.bg, fg=th.muted,
                 font=(FONT, 20)).pack(side='left')
        tk.Label(title, text=' 「%s」 ' % cur['name'], bg='#eef4ff',
                 fg=th.accent, font=(FONT, 20, 'bold'),
                 padx=10, pady=2).pack(side='left', padx=4)
        tk.Label(title, text='模式', bg=th.bg, fg=th.muted,
                 font=(FONT, 20)).pack(side='left')

        rel = self.kb.related_modes(self.selected)
        if rel:
            label(center, '相关模式', th, bold=True,
                  size=11).pack(anchor='w', pady=(14, 8))
            self.cards = {}
            area, canvas = self._scroll_area(center, 720, 340)
            self._render_cards(area, rel, related=True)
        else:
            label(center, '（这个模式还没有关联其他模式）', th,
                  size=10).pack(anchor='w', pady=(14, 8))
            tk.Frame(center, bg=th.bg, height=340, width=720).pack()

        # 底部：重新选择 / 进入
        foot = tk.Frame(center, bg=th.bg)
        foot.pack(fill='x', pady=(20, 0))
        tb.Button(foot, text='重新选择', bootstyle=OUTLINE,
                  command=self.reselect,
                  cursor='hand2').pack(side='left')
        tb.Button(foot, text='进入', bootstyle=PRIMARY,
                  command=lambda: self.enter(self.selected),
                  cursor='hand2').pack(side='right')

    # ---------- 可滚动区 ----------
    def _scroll_area(self, parent, width, height):
        th = self.theme
        holder = tk.Frame(parent, bg=th.bg, width=width)
        holder.pack(fill='both', expand=True)
        holder.pack_propagate(False)
        holder.configure(height=height)

        canvas = tk.Canvas(holder, bg=th.bg, highlightthickness=0, bd=0,
                           height=height)
        vsb = tb.Scrollbar(holder, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        # 滚动条要 pack 出来，不然看不到也点不了
        canvas.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')

        area = tk.Frame(canvas, bg=th.bg)
        win = canvas.create_window((0, 0), window=area, anchor='nw')

        def sync(_e=None):
            canvas.configure(scrollregion=canvas.bbox('all'))

        area.bind('<Configure>', sync)
        canvas.bind('<Configure>', lambda e: canvas.itemconfigure(
            win, width=e.width))

        def wheel(e):
            canvas.yview_scroll(int(-e.delta / 120), 'units')
            return 'break'

        # 滚轮绑到所有子控件上（不然鼠标在卡片上滚不动）
        def bind_all_wheel(w):
            w.bind('<MouseWheel>', wheel)
            for c in w.winfo_children():
                bind_all_wheel(c)

        canvas.bind('<MouseWheel>', wheel)
        area.bind('<MouseWheel>', wheel)
        # 卡片等子控件上滚轮也能滚（全局滚轮路由）。
        canvas._wheel_canvas = canvas
        area._wheel_canvas = canvas
        return area, canvas

    # ---------- 卡片 ----------
    def _render_cards(self, parent, modes, related=False):
        th = self.theme
        clear(parent)
        if not modes:
            label(parent, '（没有匹配的模式）', th, size=10).pack(pady=30)
            return

        cols = 2 if len(modes) >= TWO_COL_THRESHOLD else 1
        for c in range(cols):
            parent.columnconfigure(c, weight=1, uniform='m')

        for i, m in enumerate(modes):
            r, c = divmod(i, cols)
            self._card(parent, m, i, r, c, related)

    def _card(self, parent, mode, idx, row, col, related):
        th = self.theme
        stats = self._counts(mode['id'])
        two_col = len(self.all_modes) >= TWO_COL_THRESHOLD
        pad = (0, 6) if two_col and col == 0 else (0, 0)

        card = tk.Frame(parent, bg=th.soft, cursor='hand2')
        card.grid(row=row, column=col, sticky='nsew', padx=pad, pady=(0, 12))

        inner = tk.Frame(card, bg=th.soft)
        inner.pack(fill='x', padx=18, pady=16)

        head = tk.Frame(inner, bg=th.soft)
        head.pack(fill='x')
        tk.Label(head, text='%d' % (idx + 1), bg=th.soft, fg=th.muted,
                 font=(FONT, 11), width=2).pack(side='left', padx=(0, 10))
        name_size = 16 if (two_col and not related) else 20
        tk.Label(head, text=mode['name'], bg=th.soft, fg=th.fg,
                 font=(FONT, name_size, 'bold'), anchor='w').pack(
            side='left')

        sub = tk.Frame(inner, bg=th.soft)
        sub.pack(fill='x', pady=(6, 0))
        tk.Label(sub, text='%d 条素材' % stats['total'], bg=th.soft,
                 fg=th.muted, font=(FONT, 10)).pack(side='left',
                                                    padx=(34, 0))
        tk.Label(sub, text='·', bg=th.soft, fg=th.muted,
                 font=(FONT, 10)).pack(side='left', padx=8)
        tk.Label(sub, text='%d 个分类' % stats['top'], bg=th.soft,
                 fg=th.accent if stats['top'] else th.muted,
                 font=(FONT, 10, 'bold' if stats['top'] else 'normal')).pack(
            side='left')

        widgets = []

        def walk(w):
            widgets.append(w)
            for c in w.winfo_children():
                walk(c)
        walk(card)

        for w in widgets:
            w.bind('<Button-1>', lambda e, mid=mode['id']: self.select(mid))
            try:
                w.configure(cursor='hand2')
            except tk.TclError:
                pass

        def enter(_e):
            for w in widgets:
                w.configure(bg='#ffffff')
        def leave(_e):
            for w in widgets:
                w.configure(bg=th.soft)
        for w in widgets:
            w.bind('<Enter>', enter)
            w.bind('<Leave>', leave)

        self.cards[mode['id']] = card

    def _counts(self, mode_id):
        tops = [c for c in self.kb.mode_top.get(mode_id, ())
                if c in self.kb.assets]
        return {'total': len(self.kb.assets), 'top': len(tops)}

    # ================= 交互 =================
    def _filtered(self):
        if not self.q:
            return list(self.all_modes)
        q = self.q.lower()
        return [m for m in self.all_modes if q in m['name'].lower()]

    def _on_search(self):
        self.q = self.search_var.get().strip()
        # 只重画列表，不重画搜索框
        self.render()

    def _mode_by_id(self, mid):
        return next((m for m in self.all_modes if m['id'] == mid), None)

    def _last_mode_id(self):
        try:
            row = self.kb._meta_con().execute(
                "SELECT v FROM kb_meta.kb_meta WHERE k='last_mode'").fetchone()
            if row and row[0]:
                return int(row[0])
        except Exception:
            pass
        return None

    def select(self, mode_id):
        """第一步：选中一个模式 → 原地刷新到第二步。"""
        self.selected = mode_id
        self.render()

    def reselect(self):
        """回到第一步。"""
        self.selected = None
        self.render()

    def enter(self, mode_id):
        """进入主界面。"""
        try:
            self.kb._meta_con().execute(
                "INSERT INTO kb_meta.kb_meta(k, v) VALUES('last_mode', ?)"
                " ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                (str(mode_id),))
            self.kb._meta_con().commit()
        except Exception:
            pass
        self.close()
        self.on_pick(mode_id)

    def pick(self, mode_id):
        """直接进入（底部「直接进入上次的」用）。"""
        self.enter(mode_id)

    def _on_key(self, e):
        if e.keysym == 'Escape':
            if self.selected is not None:
                self.reselect()
            else:
                self.close()
            return 'break'
        if e.keysym == 'Return' and self.selected is not None:
            self.enter(self.selected)
            return 'break'
        if e.char in '123456789':
            i = int(e.char) - 1
            modes = (self._filtered() if self.selected is None
                     else self.kb.related_modes(self.selected))
            if 0 <= i < len(modes):
                if self.selected is None:
                    self.select(modes[i]['id'])
                else:
                    self.select(modes[i]['id'])
                return 'break'
