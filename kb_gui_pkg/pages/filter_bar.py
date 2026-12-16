# -*- coding: utf-8 -*-
"""可折叠的筛选栏

折叠时只占一行：▸ 筛选    （有条件下时显示「筛选（食物 ∩）」）
展开时显示三个区块：一级分类 / 展开行 / 动态标签

用法：
    bar = FilterBar(parent, page)
    bar.pack(fill='x')
    bar.render(view)
"""
import tkinter as tk

from ..theme import (tb, FONT, F9, F10, F11, OUTLINE, LINK,
                     S4, S8, S12, label, clear, make_row)
from ..widgets import HScroll, Chip


class _ChipGroup:
    """一组按 key 复用的 Chip：同一条标签只改状态/角标，不销毁重建。"""

    def __init__(self, parent, bg):
        self.bg = bg
        self.frame = tk.Frame(parent, bg=bg)
        self.frame.pack(side='left')
        self.chips = {}

    def sync(self, items, on_click, size='md', gap=S8, pady=0):
        wanted = {it['key']: it for it in items}
        for k in list(self.chips):
            if k not in wanted:
                try:
                    self.chips.pop(k).destroy()
                except Exception:
                    pass
        for it in items:
            k = it['key']
            c = self.chips.get(k)
            if c is None:
                c = Chip(self.frame, it['name'], it['state'],
                         lambda kk=k: on_click(kk), self.bg,
                         size=it.get('size', size),
                         badge=it.get('badge', ''),
                         tip=it.get('tip') or Chip.state_tip(it['name'],
                                                             it['state']))
                self.chips[k] = c
            else:
                c.set_state(it['state'], it.get('badge'))
        # 只重排、不重建：全部先脱离，再按最新顺序放回去。
        for c in self.chips.values():
            c.pack_forget()
        for it in items:
            c = self.chips[it['key']]
            c.pack(side='left', padx=(0, gap), pady=pady)


