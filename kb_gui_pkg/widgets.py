# -*- coding: utf-8 -*-
"""界面层 · 可复用组件"""
import tkinter as tk

from .theme import (tb, FONT,
                    STATE_STYLE, STATE_DIM, S4)


def add_edit_menu(widget):
    """给 Entry / Text 加右键菜单：复制、剪切、粘贴、全选。

    Tkinter 默认没有右键菜单，粘贴只能靠 Ctrl+V。
    这个函数在控件上挂一个右键菜单，整个程序通用。
    """
    menu = tk.Menu(widget, tearoff=0)
    menu.add_command(label='复制',
                     command=lambda: widget.event_generate('<<Copy>>'))
    menu.add_command(label='剪切',
                     command=lambda: widget.event_generate('<<Cut>>'))
    menu.add_command(label='粘贴',
                     command=lambda: widget.event_generate('<<Paste>>'))
    menu.add_separator()

    def select_all():
        try:
            widget.tag_add('sel', '1.0', 'end-1c')
            widget.mark_set('insert', 'end-1c')
        except tk.TclError:
            widget.selection_range(0, 'end')
            widget.icursor('end')

    menu.add_command(label='全选', command=select_all)

    def popup(event):
        menu.tk_popup(event.x_root, event.y_root)
        return 'break'

    widget.bind('<Button-3>', popup)
    return menu


def bind_edit_menu_recursive(root):
    """给一棵控件树里所有的 Entry / Text / Combobox 挂上右键菜单。

    表单建完后调一次即可。
    """
    def walk(w):
        cls = w.winfo_class()
        if cls in ('Entry', 'Text', 'TEntry', 'TCombobox', 'Spinbox'):
            try:
                add_edit_menu(w)
            except Exception:
                pass
        for c in w.winfo_children():
            walk(c)

    walk(root)


class Tooltip:
    """鼠标悬停时在鼠标下方弹出的小提示。

    用法：
        tip = Tooltip(widget, get_text)
        tip.update_text('新的提示')     # 状态变了以后刷新
    get_text 可以是字符串或返回字符串的函数。
    """

    DELAY = 380         # 悬停多久才显示（毫秒）

    def __init__(self, widget, text, bg='#2b2f36', fg='#ffffff'):
        self.widget = widget
        self._text = text
        self.bg = bg
        self.fg = fg
        self._win = None
        self._after_id = None

        widget.bind('<Enter>', self._on_enter, add='+')
        widget.bind('<Leave>', self._on_leave, add='+')
        widget.bind('<ButtonPress>', self._on_leave, add='+')

    # ---------- 文本 ----------
    def update_text(self, text):
        self._text = text
        # 正在显示的话，立刻换成新文字
        if self._win is not None and self._win.winfo_exists():
            self._build(self._win)

    def get(self):
        return self._text() if callable(self._text) else self._text

    # ---------- 事件 ----------
    def _on_enter(self, _e=None):
        self._cancel()
        self._after_id = self.widget.after(self.DELAY, self._show)

    def _on_leave(self, _e=None):
        self._cancel()
        self._hide()

    def _cancel(self):
        if self._after_id is not None:
            try:
                self.widget.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _show(self):
        text = self.get()
        if not text:
            return
        try:
            x = self.widget.winfo_rootx() + 8
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        except Exception:
            return

        if self._win is None or not self._win.winfo_exists():
            self._win = tk.Toplevel(self.widget)
            self._win.wm_overrideredirect(True)     # 无标题栏
            self._win.wm_attributes('-topmost', True)
        self._build(self._win)
        self._win.wm_geometry('+%d+%d' % (x, y))
        self._win.deiconify()

    def _build(self, win):
        for c in win.winfo_children():
            c.destroy()
        tk.Label(win, text=self.get(), bg=self.bg, fg=self.fg,
                 font=(FONT, 9), padx=10, pady=5,
                 justify='left').pack()

    def _hide(self):
        if self._win is not None and self._win.winfo_exists():
            self._win.withdraw()


