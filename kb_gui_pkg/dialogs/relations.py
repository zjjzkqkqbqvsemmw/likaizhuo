# -*- coding: utf-8 -*-
"""编辑关联"""
import tkinter as tk

from ..theme import (tb, PRIMARY, SECONDARY,
                     OUTLINE, LINK, ALL_TABLES, TABLE_LABEL,
                     T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN,
                     label, badge, clear, make_row)
from ..widgets import Dialog, HScroll
import kb_view


class RelationDialog(Dialog):
    """编辑关联：分类栏的两态版本（已关联蓝 / 未关联灰）。"""

    def __init__(self, parent, app, key):
        self.app, self.kb, self.key = app, app.kb, key
        self.sel = set(self.kb.rel.get(key, ()))
        a = self.kb.assets.get(key, {})
        super().__init__(parent, app.theme,
                         '编辑关联 · %s' % a.get('name', ''),
                         size='680x600', scroll=True)
        th = app.theme
        label(self.head, '编辑关联：', th).pack(side='left')
        label(self.head, a.get('name', ''), th, bold=True, size=11).pack(
            side='left')
        self.count = label(self.head, '', th)
        self.count.pack(side='right')

        for w in self.win.grid_slaves(row=2):
            w.destroy()
        bar = tk.Frame(self.win, bg=th.bg)
        bar.grid(row=2, column=0, sticky='ew', padx=16, pady=12)
        tb.Button(bar, text='保存', bootstyle=PRIMARY,
                  command=self.save).pack(side='right')
        tb.Button(bar, text='取消', bootstyle=OUTLINE,
                  command=self.close).pack(side='right', padx=(0, 8))
        self.render()

    def _tag(self, parent, name, key, small=False):
        b = tb.Button(parent, text=name,
                      bootstyle=PRIMARY if key in self.sel else SECONDARY,
                      command=lambda: self.toggle(key), cursor='hand2')
        if small:
            try:
                b.configure(padding=(9, 3))
            except Exception:
                pass
        return b

    def render(self):
        th = self.app.theme
        clear(self.body)
        ev = kb_view.build_relation_editor(
            self.kb, self.app.s.mode_id, self.key, self.sel)
        self.count.configure(text='已选 %d 个关联' % len(self.sel))

        label(self.body, '一级分类', th).pack(anchor='w', pady=(6, 2))
        bar = HScroll(self.body, th.bg, height=44)
        bar.pack(fill='x', pady=2)
        for t in ev['top']:
            self._tag(bar.body, t['name'], t['key']).pack(side='left',
                                                         padx=(0, 6), pady=2)
        self._finish_bar(bar)

        label(self.body, '展开行（点开的分类，展示它的一级关联，可滚轮左右移）',
              th).pack(anchor='w', pady=(12, 2))
        if not ev['rows']:
            label(self.body, '（还没选任何分类）', th).pack(anchor='w')
        for row in ev['rows']:
            bar = HScroll(self.body, th.bg, height=40)
            bar.pack(fill='x', pady=2)
            r = bar.body
            self._tag(r, row['head'], row['key']).pack(side='left')
            label(r, '›', th, size=11).pack(side='left', padx=8)
            if not row['related']:
                label(r, '（无一级关联）', th).pack(side='left')
            else:
                for x in row['related']:
                    self._tag(r, x['name'], x['key'], small=True).pack(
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

    def save(self):
        self.kb.set_relations(self.key, self.sel)
        self.close()
        self.app.after_save()
