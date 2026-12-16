# -*- coding: utf-8 -*-
"""主窗口

布局：
    ┌──────────┬──────────────────────────────────┐
    │ 侧边栏   │ 顶栏（标题 / 搜索 / 操作）        │
    │ 首页     ├──────────────────────────────────┤
    │ 词条     │ 内容区（每类一个专属页面）         │
    │ 笔记     │                                  │
    │ 日程     │                                  │
    │ 经历     │                                  │
    │ 运行     │                                  │
    └──────────┴──────────────────────────────────┘

侧边栏切换页面，每页布局各自独立（见 pages/）。
"""
import tkinter as tk

from .theme import (tb, FONT, PRIMARY, OUTLINE, LINK,
                    TYPE_ICON, HOME_ICON, TYPE_SOFT,
                    ALL_TABLES, TABLE_LABEL, F9, F10, F11, F14,
                    T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN,
                    T_ATTACH,
                    Theme, label, badge, clear, make_row)
from .widgets import add_edit_menu, install_wheel_router
from .dialogs.edit_forms import open_edit_dialog
from .dialogs.top_editor import TopEditorDialog
from .dialogs.relations import RelationDialog
from .dialogs.run_result import RunResultDialog
from .dialogs.modes import ModeDialog
from .dialogs.import_dialog import ImportDialog
from .dialogs.type_chooser import TypeChooser
from .dialogs.data_dialog import DataDialog, auto_backup_on_start
from .dialogs.about import AboutDialog
from .pages import PAGES
import kb_core
from kb_view import Session

# 构建标记：改代码后改这里，一眼能看出装的是哪一版
BUILD_TAG = '16:00'

# 侧边栏顺序：页面 id → (图标, 名称)
NAV = [('home', HOME_ICON, '首页')] + [
    ({T_ITEM: 'item', T_NOTE: 'note', T_SCHEDULE: 'schedule',
      T_EXPERIENCE: 'experience', T_RUN: 'run'}[t], TYPE_ICON[t],
     TABLE_LABEL[t]) for t in ALL_TABLES] + [
    ('attach', '📎', '附件'),
    ('table', '▦', '数据表'),
    ('split', '✂', '创建')]