class Chip(tk.Canvas):
    """圆角胶囊标签。

    state  : 四态（决定配色）
    on_click: 点击回调
    size   : 'md' 正文标签 / 'sm' 展开行里的小标签
    tip    : 悬停提示文字（字符串或返回字符串的函数）
    """

    #: 状态 → (名字, 说明, 点一下变成的状态名)
    STATE_INFO = {
        0: ('未选', '当前未选中，不受这个标签影响', '交集'),
        1: ('交集', '当前为交集（必须同时满足）', '并集'),
        2: ('并集', '当前为并集（满足其一即可）', '补集'),
        3: ('补集', '当前为补集（排除这类）', '未选'),
    }

    @classmethod
    def state_tip(cls, name, state):
        """生成「当前为 X，再点一下变 Y」的提示。"""
        cur, _desc, nxt = cls.STATE_INFO.get(state, cls.STATE_INFO[0])
        return '%s：%s\n再点一下 → %s' % (name, cur, nxt)

    PAD = {'md': (12, 6), 'sm': (9, 4)}
    FS = {'md': 10, 'sm': 9}

    def __init__(self, parent, text, state, on_click, bg, size='md',
                 badge='', tip=None):
        self.state = state
        self.on_click = on_click
        self.text = text + (' ' + badge if badge else '')
        self._tip_text = tip
        self.px, self.py = self.PAD[size]
        self.fs = self.FS[size]

        import tkinter.font as tkfont
        f = tkfont.Font(root=parent, family=FONT, size=self.fs,
                        weight='bold' if state else 'normal')
        w = f.measure(self.text) + self.px * 2
        h = f.metrics('linespace') + self.py * 2

        super().__init__(parent, width=w, height=h, bg=bg,
                         highlightthickness=0, bd=0, cursor='hand2')
        self._cw, self._ch = w, h
        self._bg_parent = bg
        self._draw()

        self.bind('<Button-1>', lambda e: self.on_click())
        self.bind('<Enter>', lambda e: self._draw(hover=True))
        self.bind('<Leave>', lambda e: self._draw(hover=False))

        # 悬停提示：说明当前状态和点一下会变成什么
        self.tooltip = None
        if self._tip_text is not None:
            self.tooltip = Tooltip(self, self._tip_text)

        # 用来做「同一批标签只更新状态、不重建」的比对
        self.name = text

    def set_state(self, state, badge=None):
        """只改状态/角标并重画，不重建控件（比重新创建快很多）。"""
        changed = False
        if getattr(self, 'state', None) != state:
            self.state = state
            tip = self.STATE_INFO.get(state, self.STATE_INFO[0])
            self._tip_text = '%s：%s\n再点一下 → %s' % (self.name, tip[0],
                                                        tip[2])
            if self.tooltip is not None:
                self.tooltip.update_text(self._tip_text)
            changed = True
        if badge is not None:
            full = self.name + (' ' + badge if badge else '')
            if full != self.text:
                self.text = full
                import tkinter.font as tkfont
                f = tkfont.Font(root=self, family=FONT, size=self.fs,
                                weight='bold' if state else 'normal')
                w = f.measure(self.text) + self.px * 2
                h = f.metrics('linespace') + self.py * 2
                self._cw, self._ch = w, h
                self.configure(width=w, height=h)
                changed = True
        if changed:
            try:
                self._draw()
            except Exception:
                pass

    def set_tip(self, text):
        """更新悬停提示。"""
        self._tip_text = text
        if self.tooltip is not None:
            self.tooltip.update_text(text)
        elif text:
            self.tooltip = Tooltip(self, text)

    # ---------- 颜色 ----------
    def _colors(self, hover=False):
        if self.state:
            base = {1: ('#2563eb', '#ffffff'),
                    2: ('#12864a', '#ffffff'),
                    3: ('#c92a2a', '#ffffff')}.get(self.state,
                                                   ('#2563eb', '#ffffff'))
            return base[0], base[1], base[0]
        if hover:
            return '#eaf0fb', '#1a1f2b', '#c7d5ee'
        return '#ffffff', '#3a4150', '#dbe1ea'

    def _draw(self, hover=False):
        fill, fg, line = self._colors(hover)
        self.delete('all')
        r = self._ch / 2
        pts = _round_rect(0.5, 0.5, self._cw - 0.5, self._ch - 0.5, r)
        self.create_polygon(pts, smooth=True, fill=fill, outline=line,
                            width=1)
        self.create_text(self._cw / 2, self._ch / 2, text=self.text,
                         font=(FONT, self.fs), fill=fg)


