# -*- coding: utf-8 -*-
"""修改一级分类"""
import tkinter as tk

from ..theme import (tb, FONT, PRIMARY, SECONDARY,
                     OUTLINE, LINK, ALL_TABLES, TABLE_LABEL,
                     T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN,
                     label, badge, clear, make_row)
from ..widgets import Dialog, HScroll


class TopEditorDialog(Dialog):
    """修改当前模式的一级分类：一级分类 + 展开行，两态（已选/未选）。"""

    def __init__(self, parent, app):
        self.app, self.kb = app, app.kb
        self.mode_id = app.s.mode_id
        mode = next((m for m in self.kb.mode_list()
                     if m['id'] == self.mode_id), None)
        self.sel = set(self.kb.mode_top.get(self.mode_id, []))
        self.order = list(self.kb.mode_top.get(self.mode_id, []))

        super().__init__(parent, app.theme,
                         '修改一级分类 · %s' % (mode['name'] if mode else ''),
                         size='760x640', scroll=True)
        th = app.theme
        label(self.head, '模式', th).pack(side='left')
        label(self.head, mode['name'] if mode else '', th, bold=True,
              size=11).pack(side='left', padx=(6, 0))
        self.count = label(self.head, '', th)
        self.count.pack(side='right')

        # 搜索
        sf = tk.Frame(self.win, bg=th.bg)
        sf.grid(row=3, column=0, sticky='ew', padx=16, pady=(4, 6))
        label(sf, '搜索', th).pack(side='left')
        self.q = tk.StringVar()
        self.q.trace_add('write', lambda *a: self.render())
        tk.Entry(sf, textvariable=self.q, font=(FONT, 10)).pack(
            side='left', fill='x', expand=True, padx=(6, 8))

        # 底部按钮
        for w in self.win.grid_slaves(row=2):
            w.destroy()
        bar = tk.Frame(self.win, bg=th.bg)
        bar.grid(row=4, column=0, sticky='ew', padx=16, pady=12)
        tb.Button(bar, text='保存', bootstyle=PRIMARY,
                  command=self.save).pack(side='right')
        tb.Button(bar, text='取消', bootstyle=OUTLINE,
                  command=self.close).pack(side='right', padx=(0, 8))
        tb.Button(bar, text='全不选', bootstyle=OUTLINE,
                  command=self.clear_all).pack(side='left')

        self.win.rowconfigure(1, weight=1)
        self.win.rowconfigure(3, weight=0)
        self.render()

    def _tag(self, parent, key, small=False):
        picked = key in self.sel
        b = tb.Button(parent, text=self.kb.assets[key]['name'],
                      bootstyle=PRIMARY if picked else SECONDARY,
                      command=lambda k=key: self.toggle(k), cursor='hand2')
        if small:
            try:
                b.configure(padding=(9, 3))
            except Exception:
                pass
        return b

    def render(self):
        th = self.app.theme
        clear(self.body)
        self.count.configure(text='已选 %d 个' % len(self.sel))

        q = self.q.get().strip()
        items = [self.kb.assets[k] for k in self.kb.by_table.get(T_ITEM, [])]
        if q:
            items = [a for a in items if q in a['name']]
        items.sort(key=lambda a: (a['key'] not in self.sel,
                                  self.kb.order_index.get(a['key'], 0)))

        # 一级分类（可横向滚动）
        label(self.body, '一级分类', th).pack(anchor='w', pady=(0, 2))
        bar = HScroll(self.body, th.bg, height=44)
        bar.pack(fill='x', pady=2)
        for a in items:
            self._tag(bar.body, a['key']).pack(side='left', padx=(0, 6),
                                               pady=2)
        if not items:
            label(bar.body, '（没有匹配的词条）', th).pack(side='left')
        self._finish_bar(bar)

        # 展开行
        rows = [(k, self.kb.related_categories(k)) for k in
                sorted(self.sel, key=lambda x: self.kb.order_index.get(x, 0))
                if k in self.kb.assets]
        if rows:
            tb.Separator(self.body, orient='horizontal').pack(fill='x',
                                                             pady=(10, 6))
            label(self.body, '展开行（选中标签的一级关联，可滚轮左右移）',
                  th).pack(anchor='w', pady=(0, 2))
            for head_key, rels in rows:
                bar = HScroll(self.body, th.bg, height=40)
                bar.pack(fill='x', pady=2)
                r = bar.body
                self._tag(r, head_key).pack(side='left')
                label(r, '›', th, size=11).pack(side='left', padx=8)
                if not rels:
                    label(r, '（无一级关联）', th).pack(side='left')
                else:
                    for x in rels:
                        self._tag(r, x['key'], small=True).pack(
                            side='left', padx=(0, 5))
                self._finish_bar(bar)
        self._sync_scroll()

    @staticmethod
    def _finish_bar(bar):
        bar.update_idletasks()
        bar._sync()
        bar.bind_wheel_to_children()

    def toggle(self, key):
        self.sel ^= {key}
        self.render()

    def clear_all(self):
        self.sel.clear()
        self.render()

    def save(self):
        ordered = [k for k in self.order if k in self.sel]
        ordered += [k for k in self.sel if k not in ordered]
        n_before = len(self.order)
        self.kb.set_top(self.mode_id, ordered)
        self.close()
        self.app.after_save()
        # 保存后展开筛选栏，让用户看到结果
        self.app.force_expand_filter()
        self.app.toast('一级分类已保存 %d 个（%s）'
                       % (len(ordered),
                          '新增 %d 个' % (len(ordered) - n_before)
                          if len(ordered) > n_before
                          else '移除了 %d 个' % (n_before - len(ordered))
                          if len(ordered) < n_before else '无变化'))
