# -*- coding: utf-8 -*-
"""经历页：时间视图（日/月/季/年） + 卡片列表

日历折叠，默认直接看列表；展开后可按日、月、季、年筛选。
"""
import datetime
import re
import tkinter as tk

from ..theme import (tb, FONT, F9, F10, F11, LINK, label,
                     S4, S8, S12, S16, S24)
from .base import Page
from .filter_bar import FilterBar
from .time_view import TimeView
from kb_core import T_EXPERIENCE, T_NOTE
from ..dnd import HAS_DND, DND_TEXT, DND_COPY


def parse_exp_date(text):
    """解析经历的时间文本 → date 或 None。"""
    t = (text or '').strip()
    if not t:
        return None
    for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y.%m.%d', '%Y-%m', '%Y/%m', '%Y'):
        try:
            return datetime.datetime.strptime(t, fmt).date()
        except ValueError:
            continue
    return None


class ExperiencePage(Page):
    title = '经历'

    def build(self):
        th = self.theme
        # 可折叠筛选栏
        bar_holder = tk.Frame(self, bg=th.bg)
        bar_holder.pack(fill='x', padx=S16, pady=(S8, 0))
        self.cat_bar = FilterBar(bar_holder, self, full=False)
        self.cat_bar.pack(fill='x')

        wrap = tk.Frame(self, bg=th.bg)
        wrap.pack(fill='both', expand=True, padx=S16, pady=(S8, S8))

        # 时间视图（日历 + 列表）
        self.tv = TimeView(wrap, self, self._records,
                           self._render_card,
                           empty_text='这个时间段没有经历',
                           id_key=lambda k: k)
        self.tv.pack(fill='both', expand=True)

    # ---------- 数据 ----------
    def _records(self):
        """返回 [(date, key), ...]。

        有日期的返回 (日期, key)；没日期的返回 (None, key)，
        会排在列表最后（不筛选时显示，一筛选就隐藏）。
        """
        out = []
        for k in self.kb.by_table.get(T_EXPERIENCE, []):
            if not self._passes(k):
                continue
            a = self.kb.assets[k]
            d = parse_exp_date(a.get('time', ''))
            out.append((d, k))
        return out

    def refresh(self, view=None):
        if view is not None:
            self.cat_bar.render(view)
        self.tv.render()

    # ---------- 卡片 ----------
    def _render_card(self, parent, date, key):
        th = self.theme
        a = self.kb.assets.get(key)
        if not a:
            return

        card = tk.Frame(parent, bg=th.soft)
        card.pack(fill='x', pady=4)

        inner = tk.Frame(card, bg=th.soft)
        inner.pack(fill='x', padx=14, pady=10)

        # 第一行：时间 + 标题 + 操作
        head = tk.Frame(inner, bg=th.soft)
        head.pack(fill='x')
        if date is None:
            tk.Label(head, text='未填时间', bg=th.soft, fg=th.muted,
                     font=(FONT, F9)).pack(side='left', padx=(0, 10))
        else:
            # 按原始时间字符串的长度决定显示粒度：
            # 2026 = 到年，2026-03 = 到月，2026-03-15 = 到日
            raw = (a.get('time') or '').strip()
            if len(raw) == 4:
                shown = raw
            elif len(raw) == 7:
                shown = raw
            else:
                shown = date.strftime('%Y-%m-%d')
            tk.Label(head, text=shown, bg=th.soft,
                     fg=th.accent, font=(FONT, F9, 'bold')).pack(
                side='left', padx=(0, 10))
        tk.Label(head, text=a['name'], bg=th.soft, fg=th.fg,
                 font=(FONT, F11, 'bold')).pack(side='left')
        if a.get('place'):
            label(head, '· ' + a['place'], th, size=F9, bg=th.soft).pack(
                side='left', padx=(8, 0))

        tb.Button(head, text='复制', bootstyle=LINK,
                  command=lambda k=key: self.app.copy_experience(k),
                  cursor='hand2').pack(side='right')
        tb.Button(head, text='编辑', bootstyle=LINK,
                  command=lambda k=key: self.app.open_edit(k),
                  cursor='hand2').pack(side='right', padx=(0, 6))

        # 正文（太长先截断，给个「展开」）
        content = (a.get('content') or '').strip()
        if content:
            body = tk.Frame(inner, bg=th.soft)
            body.pack(fill='x', pady=(6, 0))
            LIMIT = 260
            if len(content) > LIMIT:
                shown = content[:LIMIT].rstrip() + '…'
                holder = tk.Frame(body, bg=th.soft)
                holder.pack(fill='x')
                self._markdown(holder, shown)
                more = tk.Label(body, text='展开全文 ▾', bg=th.soft,
                                fg=th.accent, font=(FONT, F9),
                                cursor='hand2', anchor='w')
                more.pack(fill='x', pady=(2, 0))

                def expand(e=None, h=holder, m=more, txt=content, b=body):
                    h.destroy()
                    m.destroy()
                    self._markdown(b, txt)
                    b.update_idletasks()

                more.bind('<Button-1>', expand)
            else:
                self._markdown(body, content)

        # 关联
        rels = [self.kb.assets[r] for r in self.kb.rel.get(key, ())
                if r in self.kb.assets]
        if rels:
            row = tk.Frame(inner, bg=th.soft)
            row.pack(fill='x', pady=(6, 0))
            label(row, '关联', th, size=F9, bg=th.soft).pack(side='left',
                                                            padx=(0, 8))
            for r in rels[:8]:
                chip = tk.Label(row, text=r['name'], bg='#ffffff',
                                fg=th.accent, font=(FONT, F9), padx=8,
                                pady=1, cursor='hand2')
                chip.pack(side='left', padx=(0, 5))
                chip.bind('<Button-1>',
                          lambda e, kk=r['key']: self.app.open_edit(kk))

        # 双击卡片 → 详情（编辑按钮仍走 open_edit）
        for w_ in (card, inner):
            w_.bind('<Double-Button-1>',
                    lambda e, kk=key: self.app.open_edit(kk))

        # 拖到别的软件
        if HAS_DND:
            for w_ in (card, inner, head):
                try:
                    w_.drag_source_register(1, DND_TEXT)
                    w_.dnd_bind('<<DragInitCmd>>',
                                lambda e, k=key: self._payload(k))
                except Exception:
                    pass

    def _payload(self, key):
        a = self.kb.assets.get(key, {})
        text = a.get('name') or ''
        if a.get('time'):
            text = '%s  %s' % (a['time'], text)
        if a.get('content'):
            text += '\n\n' + a['content']
        return (DND_COPY, DND_TEXT, text)

    # ---------- 轻量 Markdown ----------
    def _markdown(self, parent, text):
        th = self.theme
        bg = th.soft
        for line in text.split('\n'):
            s = line.rstrip()
            if not s.strip():
                tk.Frame(parent, bg=bg, height=5).pack(fill='x')
                continue
            if s.startswith('#'):
                tk.Label(parent, text=s.lstrip('#').strip(), bg=bg,
                         fg=th.fg, font=(FONT, F11, 'bold'),
                         anchor='w', justify='left',
                         wraplength=760).pack(fill='x', pady=(4, 2))
                continue
            if s.startswith(('- ', '* ', '+ ')):
                row = tk.Frame(parent, bg=bg)
                row.pack(fill='x', padx=(8, 0), pady=1)
                tk.Label(row, text='•', bg=bg, fg=th.muted,
                         font=(FONT, F10)).pack(side='left', padx=(0, 6))
                self._inline(row, s[2:], bg)
                continue
            m = re.match(r'^(\d+)[.)]\s+(.*)$', s.strip())
            if m:
                row = tk.Frame(parent, bg=bg)
                row.pack(fill='x', padx=(8, 0), pady=1)
                tk.Label(row, text=m.group(1) + '.', bg=bg, fg=th.muted,
                         font=(FONT, F10)).pack(side='left', padx=(0, 6))
                self._inline(row, m.group(2), bg)
                continue
            row = tk.Frame(parent, bg=bg)
            row.pack(fill='x', pady=1)
            self._inline(row, s, bg)

    def _inline(self, parent, text, bg):
        th = self.theme
        pattern = re.compile(
            r'(\[\[[^\]]+\]\])'      # [[引用]]
            r'|(\*\*.+?\*\*)'        # **加粗**
            r'|(\*[^*]+\*)'          # *斜体*
            r'|(`[^`]+`)')           # `代码`
        pos = 0
        for m in pattern.finditer(text):
            if m.start() > pos:
                tk.Label(parent, text=text[pos:m.start()], bg=bg, fg=th.fg,
                         font=(FONT, F10), anchor='w',
                         justify='left').pack(side='left')
            seg = m.group(0)
            if seg.startswith('[['):
                name = seg[2:-2].strip()
                target = self._find_note(name)
                lb = tk.Label(
                    parent, text=name, bg=bg,
                    fg=th.accent if target else th.muted,
                    font=(FONT, F10), cursor='hand2' if target else 'arrow')
                lb.pack(side='left')
                if target:
                    lb.bind('<Button-1>',
                            lambda e, k=target: self.app.open_note_window(k))
            elif seg.startswith('**'):
                tk.Label(parent, text=seg[2:-2], bg=bg, fg=th.fg,
                         font=(FONT, F10, 'bold')).pack(side='left')
            elif seg.startswith('*'):
                tk.Label(parent, text=seg[1:-1], bg=bg, fg=th.fg,
                         font=(FONT, F10, 'italic')).pack(side='left')
            elif seg.startswith('`'):
                tk.Label(parent, text=seg[1:-1], bg='#e8ebf0', fg=th.fg,
                         font=('Consolas', 9), padx=4).pack(side='left')
            pos = m.end()
        if pos < len(text):
            tk.Label(parent, text=text[pos:], bg=bg, fg=th.fg,
                     font=(FONT, F10), anchor='w',
                     justify='left').pack(side='left')

    def _find_note(self, name):
        """按名字找一条笔记，找不到返回 None。"""
        for k in self.kb.by_table.get(T_NOTE, []):
            if self.kb.assets.get(k, {}).get('name') == name:
                return k
        return None