def _round_rect(x1, y1, x2, y2, r):
    return [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]


class HScroll(tk.Frame):
    """横向滚动容器：内容一行平铺，放不下时可以左右滚。

    内容放进 self.body。
    """

    STEP = 18      # 一格滚轮横向移动的像素

    def __init__(self, parent, bg, height=40):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0,
                                height=height)
        self.sb = tb.Scrollbar(self, orient='horizontal',
                               command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=self._on_scroll)
        self.canvas.pack(fill='both', expand=True)
        self.body = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.body,
                                              anchor='nw')
        self.body.bind('<Configure>', self._sync)
        self.canvas.bind('<Configure>', lambda e: self._refresh_sb())
        for w in (self.canvas, self.body):
            w.bind('<MouseWheel>', self._wheel)
            w.bind('<Shift-MouseWheel>', self._wheel)
        self._sb_visible = False

    def _sync(self, _e=None):
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))
        self._refresh_sb()

    def _refresh_sb(self):
        bbox = self.canvas.bbox('all')
        need = bool(bbox) and (bbox[2] - bbox[0]) > self.canvas.winfo_width() + 1
        if need and not self._sb_visible:
            self.sb.pack(fill='x', side='bottom')
            self._sb_visible = True
        elif not need and self._sb_visible:
            self.sb.pack_forget()
            self._sb_visible = False

    def _on_scroll(self, first, last):
        self.sb.set(first, last)

    def _wheel(self, e):
        """滚轮横向移动，一格约 18 像素。"""
        delta = e.delta
        notches = (delta / 120.0 if abs(delta) >= 120
                   else (1 if delta > 0 else -1))
        move = -notches * self.STEP
        bbox = self.canvas.bbox('all')
        total = (bbox[2] - bbox[0]) if bbox else 1
        if total:
            cur = self.canvas.xview()[0]
            self.canvas.xview_moveto(max(0.0, min(1.0, cur + move / total)))
        return 'break'

    def bind_wheel_to_children(self):
        for w in self.body.winfo_children():
            w.bind('<MouseWheel>', self._wheel)
            w.bind('<Shift-MouseWheel>', self._wheel)
            for c in w.winfo_children():
                c.bind('<MouseWheel>', self._wheel)
                c.bind('<Shift-MouseWheel>', self._wheel)

    def clear(self):
        for w in self.body.winfo_children():
            w.destroy()
        self._sync()

    def finish(self):
        """内容加完后调用：更新滚动范围、绑滚轮。"""
        self.update_idletasks()
        self._sync()
        self.bind_wheel_to_children()
        return self


def install_wheel_router(root):
    """全局竖向滚轮路由：鼠标在滚动区任意子控件上都能滚动该区域。

    需要滚动的内容框上设 ``_wheel_canvas = canvas``；子控件不用逐个绑。
    自带滚轮处理的部件（如 HScroll/Text）会先返回 'break'，不会被抢。
    """
    if getattr(root, '_kb_wheel_router_installed', False):
        return
    root._kb_wheel_router_installed = True

    def _handler(e):
        try:
            w = root.winfo_containing(e.x_root, e.y_root)
        except Exception:
            w = None
        while w is not None:
            cv = getattr(w, '_wheel_canvas', None)
            if cv is not None:
                try:
                    if not cv.winfo_exists():
                        return None
                    delta = e.delta
                    if abs(delta) >= 120:
                        steps = int(round(-delta / 120.0))
                    else:
                        steps = -1 if delta > 0 else 1
                    if steps:
                        cv.yview_scroll(steps, 'units')
                    return 'break'
                except Exception:
                    return None
            w = getattr(w, 'master', None)
        return None

    root.bind_all('<MouseWheel>', _handler, add='+')