class App:
    def __init__(self, root, db_path=None, ask_mode=True):
        self.root = root
        self.theme = Theme()
        self.kb = kb_core.KB(db_path)
        self._open_details = set()
        self.details = {}
        self.current_page = 'home'
        self.pages = {}
        self._refresh_after = None
        install_wheel_router(root)

        # 空库时不再自动写入演示数据
        # 首页会显示「生成演示数据」按钮，用户点了才写入
        self._startup_errors = []

        self.s = Session(self.kb)

        self._build()
        self.goto('home')
        self.start_reminder()
        # 启动时按设置做一次自动备份
        try:
            auto_backup_on_start(self.kb)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._startup_errors.append('自动备份失败：%s' % e)

        # 先选模式，再进主界面
        if ask_mode and self.kb.mode_list():
            self.root.after(60, self.ask_mode)

        # 启动过程中有问题就告诉用户（不再静默吞掉）
        if self._startup_errors:
            self.root.after(800, self._show_startup_errors)

    def _show_startup_errors(self):
        from tkinter import messagebox
        messagebox.showwarning(
            '启动时出现问题',
            '下面这些操作没有成功完成：\n\n' + '\n'.join(
                '· ' + e for e in self._startup_errors)
            + '\n\n数据可能不完整，建议检查一下。',
            parent=self.root)

    def ask_mode(self):
        """弹出模式选择。选完再刷新界面。"""
        from .dialogs.mode_chooser import ModeChooser
        ModeChooser(self.root, self, self._mode_picked)

    def _mode_picked(self, mode_id):
        self.s = Session(self.kb, mode_id)
        self.goto(self.current_page if self.current_page in self.pages
                  else 'home')
        self.refresh()

    # ================= 骨架 =================
    def _build(self):
        th, r = self.theme, self.root
        r.title('知识库 · %s' % BUILD_TAG)
        w, h = 1280, 860
        sw, sh = r.winfo_screenwidth(), r.winfo_screenheight()
        r.geometry('%dx%d+%d+%d' % (w, h, max(0, (sw - w) // 2),
                                    max(0, (sh - h) // 2 - 20)))
        r.minsize(1000, 640)
        r.configure(bg=th.bg)

        body = tk.Frame(r, bg=th.bg)
        body.pack(fill='both', expand=True)
        self._build_sidebar(body)
        self._build_main(body)

    def _build_sidebar(self, parent):
        th = self.theme
        side = tk.Frame(parent, bg=th.soft, width=190)
        side.pack(side='left', fill='y')
        side.pack_propagate(False)

        # ===== 当前模式（单独一块，显眼） =====
        self.mode_box = tk.Frame(side, bg='#eef4ff', cursor='hand2')
        self.mode_box.pack(fill='x', padx=10, pady=(14, 8))

        self.mode_caption = tk.Label(
            self.mode_box, text='当前模式', bg='#eef4ff', fg=th.accent,
            font=(FONT, F9), anchor='w', cursor='hand2')
        self.mode_caption.pack(fill='x', padx=12, pady=(10, 2))

        self.mode_name = tk.Label(
            self.mode_box, text='—', bg='#eef4ff', fg=th.fg,
            font=(FONT, 16, 'bold'), anchor='w', cursor='hand2')
        self.mode_name.pack(fill='x', padx=12)

        self.mode_rel = tk.Label(
            self.mode_box, text='', bg='#eef4ff', fg=th.muted,
            font=(FONT, F9), anchor='w', justify='left',
            wraplength=160, cursor='hand2')
        self.mode_rel.pack(fill='x', padx=12, pady=(2, 10))

        for w in (self.mode_box, self.mode_caption, self.mode_name,
                  self.mode_rel):
            w.bind('<Button-1>', lambda e: self.open_mode_center())
        # 悬停高亮
        def m_enter(_e):
            for w in (self.mode_box, self.mode_caption, self.mode_name,
                      self.mode_rel):
                w.configure(bg='#e2ecff')
        def m_leave(_e):
            for w in (self.mode_box, self.mode_caption, self.mode_name,
                      self.mode_rel):
                w.configure(bg='#eef4ff')
        for w in (self.mode_box, self.mode_caption, self.mode_name,
                  self.mode_rel):
            w.bind('<Enter>', m_enter)
            w.bind('<Leave>', m_leave)

        # ===== 导航 =====
        label(side, '素材', th, size=F9, bg=th.soft).pack(
            anchor='w', padx=20, pady=(8, 8))

        self.nav_box = tk.Frame(side, bg=th.soft)
        self.nav_box.pack(fill='x')
        self.nav_rows = {}

        for i, (pid, icon, text) in enumerate(NAV):
            if pid != 'home':
                tk.Frame(side, bg=th.line, height=1).pack(
                    fill='x', padx=16, pady=(10, 0)) if pid == 'item' else None
            r = self._nav_item(self.nav_box, icon, text,
                               lambda p=pid: self.goto(p))
            self.nav_rows[pid] = r

        # 底部：数据统计 + 说明
        foot = tk.Frame(side, bg=th.soft)
        foot.pack(side='bottom', fill='x', padx=16, pady=(10, 12))
        self.foot_lbl = label(foot, '', th, size=F9, bg=th.soft)
        self.foot_lbl.pack(anchor='w')
        help_btn = tk.Label(foot, text='说明', bg=th.soft, fg='#8a93a5',
                            font=(FONT, 8), cursor='hand2')
        help_btn.pack(anchor='w', pady=(3, 0))
        help_btn.bind('<Button-1>', lambda e: self.open_help())
        help_btn.bind('<Enter>', lambda e: help_btn.configure(fg=th.accent))
        help_btn.bind('<Leave>', lambda e: help_btn.configure(fg='#8a93a5'))

    def _nav_item(self, parent, icon, text, on_click):
        th = self.theme
        row = tk.Frame(parent, bg=th.soft, cursor='hand2')
        row.pack(fill='x', padx=8, pady=2)
        inner = tk.Frame(row, bg=th.soft)
        inner.pack(fill='x', padx=10, pady=7)

        # 图标固定列宽，保证所有行的文字左边对齐
        ic = tk.Label(inner, text=icon, bg=th.soft, fg=th.muted,
                      font=(FONT, 11), width=2, anchor='center',
                      cursor='hand2')
        ic.pack(side='left', padx=(0, 6))
        name = tk.Label(inner, text=text, bg=th.soft, fg=th.fg,
                        font=(FONT, F11), anchor='w', cursor='hand2',
                        width=6)
        name.pack(side='left', fill='x', expand=True)
        cnt = tk.Label(inner, text='', bg=th.soft, fg=th.muted,
                       font=(FONT, F9), width=4, anchor='e',
                       cursor='hand2')
        cnt.pack(side='right')
        for w_ in (row, inner, ic, name, cnt):
            w_.bind('<Button-1>', lambda e: on_click())
        return {'row': row, 'body': inner, 'icon': ic, 'name': name,
                'cnt': cnt}

    def _build_main(self, parent):
        th = self.theme
        self.main = tk.Frame(parent, bg=th.bg)
        self.main.pack(side='left', fill='both', expand=True)

        # ---- 顶栏第一行 ----
        row1 = tk.Frame(self.main, bg=th.bg, height=50)
        row1.pack(fill='x', padx=20, pady=(12, 0))
        row1.pack_propagate(False)
        self.page_title = label(row1, '首页', th, bold=True, size=F14)
        self.page_title.pack(side='left')

        # 模式入口按钮（当前模式显示在左侧边栏）
        self.mode_btn = tb.Button(row1, text='模式中心',
                                  bootstyle=OUTLINE, cursor='hand2',
                                  width=10, command=self.open_mode_center)
        self.mode_btn.pack(side='right')
        self.mode_menu = None        # 保留属性名，兼容旧测试
        tb.Button(row1, text='＋ 新建', bootstyle=OUTLINE,
                  command=self.open_new, cursor='hand2').pack(
            side='right', padx=(0, 8))
        tb.Button(row1, text='导入', bootstyle=OUTLINE,
                  command=self.open_import, cursor='hand2').pack(
            side='right', padx=(0, 6))
        tb.Button(row1, text='⟳ 重新加载', bootstyle=OUTLINE,
                  command=self.reload_all, cursor='hand2').pack(
            side='right', padx=(0, 6))

        # 设置菜单（数据管理 / 关于）
        self.file_btn = tb.Menubutton(row1, text='设置  ▾',
                                      bootstyle=OUTLINE, cursor='hand2',
                                      width=8)
        self.file_menu = tk.Menu(self.file_btn, tearoff=0, font=(FONT, 10))
        self.file_menu.add_command(label='模式中心…',
                                   command=self.open_mode_center)
        self.file_menu.add_command(label='数据备份与恢复…',
                                   command=self.open_data)
        self.file_menu.add_command(label='导出数据…',
                                   command=self.open_export)
        self.file_menu.add_separator()
        self.file_menu.add_command(label='关于知识库…',
                                   command=self.open_about)
        self.file_btn.configure(menu=self.file_menu)
        self.file_btn.pack(side='right', padx=(0, 6))

        self.diag = label(row1, '', th, size=F9)
        self.diag.pack(side='right', padx=(0, 16))

        # ---- 顶栏第二行：搜索 ----
        row2 = tk.Frame(self.main, bg=th.bg)
        row2.pack(fill='x', padx=20, pady=(0, 8))
        sbox = tk.Frame(row2, bg='#f4f6fa')
        sbox.pack(fill='x')
        tk.Label(sbox, text='🔍', bg='#f4f6fa', fg=th.muted,
                 font=(FONT, 10)).pack(side='left', padx=(10, 6), pady=6)
        self.search_var = tk.StringVar()
        self.search_var.trace_add('write', lambda *a: self.on_search())
        self.search_entry = tk.Entry(sbox, textvariable=self.search_var,
                                     font=(FONT, 10), relief='flat', bd=0,
                                     bg='#f4f6fa', fg=th.fg,
                                     insertbackground=th.fg,
                                     highlightthickness=0)
        self.search_entry.pack(side='left', fill='x', expand=True, pady=6)
        add_edit_menu(self.search_entry)
        self.search_hint = tk.Label(sbox, text='搜索名字 / 正文 / 时间 / 地点',
                                    bg='#f4f6fa', fg='#b6becc',
                                    font=(FONT, 9))
        self.search_hint.pack(side='left', padx=(0, 8))
        self.search_entry.bind('<FocusIn>',
                               lambda e: self.search_hint.pack_forget())
        self.search_entry.bind('<FocusOut>', self._maybe_show_hint)
        tb.Button(sbox, text='×', bootstyle=LINK, width=2,
                  command=self.clear_search,
                  cursor='hand2').pack(side='right')
        self.root.bind('<Control-f>', lambda e: self.focus_search())
        self.root.bind('<Control-F>', lambda e: self.focus_search())

        tk.Frame(self.main, bg=th.line, height=1).pack(fill='x')

        # ---- 内容区：页面容器 ----
        self.container = tk.Frame(self.main, bg=th.bg)
        self.container.pack(fill='both', expand=True)

    # ================= 页面切换 =================
    def goto(self, page_id):
        """切到某个页面。"""
        if page_id not in PAGES:
            return
        th = self.theme
        if self.current_page == page_id and page_id in self.pages:
            self.refresh()
            return

        # 隐藏旧页
        if self.current_page in self.pages:
            self.pages[self.current_page].pack_forget()

        # 建/显示新页
        if page_id not in self.pages:
            page = PAGES[page_id](self.container, self)
            self.pages[page_id] = page
        page = self.pages[page_id]
        page.ensure()
        page.pack(fill='both', expand=True)
        self.current_page = page_id

        title = dict((p, t) for p, _i, t in NAV).get(page_id, page_id)
        self.page_title.configure(text=title)
        self._render_nav()
        self.refresh()

    def _render_nav(self):
        """侧边栏高亮 + 各页数量。"""
        th = self.theme
        counts = {t: len(self.kb.by_table.get(t, [])) for t in ALL_TABLES}
        page_of = {T_ITEM: 'item', T_NOTE: 'note', T_SCHEDULE: 'schedule',
                   T_EXPERIENCE: 'experience', T_RUN: 'run'}
        total = sum(counts.values())

        for pid, (icon, text) in zip(
                ['home'] + [page_of[t] for t in ALL_TABLES],
                [(HOME_ICON, '首页')] + [(TYPE_ICON[t], TABLE_LABEL[t])
                                         for t in ALL_TABLES]):
            r = self.nav_rows.get(pid)
            if not r:
                continue
            on = (pid == self.current_page)
            bg = th.accent if on else th.soft
            for w in (r['row'], r['body'], r['icon'], r['name'], r['cnt']):
                w.configure(bg=bg)
            r['name'].configure(fg='#ffffff' if on else th.fg,
                                font=(FONT, F11, 'bold' if on else 'normal'))
            r['icon'].configure(fg='#ffffff' if on else th.muted)
            n = '' if pid == 'home' else str(
                counts.get({v: k for k, v in page_of.items()}[pid], 0))
            if pid == 'home':
                n = str(total)
            r['cnt'].configure(text=n,
                               fg='#c9dbff' if on else th.muted)

        # 其余页面（创建/附件/数据表）：只看高亮，附件额外显示数量
        extra = {'attach': self._attach_count(),
                 'table': '',
                 'split': ''}
        for pid, cnt in extra.items():
            r = self.nav_rows.get(pid)
            if not r:
                continue
            on = (pid == self.current_page)
            bg = th.accent if on else th.soft
            for w in (r['row'], r['body'], r['icon'], r['name'], r['cnt']):
                w.configure(bg=bg)
            r['name'].configure(fg='#ffffff' if on else th.fg,
                                font=(FONT, F11, 'bold' if on else 'normal'))
            r['icon'].configure(fg='#ffffff' if on else th.muted)
            r['cnt'].configure(text=str(cnt),
                               fg='#c9dbff' if on else th.muted)

        self.foot_lbl.configure(
            text='素材 %d · 关联 %d' % (total, len(self.kb._rel_rows)))

    def _attach_count(self):
        """附件总数。"""
        return len(self.kb.by_table.get(T_ATTACH, []))

    # ================= 刷新 =================
    def refresh(self):
        """刷新顶栏 + 当前页。"""
        if self._refresh_after is not None:
            try:
                self.root.after_cancel(self._refresh_after)
            except Exception:
                pass
            self._refresh_after = None
        self._render_mode()
        self._render_nav()
        page = self.pages.get(self.current_page)
        if page is None:
            return
        # 页面统一接收 view；不再用 try/except 兜底（会吞掉页面内部的错误）
        try:
            view = self.s.view()
        except Exception:
            view = None
        page.refresh(view)

    def schedule_refresh(self, delay=80):
        """把连续操作合并成最后一次刷新（防抖）。"""
        if self._refresh_after is not None:
            try:
                self.root.after_cancel(self._refresh_after)
            except Exception:
                pass
        self._refresh_after = self.root.after(delay, self._run_scheduled_refresh)

    def _run_scheduled_refresh(self):
        self._refresh_after = None
        self.refresh()

    def _render_mode(self):
        modes = self.kb.mode_list()
        cur = next((m for m in modes if m['id'] == self.s.mode_id), None)
        name = cur['name'] if cur else '（未选模式）'
        rel = self.kb.related_modes(self.s.mode_id) if cur else []

        # 侧边栏：当前模式（显眼那块）
        self.mode_name.configure(text=name)
        if rel:
            self.mode_rel.configure(
                text='相关：' + '、'.join(m['name'] for m in rel))
        else:
            self.mode_rel.configure(text='点这里切换 / 管理模式')

        # 右上角按钮：只做入口
        self.mode_btn.configure(text='模式中心')

        d = len(self.kb.invalid_relations)
        self.diag.configure(
            text='素材 %d · 关联 %d · 无效关联 %d'
                 % (len(self.kb.assets), len(self.kb._rel_rows), d))

    def open_mode_center(self):
        """右上角模式按钮：打开独立的模式中心窗口。"""
        from .dialogs.mode_center import ModeCenter
        ModeCenter(self.root, self)

    def switch_mode(self, mode_id):
        """切换模式并刷新整个界面。"""
        self.s = Session(self.kb, mode_id)
        self.refresh()

    # ================= 搜索 =================
    def on_search(self):
        self.s.set_query(self.search_var.get())
        self.schedule_refresh(120)

    def clear_search(self):
        self.search_var.set('')
        self.search_entry.focus_set()

    def focus_search(self):
        self.search_entry.focus_set()
        self.search_entry.select_range(0, 'end')
        return 'break'

    def _maybe_show_hint(self, _e=None):
        if not self.search_var.get():
            self.search_hint.pack(side='left', padx=(0, 8))

    # ================= 运行 =================
    def on_run(self, key):
        a = self.kb.assets.get(key, {})
        ok, out = self.kb.run_code(key)
        self.refresh()
        RunResultDialog(self.root, self, a.get('name', ''), ok, out)

    def on_reset_env(self, key):
        self.kb.reset_namespace(key)
        self.kb.update_item(key, result='（已重置，变量全部清空）')
        self.refresh()

    # ================= 日程提醒 =================
    def start_reminder(self, interval_ms=30000):
        self._reminder_after = None
        self._check_reminders()
        self._reminder_after = self.root.after(interval_ms,
                                               self.start_reminder,
                                               interval_ms)

    def _check_reminders(self):
        try:
            due = self.kb.due_schedules()
        except Exception:
            return
        if not due:
            return
        lines = []
        for a in due:
            occ = a.get('_occ')
            when = occ.strftime('%m-%d %H:%M') if occ else a['time']
            extra = when
            lines.append('• %s   %s' % (a['name'], extra))
            if a.get('content'):
                lines.append('    ' + a['content'])
            self.kb.mark_reminded(a['key'], occ=occ)
        self.kb.reload()
        self.refresh()

        win = tk.Toplevel(self.root)
        win.title('日程提醒')
        win.geometry('420x300')
        win.transient(self.root)
        win.attributes('-topmost', True)
        th = self.theme
        win.configure(bg=th.bg)
        tk.Label(win, text='⏰  到时间了', bg=th.bg, fg=th.fg,
                 font=(FONT, 13, 'bold')).pack(anchor='w', padx=18,
                                               pady=(16, 8))
        tk.Label(win, text='\n'.join(lines), bg=th.bg, fg=th.fg,
                 font=(FONT, 10), justify='left', anchor='w',
                 wraplength=380).pack(fill='both', expand=True, anchor='n',
                                      padx=18)
        tb.Button(win, text='知道了', bootstyle=PRIMARY,
                  command=win.destroy).pack(pady=(0, 16))
        win.bell()

    # ================= 笔记引用 =================
    def _find_note(self, name):
        for k in self.kb.by_table.get(T_NOTE, []):
            if self.kb.assets[k]['name'] == name:
                return k
        return None

    def copy_note_ref(self, key):
        a = self.kb.assets.get(key)
        if not a or key[0] != T_NOTE:
            return
        ref = '[[%s]]' % a['name']
        self.root.clipboard_clear()
        self.root.clipboard_append(ref)
        from tkinter import messagebox
        messagebox.showinfo('已复制引用',
                            '把下面这段粘到别的素材正文里就能引用这条笔记：\n\n'
                            + ref, parent=self.root)

    def copy_experience(self, key):
        """复制经历：标题 + 时间 + 正文。"""
        a = self.kb.assets.get(key)
        if not a:
            return

        lines = []
        if a.get('name'):
            lines.append(a['name'])
        raw = (a.get('time') or '').strip()
        end = (a.get('end_time') or '').strip()
        if raw and end:
            lines.append('%s ~ %s' % (raw, end))
        elif raw:
            lines.append(raw)
        elif end:
            lines.append('~ %s' % end)

        text = '\n'.join(lines)
        if a.get('content'):
            text += '\n\n' + a['content']

        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        from tkinter import messagebox
        messagebox.showinfo('已复制',
                            '经历已复制（标题、时间、正文）。',
                            parent=self.root)

    # ================= 集合筛选（词条页用） =================
    def on_toggle_type(self, table):
        self.s.toggle_type(table)
        self.refresh()

    def on_show_all(self):
        self.s.show_all_types()
        self.refresh()

    def on_toggle_detail(self, key):
        self._open_details ^= {key}
        self.refresh()

    def on_click(self, key):
        self.s.click_tag(key)
        self.refresh()

    def on_click_row_head(self, key):
        self.s.click_row_head(key)
        self.refresh()

    def on_clear(self):
        self.s.clear()
        if self.search_var.get():
            self.search_var.set('')
        self.refresh()

    def on_page(self, delta):
        self.s.go_page(delta)
        self.refresh()

    def on_more(self):
        self.s.more()
        self.refresh()

    def on_toggle_dyn(self):
        self.s.toggle_dyn()
        self.refresh()

    # ================= 模式 =================
    def _pick_mode(self, mode_id):
        self.s.switch_mode(mode_id)
        self.refresh()

    def _new_mode_dialog(self):
        from tkinter import simpledialog, messagebox
        name = simpledialog.askstring(
            '新建模式',
            '模式名称：\n\n（新模式下会先沿用当前模式的一级分类，之后可再改）',
            parent=self.root)
        if not name or not name.strip():
            return
        name = name.strip()
        if any(m['name'] == name for m in self.kb.mode_list()):
            messagebox.showinfo('提示', '已经有同名模式了', parent=self.root)
            return
        new_id = self.kb.add_mode(name, copy_top_from=self.s.mode_id)
        if new_id:
            self.s.switch_mode(new_id)
            self.refresh()

    # ================= 弹窗 =================
    def open_edit(self, key):
        a = self.kb.assets.get(key)
        if a:
            open_edit_dialog(self.root, self, key, a)

    def open_detail(self, key):
        """双击日程：先看详情（只读），里面点「编辑」才进编辑表单。"""
        if key not in self.kb.assets:
            return
        from .dialogs.detail_dialog import DetailDialog
        win = getattr(self, '_detail_win', None)
        if win is not None and win.win.winfo_exists():
            win.close()
        self._detail_win = DetailDialog(self.root, self, key)

    def open_note_window(self, key):
        """单独开一个窗口看笔记（点 [[引用]] 时用）。"""
        if key not in self.kb.assets:
            return
        from .dialogs.note_window import NoteWindow
        NoteWindow(self.root, self, key)

    def open_new(self):
        """新建：先选类型，再填内容。"""
        TypeChooser(self.root, self, self._after_type_pick)

    def _after_type_pick(self, table):
        open_edit_dialog(self.root, self, None, None, new_table=table)

    def open_relations(self, key):
        RelationDialog(self.root, self, key)

    def open_modes(self):
        ModeDialog(self.root, self)

    def open_top_editor(self):
        TopEditorDialog(self.root, self)

    def open_import(self):
        ImportDialog(self.root, self)

    def open_data(self):
        DataDialog(self.root, self)

    def open_about(self):
        AboutDialog(self.root, self)

    def open_export(self):
        """导出数据（Markdown / JSON）。"""
        from .dialogs.export_dialog import ExportDialog
        # 把当前筛选结果传给导出窗口
        try:
            result_set, _info = self.kb.filter_items(self.s.states)
        except Exception:
            result_set = None
        ExportDialog(self.root, self, filtered_keys=result_set)

    def open_help(self):
        """左下角「说明」按钮：打开使用说明。"""
        from .dialogs.help_dialog import HelpDialog
        win = getattr(self, '_help_win', None)
        if win is not None and win.winfo_exists():
            win.lift()
            return
        self._help_win = HelpDialog(self.root, self)

    def reload_kb(self):
        """恢复备份后重建数据并刷新界面。"""
        # 分库结构：用 data_dir 重建（kb.path 是 kb/ 目录，会被误当成 data）
        self.kb = kb_core.KB(self.kb.data_dir)
        self.s = Session(self.kb)
        for page in self.pages.values():
            page.kb = self.kb
        self.refresh()

    def reload_all(self):
        """重新从磁盘读数据并刷新界面（外部改了数据时用）。"""
        try:
            self.kb.reload()
        except Exception:
            pass
        # 清掉筛选缓存，避免旧结果
        self._filter_cache = {}
        try:
            self._render_mode()
            self._render_nav()
        except Exception:
            pass
        for page in self.pages.values():
            try:
                page.kb = self.kb
            except Exception:
                pass
        # 让当前页重新渲染（强制）
        page = self.pages.get(self.current_page)
        if page is not None:
            try:
                # 清掉签名，强制重建列表
                if hasattr(page, '_last_sig'):
                    page._last_sig = {}
                if hasattr(page, '_sig_cache'):
                    page._sig_cache = {}
                view = None
                try:
                    view = self.s.view()
                except Exception:
                    pass
                page.refresh(view)
            except Exception:
                pass

    def after_save(self, silent=False):
        self.kb.reload()
        self._open_details.clear()
        self.refresh()

    def force_expand_filter(self):
        """保存一级分类后展开筛选栏，让用户看到变化。"""
        page = self.pages.get(self.current_page)
        bar = getattr(page, 'cat_bar', None)
        if bar is not None:
            bar.set_expanded(True)

    def toast(self, text, ms=2600):
        """顶部浮一层小提示，几秒后自动消失。"""
        try:
            if getattr(self, '_toast_win', None) is not None:
                self._toast_win.destroy()
        except Exception:
            pass
        th = self.theme
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes('-topmost', True)
        win.configure(bg='#1f2430')
        tk.Label(win, text=text, bg='#1f2430', fg='#ffffff',
                 font=(FONT, 10), padx=16, pady=8).pack()
        win.update_idletasks()
        w = win.winfo_reqwidth()
        h = win.winfo_reqheight()
        rx = self.root.winfo_rootx() + (self.root.winfo_width() - w) // 2
        ry = self.root.winfo_rooty() + 80
        win.geometry('%dx%d+%d+%d' % (w, h, rx, ry))
        self._toast_win = win

        def close():
            try:
                win.destroy()
            except Exception:
                pass
            self._toast_win = None

        self.root.after(ms, close)
