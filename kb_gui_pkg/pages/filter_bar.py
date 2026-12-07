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
            # 内容没变就只更新标签状态，不重建控件（省掉大量 destroy/create）
            sig = self._signature(view)
            if sig == getattr(self, '_last_sig', None):
                self._apply_states(view)
            else:
                self._last_sig = sig
                self._render_all()

    def _signature(self, v):
        """影响分类栏结构的东西：标签集合 + 展开行 + 动态标签 + 选中项。"""
        bar = v.get('bar') or {}
        parts = []
        top = bar.get('top') or []
        parts.append(tuple(t.get('name') for t in top))
        rows = bar.get('expand_rows') or []
        parts.append(tuple((r.get('head', {}).get('name'),
                            tuple(x.get('name') for x in (r.get('related') or [])))
                           for r in rows))
        dyn = bar.get('dynamic') or {}
        parts.append(tuple(d.get('name') for d in (dyn.get('tags') or [])))
        parts.append(dyn.get('more') or 0)
        sel = v.get('selected') or set()
        parts.append(tuple(sorted(sel)))
        return tuple(parts)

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
        clear(self.top_wrap)
        # 一级分类：标签多了横向滚动
        bar = HScroll(self.top_wrap, th.bg, height=40)
        bar.pack(fill='x', pady=2)
        for t in v['bar']['top']:
            tip = Chip.state_tip(t['name'], t['state'])
            Chip(bar.body, t['name'], t['state'],
                 lambda k=t['key']: self.on_click(k), th.bg,
                 badge=t['badge'], tip=tip).pack(side='left',
                                                padx=(0, S8), pady=2)
        tb.Button(bar.body, text='+ 编辑', bootstyle=LINK,
                  command=self.app.open_top_editor,
                  cursor='hand2').pack(side='left', padx=(S4, 0))
        bar.finish()

    def _render_expand(self, v):
        th = self.theme
        clear(self.exp_wrap)
        self.exp_bars = []
        rows = v['bar']['expand_rows']
        if not rows:
            label(self.exp_wrap, '（没有选中任何标签）', th,
                  size=F9).pack(anchor='w', pady=2)
            return
        for row in rows:
            bar = HScroll(self.exp_wrap, th.bg, height=40)
            bar.pack(fill='x', pady=2)
            h = row['head']
            Chip(bar.body, h['name'], h['state'],
                 lambda k=h['key']: self.on_click_row_head(k), th.bg,
                 badge=h['badge']).pack(side='left')
            label(bar.body, '›', th, size=F11).pack(side='left', padx=10)
            for r in row['related']:
                Chip(bar.body, r['name'], r['state'],
                     lambda k=r['key']: self.on_click(k), th.bg,
                     size='sm', badge=r['badge']).pack(side='left',
                                                       padx=(0, 6))
            bar.finish()
            self.exp_bars.append(bar)

    def _render_dyn(self, v):
        th = self.theme
        clear(self.dyn_wrap)
        d = v['bar']['dynamic']
        if d.get('hidden'):
            return
        bar = HScroll(self.dyn_wrap, th.bg, height=40)
        bar.pack(fill='x')
        label(bar.body, '动态标签 %d' % d['total'], th,
              size=F9).pack(side='left', padx=(0, S8))
        for x in d['items']:
            tip = Chip.state_tip(x['name'], x['state'])
            Chip(bar.body, x['name'], x['state'],
                 lambda k=x['key']: self.on_click(k), th.bg,
                 size='sm', tip=tip).pack(side='left', padx=(0, 6), pady=2)
        if d['more']:
            tb.Button(bar.body, text='+ 更多(%d)' % d['more'],
                      bootstyle=LINK, command=self.app.on_more,
                      cursor='hand2').pack(side='left', padx=(S4, 0))
        bar.finish()
        self.dyn_bar = bar

    # ---------- 交互 ----------
    def on_click(self, key):
        self.app.s.click_tag(key)
        self.app.refresh()

    def on_click_row_head(self, key):
        self.app.s.click_row_head(key)
        self.app.refresh()

    def on_clear(self):
        self.app.on_clear()


def th_color(bar):
    return bar.theme.accent
