# -*- coding: utf-8 -*-
"""界面层 · 主题与公共常量

设计规范：
    留白  4 / 8 / 12 / 16 / 24（统一节奏，不再随手写 6、10）
    字号  9 辅助 · 10 正文 · 11 小标题 · 14 标题 · 20 大标题
    圆角  卡片 8 · 标签 14（胶囊）
    配色  冷灰底 + 白卡片 + 一个主色
"""
import tkinter as tk

try:
    import ttkbootstrap as tb
    from ttkbootstrap.constants import (PRIMARY, SECONDARY, SUCCESS, DANGER,
                                        INFO, LIGHT, OUTLINE, LINK)
    HAS_TB, TB_IMPORT_ERR = True, ''
except Exception as _e:
    import traceback as _trace
    import tkinter.ttk as tb
    HAS_TB = False
    TB_IMPORT_ERR = '%s: %s\n%s' % (type(_e).__name__, _e, _trace.format_exc())
    PRIMARY = SECONDARY = SUCCESS = DANGER = INFO = LIGHT = OUTLINE = LINK = ''

from kb_core import (ST_NONE, ST_INTER, ST_UNION, ST_EXCL,
                     T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN,
                     T_ATTACH,
                     TABLE_LABEL)

FONT = 'Microsoft YaHei UI'
THEME = 'cosmo'
ALL_TABLES = (T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN)

# ---------- 间距 ----------
S4, S8, S12, S16, S24 = 4, 8, 12, 16, 24

# ---------- 字号 ----------
F9, F10, F11, F14, F20 = 9, 10, 11, 14, 20
F8 = 9  # 兼容旧代码：本主题没有 8pt 字体常量，使用最小字号

# 四态 → 样式名
STATE_STYLE = {ST_NONE: LIGHT, ST_INTER: PRIMARY,
               ST_UNION: SUCCESS, ST_EXCL: DANGER}
STATE_DIM = {ST_NONE: SECONDARY, ST_INTER: PRIMARY,
             ST_UNION: SUCCESS, ST_EXCL: DANGER}

# 类型 → ttkbootstrap 配色名
TYPE_STYLE = {T_ITEM: 'info', T_NOTE: 'warning', T_SCHEDULE: 'danger',
              T_EXPERIENCE: 'success', T_RUN: 'secondary'}

# 类型 → 浅色底 + 深色字（徽章）
TYPE_SOFT = {T_ITEM: '#e8efff', T_NOTE: '#fff4e0', T_SCHEDULE: '#ffeaea',
             T_EXPERIENCE: '#e6f7ee', T_RUN: '#eef1f6',
             'attach': '#fff0e6'}
TYPE_TEXT = {T_ITEM: '#2563eb', T_NOTE: '#b45309', T_SCHEDULE: '#c92a2a',
             T_EXPERIENCE: '#0f7b3e', T_RUN: '#4b5563',
             'attach': '#b45309'}

# 侧边栏图标
TYPE_ICON = {T_ITEM: '●', T_NOTE: '📝', T_SCHEDULE: '📅',
             T_EXPERIENCE: '📖', T_RUN: '⚡', 'attach': '📎'}
HOME_ICON = '🏠'


class Theme:
    """主题色。全部集中在这里取，改配色只改这一个类。"""

    def __init__(self):
        def c(name, fb):
            if not HAS_TB:
                return fb
            try:
                return tb.Style().colors.get(name, fb)
            except Exception:
                return fb

        self.bg = c('bg', '#ffffff')            # 窗口底 / 卡片
        self.fg = c('fg', '#1a1f2b')            # 正文
        self.muted = c('secondary', '#8b94a3')  # 次要文字
        self.odd = '#f7f9fc'                     # 斑马纹行
        self.soft = '#f2f5f9'                    # 浅色块（侧边栏、条件条）
        self.canvas_bg = '#eef1f6'               # 窗口背景（卡片浮在上面）
        self.accent = c('primary', '#2f6fed')
        self.line = '#e3e8ef'                    # 分割线
        self.danger = c('danger', '#b42318')
        self.hover = '#e9eef7'
        self.type_fg = dict(TYPE_TEXT)

    def label_font(self, size=F10, bold=False):
        return (FONT, size, 'bold' if bold else 'normal')


def label(parent, text, theme, bold=False, size=F9, fg=None, bg=None, **kw):
    return tk.Label(parent, text=text, bg=bg or theme.bg,
                    fg=fg or (theme.fg if bold else theme.muted),
                    font=(FONT, size, 'bold' if bold else 'normal'), **kw)


def badge(parent, text, table, theme, bg=None):
    """类型徽章：浅色胶囊 + 深色字。"""
    return tk.Label(parent, text=text, bg=TYPE_SOFT.get(table, '#eef1f5'),
                    fg=theme.type_fg.get(table, '#5b6472'),
                    font=(FONT, 8), padx=6, pady=1)


def clear(container):
    for w in container.winfo_children():
        w.destroy()


def make_row(parent, bg):
    row = tk.Frame(parent, bg=bg)
    row.pack(fill='x', pady=2)
    return row


def hsep(parent, theme, padx=0, pady=0):
    """1 像素分割线。"""
    f = tk.Frame(parent, bg=theme.line, height=1)
    f.pack(fill='x', padx=padx, pady=pady)
    return f


def vsep(parent, theme, pady=0):
    return tk.Frame(parent, bg=theme.line, width=1)