class Dialog:
    """弹窗骨架：标题栏 + 正文 + 底部按钮条。"""

    def __init__(self, parent, theme, title, size='680x600', scroll=False):
        self.theme = theme
        self.win = tk.Toplevel(parent)
        self.win.title(title)
        self.win.geometry(size)
        self.win.minsize(460, 380)
        self.win.transient(parent)
        self.win.grab_set()
        self.win.configure(bg=theme.bg)
        self.win.columnconfigure(0, weight=1)
        self.win.rowconfigure(1, weight=1)

        self.head = tk.Frame(self.win, bg=theme.bg)
        self.head.grid(row=0, column=0, sticky='ew', padx=16, pady=(14, 6))

        if scroll:
            holder = tk.Frame(self.win, bg=theme.bg)
            holder.grid(row=1, column=0, sticky='nsew', padx=16)
            self.canvas = tk.Canvas(holder, bg=theme.bg,
                                    highlightthickness=0, bd=0)
            vsb = tb.Scrollbar(holder, orient='vertical',
                               command=self.canvas.yview)
            self.canvas.configure(yscrollcommand=vsb.set)
            self.canvas.pack(side='left', fill='both', expand=True)
            vsb.pack(side='right', fill='y')
            self.body = tk.Frame(self.canvas, bg=theme.bg)
            self._win = self.canvas.create_window((0, 0), window=self.body,
                                                  anchor='nw')
            self.body.bind('<Configure>', self._sync_scroll)
            self.canvas.bind('<Configure>', lambda e:
                             self.canvas.itemconfigure(self._win, width=e.width))

            def wheel(e):
                self.canvas.yview_scroll(int(-e.delta / 120), 'units')
                return 'break'

            self._wheel = wheel
            self.canvas.bind('<MouseWheel>', wheel)
            # 内容重画后（比如 build() 清空重建），重新把所有子控件的滚轮接上
            self.body.bind('<Configure>', self._rebind_wheel, add='+')
        else:
            self.body = tk.Frame(self.win, bg=theme.bg)
            self.body.grid(row=1, column=0, sticky='nsew', padx=16)

        self.win.bind('<Escape>', lambda e: self.close())

    def _sync_scroll(self, _e=None):
        self.canvas.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))

    def _rebind_wheel(self, _e=None):
        """内容变动后，把滚轮事件接到所有新子控件上。"""
        self._sync_scroll()
        if not hasattr(self, '_wheel'):
            return

        def walk(w):
            try:
                w.bind('<MouseWheel>', self._wheel)
                w.bind('<Shift-MouseWheel>', self._wheel)
            except Exception:
                pass
            for c in w.winfo_children():
                walk(c)

        walk(self.body)

    def add_buttons(self, buttons, row=2):
        """buttons: [(文字, 回调, 样式), ...]，从右往左摆。"""
        th = self.theme
        bar = tk.Frame(self.win, bg=th.bg)
        bar.grid(row=row, column=0, sticky='ew', padx=16, pady=12)
        for text, cmd, style in buttons:
            tb.Button(bar, text=text, bootstyle=style,
                      command=cmd or self.close).pack(side='right',
                                                      padx=(8, 0))
        # 表单里的输入框统一挂右键菜单（复制/粘贴/全选）
        bind_edit_menu_recursive(self.win)
        return bar

    def close(self):
        self.win.destroy()
