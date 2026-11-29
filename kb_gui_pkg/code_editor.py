# -*- coding: utf-8 -*-
"""界面层 · 代码编辑区

tkinter Text + Pygments 实现语法高亮：
    · 左侧行号
    · 关键字 / 字符串 / 注释 / 数字 上色
    · Tab 缩进、Shift+Tab 反缩进
    · Ctrl+S 保存
没有 Pygments 时自动降级成普通文本框，其余功能不受影响。
"""
import tkinter as tk

from .theme import tb

try:
    from pygments import lex
    from pygments.lexers import get_lexer_by_name
    HAS_PYGMENTS = True
except Exception:
    HAS_PYGMENTS = False

DARK_BG = '#10131a'
DARK_FG = '#d6e4ff'
GUTTER_BG = '#0b0e14'
GUTTER_FG = '#4b5566'
SEL_BG = '#264f78'

# token 类型名 → 颜色（用字符串前缀匹配，避免依赖 pygments 的内部对象）
TOKEN_COLORS = {
    'Token.Comment': '#6272a4',
    'Token.Keyword': '#ff79c6',
    'Token.Literal.String': '#f1fa8c',
    'Token.Literal.Number': '#bd93f9',
    'Token.Name.Builtin': '#8be9fd',
    'Token.Name.Function': '#50fa7b',
    'Token.Name.Class': '#8be9fd',
    'Token.Name.Decorator': '#50fa7b',
    'Token.Operator': '#ff79c6',
    'Token.Punctuation': '#b0b8c8',
}

# 常见后缀 → pygments 语言名
LANG_ALIAS = {
    'py': 'python', 'python': 'python',
    'js': 'javascript', 'javascript': 'javascript',
    'ts': 'typescript', 'json': 'json',
    'sql': 'sql', 'sh': 'bash', 'bash': 'bash',
    'bat': 'bat', 'ps1': 'powershell', 'powershell': 'powershell',
    'html': 'html', 'css': 'css', 'xml': 'xml',
    'java': 'java', 'c': 'c', 'cpp': 'cpp', 'go': 'go', 'rs': 'rust',
    'yaml': 'yaml', 'yml': 'yaml', 'md': 'markdown',
    'text': '', 'txt': '', '': '',
}


def color_of(ttype):
    """给一个 token 类型找颜色：从最具体往上层找。"""
    name = str(ttype)
    while name:
        if name in TOKEN_COLORS:
            return TOKEN_COLORS[name]
        if '.' not in name:
            break
        name = name.rsplit('.', 1)[0]
    return None


