# -*- coding: utf-8 -*-
"""素材详情窗口（只读）

双击日程时打开，显示全部字段；底部有「编辑」按钮进真正的编辑表单。
"""
import tkinter as tk

from ..theme import tb, FONT, F9, F10, F11, PRIMARY, OUTLINE, label
from ..widgets import Dialog
import kb_repeat


class DetailDialog(Dialog):
    def _open_file(self, full):
        import os
        import traceback
        try:
            if os.path.isfile(full):
                os.startfile(full)
        except Exception:
            traceback.print_exc()

    def __init__(self, parent, app, key):
        self.app = app
        self.kb = app.kb
        self.key = key
        if key in self.kb.rel:
            self.kb.rel = {k: set(v) for k, v in self.kb.rel.items()}
        a = self.kb.assets.get(key, {})
        super().__init__(parent, app.theme,
                         '详情 · %s' % a.get('name', ''), size='620x640',
                         scroll=True)
        th = app.theme
        b = self.body

        tk.Label(b, text=a.get('name', '（未命名）'), bg=th.bg, fg=th.fg,
                 font=(FONT, 14, 'bold'), anchor='w').pack(fill='x')
        tk.Label(b, text=a.get('type_label', ''), bg=th.bg, fg=th.muted,
                 font=(FONT, F9), anchor='w').pack(fill='x', pady=(2, 12))

        for name, value in self._fields(a):
            row = tk.Frame(b, bg=th.bg)
            row.pack(fill='x', pady=3)
            tk.Label(row, text=name, bg=th.bg, fg=th.muted,
                     font=(FONT, F9), width=8, anchor='w').pack(
                side='left', anchor='n')
            if name == '正文':
                # 正文里可能有 [[引用]]，用能点的渲染
                holder = tk.Frame(row, bg=th.bg)
                holder.pack(side='left', fill='x', expand=True)
                self._render_text(holder, str(value))
            else:
                tk.Label(row, text=str(value), bg=th.bg, fg=th.fg,
                         font=(FONT, F10), anchor='w', justify='left',
                         wraplength=460).pack(side='left', fill='x',
                                              expand=True)

        rels = [self.kb.assets[r] for r in self.kb.rel.get(key, ())
                if r in self.kb.assets]
        if rels:
            tk.Frame(b, bg=th.line, height=1).pack(fill='x', pady=(12, 8))
            tk.Label(b, text='关联（%d）' % len(rels), bg=th.bg,
                     fg=th.muted, font=(FONT, F9, 'bold'),
                     anchor='w').pack(fill='x', pady=(0, 6))

            # 自动换行：一行放不下就另起一行
            wrap = tk.Frame(b, bg=th.bg)
            wrap.pack(fill='x')
            used = 0
            LIMIT = 500
            line = wrap

            def new_line():
                nonlocal line, used
                line = tk.Frame(wrap, bg=th.bg)
                line.pack(fill='x', pady=(1, 1))
                used = 0

            new_line()
            seen = set()
            for r in rels:
                if r['key'] in seen:        # 去重
                    continue
                seen.add(r['key'])
                w = len(r['name']) * 14 + 22
                if used + w > LIMIT and used > 0:
                    new_line()
                chip = tk.Label(line, text=r['name'],
                                bg='#eef4ff', fg=th.accent,
                                font=(FONT, F9), padx=8, pady=2,
                                cursor='hand2')
                chip.pack(side='left', padx=(0, 6), pady=2)
                chip.bind('<Button-1>',
                          lambda e, kk=r['key']: self._open(kk))
                used += w

        self._bar = self.add_buttons([('编辑', self.do_edit, PRIMARY),
                                      ('关闭', self.close, OUTLINE)])

        # 附件多一个「打开文件」
        if a.get('type_label') == '附件' or a.get('path'):
            self._add_open_button(a)

    def _add_open_button(self, a):
        """在按钮行加「打开文件」。"""
        try:
            full = a.get('full') or ''
            if not full:
                import os
                p = a.get('path') or ''
                if p:
                    full = os.path.join(self.kb.attachments_dir(), p)
            if not full:
                return
            # 仍用主题按钮；普通 tk 按钮不接受 bootstyle。
            tb.Button(self._bar, text='打开文件', bootstyle=OUTLINE,
                      command=lambda: self._open_file(full),
                      cursor='hand2').pack(side='left')
        except Exception:
            pass

    def _open_file(self, full):
        import os
        import subprocess
        try:
            if os.path.exists(full):
                os.startfile(full)
        except Exception:
            pass

    def _open(self, key):
        self.close()
        DetailDialog(self.app.root, self.app, key)

    def _render_text(self, parent, text):
        """渲染正文：[[引用]] 变可点，其他保持原样（按行显示）。"""
        import re
        th = self.theme
        pattern = re.compile(r'(\[\[\s+[^\[\]]+?\s+\]\])')

        for line in (text or '').split('\n'):
            if not line.strip():
                tk.Frame(parent, bg=th.bg, height=5).pack(fill='x')
                continue
            row = tk.Frame(parent, bg=th.bg)
            row.pack(fill='x', pady=1)
            pos = 0
            for m in pattern.finditer(line):
                if m.start() > pos:
                    tk.Label(row, text=line[pos:m.start()], bg=th.bg,
                             fg=th.fg, font=(FONT, F10), anchor='w',
                             justify='left').pack(side='left')
                seg = m.group(0)
                name = seg[2:-2].strip()
                target = self._find_note(name)
                lb = tk.Label(
                    row, text=name, bg=th.bg,
                    fg=th.accent if target else th.muted,
                    font=(FONT, F10),
                    cursor='hand2' if target else 'arrow')
                lb.pack(side='left')
                if target:
                    lb.bind('<Button-1>',
                            lambda e, k=target: self._open_note(k))
                pos = m.end()
            if pos < len(line):
                tk.Label(row, text=line[pos:], bg=th.bg, fg=th.fg,
                         font=(FONT, F10), anchor='w',
                         justify='left').pack(side='left')

    def _find_note(self, name):
        """按名字找一条笔记。"""
        for k, a in self.kb.assets.items():
            if a.get("name") == name:
                return k
        return None

    def _open_note(self, key):
        """点引用 → 开详情窗口（任意类型）。"""
        self.close()
        DetailDialog(self.app.root, self.app, key)

    def _fields(self, a):
        out = []
        if a.get('type_label') == '附件':
            meta = '；'.join(x for x in (a['time'], a.get('end_time')) if x)
            if meta:
                out.append(('时间' if a.get('time') else '修改时间', meta))
            if a.get('initial'):
                out.append(('首字母', a['initial']))
        elif a.get('time'):
            out.append(('时间', a['time']))
        if a.get('type_label') != '附件' and a.get('end_time'):
            out.append(('结束时间', a['end_time']))
        if a.get('repeat'):
            out.append(('重复', kb_repeat.describe(a['repeat'])))
        if a.get('repeat_until'):
            out.append(('重复到', a['repeat_until']))
        if a.get('done'):
            out.append(('状态', '已完成'))
        if a.get('result'):
            out.append(('运行结果', str(a['result'])[:500]))
        if a.get('path'):
            out.append(('文件', a['path']))
        if a.get('size'):
            out.append(('大小', '%d B' % a['size']))
        if a.get('updated_at'):
            out.append(('最后修改', a['updated_at']))
        content = (a.get('content') or '').strip()
        out.append(('正文', content if content else '（空）'))
        return out

    def do_edit(self):
        self.close()
        self.app.open_edit(self.key)
