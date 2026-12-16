# -*- coding: utf-8 -*-
"""五种素材的专属编辑表单

每类只显示自己需要的字段，都带「关联」行：
    词条   名称 / 说明 / 关联
    笔记   名称 / 关联 / 正文（Markdown）
    日程   名称 / 日期时刻 / 地点 / 提醒 / 备注 / 关联
    经历   名称 / 时间 / 地点 / 关联 / 正文
    运行   名称 / 关联 / 代码
"""
import os
import re
import tkinter as tk
from datetime import datetime, timedelta

from ..theme import (tb, FONT, F9, F10, PRIMARY, OUTLINE, DANGER,
                     LINK, T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN,
                     T_ATTACH,
                     TABLE_LABEL, TYPE_ICON, TYPE_SOFT, TYPE_TEXT,
                     label, clear)
from ..widgets import Dialog
from ..code_editor import CodeEditor, HAS_PYGMENTS
from .link_picker import LinkPicker
from .date_picker import DateField, TimeField
from .repeat_field import RepeatField
from kb_core import _parse_dt


class BaseEdit(Dialog):
    """编辑表单基类：名称 + 关联 + 保存。

    子类实现：
        extra_fields(parent, row)   在名称和关联之间插自己的字段，返回下一个行号
        content_field(parent, row)  正文/代码区
        build_title()               窗口标题
        read_extra() -> dict        读取自己字段的值
        write_extra(asset)          把值写进 asset（编辑已有素材时）
    """

    table = T_ITEM
    wide = False        # 是否需要更宽的窗口（代码编辑器）

    def __init__(self, parent, app, key, asset):
        self.app, self.kb, self.key = app, app.kb, key
        self.is_new = key is None
        self.asset = asset or {}
        size = '700x760' if self.wide else '640x680'
        super().__init__(parent, app.theme, self.build_title(), size=size)
        th = app.theme

        btns = [('保存', self.save, PRIMARY),
                ('取消', self.close, OUTLINE)]
        if not self.is_new:
            btns.insert(0, ('删除', self.do_delete, DANGER))
        self.add_buttons(btns)

        b = self.body
        b.columnconfigure(1, weight=1)

        row = 0
        # ---- 名称 ----
        label(b, '名称', th).grid(row=row, column=0, sticky='w', pady=4)
        self.name_var = tk.StringVar(value=self.asset.get('name', ''))
        self.name_entry = tk.Entry(b, textvariable=self.name_var,
                                   font=(FONT, F10))
        self.name_entry.grid(row=row, column=1, sticky='we', pady=4)
        row += 1

        # ---- 子类字段 ----
        row = self.extra_fields(b, row)

        # ---- 关联 ----
        label(b, '关联', th).grid(row=row, column=0, sticky='nw', pady=6)
        self.links_box = tk.Frame(b, bg=th.bg)
        self.links_box.grid(row=row, column=1, sticky='we', pady=6)
        self.linked = set(self._load_links())
        self._render_links()
        row += 1

        # ---- 附件（只有笔记需要） ----
        if self.table == T_NOTE:
            label(b, '附件', th).grid(row=row, column=0, sticky='nw', pady=6)
            self.attach_box = tk.Frame(b, bg=th.bg)
            self.attach_box.grid(row=row, column=1, sticky='we', pady=6)
            self._render_attachments()
            row += 1

        # ---- 引用（六类都能引用，往正文里插 [[名称]]） ----
        label(b, '引用', th).grid(row=row, column=0, sticky='nw', pady=6)
        ref_row = tk.Frame(b, bg=th.bg)
        ref_row.grid(row=row, column=1, sticky='we', pady=6)
        tb.Button(ref_row, text='+ 引用', bootstyle=LINK,
                  command=self._pick_reference,
                  cursor='hand2').pack(side='left')
        label(ref_row, '插入到光标处', th, size=F9).pack(
            side='left', padx=(8, 0))
        row += 1

        # ---- 正文 ----
        b.rowconfigure(row, weight=1)
        self.content_row = row
        self._build_content(b, row)

        self.name_entry.focus_set()

        # 所有输入框挂右键菜单（复制/粘贴/全选）
        from ..widgets import bind_edit_menu_recursive
        bind_edit_menu_recursive(self.win)

    def do_delete(self):
        """删除这条素材（连同关联）。"""
        if self.is_new or not self.key:
            return
        from tkinter import messagebox
        a = self.asset or {}
        name = a.get('name', '')
        if not messagebox.askyesno(
                '删除素材',
                '删除「%s」？\n\n这条素材和它的所有关联都会被删掉，不能恢复。' % name,
                parent=self.win):
            return
        self.kb.delete_item(self.key)
        self.close()
        self.app.refresh()

    # ---------- 关联 ----------
    def _load_links(self):
        if not self.key:
            return []
        return [k for k in self.kb.rel.get(self.key, ())]
    def _render_links(self):
        """关联区：按钮在前，词条标签一行排开，多了横向滚动。"""
        th = self.theme
        clear(self.links_box)

        # 外层：按钮 + 可横向滚动的标签条
        outer = tk.Frame(self.links_box, bg=th.bg)
        outer.pack(fill='x')

        # 添加按钮放最前面（固定不动）
        tb.Button(outer, text='+ 添加关联', bootstyle=LINK,
                  command=self._pick_links,
                  cursor='hand2').pack(side='left', padx=(0, 8))

        # 只显示词条
        item_links = [k for k in self.linked
                      if k and k[0] == T_ITEM and k in self.kb.assets]
        if not item_links:
            label(outer, '（还没有关联词条）', th, size=F9).pack(side='left')
            return

        # 横向滚动容器
        holder = tk.Frame(outer, bg=th.bg)
        holder.pack(side='left', fill='x', expand=True)

        canvas = tk.Canvas(holder, bg=th.bg, highlightthickness=0, bd=0,
                           height=32)
        hsb = tb.Scrollbar(holder, orient='horizontal',
                           command=canvas.xview)
        canvas.configure(xscrollcommand=self._auto_hide_sb(hsb, canvas))
        canvas.pack(fill='x')

        inner = tk.Frame(canvas, bg=th.bg)
        win = canvas.create_window((0, 0), window=inner, anchor='nw')

        def sync(_e=None):
            canvas.configure(scrollregion=canvas.bbox('all'))

        inner.bind('<Configure>', sync)

        for k in sorted(item_links,
                        key=lambda x: self.kb.assets.get(x, {}).get('name',
                                                                    '')):
            a = self.kb.assets.get(k)
            chip = tk.Frame(inner, bg='#eef4ff')
            chip.pack(side='left', padx=(0, 6), pady=2)
            tk.Label(chip, text=a['name'], bg='#eef4ff', fg=th.accent,
                     font=(FONT, F9)).pack(side='left', padx=(8, 2), pady=2)
            x = tk.Label(chip, text='×', bg='#eef4ff', fg=th.muted,
                         font=(FONT, F9), cursor='hand2')
            x.pack(side='left', padx=(0, 6))
            x.bind('<Button-1>', lambda e, kk=k: self._unlink(kk))

        # 滚轮：竖着滚变成横着滚
        def wheel(e):
            canvas.xview_scroll(int(-e.delta / 120), 'units')
            return 'break'

        def bind_tag_wheel(w):
            w.bind('<MouseWheel>', wheel)
            w.bind('<Shift-MouseWheel>', wheel)
            for c in w.winfo_children():
                bind_tag_wheel(c)

        for w in (canvas, inner):
            bind_tag_wheel(w)

        # 拖拽也能滚
        def start_drag(e):
            canvas.scan_mark(e.x, e.y)

        def on_drag(e):
            canvas.scan_dragto(e.x, e.y, gain=1)

        canvas.bind('<ButtonPress-1>', start_drag)
        canvas.bind('<B1-Motion>', on_drag)

    def _pick_reference(self):
        """先选类型（六类），再选条目，选中后把 [[名称]] 插到光标处。"""
        try:
            self.win.grab_release()
        except Exception:
            pass

        from .reference_picker import open_reference_picker

        def done(keys):
            names = []
            for k in keys:
                a = self.kb.assets.get(k)
                if a and a.get('name'):
                    names.append(a['name'])
            if names:
                self._insert_references(names)
            try:
                self.win.grab_set()
            except Exception:
                pass

        open_reference_picker(self.app.root, self.app, done)

    def _insert_references(self, names):
        """把 [[名称]] 插入到正文光标处。"""
        text = ' '.join('[[%s]]' % n for n in names)
        widget = getattr(self, 'text', None)
        if widget is not None:
            try:
                widget.insert('insert', text)
                return
            except Exception:
                pass
            try:
                widget.insert('end', text)
                return
            except Exception:
                pass
        # 代码编辑器
        code = getattr(self, 'code', None)
        if code is not None:
            try:
                code.text.insert('insert', '\n' + text)
            except Exception:
                pass

    def _pick_links(self):
        LinkPicker(self.win, self.app, self.linked, self._set_links)

    # ---------- 附件 ----------
    def _render_attachments(self):
        """附件区：+ 添加按钮在最前，后面列出已有附件（横向滚动）。"""
        th = self.theme
        if not hasattr(self, 'attach_box'):
            return
        clear(self.attach_box)

        outer = tk.Frame(self.attach_box, bg=th.bg)
        outer.pack(fill='x')

        tb.Button(outer, text='+ 添加附件', bootstyle=LINK,
                  command=self._pick_attachment,
                  cursor='hand2').pack(side='left', padx=(0, 8))

        # 新建的笔记还没存库：显示已勾选的附件（还没写入挂载）
        if self.is_new:
            atts = []
            for k in getattr(self, '_pending_att_keys', set()):
                a = self.kb.assets.get(k)
                if a:
                    full = self.kb.attachments_dir()
                    p = a.get('path') or ''
                    atts.append({
                        'key': k, 'id': k[1], 'name': a.get('name', ''),
                        'size': a.get('size') or 0,
                        'full': os.path.join(full, p) if p else '',
                    })
        else:
            atts = self.kb.attachments(self.key)

        # 时间/名称字段或链接变更后，已显示的挂载也必须跟着更新。
        self._att_view_key = (
            tuple(sorted(set(self.linked))),
            [(a['key'], a['name'], a.get('size', 0), a.get('full', ''))
             for a in atts],
        )
        if not atts:
            label(outer, '（还没有附件）', th, size=F9).pack(side='left')
            return

        holder = tk.Frame(outer, bg=th.bg)
        holder.pack(side='left', fill='x', expand=True)
        canvas = tk.Canvas(holder, bg=th.bg, highlightthickness=0, bd=0,
                           height=32)
        hsb = tb.Scrollbar(holder, orient='horizontal',
                           command=canvas.xview)
        canvas.configure(xscrollcommand=self._auto_hide_sb(hsb, canvas))
        canvas.pack(fill='x')
        inner = tk.Frame(canvas, bg=th.bg)
        canvas.create_window((0, 0), window=inner, anchor='nw')

        def sync(_e=None):
            canvas.configure(scrollregion=canvas.bbox('all'))
        inner.bind('<Configure>', sync)

        for a in atts:
            chip = tk.Frame(inner, bg='#fff4e6')
            chip.pack(side='left', padx=(0, 6), pady=2)
            icon = '🖼' if self._is_image(a['name']) else '📎'
            tk.Label(chip, text='%s %s' % (icon, a['name']),
                     bg='#fff4e6', fg='#b45309',
                     font=(FONT, F9)).pack(side='left', padx=(8, 2),
                                           pady=2)
            x = tk.Label(chip, text='×', bg='#fff4e6', fg=th.muted,
                         font=(FONT, F9), cursor='hand2')
            x.pack(side='left', padx=(0, 6))
            x.bind('<Button-1>', lambda e, aa=a: self._remove_attachment(aa))

        def wheel(e):
            canvas.xview_scroll(int(-e.delta / 120), 'units')
            return 'break'

        def attach_wheel(w):
            w.bind('<MouseWheel>', wheel)
            w.bind('<Shift-MouseWheel>', wheel)
            for c in w.winfo_children():
                attach_wheel(c)

        for w in (canvas, inner):
            w.bind('<MouseWheel>', wheel)
        attach_wheel(inner)

        holder._hsb = hsb

    @staticmethod
    def _auto_hide_sb(sb, canvas):
        """内容不够宽时自动隐藏滚动条。"""
        def cb(first, last):
            sb.set(first, last)
            need = not (float(first) <= 0.0 and float(last) >= 1.0)
            if need:
                sb.pack(side='bottom', fill='x')
            else:
                sb.pack_forget()
        return cb

    @staticmethod
    def _is_image(name):
        return (name or '').lower().endswith(
            ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'))

    def _pick_attachment(self):
        """打开「选附件」页面：能加新文件（同时进附件库），也能勾选已有的。"""
        # 当前已挂载的附件（新笔记用暂存选择，已有笔记读挂载字段）
        if self.is_new:
            cur = set(getattr(self, '_pending_att_keys', set()))
        else:
            cur = {a['key'] for a in self.kb.attachments(self.key)}

        from .attach_picker import AttachPicker

        # 编辑表单是模态的（grab_set），先释放，否则子窗口打不开
        try:
            self.win.grab_release()
        except Exception:
            pass

        def done(keys):
            keys = set(keys)
            if self.is_new:
                # 还没存库：先记着，保存时再建立关联
                self._pending_att_keys = keys
                self._render_attachments()
            else:
                # 已存在：只更新笔记「挂载」，普通关联不动
                self.kb.mount_attachments(self.key, keys)
                self.kb.reload()
                self.app._filter_cache = {}
                self._render_attachments()
                if self.app.current_page == 'attach':
                    self.app.refresh()
            # 恢复模态
            try:
                self.win.grab_set()
            except Exception:
                pass

        def closed():
            try:
                self.win.grab_set()
            except Exception:
                pass

        AttachPicker(self.app.root, self.app, cur, done, on_close=closed)

    def _remove_attachment(self, att):
        """从当前笔记移除挂载；不删除附件库中的记录和文件。"""
        name = att.get('name') if isinstance(att, dict) else str(att)
        if self.is_new:
            keys = set(getattr(self, '_pending_att_keys', set()))
            keys = {k for k in keys
                    if self.kb.assets.get(k, {}).get('name') != name}
            self._pending_att_keys = keys
            self._render_attachments()
            return
        keep = {a['key'] for a in self.kb.attachments(self.key)
                if a.get('name') != name}
        # 仅移除当前笔记中的挂载项，其他关联和未改内容不动。
        current = self.kb.assets.get(self.key, {})
        names = [n for n in self.kb._mount_names(current) if n != name]
        self.kb.update_item(self.key, 挂载=','.join(names))
        self.kb.reload()
        self.app._filter_cache = {}
        self._render_attachments()
        self.app.refresh()

    def _flush_pending_attachments(self, key):
        """保存笔记的挂载列；普通关联不改。"""
        if self.table == T_NOTE:
            pending = getattr(self, '_pending_att_keys', set())
            if pending:
                self.kb.mount_attachments(key, pending)
        self._pending_att_keys = set()

    def _set_links(self, keys):
        self.linked = set(keys)
        self._render_links()
        if getattr(self, '_att_view_key', None) is not None:
            self._render_attachments()

    def _unlink(self, key):
        self.linked.discard(key)
        self._render_links()

    # ---------- 由子类实现 ----------
    def build_title(self):
        name = TABLE_LABEL[self.table]
        return ('新建%s' % name) if self.is_new else ('编辑%s' % name)

    def extra_fields(self, parent, row):
        return row

    def read_extra(self):
        return {}

    def write_extra(self, values):
        pass

    def _build_content(self, parent, row):
        """默认：正文文本框。子类可覆盖。"""
        th = self.theme
        label(parent, '正文', th).grid(row=row, column=0, sticky='nw',
                                      pady=6)
        self.text = tk.Text(parent, font=(FONT, F10), wrap='word',
                            height=12, relief='flat',
                            highlightthickness=1,
                            highlightbackground=th.line,
                            highlightcolor=th.accent)
        self.text.grid(row=row, column=1, sticky='nsew', pady=6)
        if self.asset.get('content'):
            self.text.insert('1.0', self.asset['content'])

    def get_content(self):
        return self.text.get('1.0', 'end').strip() if hasattr(self, 'text') else ''

    # ---------- 保存 ----------
    def save(self):
        name = self.name_var.get().strip()
        if not name:
            from tkinter import messagebox
            messagebox.showinfo('提示', '名称不能为空', parent=self.win)
            return
        # 六类素材之间不能重名
        dup = self.kb.name_taken(
            name, exclude=None if self.is_new else self.key)
        if dup is not None:
            from tkinter import messagebox
            other = self.kb.assets.get(dup, {})
            messagebox.showwarning(
                '名称重复',
                '「%s」已经有一条%s了。\n换个名字再保存。'
                % (name, other.get('type_label', '素材')),
                parent=self.win)
            return
        if not self.linked:
            from tkinter import messagebox
            messagebox.showwarning(
                '需要关联词条',
                '没有关联词条的素材不能保存。\n'
                '请先在「关联」里至少选一个词条。',
                parent=self.win)
            return
        extra = self.read_extra()
        content = self.get_content()

        if self.is_new:
            key = self.kb.add_item(name, self.table, content,
                                   extra.get('time', ''))
            # 日程的重复规则要单独写
            if self.table == T_SCHEDULE:
                self.kb.update_item(key,
                                    repeat=extra.get('repeat', ''),
                                    repeat_until=extra.get('repeat_until',
                                                           ''))
            # 经历的结束时间
            if self.table == T_EXPERIENCE and extra.get('end_time') is not None:
                self.kb.update_item(key, end_time=extra.get('end_time'))
            if self.table == T_NOTE:
                self._flush_pending_attachments(key)
        else:
            key = self.key
            kw = {'name': name, 'content': content,
                  'time': extra.get('time')}
            if self.table == T_SCHEDULE:
                kw['repeat'] = extra.get('repeat', '')
                kw['repeat_until'] = extra.get('repeat_until', '')
            if self.table == T_EXPERIENCE:
                kw['end_time'] = extra.get('end_time', '')
            self.kb.update_item(key, **kw)
            self.write_extra(extra)

        # 关联：先删掉多的，再加上新的
        old = set(self.kb.rel.get(key, ()))
        for k in old - self.linked:
            self.kb.delete_relation(key, k)
        for k in self.linked - old:
            self.kb.add_relation(key, k)

        self.saved_key = key          # 给 on_saved 回调取用
        self.close()
        self.app.after_save()


# ================= 词条 =================
class EditItem(BaseEdit):
    table = T_ITEM

    def extra_fields(self, parent, row):
        th = self.theme
        self.extra_frame = tk.Frame(parent, bg=th.bg)
        return row

    def _build_content(self, parent, row):
        th = self.theme
        label(parent, '说明', th).grid(row=row, column=0, sticky='nw', pady=6)
        self.text = tk.Text(parent, font=(FONT, F10), wrap='word', height=10,
                            relief='flat', highlightthickness=1,
                            highlightbackground=th.line,
                            highlightcolor=th.accent)
        self.text.grid(row=row, column=1, sticky='nsew', pady=6)
        if self.asset.get('content'):
            self.text.insert('1.0', self.asset['content'])


# ================= 笔记 =================
class EditNote(BaseEdit):
    table = T_NOTE

    def _build_content(self, parent, row):
        th = self.theme
        head = tk.Frame(parent, bg=th.bg)
        head.grid(row=row, column=0, columnspan=2, sticky='w', pady=(8, 2))
        label(head, '正文', th, bold=True).pack(side='left')
        label(head, '支持 Markdown：# 标题、**加粗**、- 列表、```代码块、'
                    '[[笔记名]] 引用', th, size=F9).pack(side='left',
                                                        padx=(8, 0))
        self.text = tk.Text(parent, font=(FONT, F10), wrap='word', height=16,
                            relief='flat', highlightthickness=1,
                            highlightbackground=th.line,
                            highlightcolor=th.accent)
        self.text.grid(row=row + 1, column=0, columnspan=2, sticky='nsew',
                       pady=(0, 6))
        parent.rowconfigure(row + 1, weight=1)
        if self.asset.get('content'):
            self.text.insert('1.0', self.asset['content'])


# ================= 日程 =================
class EditSchedule(BaseEdit):
    table = T_SCHEDULE

    def build_title(self):
        return '新建日程' if self.is_new else '编辑日程'

    def extra_fields(self, parent, row):
        th = self.theme
        raw = self.asset.get('time', '') or ''
        dt = _parse_dt(raw)

        # 日期：日历选择
        label(parent, '日期', th).grid(row=row, column=0, sticky='w', pady=4)
        drow = tk.Frame(parent, bg=th.bg)
        drow.grid(row=row, column=1, sticky='we', pady=4)
        self.date_field = DateField(
            drow, th, dt.date() if dt else datetime.now().date())
        self.date_field.pack(side='left')
        row += 1

        # 时间：下拉选择
        label(parent, '时间', th).grid(row=row, column=0, sticky='w', pady=4)
        trow = tk.Frame(parent, bg=th.bg)
        trow.grid(row=row, column=1, sticky='we', pady=4)
        self.time_field = TimeField(
            trow, th, dt.time() if dt else datetime.now()
            .replace(hour=9, minute=0, second=0).time())
        self.time_field.pack(side='left')
        row += 1

        # 重复规则
        label(parent, '重复', th).grid(row=row, column=0, sticky='nw', pady=4)
        reprow = tk.Frame(parent, bg=th.bg)
        reprow.grid(row=row, column=1, sticky='we', pady=4)
        self.repeat_field = RepeatField(
            reprow, th, self.asset.get('repeat', ''),
            self.asset.get('time') and dt.date() or datetime.now().date())
        self.repeat_field.pack(side='left', fill='x', expand=True)
        row += 1

        # 重复截止（可选）：填了就只在这个日期之前重复
        label(parent, '重复到', th).grid(row=row, column=0, sticky='w',
                                       pady=4)
        urow = tk.Frame(parent, bg=th.bg)
        urow.grid(row=row, column=1, sticky='we', pady=4)
        self.until_on = tk.BooleanVar(
            value=bool(self.asset.get('repeat_until')))
        tk.Checkbutton(urow, text='', variable=self.until_on,
                       command=self._toggle_until, bg=th.bg).pack(side='left')
        raw_until = _parse_dt(self.asset.get('repeat_until', ''))
        default_until = ((dt.date() if dt else datetime.now().date())
                         + timedelta(days=30))
        self.until_field = DateField(
            urow, th, raw_until.date() if raw_until else default_until,
            quick=False)
        self.until_field.pack(side='left')
        label(urow, '（不填就一直重复）', th, size=F9).pack(
            side='left', padx=(8, 0))
        row += 1

        # 提醒开关
        label(parent, '提醒', th).grid(row=row, column=0, sticky='w', pady=4)
        rrow = tk.Frame(parent, bg=th.bg)
        rrow.grid(row=row, column=1, sticky='w', pady=4)
        self.remind_var = tk.BooleanVar(
            value=not bool(self.asset.get('reminded', 0)) if not self.is_new
            else True)
        tb.Checkbutton(rrow, text='到时间弹窗提醒', variable=self.remind_var,
                       bootstyle='round-toggle').pack(side='left')
        row += 1

        self._toggle_until()
        return row

    def _toggle_until(self):
        """勾了「重复到」才显示日期选择。"""
        if self.until_on.get():
            self.until_field.pack(side='left')
        else:
            self.until_field.pack_forget()

    def read_extra(self):
        d = self.date_field.get()
        t = self.time_field.get()
        time = '%s %02d:%02d' % (d.strftime('%Y-%m-%d'), t.hour, t.minute)
        until = ''
        if self.until_on.get():
            until = self.until_field.get().strftime('%Y-%m-%d')
        return {'time': time,
                'repeat': self.repeat_field.get(),
                'repeat_until': until}

    def _build_content(self, parent, row):
        th = self.theme
        label(parent, '备注', th).grid(row=row, column=0, sticky='nw', pady=6)
        self.text = tk.Text(parent, font=(FONT, F10), wrap='word', height=5,
                            relief='flat', highlightthickness=1,
                            highlightbackground=th.line,
                            highlightcolor=th.accent)
        self.text.grid(row=row, column=1, sticky='nsew', pady=6)
        parent.rowconfigure(row, weight=1)
        if self.asset.get('content'):
            self.text.insert('1.0', self.asset['content'])


# ================= 经历 =================
class EditExperience(BaseEdit):
    table = T_EXPERIENCE

    def build_title(self):
        return '新建经历' if self.is_new else '编辑经历'

    def extra_fields(self, parent, row):
        th = self.theme
        raw = (self.asset.get('time', '') or '').strip()
        raw_end = (self.asset.get('end_time', '') or '').strip()

        # 判断原来的粒度
        if len(raw) == 10:
            self.grain = 'day'
        elif len(raw) == 7:
            self.grain = 'month'
        elif len(raw) == 4:
            self.grain = 'year'
        else:
            self.grain = 'day'

        # 时间粒度
        label(parent, '时间', th).grid(row=row, column=0, sticky='w', pady=4)
        grow = tk.Frame(parent, bg=th.bg)
        grow.grid(row=row, column=1, sticky='we', pady=4)
        self.grain_var = tk.StringVar(
            value={'day': '到日', 'month': '到月', 'year': '到年'}[self.grain])
        for text in ('到日', '到月', '到年'):
            tk.Radiobutton(grow, text=text, value=text,
                           variable=self.grain_var,
                           command=self._on_grain,
                           bg=th.bg, font=(FONT, F10)).pack(side='left',
                                                            padx=(0, 8))
        row += 1

        # 开始时间
        dt = _parse_dt(raw)
        base_date = dt.date() if dt else datetime.now().date()
        label(parent, '开始', th).grid(row=row, column=0, sticky='w', pady=4)
        srow = tk.Frame(parent, bg=th.bg)
        srow.grid(row=row, column=1, sticky='we', pady=4)
        self.date_field = DateField(srow, th, base_date, quick=False,
                                    grain=self.grain)
        self.date_field.pack(side='left')
        self.grain_hint = label(srow, '', th, size=F9)
        self.grain_hint.pack(side='left', padx=(8, 0))
        row += 1

        # 结束时间（可选）
        label(parent, '结束', th).grid(row=row, column=0, sticky='w', pady=4)
        erow = tk.Frame(parent, bg=th.bg)
        erow.grid(row=row, column=1, sticky='we', pady=4)
        end_dt = _parse_dt(raw_end)
        self.has_end = tk.BooleanVar(value=bool(raw_end))
        tk.Checkbutton(erow, text='', variable=self.has_end,
                       command=self._toggle_end, bg=th.bg).pack(side='left')
        self.end_field = DateField(
            erow, th, end_dt.date() if end_dt else base_date,
            quick=False, grain=self.grain)
        label(erow, '（不填就是单一时点）', th, size=F9).pack(
            side='left', padx=(8, 0))
        row += 1

        self._on_grain()
        return row

    def _on_grain(self):
        """粒度变了：更新提示文字，并改输入框的显示格式。"""
        g = self.grain_var.get()
        self.grain = {'到日': 'day', '到月': 'month', '到年': 'year'}[g]
        hint = {'day': '格式：2026-03-15',
                'month': '格式：2026-03',
                'year': '格式：2026'}[self.grain]
        try:
            self.grain_hint.configure(text=hint)
        except Exception:
            pass
        # 输入框跟着改精度（显示 2026 / 2026-03 / 2026-03-15）
        try:
            self.date_field.set_grain(self.grain)
            self.end_field.set_grain(self.grain)
        except Exception:
            pass

    def _toggle_end(self):
        if self.has_end.get():
            self.end_field.pack(side='left')
        else:
            self.end_field.pack_forget()

    def _fmt_by_grain(self, d):
        if self.grain == 'year':
            return d.strftime('%Y')
        if self.grain == 'month':
            return d.strftime('%Y-%m')
        return d.strftime('%Y-%m-%d')

    def read_extra(self):
        d = self.date_field.get()
        time = self._fmt_by_grain(d)
        end_time = ''
        if self.has_end.get():
            end_time = self._fmt_by_grain(self.end_field.get())
        return {'time': time, 'end_time': end_time}

    def _build_content(self, parent, row):
        th = self.theme
        head = tk.Frame(parent, bg=th.bg)
        head.grid(row=row, column=0, columnspan=2, sticky='w', pady=(8, 2))
        label(head, '内容', th, bold=True).pack(side='left')
        label(head, '支持 **加粗**、- 列表、`代码`', th, size=F9).pack(
            side='left', padx=(8, 0))
        self.text = tk.Text(parent, font=(FONT, F10), wrap='word', height=14,
                            relief='flat', highlightthickness=1,
                            highlightbackground=th.line,
                            highlightcolor=th.accent)
        self.text.grid(row=row + 1, column=0, columnspan=2, sticky='nsew',
                       pady=(0, 6))
        parent.rowconfigure(row + 1, weight=1)
        if self.asset.get('content'):
            self.text.insert('1.0', self.asset['content'])


# ================= 运行 =================
class EditRun(BaseEdit):
    table = T_RUN
    wide = True

    def build_title(self):
        return '新建运行' if self.is_new else '编辑运行'

    def extra_fields(self, parent, row):
        th = self.theme
        label(parent, '语言', th).grid(row=row, column=0, sticky='w', pady=4)
        self.lang_var = tk.StringVar(value='Python')
        box = tb.Combobox(parent, textvariable=self.lang_var,
                          values=['Python'], state='readonly', width=12,
                          font=(FONT, F10))
        box.grid(row=row, column=1, sticky='w', pady=4)
        return row + 1

    def read_extra(self):
        return {}

    def _build_content(self, parent, row):
        th = self.theme
        head = tk.Frame(parent, bg=th.bg)
        head.grid(row=row, column=0, columnspan=2, sticky='w', pady=(8, 2))
        label(head, '代码', th, bold=True).pack(side='left')
        label(head, 'np / pd / plt 已预导入；多次运行变量保留'
              + ('' if HAS_PYGMENTS else '  [无高亮]'),
              th, size=F9).pack(side='left', padx=(8, 0))
        holder = tk.Frame(parent, bg=th.bg)
        holder.grid(row=row + 1, column=0, columnspan=2, sticky='nsew',
                    pady=(0, 6))
        parent.rowconfigure(row + 1, weight=1)
        self.code = CodeEditor(holder, th, height=18, lang='python',
                               on_save=lambda s: self.save())
        self.code.pack(fill='both', expand=True)
        if self.asset.get('content'):
            self.code.set_text(self.asset['content'])

    def get_content(self):
        return self.code.get_text().strip() if hasattr(self, 'code') else ''


class EditAttach(BaseEdit):
    table = T_ATTACH

    def build_title(self):
        return '新建附件' if self.is_new else '编辑附件'

    def extra_fields(self, parent, row):
        th = self.theme
        # 显示文件信息（只读）
        name = self.asset.get('name', '')
        p = self.asset.get('path', '')
        size = self.asset.get('size', 0)
        if p or size:
            info = '文件：%s' % (p or '（无）')
            if size:
                if size < 1024:
                    info += '  %d B' % size
                elif size < 1024 * 1024:
                    info += '  %.1f KB' % (size / 1024)
                else:
                    info += '  %.1f MB' % (size / 1024 / 1024)
            label(parent, '文件', th).grid(row=row, column=0, sticky='w',
                                          pady=4)
            label(parent, info, th, size=F9).grid(row=row, column=1,
                                                 sticky='w', pady=4)
            row += 1
        return row

    def read_extra(self):
        return {}


# ================= 工厂 =================
BY_TABLE = {T_ITEM: EditItem, T_NOTE: EditNote,
            T_SCHEDULE: EditSchedule, T_EXPERIENCE: EditExperience,
            T_RUN: EditRun, T_ATTACH: EditAttach}


def open_edit_dialog(parent, app, key, asset, new_table=None, prefill=None,
                     on_saved=None):
    """按类型打开对应的编辑表单。

    prefill  : 新建时预填 {"name": ..., "content": ...}
    on_saved : 保存成功后回调 (key, table)
    """
    if asset is not None:
        table = asset['table']
        dlg = BY_TABLE[table](parent, app, key, asset)
    else:
        table = new_table or T_ITEM
        base = dict(prefill or {}) if prefill else None
        dlg = BY_TABLE[table](parent, app, None, base)
    if on_saved is not None:
        old_save = dlg.save

        def wrapped(*a, **kw):
            old_save(*a, **kw)
            # 保存成功（窗口已关）才回调
            if not dlg.win.winfo_exists():
                try:
                    last = getattr(dlg, 'saved_key', None)
                    on_saved(last or key, dlg.table)
                except Exception:
                    pass

        dlg.save = wrapped
    return dlg