class CodeEditor(tk.Frame):
    """代码编辑区：行号 + 语法高亮 + Tab 缩进。"""

    def __init__(self, parent, theme, height=12, lang='python',
                 read_only=False, on_save=None):
        super().__init__(parent, bg=DARK_BG)
        self.theme = theme
        self.lang = LANG_ALIAS.get((lang or '').lower(), lang or '')
        self.on_save = on_save
        self._read_only = read_only
        self._loading = False

        # 行号
        self.gutter = tk.Text(self, width=4, padx=6, takefocus=0, bd=0,
                              bg=GUTTER_BG, fg=GUTTER_FG, relief='flat',
                              font=('Consolas', 10), highlightthickness=0,
                              state='disabled')
        self.gutter.pack(side='left', fill='y')

        # 代码
        self.text = tk.Text(self, wrap='none', undo=True, bd=0, bg=DARK_BG,
                            fg=DARK_FG, insertbackground=DARK_FG,
                            selectbackground=SEL_BG, font=('Consolas', 10),
                            height=height, relief='flat',
                            highlightthickness=0, padx=8, pady=6)
        vsb = tb.Scrollbar(self, orient='vertical', command=self._yview)
        hsb = tb.Scrollbar(self, orient='horizontal', command=self.text.xview)
        self.text.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        hsb.pack(side='bottom', fill='x')
        self.text.pack(side='left', fill='both', expand=True)
        vsb.pack(side='right', fill='y')

        self._config_tags()
        self.lexer = self._make_lexer(self.lang)

        self.text.bind('<KeyRelease>', self._on_key)
        self.text.bind('<Tab>', self._on_tab)
        self.text.bind('<Shift-Tab>', self._on_shift_tab)
        self.text.bind('<Control-s>', self._on_save)
        self.text.bind('<MouseWheel>', self._on_wheel)
        if read_only:
            self.text.configure(state='disabled')

    # ---------- 配置 ----------
    def _config_tags(self):
        for token, color in TOKEN_COLORS.items():
            self.text.tag_configure(self._tag_name(token), foreground=color)

    @staticmethod
    def _tag_name(token):
        return 'tok_' + token.replace('Token.', '').replace('.', '_')

    def _make_lexer(self, lang):
        if not HAS_PYGMENTS or not lang:
            return None
        try:
            return get_lexer_by_name(lang, stripnl=False)
        except Exception:
            return None

    def set_language(self, lang):
        self.lang = LANG_ALIAS.get((lang or '').lower(), lang or '')
        self.lexer = self._make_lexer(self.lang)
        self.highlight()

    # ---------- 读写 ----------
    def get_text(self):
        return self.text.get('1.0', 'end-1c')

    def set_text(self, s):
        self._loading = True
        state = self.text.cget('state')
        self.text.configure(state='normal')
        self.text.delete('1.0', 'end')
        self.text.insert('1.0', s or '')
        self.text.edit_reset()
        self.text.edit_modified(False)
        if state == 'disabled':
            self.text.configure(state='disabled')
        self._loading = False
        self.highlight(force=True)
        self._update_gutter()

    def focus_editor(self):
        if not self._read_only:
            self.text.focus_set()

    # ---------- 高亮 ----------
    def highlight(self, force=False):
        """把所有 token 类型标签清掉，再按当前内容重新上色。"""
        if not self.lexer:
            return
        for token in TOKEN_COLORS:
            self.text.tag_remove(self._tag_name(token), '1.0', 'end')
        src = self.get_text()
        if not src:
            return
        idx = '1.0'
        try:
            for ttype, value in lex(src, self.lexer):
                if not value:
                    continue
                color = color_of(ttype)
                if color:
                    token = self._matched_token(ttype)
                    self.text.tag_add(self._tag_name(token), idx,
                                      self._advance(idx, value))
                idx = self._advance(idx, value)
        except Exception:
            pass
        # 重新上色后光标可能跑到标签边缘，保持可见
        self.text.see('insert')

    @staticmethod
    def _matched_token(ttype):
        name = str(ttype)
        while name:
            if name in TOKEN_COLORS:
                return name
            if '.' not in name:
                break
            name = name.rsplit('.', 1)[0]
        return 'Token.Name'

    def _advance(self, idx, value):
        return self.text.index('%s + %dc' % (idx, len(value)))

    # ---------- 行号 ----------
    def _update_gutter(self):
        lines = int(self.text.index('end-1c').split('.')[0])
        self.gutter.configure(state='normal')
        self.gutter.delete('1.0', 'end')
        self.gutter.insert('1.0', '\n'.join(str(i) for i in range(1, lines + 1)))
        self.gutter.configure(state='disabled')
        self.gutter.yview_moveto(self.text.yview()[0])

    # ---------- 事件 ----------
    def _on_key(self, _e=None):
        if self._loading:
            return
        self.highlight()
        self._update_gutter()

    def _on_save(self, _e=None):
        if self.on_save:
            self.on_save(self.get_text())
        return 'break'

    def _on_wheel(self, e):
        self.text.yview_scroll(int(-e.delta / 120), 'units')
        self.gutter.yview_moveto(self.text.yview()[0])
        return 'break'

    def _yview(self, *args):
        self.text.yview(*args)
        self.gutter.yview_moveto(self.text.yview()[0])

    # ---------- 缩进 ----------
    def _on_tab(self, _e=None):
        try:
            if self.text.tag_ranges('sel'):
                self._indent_selection(+1)
            else:
                self.text.insert('insert', '    ')
        except Exception:
            pass
        self.highlight()
        return 'break'

    def _on_shift_tab(self, _e=None):
        self._indent_selection(-1)
        self.highlight()
        return 'break'

    def _indent_selection(self, direction):
        try:
            first = int(self.text.index('sel.first').split('.')[0])
            last = int(self.text.index('sel.last').split('.')[0])
        except Exception:
            first = last = int(self.text.index('insert').split('.')[0])
        for ln in range(first, last + 1):
            if direction > 0:
                self.text.insert('%d.0' % ln, '    ')
            else:
                head = self.text.get('%d.0' % ln, '%d.4' % ln)
                strip = len(head) - len(head.lstrip(' '))
                if strip:
                    self.text.delete('%d.0' % ln, '%d.%d' % (ln, strip))
