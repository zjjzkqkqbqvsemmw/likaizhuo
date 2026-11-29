# -*- coding: utf-8 -*-
"""词条选择器：三个区块，结构和分类栏完全一致

    区块1 一级分类   当前模式下预设的标签
    区块2 展开行     已选标签的一级关联，每个已选标签一行
    区块3 动态标签   从当前结果自动发现的词条

区别只在规则：这里点一下是「选中/取消」（两态），分类栏是四态筛选。
"""
import tkinter as tk

from ..theme import (tb, FONT, F9, F10, F11, PRIMARY, OUTLINE,
                     label, clear)
from ..widgets import Dialog
from kb_core import T_ITEM


class LinkPicker(Dialog):
    """选择要关联的词条。三个区块，横排胶囊。

    on_done(keys) 在点确定时调用，参数是 (table, id) 列表。
    """

    def __init__(self, parent, app, selected, on_done):
        self.app, self.kb = app, app.kb
        self.on_done = on_done
        self.chosen = set(selected)

        # 三个区块的数据从当前视图拿
        try:
            self.view = app.s.view()
        except Exception:
            self.view = None

        super().__init__(parent, app.theme, '选择要关联的词条',
                         size='760x620')
        th = app.theme

        # ---------- 顶部计数 ----------
        top = tk.Frame(self.body, bg=th.bg)
        top.pack(fill='x', pady=(0, 8))
        self.count_lbl = label(top, '', th, bold=True, size=F10)
        self.count_lbl.pack(side='left')
        label(top, '点一下选中，再点取消', th, size=F9).pack(
            side='left', padx=(10, 0))

        # ---------- 滚动区放三个区块 ----------
        holder = tk.Frame(self.body, bg=th.bg)
        holder.pack(fill='both', expand=True)

        self.canvas = tk.Canvas(holder, bg=th.bg, highlightthickness=0, bd=0)
        vsb = tb.Scrollbar(holder, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')

        self.area = tk.Frame(self.canvas, bg=th.bg)
        win = self.canvas.create_window((0, 0), window=self.area, anchor='nw')
        self.area.bind('<Configure>', lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>', lambda e: self.canvas.itemconfigure(
            win, width=e.width))
        for w in (self.canvas, self.area):
            w.bind('<MouseWheel>', lambda e: self.canvas.yview_scroll(
                int(-e.delta / 120), 'units'))

        self.add_buttons([
            ('确定', self.confirm, PRIMARY),
            ('取消', self.close, OUTLINE),
        ])
        self.render()

    # ---------------- 渲染 ----------------
    def render(self):
        th = self.theme
        clear(self.area)
        self.count_lbl.configure(text='已选 %d 个' % len(self.chosen))

        self._block_top()
        self._block_expand()
        self._block_dynamic()

        self.area.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))

    def _section_head(self, title, sub, right=None):
        th = self.theme
        row = tk.Frame(self.area, bg=th.bg)
        row.pack(fill='x', pady=(0, 4))
        label(row, title, th, bold=True, size=F10).pack(side='left')
        if sub:
            label(row, sub, th, size=F9).pack(side='left', padx=(8, 0))
        if right:
            right(row)
        return row

    def _divider(self):
        tk.Frame(self.area, bg=self.theme.line, height=1).pack(
            fill='x', pady=8)

    def _chip_grid(self, parent, keys, size='md'):
        """把一组词条排成横排胶囊，自动换行。"""
        th = self.theme
        if not keys:
            label(parent, '（没有）', th, size=F9).pack(anchor='w', pady=2)
            return
        row = tk.Frame(parent, bg=th.bg)
        row.pack(fill='x')
        # 用对话框宽度算，画布此刻可能还没布局
        try:
            width = self.win.winfo_width()
        except Exception:
            width = 0
        if width < 200:
            width = 760
        width -= 60          # 留给滚动条和内边距

        used = 0
        for k in keys:
            a = self.kb.assets.get(k)
            if not a:
                continue
            on = k in self.chosen
            chip = self._make_chip(row, a['name'], on, k, size)
            cw, _ch = chip._csize
            need = cw + 6
            if used + need > width and used > 0:
                row = tk.Frame(parent, bg=th.bg)
                row.pack(fill='x', pady=(4, 0))
                used = 0
            chip.pack(side='left', padx=(0, 6), pady=1)
            used += need

    def _make_chip(self, parent, text, on, key, size='md'):
        """两态胶囊：选中蓝底白字，未选白底灰边。"""
        import tkinter.font as tkfont
        th = self.theme
        pad_x = 12 if size == 'md' else 9
        pad_y = 6 if size == 'md' else 4
        fs = 10 if size == 'md' else 9

        f = tkfont.Font(root=parent, family=FONT, size=fs,
                        weight='bold' if on else 'normal')
        w = f.measure(text) + pad_x * 2
        h = f.metrics('linespace') + pad_y * 2

        c = tk.Canvas(parent, width=w, height=h, bg=th.bg,
                      highlightthickness=0, bd=0, cursor='hand2')
        c._csize = (w, h)
        c._fs = fs
        c._text = text
        c._key = key

        def draw(hover=False):
            c.delete('all')
            if on:
                fill, fg, line = '#2563eb', '#ffffff', '#2563eb'
            elif hover:
                fill, fg, line = '#eaf0fb', '#1a1f2b', '#c7d5ee'
            else:
                fill, fg, line = '#ffffff', '#3a4150', '#dbe1ea'
            r = h / 2
            pts = [r, 0.5, w - r, 0.5, w - 0.5, 0.5, w - 0.5, r,
                   w - 0.5, h - r, w - 0.5, h - 0.5, w - r, h - 0.5,
                   r, h - 0.5, 0.5, h - 0.5, 0.5, h - r, 0.5, r, 0.5, 0.5]
            c.create_polygon(pts, smooth=True, fill=fill, outline=line,
                             width=1)
            c.create_text(w / 2, h / 2, text=text,
                          font=(FONT, fs, 'bold' if on else 'normal'),
                          fill=fg)

        draw()
        c.bind('<Button-1>', lambda e: self.toggle(key))
        c.bind('<Enter>', lambda e: draw(True))
        c.bind('<Leave>', lambda e: draw(False))
        return c

    # ---------------- 三个区块 ----------------
    def _top_items(self):
        """区块1：当前模式的一级分类。"""
        if not self.view:
            return [k for k in self.kb.by_table.get(T_ITEM, [])][:24]
        return [t['key'] for t in self.view['bar']['top']]

    def _expand_rows(self):
        """区块2：已选中的词条各自的关联。"""
        if not self.chosen:
            return []
        out = []
        for k in sorted(self.chosen,
                        key=lambda x: self.kb.assets.get(x, {}).get('name', '')):
            a = self.kb.assets.get(k)
            if not a:
                continue
            rel = [r for r in self.kb.rel.get(k, ())
                   if r in self.kb.assets and r[0] == T_ITEM]
            rel.sort(key=lambda x: self.kb.assets[x]['name'])
            out.append({'head': a, 'related': rel})
        return out

    def _dynamic_items(self):
        """区块3：从当前结果自动发现，排除已显示的。"""
        if not self.view:
            return []
        shown = set(self._top_items())
        items = self.view['bar']['dynamic'].get('items', [])
        return [x['key'] for x in items if x['key'] not in shown]

    def _block_top(self):
        th = self.theme
        self._section_head('一级分类', '当前模式下预设的标签')
        box = tk.Frame(self.area, bg=th.bg)
        box.pack(fill='x', pady=(0, 4))
        self._chip_grid(box, self._top_items())

    def _block_expand(self):
        th = self.theme
        rows = self._expand_rows()
        if not rows:
            return
        self._divider()
        self._section_head('展开行', '已选标签的一级关联')
        for r in rows:
            line = tk.Frame(self.area, bg=th.bg)
            line.pack(fill='x', pady=2)
            # 头部：已选中的标签（蓝底）
            self._make_chip(line, r['head']['name'], True,
                            r['head']['key']).pack(side='left')
            label(line, '›', th, size=F11).pack(side='left', padx=8)
            # 关联词条
            sub = tk.Frame(line, bg=th.bg)
            sub.pack(side='left', fill='x', expand=True)
            if not r['related']:
                label(sub, '（无关联）', th, size=F9).pack(side='left')
            for k in r['related']:
                self._make_chip(sub, self.kb.assets[k]['name'],
                                k in self.chosen, k, size='sm').pack(
                    side='left', padx=(0, 6))

    def _block_dynamic(self):
        th = self.theme
        keys = self._dynamic_items()
        if not keys:
            return
        self._divider()
        self._section_head('动态标签', '从当前结果自动发现的词条 · %d 个'
                           % len(keys))
        box = tk.Frame(self.area, bg=th.bg)
        box.pack(fill='x', pady=(0, 4))
        self._chip_grid(box, keys)

    # ---------------- 交互 ----------------
    def toggle(self, key):
        if key in self.chosen:
            self.chosen.discard(key)
        else:
            self.chosen.add(key)
        self.render()

    def confirm(self):
        keys = list(self.chosen)
        self.close()
        self.on_done(keys)
