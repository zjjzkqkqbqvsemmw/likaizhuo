# -*- coding: utf-8 -*-
"""分屏页：左侧划线 → 右侧生成卡片 → 一键存进数据库

    ┌─────────────────┬─────────────────┐
    │ 左侧文本区       │ 右侧卡片         │
    │ 选中文字         │ 类型/内容/关联/× │
    │      ↓           │                 │
    │  自动生成卡片    │                 │
    └─────────────────┴─────────────────┘
                [一键保存]

保存后卡片保留，标记「已保存」。
"""
import tkinter as tk

from ..theme import (tb, FONT, F9, F10, F11, LINK, OUTLINE,
                     label, clear, S4, S8, S12, S16)
from .base import Page
from kb_core import T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN

# 类型下拉的显示名 → 表名
TYPE_TABLE = [
    ('词条', T_ITEM),
    ('笔记', T_NOTE),
    ('日程', T_SCHEDULE),
    ('经历', T_EXPERIENCE),
    ('运行', T_RUN),
]


class DraftCard(tk.Frame):
    """一张卡片：类型 + 标签 + 内容 + 删除。"""

    def __init__(self, parent, page, text):
        th = page.theme
        super().__init__(parent, bg='#ffffff', bd=1, relief='solid',
                         highlightthickness=0)
        self.page = page
        self.saved_key = None
        self.ai_name = ''          # AI 判定的名称（双击时预填）
        self.tags = []             # AI 提取的标签

        # 顶行：类型 + 删除
        top = tk.Frame(self, bg='#ffffff')
        top.pack(fill='x', padx=10, pady=(8, 4))

        self.type_var = tk.StringVar(value='词条')
        cb = tb.Combobox(top, textvariable=self.type_var,
                         values=[n for n, _ in TYPE_TABLE],
                         state='readonly', width=8, font=(FONT, F9))
        cb.pack(side='left')

        self.status = tk.Label(top, text='双击进入', bg='#ffffff',
                               fg='#8a93a5', font=(FONT, F9))
        self.status.pack(side='left', padx=(8, 0))

        del_btn = tk.Label(top, text='×', bg='#ffffff', fg='#c92a2a',
                           font=(FONT, 12), cursor='hand2')
        del_btn.pack(side='right')
        del_btn.bind('<Button-1>', lambda e: page.remove_card(self))

        # 标签行（AI 分析后才显示）
        self.tag_bar = tk.Frame(self, bg='#ffffff')
        self.tag_bar.pack(fill='x', padx=10, pady=(0, 4))

        # 内容（可直接编辑，长了内部滚动）
        self.text = tk.Text(self, height=3, bd=0, bg='#f4f6f9',
                            font=(FONT, F10), wrap='word', padx=8, pady=6,
                            undo=True)
        self.text.pack(fill='x', padx=10, pady=(0, 8))
        self.text.insert('1.0', text)
        page._right_menu(self.text)
        # 按内容算高度，最多 6 行，再多内部滚动
        self.text.update_idletasks()
        try:
            n = int(self.text.count('1.0', 'end', 'displaycols')[0])
        except Exception:
            try:
                n = int(self.text.count('1.0', 'end', 'displaylines')[0])
            except Exception:
                n = text.count('\n') + 1
        self.text.configure(height=max(2, min(6, n)))
        # 双击卡片的非文字区域 → 打开完整表单
        for w in (self, top):
            w.bind('<Double-Button-1>', lambda e: page.open_form(self))

    def table(self):
        name = self.type_var.get()
        return next(t for n, t in TYPE_TABLE if n == name)

    def set_type(self, table_name):
        """AI 判定后设置类型。"""
        for n, t in TYPE_TABLE:
            if t == table_name:
                self.type_var.set(n)
                return

    def set_tags(self, tags):
        """显示 AI 提取的标签，可点掉。"""
        self.tags = list(tags or [])
        if not hasattr(self, 'tag_bar'):
            return
        clear(self.tag_bar)
        if not self.tags:
            return
        tk.Label(self.tag_bar, text='标签', bg='#ffffff', fg='#8a93a5',
                 font=(FONT, F9)).pack(side='left', padx=(0, 4))
        for name in self.tags:
            chip = tk.Frame(self.tag_bar, bg='#e8efff')
            chip.pack(side='left', padx=(0, 4))
            tk.Label(chip, text=name, bg='#e8efff', fg='#2563eb',
                     font=(FONT, F9)).pack(side='left', padx=(6, 2), pady=1)
            x = tk.Label(chip, text='×', bg='#e8efff', fg='#8a93a5',
                         font=(FONT, F9), cursor='hand2')
            x.pack(side='left', padx=(0, 5))
            x.bind('<Button-1>',
                   lambda e, n=name: self._drop_tag(n))

    def _drop_tag(self, name):
        if name in self.tags:
            self.tags.remove(name)
        self.set_tags(self.tags)

    def content(self):
        return self.text.get('1.0', 'end-1c').strip()

    def mark_saved(self, key):
        self.saved_key = key
        self.status.configure(text='已保存', fg='#12864a')
        self.configure(highlightbackground='#12864a')
        try:
            self.configure(bd=1, relief='solid')
        except Exception:
            pass

    def mark_dirty(self):
        if self.saved_key:
            self.status.configure(text='已修改', fg='#c92a2a')


