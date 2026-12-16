# -*- coding: utf-8 -*-
"""首页：按「时间 + 行动」排序

    今天要做     今天到期的日程（最紧急）
    接下来       未来 7 天的日程
    最近动过     按 updated_at 排序的素材
    全部统计     五类数量 + 筛选入口
"""
import datetime
import tkinter as tk

from ..theme import (tb, FONT, F9, F10, F11, F14,
                     TYPE_ICON, TYPE_SOFT, TYPE_TEXT, ALL_TABLES,
                     TABLE_LABEL, S4, S8, S12, S16, S24,
                     label, clear, OUTLINE)
from .base import Page
from .filter_bar import FilterBar
from kb_core import (T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN,
                     _parse_dt)

PAGE_OF = {T_ITEM: 'item', T_NOTE: 'note', T_SCHEDULE: 'schedule',
           T_EXPERIENCE: 'experience', T_RUN: 'run'}


def human_time(ts):
    """把时间戳转成「刚刚 / 3 小时前 / 昨天 / 3 天前」。"""
    if not ts:
        return ''
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
        try:
            t = datetime.datetime.strptime(ts, fmt)
            break
        except ValueError:
            continue
    else:
        return ts

    now = datetime.datetime.now()
    delta = now - t
    secs = delta.total_seconds()

    if secs < 60:
        return '刚刚'
    if secs < 3600:
        return '%d 分钟前' % int(secs // 60)
    if secs < 86400 and t.date() == now.date():
        return '%d 小时前' % int(secs // 3600)
    days = (now.date() - t.date()).days
    if days == 0:
        return '%d 小时前' % max(1, int(secs // 3600))
    if days == 1:
        return '昨天'
    if days < 7:
        return '%d 天前' % days
    if days < 30:
        return '%d 周前' % (days // 7)
    return t.strftime('%Y-%m-%d')


class HomePage(Page):
    title = '首页'

    def build(self):
        th = self.theme

        # 整页用 grid：上半是原本的内容，下半两个列表各占一半
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=0)      # 原本内容：固定高度
        self.rowconfigure(1, weight=1)      # 今天要做：一半
        self.rowconfigure(2, weight=1)      # 接下来：一半

        # ===== 原本的内容区 =====
        top = tk.Frame(self, bg=th.bg)
        top.grid(row=0, column=0, sticky='ew')
        self.box = tk.Frame(top, bg=th.bg)
        self.box.pack(fill='x', padx=S24, pady=(S16, S8))

        # 问候 + 对话按钮
        top_row = tk.Frame(self.box, bg=th.bg)
        top_row.pack(fill='x')
        self.welcome = label(top_row, '', th, bold=True, size=F14)
        self.welcome.pack(side='left')
        tb.Button(top_row, text='🤖 DeepSeek Harness', bootstyle=OUTLINE,
                  command=self._open_cherry,
                  cursor='hand2').pack(side='right')
        self.sub = label(self.box, '', th, size=F10)
        self.sub.pack(anchor='w', pady=(2, S12))

        # 库为空时的提示：生成演示数据
        self._empty_box = tk.Frame(self.box, bg=th.bg)
        eb = self._empty_box
        label(eb, '还没有任何素材。', th, size=F10).pack(anchor='w')
        row = tk.Frame(eb, bg=th.bg)
        row.pack(anchor='w', pady=(6, 0))
        tb.Button(row, text='生成演示数据', bootstyle=OUTLINE,
                  command=self._make_demo,
                  cursor='hand2').pack(side='left')
        label(row, '会创建两个模式、六类示例素材和它们之间的关联',
              th, size=F9).pack(side='left', padx=(10, 0))

        # 五类统计卡片
        self.stats_row = tk.Frame(self.box, bg=th.bg)
        self.stats_row.pack(fill='x', pady=(0, S12))

        # 筛选栏
        self.filter_holder = tk.Frame(self.box, bg=th.bg)
        self.filter_holder.pack(fill='x', pady=(0, S8))
        self.cat_bar = FilterBar(self.filter_holder, self, full=True)
        self.cat_bar.pack(fill='x')

        # ===== 今天要做（占剩余空间一半）=====
        t_holder = tk.Frame(self, bg=th.bg)
        t_holder.grid(row=1, column=0, sticky='nsew', padx=S24, pady=(S8, S8))
        self.today_head = self._section(t_holder, '今天要做')
        self.today_box = tk.Frame(t_holder, bg=th.bg)
        self.today_box.pack(fill='both', expand=True, pady=(S4, 0))

        # ===== 接下来（占剩余空间一半）=====
        n_holder = tk.Frame(self, bg=th.bg)
        n_holder.grid(row=2, column=0, sticky='nsew', padx=S24, pady=(0, S16))
        self.next_head = self._section(n_holder, '接下来')
        self.next_box = tk.Frame(n_holder, bg=th.bg)
        self.next_box.pack(fill='both', expand=True, pady=(S4, 0))

        # 「最近动过」已移除，保留对象避免其它代码引用出错
        self.recent_head = None
        self.recent_box = tk.Frame(self, bg=th.bg)

    def _section(self, parent, title):
        th = self.theme
        row = tk.Frame(parent, bg=th.bg)
        row.pack(fill='x', pady=(0, 2))
        lbl = label(row, title, th, bold=True, size=F11)
        lbl.pack(side='left')
        return row

    # ---------- 渲染 ----------
    def refresh(self, view=None):
        th = self.theme
        if view is not None:
            self.cat_bar.render(view)

        now = datetime.datetime.now()
        hour = now.hour
        greet = ('凌晨好' if hour < 6 else '早上好' if hour < 11
                 else '中午好' if hour < 14 else '下午好'
                 if hour < 18 else '晚上好')
        self.welcome.configure(text='%s，%s' % (greet, now.strftime('%Y-%m-%d')))

        filtering = bool(self.app.s.states) or bool(self.app.s.query)
        counts = {}
        for t in ALL_TABLES:
            keys = self.kb.by_table.get(t, [])
            if filtering:
                keys = [k for k in keys if self._passes(k)]
            counts[t] = len(keys)
        total = sum(counts.values())

        if filtering:
            all_total = sum(len(self.kb.by_table.get(t, []))
                            for t in ALL_TABLES)
            self.sub.configure(
                text='筛选出 %d 条（共 %d 条）' % (total, all_total),
                fg=th.accent)
        else:
            self.sub.configure(text='共 %d 条素材' % total, fg=th.muted)

        # 导航及页脚计数也随刷新（不依赖本次手写清缓存或另一个刷新入口）。
        render_nav = getattr(self.app, '_render_nav', None)
        if render_nav is not None:
            render_nav()
        self._render_stats(counts)
        self._render_today(now)
        self._render_next(now)
        self._render_empty_hint(total)

    def _render_empty_hint(self, total):
        """库是空的时候，显示「生成演示数据」的入口。"""
        box = getattr(self, '_empty_box', None)
        if box is None:
            return
        if total > 0:
            try:
                box.pack_forget()
            except Exception:
                pass
            return
        try:
            box.pack(fill='x', pady=(0, 12), after=self.sub)
        except Exception:
            pass

    # ---------- 对话：打开 Cherry Studio ----------
    def _open_cherry(self):
        """打开 DeepSeek Harness（它已经连好知识库了）。"""
        import os
        import subprocess
        from tkinter import messagebox

        card = self._dsh_card()

        if self._dsh_exe() is None:
            self._show_copy_dialog('连 DeepSeek Harness', card, None)
            return

        def after_ok():
            try:
                exe = self._dsh_exe()
                subprocess.Popen([exe], cwd=os.path.dirname(exe),
                                 creationflags=getattr(
                                     subprocess, 'DETACHED_PROCESS', 0))
            except Exception as e:
                messagebox.showerror('打开失败', str(e),
                                     parent=self.app.root)

        self._show_copy_dialog('连 DeepSeek Harness', card, after_ok)

    def _dsh_exe(self):
        """找 DeepSeek Harness 的程序。"""
        import os
        cands = [
            r'D:\deepseek\DeepSeek Harness.exe',
        ]
        for key in ('LOCALAPPDATA', 'APPDATA', 'ProgramFiles'):
            d = os.environ.get(key)
            if d:
                cands.append(os.path.join(d, 'DeepSeek Harness',
                                          'DeepSeek Harness.exe'))
                cands.append(os.path.join(d, 'DeepSeekHarness',
                                          'DeepSeek Harness.exe'))
        for c in cands:
            if c and os.path.exists(c):
                return c
        return None

    def _dsh_card(self):
        """DeepSeek Harness 的接入说明（可复制）。"""
        mcp = self._mcp_path() or '知识库_mcp.exe（在安装目录里）'
        return (
            'DeepSeek Harness 已经通过官方 MCP 客户端连上知识库了。\n'
            '在这个对话里可以直接说：\n'
            '\n'
            '  知识库里有多少素材\n'
            '  帮我搜一下关于装修的笔记\n'
            '  记一下：明天下午三点拿体检报告\n'
            '\n'
            '─────────────────────────────\n'
            '如果还没连上，检查这个配置文件：\n'
            '\n'
            '  %%USERPROFILE%%\\.dsh\\profiles\\desktop\\cordis.patch.yml\n'
            '\n'
            '里面要有这一段：\n'
            '\n'
            '- id: mcp-knowledge\n'
            '  name: "@deepseek-ai/dsh-mcp-client"\n'
            '  config:\n'
            '    serverName: knowledge\n'
            '    transport: stdio\n'
            '    command: %s\n'
            '    args: []\n'
            '\n'
            '加完重启 DeepSeek Harness。\n'
            '\n'
            '模型能看到的工具名：\n'
            '  mcp__knowledge__kb_stats\n'
            '  mcp__knowledge__kb_search\n'
            '  mcp__knowledge__kb_list\n'
            '  mcp__knowledge__kb_get\n'
            '  mcp__knowledge__kb_add\n'
            '  mcp__knowledge__kb_remember\n'
            % mcp)

    def _ensure_ollama(self):
        """Ollama 没在跑就启动它。"""
        import os
        import subprocess
        import threading
        import time
        import urllib.request

        def alive():
            try:
                with urllib.request.urlopen(
                        'http://127.0.0.1:11434/api/tags', timeout=2) as r:
                    return bool(r.read())
            except Exception:
                return False

        if alive():
            return

        # 找 ollama app.exe
        cands = [
            os.path.join(os.environ.get('LOCALAPPDATA', ''),
                         'Programs', 'Ollama', 'ollama app.exe'),
            os.path.join(os.environ.get('ProgramFiles', ''),
                         'Ollama', 'ollama app.exe'),
        ]
        app = next((p for p in cands if p and os.path.exists(p)), None)
        if app is None:
            return
        try:
            subprocess.Popen([app],
                             creationflags=getattr(
                                 subprocess, 'DETACHED_PROCESS', 0))
        except Exception:
            return

        # 后台等它起来（最多 15 秒），不阻塞界面
        def wait():
            for _ in range(30):
                time.sleep(0.5)
                if alive():
                    return
        threading.Thread(target=wait, daemon=True).start()

    def _show_copy_dialog(self, title, text, on_ok):
        """带「复制全部」按钮的说明窗。"""
        import tkinter as tk
        from ..theme import FONT, F9, F10, F11, OUTLINE, PRIMARY

        th = self.theme
        win = tk.Toplevel(self.app.root)
        win.title(title)
        win.geometry('720x680')
        win.transient(self.app.root)
        win.configure(bg=th.bg)

        tk.Label(win, text=title, bg=th.bg, fg=th.fg,
                 font=(FONT, F11, 'bold')).pack(anchor='w', padx=16,
                                                pady=(14, 6))

        holder = tk.Frame(win, bg=th.bg)
        holder.pack(fill='both', expand=True, padx=16)

        txt = tk.Text(holder, wrap='word', font=(FONT, F9), bg='#ffffff',
                      fg=th.fg, relief='flat', padx=10, pady=8,
                      highlightthickness=1, highlightbackground=th.line)
        sb = tk.Scrollbar(holder, command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        txt.insert('1.0', text)
        txt.configure(state='normal')

        btns = tk.Frame(win, bg=th.bg)
        btns.pack(fill='x', padx=16, pady=12)

        def copy_all():
            try:
                win.clipboard_clear()
                win.clipboard_append(text)
                hint.configure(text='已复制到剪贴板')
            except Exception:
                pass

        hint = tk.Label(btns, text='', bg=th.bg, fg='#12864a',
                        font=(FONT, F9))
        hint.pack(side='left')

        def ok():
            win.destroy()
            if on_ok:
                on_ok()

        tb.Button(btns, text='取消', bootstyle=OUTLINE,
                  command=win.destroy, cursor='hand2').pack(side='right')
        tb.Button(btns, text='确定并打开', bootstyle=PRIMARY,
                  command=ok, cursor='hand2').pack(side='right', padx=(0, 6))
        tb.Button(btns, text='复制全部', bootstyle=OUTLINE,
                  command=copy_all, cursor='hand2').pack(side='right',
                                                        padx=(0, 6))

        win.grab_set()

    def _mcp_path(self):
        """找出 知识库_mcp.exe 的位置。"""
        import os
        import sys
        # 打包后：exe 旁边
        if getattr(sys, 'frozen', False):
            d = os.path.dirname(sys.executable)
            p = os.path.join(d, '知识库_mcp.exe')
            if os.path.exists(p):
                return p
        # 安装目录
        local = os.environ.get('LOCALAPPDATA', '')
        if local:
            p = os.path.join(local, 'Programs', '知识库', '知识库_mcp.exe')
            if os.path.exists(p):
                return p
        # 源码目录
        d = os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))))
        p = os.path.join(d, 'kb_mcp_server.py')
        if os.path.exists(p):
            return 'python %s' % p
        return ''

    def _make_demo(self):
        """生成演示数据：两个模式 + 六类示例 + 关联。"""
        from tkinter import messagebox
        if self.kb.assets:
            messagebox.showinfo('提示', '库里已经有素材了', parent=self.app.root)
            return
        if not messagebox.askyesno(
                '生成演示数据',
                '会创建两个模式、六类示例素材和它们之间的关联。\n\n继续吗？',
                parent=self.app.root):
            return
        try:
            import kb_seed
            kb_seed.bootstrap(self.kb)
            self.kb.reload()
            self.app.switch_mode(self.kb.mode_list()[0]['id'])
            self.app.refresh()
            messagebox.showinfo('完成', '演示数据已生成。', parent=self.app.root)
        except Exception as e:
            messagebox.showerror('生成失败', str(e), parent=self.app.root)

    def _schedules(self):
        """取所有日程（遵守筛选），返回 [(dt, asset)] 按时间升序。"""
        out = []
        for k in self.kb.by_table.get(T_SCHEDULE, []):
            if not self._passes(k):
                continue
            a = self.kb.assets[k]
            dt = _parse_dt(a.get('time', ''))
            if dt:
                out.append((dt, a))
        out.sort(key=lambda x: x[0])
        return out

    # 首页两个列表每页显示的条数
    # 首页列表每项大概多高、最少显示几条
    HOME_ITEM_H = 38
    HOME_MIN = 3

    def _home_per_page(self, box):
        """按列表区高度算这一页能放几条。"""
        try:
            h = box.winfo_height()
        except Exception:
            h = 0
        if h <= 60:
            try:
                h = box.winfo_reqheight()
            except Exception:
                h = 0
        if h <= 60:
            return 5
        # 扣掉分页条高度，再按每项高度算
        return max(self.HOME_MIN, int((h - 30) // self.HOME_ITEM_H))

    def _render_today(self, now):
        th = self.theme
        today = now.date()
        items = [(dt, a) for dt, a in self._schedules() if dt.date() == today]

        clear(self.today_box)
        if not items:
            label(self.today_box, '今天没有安排', th, size=F9).pack(
                anchor='w', pady=2)
            return
        self._paged_rows(self.today_box, items, 'today', show_date=False)

    def _render_next(self, now):
        th = self.theme
        today = now.date()
        limit = today + datetime.timedelta(days=30)
        items = [(dt, a) for dt, a in self._schedules()
                 if today < dt.date() <= limit]

        clear(self.next_box)
        if not items:
            label(self.next_box, '未来 30 天没有安排', th, size=F9).pack(
                anchor='w', pady=2)
            return
        self._paged_rows(self.next_box, items, 'next', show_date=True)

    def _paged_rows(self, box, items, which, show_date):
        """带分页的列表。which 用来分别记两个列表的页码。"""
        th = self.theme
        size = self._home_per_page(box)
        pages = max(1, (len(items) + size - 1) // size)
        key = '_page_' + which
        cur = min(max(1, getattr(self, key, 1)), pages)
        setattr(self, key, cur)

        # 分页条先占住底部，列表占剩下的空间
        bar = tk.Frame(box, bg=th.bg)
        bar.pack(side='bottom', fill='x', pady=(4, 0))
        rows = tk.Frame(box, bg=th.bg)
        rows.pack(side='top', fill='both', expand=True)

        start = (cur - 1) * size
        for dt, a in items[start:start + size]:
            self._sched_row(rows, dt, a, show_date=show_date)

        if pages <= 1:
            return

        def go(p, k=key):
            setattr(self, k, p)
            self.refresh()

        prev_on = cur > 1
        tk.Button(bar, text='‹', relief='flat', bd=0, bg=th.bg,
                  fg=th.accent if prev_on else '#c3c9d4', font=(FONT, 9),
                  cursor='hand2' if prev_on else 'arrow',
                  command=(lambda: go(cur - 1)) if prev_on
                  else lambda: None).pack(side='left')

        tk.Label(bar, text='%d / %d' % (cur, pages), bg=th.bg,
                 fg=th.muted, font=(FONT, 9)).pack(side='left',
                                                   padx=6)

        nxt_on = cur < pages
        tk.Button(bar, text='›', relief='flat', bd=0, bg=th.bg,
                  fg=th.accent if nxt_on else '#c3c9d4', font=(FONT, 9),
                  cursor='hand2' if nxt_on else 'arrow',
                  command=(lambda: go(cur + 1)) if nxt_on
                  else lambda: None).pack(side='left')

        tk.Label(bar, text='共 %d 条' % len(items), bg=th.bg,
                 fg=th.muted, font=(FONT, 9)).pack(side='right')

    def _sched_row(self, parent, dt, a, show_date):
        th = self.theme
        row = tk.Frame(parent, bg=th.soft, cursor='hand2')
        row.pack(fill='x', pady=1)
        text = dt.strftime('%m-%d %H:%M') if show_date else dt.strftime('%H:%M')
        tk.Label(row, text=text, bg=th.soft, fg=th.accent,
                 font=(FONT, F9, 'bold'), width=11,
                 anchor='w').pack(side='left', padx=(S12, S8), pady=5)
        tk.Label(row, text=a['name'], bg=th.soft, fg=th.fg,
                 font=(FONT, F10), anchor='w').pack(side='left')
        key = a['key']
        for w in (row,) + tuple(row.winfo_children()):
            w.bind('<Button-1>', lambda e, k=key: self.app.open_edit(k))

    def _render_recent(self):
        th = self.theme
        clear(self.recent_box)
        items = [a for a in self.kb.assets.values() if self._passes(a['key'])]
        items.sort(key=lambda a: (a.get('updated_at') or ''), reverse=True)
        items = [a for a in items if a.get('updated_at')][:6]

        if not items:
            label(self.recent_box, '还没有改动记录',
                  th, size=F9).pack(anchor='w', pady=2)
            label(self.recent_box,
                  '（改过或新建的素材会出现在这里）',
                  th, size=F9).pack(anchor='w')
            return
        for a in items:
            row = tk.Frame(self.recent_box, bg=th.bg, cursor='hand2')
            row.pack(fill='x', pady=1)
            bg = TYPE_SOFT.get(a['table'], '#eef1f5')
            fg = TYPE_TEXT.get(a['table'], th.muted)
            tk.Label(row, text=' ' + TABLE_LABEL[a['table']] + ' ', bg=bg,
                     fg=fg, font=(FONT, 8)).pack(side='left', pady=4)
            tk.Label(row, text=a['name'], bg=th.bg, fg=th.fg,
                     font=(FONT, F10), anchor='w').pack(
                side='left', fill='x', expand=True, padx=(S8, 0))
            tk.Label(row, text=human_time(a.get('updated_at')), bg=th.bg,
                     fg=th.muted, font=(FONT, F9)).pack(side='right',
                                                        padx=(0, S8))
            key = a['key']
            for w in (row,) + tuple(row.winfo_children()):
                w.bind('<Button-1>', lambda e, k=key: self.app.open_edit(k))

    def _render_stats(self, counts):
        th = self.theme
        clear(self.stats_row)
        for t in ALL_TABLES:
            cell = tk.Frame(self.stats_row, bg=th.soft, cursor='hand2')
            cell.pack(side='left', fill='x', expand=True, padx=(0, S8))
            inner = tk.Frame(cell, bg=th.soft)
            inner.pack(fill='x', padx=S12, pady=S8)
            top = tk.Frame(inner, bg=th.soft)
            top.pack(fill='x')
            tk.Label(top, text=TYPE_ICON[t], bg=th.soft,
                     font=(FONT, F10)).pack(side='left')
            tk.Label(top, text=str(counts[t]), bg=th.soft,
                     fg=TYPE_TEXT.get(t, th.fg),
                     font=(FONT, 15, 'bold')).pack(side='right')
            label(inner, TABLE_LABEL[t], th, size=F9, bg=th.soft).pack(
                anchor='w', pady=(2, 0))
            for w in (cell, inner, top):
                w.bind('<Button-1>',
                       lambda e, tt=t: self.app.goto(PAGE_OF[tt]))