class FilterBar(tk.Frame):
    """筛选栏：可折叠，三区块（一级分类 / 展开行 / 动态标签）。

    full=True  词条页用，展开时显示全部三块
    full=False 其他页用，展开时只显示一级分类 + 动态标签
    """

    def __init__(self, parent, page, full=False):
        super().__init__(parent, bg=page.theme.bg)
        self.page = page
        self.app = page.app
        self.theme = page.theme
        self.full = full
        self.expanded = False        # 默认折叠
        self._has_cond = False
        th = self.theme
        self._top_bar = None
        self._top_group = None
        self._top_edit = None
        self._exp_rows = {}
        self._exp_empty = None
        self.exp_bars = []
        self._dyn_bar = None
        self._dyn_group = None
        self._dyn_lbl = None
        self._dyn_more = None
        self.dyn_bar = None

        # ---------- 折叠头 ----------
        self.head = tk.Frame(self, bg=th.bg, cursor='hand2')
        self.head.pack(fill='x')

        self.toggle_btn = tk.Label(
            self.head, text='▸  筛选', bg=th.bg, fg=th.fg,
            font=(FONT, F10, 'bold'), cursor='hand2', anchor='w')
        self.toggle_btn.pack(side='left')

        self.summary = tk.Label(self.head, text='', bg=th.bg, fg=th.muted,
                                font=(FONT, F9), cursor='hand2')
        self.summary.pack(side='left', padx=(10, 0))

        self.clear_btn = tb.Button(self.head, text='清空', bootstyle=OUTLINE,
                                   width=5, command=self.on_clear,
                                   cursor='hand2')
        # 只在有条件下才 pack

        for w in (self.head, self.toggle_btn, self.summary):
            w.bind('<Button-1>', lambda e: self.toggle())

        # ---------- 展开区 ----------
        self.body = tk.Frame(self, bg=th.bg)

        # 一级分类
        self.top_wrap = tk.Frame(self.body, bg=th.bg)
        self.top_wrap.pack(fill='x', pady=(S8, S4))

        # 展开行（仅 full=True）
        self.sec_exp = tk.Frame(self.body, bg=th.bg)
        self.exp_wrap = tk.Frame(self.sec_exp, bg=th.bg)
        if full:
            self.sec_exp.pack(fill='x', pady=(S4, S4))
            self.exp_wrap.pack(fill='x', pady=(S4, 0))

        # 分隔线
        self.sep = tk.Frame(self.body, bg=th.line, height=1)
        self.sep.pack(fill='x', pady=(S4, S4))

        # 动态标签
        self.sec_dyn = tk.Frame(self.body, bg=th.bg)
        self.sec_dyn.pack(fill='x')
        self.dyn_wrap = tk.Frame(self.sec_dyn, bg=th.bg)
        self.dyn_wrap.pack(fill='x', pady=(S4, 0))

    # ---------- 折叠 ----------
    def toggle(self):
        self.set_expanded(not self.expanded)

    def set_expanded(self, on):
        self.expanded = bool(on)
        if self.expanded:
            self.toggle_btn.configure(text='▾  筛选')
            self.body.pack(fill='x', pady=(S8, S8))
            self._render_all()
        else:
            self.toggle_btn.configure(text='▸  筛选')
            self.body.pack_forget()

    # ---------- 渲染 ----------
    def render(self, view=None):
        """数据变了。折叠时只更新摘要；展开时按需重画。"""
        if view is None:
            try:
                view = self.app.s.view()
            except Exception:
                return
        self._view = view
        cond = view.get('condition', {})
        self._has_cond = bool(cond.get('can_clear'))
        text = (cond.get('text') or '').strip()

        # 有筛选条件时自动展开，让人看到条件
        if self._has_cond and not self.expanded:
            self.set_expanded(True)

        # 摘要
        if self._has_cond:
            self.summary.configure(text=text or '（有筛选）', fg=th_color(self))
            self.clear_btn.pack(side='right', padx=(S8, 0))
        else:
            self.summary.configure(text='点标签筛选', fg=self.theme.muted)
            self.clear_btn.pack_forget()

        if self.expanded:
            self._render_all()
    def _apply_states(self, v):
        """内容没变时：只把每个标签的颜色/提示更新到当前状态。"""
        bar = v.get('bar') or {}
        # 把三层（一级 / 展开行 / 动态）的状态收集成 {名字: 状态}
        states = {}
        for t in (bar.get('top') or []):
            states[t.get('name')] = t.get('state', 0)
        for r in (bar.get('expand_rows') or []):
            h = r.get('head') or {}
            states[h.get('name')] = h.get('state', 0)
            for x in (r.get('related') or []):
                states[x.get('name')] = x.get('state', 0)
        for d in ((bar.get('dynamic') or {}).get('tags') or []):
            states[d.get('name')] = d.get('state', 0)

        for wrap in (getattr(self, 'top_wrap', None),
                     getattr(self, 'row_wrap', None),
                     getattr(self, 'dyn_wrap', None)):
            if wrap is None:
                continue
            self._walk_states(wrap, states)

    def _walk_states(self, w, states):
        for c in w.winfo_children():
            if hasattr(c, 'set_state') and hasattr(c, 'name'):
                try:
                    st = states.get(c.name)
                    if st is not None:
                        c.set_state(st)
                except Exception:
                    pass
            self._walk_states(c, states)

    def _render_all(self):
        v = getattr(self, '_view', None)
        if v is None:
            return
        self._render_top(v)
        if self.full:
            self._render_expand(v)
        self._render_dyn(v)

    def _render_top(self, v):
        th = self.theme
        if self._top_bar is None:
            # 一级分类：标签多了横向滚动；整条只建一次。
            bar = HScroll(self.top_wrap, th.bg, height=40)
            bar.pack(fill='x', pady=2)
            self._top_bar = bar
            self._top_group = _ChipGroup(bar.body, th.bg)
            self._top_edit = tb.Button(
                bar.body, text='+ 编辑', bootstyle=LINK,
                command=self.app.open_top_editor, cursor='hand2')
            self._top_edit.pack(side='left', padx=(S4, 0))
        items = [{'key': t['key'], 'name': t['name'], 'state': t['state'],
                  'badge': t.get('badge', '')}
                 for t in v['bar']['top']]
        self._top_group.sync(items, self.on_click, gap=S8, pady=2)
        self._top_bar.finish()

    def _render_expand(self, v):
        th = self.theme
        rows = v['bar']['expand_rows']
        active = {r['head']['key'] for r in rows}
        # 不再 rebuild 整栏：只销毁已经取消选中的行，其余行保留复用。
        for k in list(self._exp_rows):
            if k not in active:
                try:
                    self._exp_rows.pop(k)['bar'].destroy()
                except Exception:
                    pass
        if not rows:
            if self._exp_empty is None:
                self._exp_empty = label(self.exp_wrap, '（没有选中任何标签）',
                                        th, size=F9)
            self._exp_empty.pack(anchor='w', pady=2)
            self.exp_bars = []
            return
        if self._exp_empty is not None:
            self._exp_empty.pack_forget()
        self.exp_bars = []
        for row in rows:
            h = row['head']
            hk = h['key']
            ent = self._exp_rows.get(hk)
            if ent is None:
                bar = HScroll(self.exp_wrap, th.bg, height=40)
                hg = _ChipGroup(bar.body, th.bg)
                sep = label(bar.body, '›', th, size=F11)
                sep.pack(side='left', padx=10)
                rg = _ChipGroup(bar.body, th.bg)
                ent = {'bar': bar, 'head_group': hg, 'rel_group': rg,
                       'sep': sep}
                self._exp_rows[hk] = ent
            ent['head_group'].sync(
                [{'key': hk, 'name': h['name'], 'state': h['state'],
                  'badge': h.get('badge', '')}],
                self.on_click_row_head, gap=0)
            related = [{'key': r['key'], 'name': r['name'],
                        'state': r['state'], 'badge': r.get('badge', ''),
                        'size': 'sm'}
                       for r in row['related']]
            ent['rel_group'].sync(related, self.on_click, size='sm', gap=6)
            bar = ent['bar']
            bar.pack_forget()
            bar.pack(fill='x', pady=2)
            bar.finish()
            self.exp_bars.append(bar)

    def _render_dyn(self, v):
        th = self.theme
        d = v['bar']['dynamic']
        if d.get('hidden'):
            if self._dyn_bar is not None:
                self._dyn_bar.pack_forget()
            self.dyn_bar = None
            return
        if self._dyn_bar is None:
            bar = HScroll(self.dyn_wrap, th.bg, height=40)
            self._dyn_lbl = label(bar.body, '', th, size=F9)
            self._dyn_lbl.pack(side='left', padx=(0, S8))
            self._dyn_group = _ChipGroup(bar.body, th.bg)
            self._dyn_more = tb.Button(
                bar.body, text='', bootstyle=LINK,
                command=self.app.on_more, cursor='hand2')
            self._dyn_bar = bar
        bar = self._dyn_bar
        if not bar.winfo_manager():
            bar.pack(fill='x')
        self._dyn_lbl.configure(text='动态标签 %d' % d['total'])
        items = [{'key': x['key'], 'name': x['name'], 'state': x['state'],
                  'badge': x.get('badge', ''), 'size': 'sm'}
                 for x in d['items']]
        self._dyn_group.sync(items, self.on_click, size='sm', gap=6, pady=2)
        if d['more']:
            self._dyn_more.configure(text='+ 更多(%d)' % d['more'])
            if not self._dyn_more.winfo_manager():
                self._dyn_more.pack(side='left', padx=(S4, 0))
        else:
            self._dyn_more.pack_forget()
        bar.finish()
        self.dyn_bar = bar

    # ---------- 交互 ----------
    def on_click(self, key):
        self.app.s.click_tag(key)
        self.app.schedule_refresh(70)

    def on_click_row_head(self, key):
        self.app.s.click_row_head(key)
        self.app.schedule_refresh(70)

    def on_clear(self):
        self.app.on_clear()


def th_color(bar):
    return bar.theme.accent