class SplitPage(Page):
    title = '分屏'

    def build(self):
        th = self.theme
        self.cards = []

        # 顶部说明
        head = tk.Frame(self, bg=th.bg)
        head.pack(fill='x', padx=S16, pady=(S8, 0))
        label(head, '分屏摘录', th, bold=True, size=F11).pack(side='left')
        label(head, '  在左边选中文字，右边自动生成卡片', th,
              size=F9).pack(side='left')

        # AI 分析按钮（在右侧）
        self.ai_btn = tb.Button(
            head, text='✦ AI 分析', bootstyle=OUTLINE,
            command=self._ai_analyze, cursor='hand2')
        self.ai_btn.pack(side='right')
        self.ai_hint = label(head, '', th, size=F9)
        self.ai_hint.pack(side='right', padx=(0, 8))

        # 主体：左 50% / 右 50%
        body = tk.Frame(self, bg=th.bg)
        body.pack(fill='both', expand=True, padx=S16, pady=(S8, S8))
        body.grid_columnconfigure(0, weight=1, uniform='half')
        body.grid_columnconfigure(1, weight=1, uniform='half')
        body.grid_rowconfigure(0, weight=1)

        # ---- 左：文本区 ----
        left = tk.Frame(body, bg=th.bg)
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 6))

        lh = tk.Frame(left, bg=th.bg)
        lh.pack(fill='x', pady=(0, 4))
        label(lh, '原文', th, bold=True, size=F10).pack(side='left')
        tb.Button(lh, text='清空', bootstyle=LINK,
                  command=self._clear_source,
                  cursor='hand2').pack(side='right')

        self.source = tk.Text(left, wrap='word', font=(FONT, F10),
                              bg='#ffffff', fg=th.fg, relief='flat',
                              padx=12, pady=10, undo=True,
                              highlightthickness=1,
                              highlightbackground=th.line)
        self.source.pack(fill='both', expand=True)
        self.source.insert('1.0', DEMO_TEXT)
        self.source.bind('<ButtonRelease-1>', self._on_select)
        self.source.bind('<Control-Return>', self._on_select)
        self._right_menu(self.source)

        # ---- 右：卡片区 ----
        right = tk.Frame(body, bg=th.bg)
        right.grid(row=0, column=1, sticky='nsew', padx=(6, 0))

        rh = tk.Frame(right, bg=th.bg)
        rh.pack(fill='x', pady=(0, 4))
        label(rh, '卡片', th, bold=True, size=F10).pack(side='left')
        self.count_lbl = label(rh, '', th, size=F9)
        self.count_lbl.pack(side='left', padx=(8, 0))
        label(rh, '  双击卡片进入表单', th, size=F9).pack(side='left')
        tb.Button(rh, text='全部删除', bootstyle=LINK,
                  command=self._clear_cards,
                  cursor='hand2').pack(side='right')

        # 卡片区：能滚动，带滚动条（分页 + 滚动）
        th2 = th
        card_holder = tk.Frame(right, bg=th2.bg)
        card_holder.pack(fill='both', expand=True)
        self.canvas = tk.Canvas(card_holder, bg=th2.bg,
                                highlightthickness=0, bd=0)
        vsb = tb.Scrollbar(card_holder, orient='vertical',
                           command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')
        self.cards_box = tk.Frame(self.canvas, bg=th2.bg)
        self._cards_win = self.canvas.create_window(
            (0, 0), window=self.cards_box, anchor='nw')
        self.cards_box.bind('<Configure>', lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>', lambda e: self.canvas.itemconfigure(
            self._cards_win, width=e.width))

        def _wheel(e):
            self.canvas.yview_scroll(int(-e.delta / 120), 'units')
            return 'break'

        self.canvas.bind('<MouseWheel>', _wheel)
        self.cards_box.bind('<MouseWheel>', _wheel)
        # 鼠标在卡片内任意子控件上，也能滚这个区域（走全局滚轮路由）。
        self.canvas._wheel_canvas = self.canvas
        self.cards_box._wheel_canvas = self.canvas

        # 卡片分页条
        self.card_page = 1
        self.pager_bar = tk.Frame(right, bg=th.bg)
        self.pager_bar.pack(fill='x', pady=(6, 0))

        self._update_count()

    def _right_menu(self, widget):
        """给 Text 加右键菜单：复制 / 剪切 / 粘贴 / 全选。"""
        menu = tk.Menu(widget, tearoff=0)
        menu.add_command(label='复制',
                         command=lambda: widget.event_generate('<<Copy>>'))
        menu.add_command(label='剪切',
                         command=lambda: widget.event_generate('<<Cut>>'))
        menu.add_command(label='粘贴',
                         command=lambda: widget.event_generate('<<Paste>>'))
        menu.add_separator()

        def select_all():
            widget.tag_add('sel', '1.0', 'end-1c')
            widget.mark_set('insert', 'end-1c')

        menu.add_command(label='全选', command=select_all)
        widget.bind('<Button-3>',
                    lambda e: menu.tk_popup(e.x_root, e.y_root))

    # ---------- 选中 → 生成卡片 ----------
    def _on_select(self, _event=None):
        try:
            text = self.source.get('sel.first', 'sel.last')
        except tk.TclError:
            return
        text = text.strip()
        if text:
            self.add_card(text)

    def add_card(self, text):
        card = DraftCard(self.cards_box, self, text)
        # 先不 pack，由 _render_cards_page 统一决定哪张显示
        self.cards.append(card)
        # 跳到最后一页（新卡片在最后）
        per = self._cards_per_page()
        self.card_page = max(1, (len(self.cards) + per - 1) // per)
        self._render_cards_page()
        self._update_count()
        return card

    # ---------- AI 分析 ----------
    def _ai_analyze(self):
        """把原文按句拆开，每句一次调用拿到类型/名称/标签。

        结果只写进卡片（待确认），不自动入库。
        """
        import threading
        import re

        raw = self.source.get('1.0', 'end-1c').strip()
        if not raw:
            self._ai_status('左边没有内容', 'warn')
            return

        sents = [s.strip() for s in re.split(r'[。！？\n]+', raw)
                 if s.strip()]
        sents = [s for s in sents if len(s) >= 4][:20]
        if not sents:
            self._ai_status('没有可分句的内容', 'warn')
            return

        self._ai_status('正在分析 %d 句…' % len(sents), 'busy')
        try:
            self.ai_btn.configure(state='disabled')
        except Exception:
            pass

        def work():
            try:
                from kb_local_ai import Ollama
                from kb_rag_fast import FastRAG
                ai = Ollama()
                if not ai.alive():
                    self._ai_done('本地模型没启动（Ollama）', 'warn')
                    return
                # 复用 FastRAG 的一次调用逻辑，但不写库
                rt = FastRAG(kb=self.app.kb, ai=ai)
                results = []
                for s in sents:
                    r = rt.analyze(s)
                    results.append({'text': s, 'type': r['type'],
                                    'name': r['name'],
                                    'tags': r['tags']})
                self._ai_done(results, 'ok')
            except Exception as e:
                self._ai_done('分析出错：%s' % e, 'warn')

        threading.Thread(target=work, daemon=True).start()

    def _ai_status(self, msg, kind='info'):
        def do():
            try:
                color = {'busy': '#b45309', 'warn': '#c92a2a',
                         'ok': '#12864a'}.get(kind, self.theme.muted)
                self.ai_hint.configure(text=msg, fg=color)
            except Exception:
                pass
        try:
            self.app.root.after(0, do)
        except Exception:
            pass

    def _ai_done(self, results, kind):
        """回到主线程：把结果写进卡片。"""
        def do():
            try:
                self.ai_btn.configure(state='normal')
            except Exception:
                pass
            if kind != 'ok':
                self._ai_status(results, 'warn')
                return
            # 先清空旧卡片
            self._clear_cards()
            n_store = 0
            for r in results:
                card = self.add_card(r['text'])
                if r['type'] == 'chat':
                    card.status.configure(text='闲聊，跳过',
                                          fg='#8a93a5')
                    card.configure(bg='#f7f8fa')
                    continue
                card.set_type(r['type'])
                card.ai_name = r['name']
                card.set_tags(r['tags'])
                card.status.configure(
                    text='AI：%s' % (r['name'] or '待定'), fg='#b45309')
                n_store += 1
            self._ai_status('分析完成，%d 条可入库（双击确认）' % n_store,
                            'ok')
        try:
            self.app.root.after(0, do)
        except Exception:
            pass

    def remove_card(self, card):
        if card in self.cards:
            self.cards.remove(card)
        card.destroy()
        self._render_cards_page()
        self._update_count()

    def _clear_cards(self):
        for c in list(self.cards):
            c.destroy()
        self.cards = []
        self.card_page = 1
        self._render_cards_page()
        self._update_count()

    def _cards_per_page(self):
        """每页张数 = 高度能放下的数量 × 3（超出的靠滚动看）。"""
        try:
            h = self.canvas.winfo_height()
        except Exception:
            h = 0
        if h <= 100:
            base = 3
        else:
            base = max(2, int((h - 20) // 150))
        return base * 3

    def _render_cards_page(self):
        """只显示当前页的卡片。"""
        th = self.theme
        per = self._cards_per_page()
        total = len(self.cards)
        pages = max(1, (total + per - 1) // per)
        self.card_page = min(max(1, self.card_page), pages)
        start = (self.card_page - 1) * per

        # 先全部隐藏
        for c in self.cards:
            c.pack_forget()
        # 再显示当前页的
        for c in self.cards[start:start + per]:
            c.pack(fill='x', pady=4, padx=2)

        # 分页条
        for w in self.pager_bar.winfo_children():
            w.destroy()
        if pages <= 1:
            return

        def go(p):
            self.card_page = p
            self._render_cards_page()

        prev_on = self.card_page > 1
        tk.Button(self.pager_bar, text='‹ 上一页', relief='flat', bd=0,
                  bg=th.bg, fg=th.accent if prev_on else '#c3c9d4',
                  font=(FONT, 9),
                  cursor='hand2' if prev_on else 'arrow',
                  command=(lambda: go(self.card_page - 1)) if prev_on
                  else lambda: None).pack(side='left')

        tk.Label(self.pager_bar, text='%d / %d' % (self.card_page, pages),
                 bg=th.bg, fg=th.muted, font=(FONT, 9)).pack(
            side='left', expand=True)

        nxt_on = self.card_page < pages
        tk.Button(self.pager_bar, text='下一页 ›', relief='flat', bd=0,
                  bg=th.bg, fg=th.accent if nxt_on else '#c3c9d4',
                  font=(FONT, 9),
                  cursor='hand2' if nxt_on else 'arrow',
                  command=(lambda: go(self.card_page + 1)) if nxt_on
                  else lambda: None).pack(side='right')

        self.pager_bar.pack(fill='x', pady=(6, 0))

    def _clear_source(self):
        self.source.delete('1.0', 'end')

    def _update_count(self):
        n = len(self.cards)
        per = self._cards_per_page()
        pages = max(1, (n + per - 1) // per)
        if pages > 1:
            self.count_lbl.configure(
                text='%d 张（第 %d/%d 页）' % (n, self.card_page, pages))
        else:
            self.count_lbl.configure(text='%d 张' % n)

    # ---------- 点卡片 → 打开完整表单 ----------
    def open_form(self, card):
        """用卡片上的文字预填，打开「新建素材」那种完整表单。"""
        from ..dialogs.edit_forms import open_edit_dialog
        text = card.content()
        prefill = {'name': text.split('\n')[0][:40], 'content': text}

        # 卡片的关联一起带过去
        dlg = open_edit_dialog(self.app.root, self.app, None, None,
                               new_table=card.table(), prefill=prefill,
                               on_saved=lambda k, t: card.mark_saved(k))


DEMO_TEXT = """把手里的资料贴到这里，选中一句就会生成一张卡片。

比如：摇一摇，有轻微晃动说明熟了。

再比如：闻底部，有香味但不能太冲。

可以连续选多段，每段都会变成一张独立的卡片。
选好类型后，双击卡片进入完整表单，填完保存就存进数据库。
"""
