# -*- coding: utf-8 -*-
"""笔记页：左侧列表 + 右侧阅读区（Markdown 渲染）

没有 Markdown 库时降级为纯文本，并支持 [[笔记名]] 引用可点。
"""
import os
import re
import tkinter as tk

from ..theme import (tb, FONT, F8, F9, F10, F11, OUTLINE,
                     label, clear)
from .base import Page
from ..theme import S8, S16
from .filter_bar import FilterBar
from kb_core import T_NOTE

try:
    import markdown as _md
    HAS_MD = True
except Exception:
    _md = None
    HAS_MD = False


class NotePage(Page):
    title = '笔记'

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.current = None
        self.page_no = 1

    def build(self):
        th = self.theme
        # 可折叠筛选栏
        bar_holder = tk.Frame(self, bg=th.bg)
        bar_holder.pack(fill='x', padx=S16, pady=(S8, 0))
        self.cat_bar = FilterBar(bar_holder, self, full=True)
        self.cat_bar.pack(fill='x')

        self.paned = tk.Frame(self, bg=th.bg)
        self.paned.pack(fill='both', expand=True, padx=16, pady=10)

        # ---------- 左：列表 ----------
        left = tk.Frame(self.paned, bg=th.soft, width=360)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        head = tk.Frame(left, bg=th.soft)
        head.pack(fill='x', padx=12, pady=(12, 6))
        label(head, '笔记', th, bold=True, size=F10,
              bg=th.soft).pack(side='left')
        self.count_lbl = label(head, '', th, size=F9, bg=th.soft)
        self.count_lbl.pack(side='right')

        # 列表（纯分页，不用滚动；不再提供只看无关联筛选）
        self.list_box = tk.Frame(left, bg=th.soft)

        # 分页条：先 pack，保证 list_box 不会把它挤掉
        from .pager import Pager
        self.pager = Pager(left, self, on_change=self.refresh)
        self.pager.pack(side='bottom', fill='x', pady=(6, 0))

        self.list_box.pack(fill='both', expand=True, padx=6)

        tk.Frame(self.paned, bg=th.line, width=1).pack(side='left', fill='y')

        # ---------- 右：阅读区 ----------
        right = tk.Frame(self.paned, bg=th.bg)
        right.pack(side='left', fill='both', expand=True, padx=(12, 0))

        bar = tk.Frame(right, bg=th.bg)
        bar.pack(fill='x', pady=(0, 8))
        self.title_lbl = label(bar, '（未选择）', th, bold=True, size=F11)
        self.title_lbl.pack(side='left')
        tb.Button(bar, text='编辑', bootstyle=OUTLINE,
                  command=self.edit_current,
                  cursor='hand2').pack(side='right')
        tb.Button(bar, text='复制引用', bootstyle=OUTLINE,
                  command=self.copy_ref,
                  cursor='hand2').pack(side='right', padx=(0, 8))

        info = label(right, ('Markdown 渲染' if HAS_MD else '纯文本显示')
                     + ' · 支持 [[笔记名]] 引用',
                     th, size=F9)
        info.pack(anchor='w', pady=(0, 6))

        self.body_holder = tk.Frame(right, bg=th.bg)
        self.body_holder.pack(fill='both', expand=True)
        self.canvas, self.read_box = self.scroll_area(self.body_holder)
        # 渲染图片时保存 PhotoImage 引用，防止被垃圾回收变空白。
        self._images = {}

    # ---------- 列表 ----------
    def refresh(self, view=None):
        if view is not None:
            self.cat_bar.render(view)
        th = self.theme

        keys = [k for k in self.kb.by_table.get(T_NOTE, [])
                if self._passes(k)]
        self.count_lbl.configure(text=str(len(keys)))
        # 重算整页（包括刷新当前条），不能只在切选笔记时重画阅读区。
        previous = self.current
        clear(self.list_box)
        self.pager.render(keys)
        if not keys:
            label(self.list_box, '还没有笔记', th, size=F9,
                  bg=th.soft).pack(anchor='w', padx=6, pady=8)
            self.current = None
            self.show_note(None)
            return

        page = self.pager.slice(keys)
        page_set = set(page)
        self.current = previous if previous in page_set else page[0]
        linked_p = [k for k in page if self.kb.rel.get(k)]
        alone_p = [k for k in page if not self.kb.rel.get(k)]
        if linked_p:
            if alone_p:
                self._group_head('有关联  %d 条' % len(linked_p))
            for k in linked_p:
                self._list_item(k)
        if alone_p:
            self._group_head('无关联  %d 条' % len(alone_p))
            for k in alone_p:
                self._list_item(k)
        self.show_note(self.current)

    def _group_head(self, text):
        th = self.theme
        tk.Label(self.list_box, text=text, bg=th.soft, fg=th.muted,
                 font=(FONT, 9, 'bold'), anchor='w').pack(
            fill='x', padx=6, pady=(8, 2))

    def _list_item(self, k):
        th = self.theme
        a = self.kb.assets[k]
        on = (k == self.current)
        bg = th.accent if on else th.soft
        fg = '#ffffff' if on else th.fg
        row = tk.Frame(self.list_box, bg=bg, cursor='hand2')
        row.pack(fill='x', pady=1)
        ic = tk.Label(row, text='📝', bg=bg,
                      fg='#dbe7ff' if on else th.muted,
                      font=(FONT, F9), cursor='hand2')
        ic.pack(side='left', padx=(8, 6), pady=6)
        nm = tk.Label(row, text=a['name'], bg=bg, fg=fg,
                      font=(FONT, F10), anchor='w', cursor='hand2')
        nm.pack(side='left', fill='x', expand=True)
        for w_ in (row, ic, nm):
            w_.bind('<Button-1>', lambda e, kk=k: self.select(kk))

    def select(self, key):
        self.current = key
        self.refresh_list_only()
        self.show_note(key)

    def refresh_list_only(self):
        """只重画左侧高亮，不动阅读区（避免闪烁）。"""
        th = self.theme
        for row in self.list_box.winfo_children():
            kids = row.winfo_children()
            if len(kids) < 2:
                continue
            nm = kids[1]
            on = nm.cget('text') == self.kb.assets.get(
                self.current, {}).get('name')
            bg = th.accent if on else th.soft
            for w_ in (row,) + tuple(kids):
                w_.configure(bg=bg)
            kids[0].configure(fg='#dbe7ff' if on else th.muted)
            nm.configure(fg='#ffffff' if on else th.fg)

    # ---------- 阅读区 ----------
    def show_note(self, key):
        th = self.theme
        clear(self.read_box)
        if key is None:
            self.title_lbl.configure(text='（未选择）')
            self.empty_state(self.read_box, '点左边选一条笔记')
            return
        a = self.kb.assets.get(key, {})
        self.title_lbl.configure(text=a.get('name', ''))
        content = a.get('content', '') or ''
        atts = self.kb.attachments(key)
        rels = [self.kb.assets[r] for r in self.kb.rel.get(key, ())
                if r in self.kb.assets]

        if not content.strip() and not atts and not rels:
            self.empty_state(self.read_box, '这条笔记还没有内容',
                             '点右上角「编辑」写点东西')
            return

        # 关联放最上面，一眼能看到
        if rels:
            self._render_relations(rels)

        if content.strip():
            self.render_markdown(content)

        if atts:
            self._render_attachments(atts)

    def _render_relations(self, rels):
        """阅读区顶部的关联素材：点一下跳过去。"""
        th = self.theme
        row_bar = tk.Frame(self.read_box, bg=th.bg)
        row_bar.pack(fill='x', pady=(0, 8))
        tk.Label(row_bar, text='关联（%d）' % len(rels), bg=th.bg,
                 fg=th.muted, font=(FONT, F9, 'bold')).pack(side='left')

        for i, r in enumerate(rels):
            name = r.get('name') or ''
            chip = tk.Frame(row_bar, bg='#eef4ff', cursor='hand2')
            chip.pack(side='left', padx=(8, 0))
            tk.Label(chip, text='🔗', bg='#eef4ff', fg='#2563eb',
                     font=(FONT, F9)).pack(side='left', padx=(6, 2))
            tk.Label(chip, text=name, bg='#eef4ff', fg='#2563eb',
                     font=(FONT, F9)).pack(side='left')
            tk.Label(chip, text=r.get('type_label', ''), bg='#eef4ff',
                     fg=th.muted, font=(FONT, F8)).pack(side='left',
                                                       padx=(2, 6))
            for w in (chip,) + tuple(chip.winfo_children()):
                w.bind('<Button-1>',
                       lambda e, k=(r.get('table'), r.get('id')):
                       self.app.open_detail(k))

    def _render_attachments(self, atts):
        """阅读区下方的附件：点一下用系统默认程序打开。"""
        th = self.theme
        tk.Frame(self.read_box, bg=th.line, height=1).pack(
            fill='x', pady=(16, 8))
        tk.Label(self.read_box, text='附件（%d）' % len(atts), bg=th.bg,
                 fg=th.muted, font=(FONT, F9, 'bold'),
                 anchor='w').pack(fill='x', pady=(0, 6))

        for a in atts:
            row = tk.Frame(self.read_box, bg='#fff4e6', cursor='hand2')
            row.pack(fill='x', pady=1)
            icon = '🖼' if self._is_image(a['name']) else '📎'
            tk.Label(row, text=icon, bg='#fff4e6', fg='#b45309',
                     font=(FONT, F10)).pack(side='left', padx=(10, 6),
                                            pady=4)
            tk.Label(row, text=a['name'], bg='#fff4e6', fg='#b45309',
                     font=(FONT, F10), anchor='w').pack(
                side='left', fill='x', expand=True)
            tk.Label(row, text=self._fmt_size(a['size']), bg='#fff4e6',
                     fg='#c2843c', font=(FONT, F9)).pack(
                side='right', padx=(0, 10))
            for w in (row,) + tuple(row.winfo_children()):
                w.bind('<Button-1>',
                       lambda e, full=a['full']: self._open_attachment(full))

    @staticmethod
    def _is_image(name):
        return (name or '').lower().endswith(
            ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'))

    @staticmethod
    def _fmt_size(n):
        n = int(n or 0)
        if n < 1024:
            return '%d B' % n
        if n < 1024 * 1024:
            return '%.1f KB' % (n / 1024)
        return '%.1f MB' % (n / 1024 / 1024)

    def _open_attachment(self, full):
        """用系统默认程序打开附件。"""
        from tkinter import messagebox
        import os
        if not os.path.isfile(full):
            messagebox.showinfo('文件不见了',
                                '附件文件找不到：\n%s' % full,
                                parent=self.app.root)
            return
        try:
            os.startfile(full)
        except Exception as e:
            messagebox.showwarning('打不开这个文件', str(e),
                                   parent=self.app.root)

    def render_markdown(self, text):
        """简易 Markdown 渲染：标题、列表、代码块、引用、双链、图片。

        ![说明](附件路径) 使用本地图片（附件名或绝对路径），不加载网络地址。
        """
        th = self.theme
        self._images = {}
        lines = text.split('\n')
        buf = []
        in_code = False
        code_buf = []
        img_re = re.compile(r'^!\[([^\]]*)\]\(([^)]+)\)\s*$')

        def flush_para():
            if buf:
                para = ' '.join(buf).strip()
                if para:
                    self._para(para)
                buf.clear()

        for line in lines:
            if line.strip().startswith('```'):
                if in_code:
                    self._code('\n'.join(code_buf))
                    code_buf = []
                    in_code = False
                else:
                    flush_para()
                    in_code = True
                continue
            if in_code:
                code_buf.append(line)
                continue

            s = line.rstrip()
            if not s.strip():
                flush_para()
                continue
            m_img = img_re.match(s.strip())
            if m_img:
                flush_para()
                self._image(m_img.group(1), m_img.group(2).strip())
                continue
            if s.startswith('#'):
                flush_para()
                level = len(s) - len(s.lstrip('#'))
                self._heading(s.lstrip('#').strip(), level)
                continue
            if s.startswith(('- ', '* ', '+ ')):
                flush_para()
                self._bullet(s[2:].strip())
                continue
            m = re.match(r'^(\d+)[.)]\s+(.*)$', s.strip())
            if m:
                flush_para()
                self._bullet('%s. %s' % (m.group(1), m.group(2)))
                continue
            if s.startswith('>'):
                flush_para()
                self._quote(s.lstrip('>').strip())
                continue
            buf.append(s.strip())
        if in_code and code_buf:
            self._code('\n'.join(code_buf))
        flush_para()

    def _image(self, alt, target):
        """渲染本地图片：附件名或绝对路径；未知或远程则显示占位文字。"""
        import os
        th = self.theme
        path = (target or '').strip().strip('<>')
        if path.startswith(('http://', 'https://', 'data:')):
            path = ''
        full = ''
        if os.path.isfile(path):
            full = path
        else:
            # 先按附件素材名查找，再尝试其存储路径（支持 attach:1 引用）。
            want = (path or '').split(':', 1)[-1]
            for k in self.kb.by_table.get('attach', []):
                a = self.kb.assets.get(k, {})
                if (a.get('name') == path or a.get('path') == path
                        or str(a.get('id')) == want):
                    p = a.get('path') or ''
                    full = os.path.join(self.kb.attachments_dir(), p)
                    break
        holder = tk.Frame(self.read_box, bg=th.bg)
        holder.pack(fill='x', pady=6)
        if not full or not os.path.isfile(full):
            label(holder, '[图片：%s]（找不到 %s）' % (alt or '未命名', path),
                  th, size=F9, fg=th.muted).pack(anchor='w')
            return
        try:
            from PIL import Image, ImageTk
            im = Image.open(full)
            w, h = im.size
            # 最宽适应阅读区，过大的图片先缩小，避免撑破窗口。
            max_w = 680
            if w > max_w:
                h = max(1, int(h * max_w / w))
                w = max_w
            im = im.resize((w, h))
            photo = ImageTk.PhotoImage(im)
            self._images[(alt, target)] = photo
            lbl = tk.Label(holder, image=photo, bg=th.bg, cursor='hand2')
            lbl.pack(anchor='w')
            lbl.bind('<Button-1>', lambda e, f=full: self._open_attachment(f))
            if alt:
                label(holder, alt, th, size=F9, fg=th.muted).pack(
                    anchor='w', pady=(2, 0))
        except Exception:
            label(holder, '[图片：%s]（无法显示）' % (alt or path),
                  th, size=F9, fg=th.muted).pack(anchor='w')

    def _heading(self, text, level):
        th = self.theme
        size = {1: 16, 2: 14, 3: 12}.get(level, 11)
        w = tk.Label(self.read_box, text=text, bg=th.bg, fg=th.fg,
                     font=(FONT, size, 'bold'), anchor='w', justify='left',
                     wraplength=660)
        w.pack(fill='x', pady=(10 if level == 1 else 8, 4))

    def _para(self, text):
        th = self.theme
        wrap = tk.Frame(self.read_box, bg=th.bg)
        wrap.pack(fill='x', pady=3)
        self._rich_label(wrap, text, size=F10)

    def _bullet(self, text):
        th = self.theme
        row = tk.Frame(self.read_box, bg=th.bg)
        row.pack(fill='x', pady=2, padx=(12, 0))
        tk.Label(row, text='•', bg=th.bg, fg=th.muted,
                 font=(FONT, F10)).pack(side='left', padx=(0, 6))
        self._rich_label(row, text, size=F10)

    def _quote(self, text):
        th = self.theme
        row = tk.Frame(self.read_box, bg='#f6f8fb')
        row.pack(fill='x', pady=4)
        tk.Frame(row, bg=th.accent, width=3).pack(side='left', fill='y')
        label(row, text, th, size=F10, bg='#f6f8fb').pack(
            side='left', padx=10, pady=6, anchor='w')

    def _code(self, text):
        th = self.theme
        box = tk.Frame(self.read_box, bg='#10131a')
        box.pack(fill='x', pady=6)
        tk.Label(box, text=text or ' ', bg='#10131a', fg='#d6e4ff',
                 font=('Consolas', 9), justify='left', anchor='w',
                 padx=10, pady=8).pack(fill='x')

    def _rich_label(self, parent, text, size=F10):
        """带行内格式的文字：[[笔记名]] 引用、**加粗**、*斜体*、`代码`。

        用 Text 控件实现，才能混排不同字体和可点文字。
        注意：不能设 state='disabled'，否则收不到鼠标事件，
        [[引用]] 点不动。改用只读的键盘拦截。
        """
        th = self.theme
        lines = text.split('\n')
        for li, line_text in enumerate(lines):
            if not line_text:
                continue
            holder = tk.Frame(parent, bg=th.bg)
            holder.pack(side='top', fill='x')
            txt = tk.Text(holder, height=1, wrap='word', bd=0,
                          bg=th.bg, fg=th.fg, font=(FONT, size),
                          highlightthickness=0, cursor='arrow',
                          spacing1=0, spacing3=2)
            txt.pack(fill='x', expand=True)
            self._fill_text(txt, line_text, size)
            # 高度自适应行数
            txt.update_idletasks()
            n = max(1, int(txt.count('1.0', 'end', 'displaylines')[0])
                    if txt.count('1.0', 'end', 'displaylines') else 1)
            txt.configure(height=n)
            # 只读：拦截输入和删除，但保留鼠标事件（链接要点）
            self._make_readonly(txt)

    def _make_readonly(self, txt):
        """让 Text 只读但还能点链接。

        不设 state='disabled'（那样收不到鼠标事件），
        而是拦掉所有会改内容的按键。
        """
        blocked = ('<Key>', '<BackSpace>', '<Delete>', '<Return>',
                   '<Control-v>', '<Control-V>', '<Control-x>',
                   '<Control-X>', '<Button-2>', '<Button-3>')
        for seq in blocked:
            txt.bind(seq, lambda e: 'break')

    def _fill_text(self, txt, text, size):
        """把带标记的文字写进 Text，并打上格式标签。"""
        th = self.theme
        txt.tag_configure('bold', font=(FONT, size, 'bold'))
        txt.tag_configure('italic', font=(FONT, size, 'italic'))
        txt.tag_configure('code', font=('Consolas', size - 1),
                          background='#f0f2f6')
        txt.tag_configure('link', foreground=th.accent,
                          underline=True)
        txt.configure(state='normal')

        pattern = re.compile(
            r'(\[\[[^\]]+\]\])'      # 引用
            r'|(\*\*.+?\*\*)'        # 加粗
            r'|(\*[^*]+\*)'          # 斜体
            r'|(`[^`]+`)')           # 行内代码
        pos = 0
        for m in pattern.finditer(text):
            if m.start() > pos:
                txt.insert('end', text[pos:m.start()])
            seg = m.group(0)
            if seg.startswith('[['):
                name = seg[2:-2].strip()
                target = self._find_note(name)
                tag = 'link' if target else 'dim'
                if not target:
                    txt.tag_configure('dim', foreground=th.muted)
                txt.insert('end', name, tag)
                if target:
                    def jump(e=None, k=target):
                        # 单独开窗口看被引用的笔记，不切换当前页
                        self.app.open_note_window(k)
                        return 'break'
                    txt.tag_bind(tag, '<Button-1>', jump)
            elif seg.startswith('**'):
                txt.insert('end', seg[2:-2], 'bold')
            elif seg.startswith('*'):
                txt.insert('end', seg[1:-1], 'italic')
            elif seg.startswith('`'):
                txt.insert('end', seg[1:-1], 'code')
            pos = m.end()
        if pos < len(text):
            txt.insert('end', text[pos:])

    def _find_note(self, name):
        for k in self.kb.by_table.get(T_NOTE, []):
            if self.kb.assets[k]['name'] == name:
                return k
        return None

    # ---------- 操作 ----------
    def edit_current(self):
        if self.current:
            self.app.open_edit(self.current)

    def copy_ref(self):
        if self.current:
            self.app.copy_note_ref(self.current)
