# -*- coding: utf-8 -*-
"""数据管理弹窗：备份 / 恢复 / 自动备份"""
import os
import time
import tkinter as tk
from tkinter import filedialog

from ..theme import tb, FONT, F9, PRIMARY, OUTLINE, label
from ..widgets import Dialog
import kb_backup


class DataDialog(Dialog):
    """数据备份与恢复。"""

    def __init__(self, parent, app):
        self.app, self.kb = app, app.kb
        self.bk_dir = kb_backup.default_backup_dir(self.kb)
        super().__init__(parent, app.theme, '数据管理', size='700x600')
        th = app.theme

        # 顶部：当前库信息
        info = tk.Frame(self.body, bg=th.soft)
        info.pack(fill='x', pady=(0, 12))
        inner = tk.Frame(info, bg=th.soft)
        inner.pack(fill='x', padx=14, pady=10)
        tk.Label(inner, text='当前数据', bg=th.soft, fg=th.muted,
                 font=(FONT, F9)).pack(anchor='w')
        tk.Label(inner, text=self.kb.path.replace('\\', ' / '),
                 bg=th.soft, fg=th.fg, font=(FONT, F9)).pack(anchor='w')
        st = os.stat(self.kb.path) if os.path.exists(self.kb.path) else None
        size_txt = '%.1f KB' % (st.st_size / 1024) if st else '—'
        tk.Label(inner,
                 text='%d 条素材 · %d 条关联 · 文件 %s'
                      % (len(self.kb.assets), len(self.kb._rel_rows), size_txt),
                 bg=th.soft, fg=th.muted, font=(FONT, F9)).pack(anchor='w',
                                                                pady=(4, 0))

        # 操作按钮
        ops = tk.Frame(self.body, bg=th.bg)
        ops.pack(fill='x', pady=(0, 12))
        tb.Button(ops, text='备份到现在…', bootstyle=PRIMARY,
                  command=self.do_backup).pack(side='left')
        tb.Button(ops, text='从备份恢复…', bootstyle=OUTLINE,
                  command=self.do_restore).pack(side='left', padx=(8, 0))
        tb.Button(ops, text='立即自动备份', bootstyle=OUTLINE,
                  command=self.do_auto).pack(side='left', padx=(8, 0))
        tb.Button(ops, text='修复：重建演示数据', bootstyle=OUTLINE,
                  command=self.do_reseed).pack(side='left', padx=(8, 0))

        # 自动备份设置
        cfg = tk.Frame(self.body, bg=th.bg)
        cfg.pack(fill='x', pady=(0, 8))
        self.auto_var = tk.BooleanVar(value=False)
        tb.Checkbutton(cfg, text='启动时自动备份（保留最近 10 份）',
                       variable=self.auto_var,
                       bootstyle='round-toggle',
                       command=self.toggle_auto).pack(side='left')
        self.auto_lbl = label(cfg, '', th, size=F9)
        self.auto_lbl.pack(side='left', padx=(10, 0))

        # 备份列表
        label(self.body, '本地自动备份（%s）' % self.bk_dir.replace('\\', ' / '),
              th, size=F9).pack(anchor='w', pady=(6, 4))

        box = tk.Frame(self.body, bg=th.soft)
        box.pack(fill='both', expand=True)
        self.listbox = tk.Listbox(box, bg=th.soft, fg=th.fg,
                                  font=(FONT, F9), relief='flat',
                                  activestyle='none',
                                  selectbackground=th.accent,
                                  selectforeground='#ffffff',
                                  highlightthickness=0)
        sb = tb.Scrollbar(box, orient='vertical', command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.pack(side='left', fill='both', expand=True, padx=10,
                          pady=8)
        sb.pack(side='right', fill='y')

        self.add_buttons([('关闭', self.close, OUTLINE)])
        self.refresh_list()

    # ---------- 列表 ----------
    def refresh_list(self):
        self.listbox.delete(0, 'end')
        self._backups = kb_backup.list_backups(self.bk_dir)
        if not self._backups:
            self.listbox.insert('end', '（还没有自动备份）')
            return
        for b in self._backups:
            t = time.strftime('%Y-%m-%d %H:%M', time.localtime(b['mtime']))
            self.listbox.insert('end', '%s    %.1f KB'
                                % (t, b['size'] / 1024))

    def selected_backup(self):
        sel = self.listbox.curselection()
        if not sel or not self._backups:
            return None
        i = sel[0]
        return self._backups[i] if i < len(self._backups) else None

    # ---------- 操作 ----------
    def do_backup(self):
        from tkinter import messagebox
        path = filedialog.asksaveasfilename(
            parent=self.win, title='保存备份',
            defaultextension='.db',
            initialfile='知识库备份_%s.db' % time.strftime('%Y%m%d'),
            filetypes=[('数据库备份', '*.db'), ('全部文件', '*.*')])
        if not path:
            return
        try:
            kb_backup.backup(self.kb, path)
        except Exception as e:
            messagebox.showerror('备份失败', str(e), parent=self.win)
            return
        messagebox.showinfo('备份完成', '已备份到：\n%s' % path,
                            parent=self.win)

    def do_restore(self):
        from tkinter import messagebox
        # 可以从本地备份列表选，也可以选外部文件
        path = None
        b = self.selected_backup()
        if b:
            if not messagebox.askyesno(
                    '确认恢复',
                    '用这个备份覆盖当前数据？\n\n%s\n\n'
                    '当前数据会先自动另存一份。' % b['path'],
                    parent=self.win):
                return
            path = b['path']
        else:
            path = filedialog.askopenfilename(
                parent=self.win, title='选择备份文件',
                filetypes=[('数据库备份', '*.db'), ('全部文件', '*.*')])
            if not path:
                return
        self._restore(path)

    def _restore(self, path):
        from tkinter import messagebox
        okd, msg = kb_backup.restore(self.kb, path)
        if not okd:
            messagebox.showerror('恢复失败', msg, parent=self.win)
            return
        messagebox.showinfo('恢复完成', msg + '\n\n界面即将刷新。',
                            parent=self.win)
        self.close()
        self.app.reload_kb()

    def do_auto(self):
        from tkinter import messagebox
        try:
            path, removed = kb_backup.auto_backup(self.kb, self.bk_dir)
        except Exception as e:
            messagebox.showerror('自动备份失败', str(e), parent=self.win)
            return
        self.refresh_list()
        messagebox.showinfo(
            '已完成',
            '已备份到：\n%s' % path + ('\n（清理了 %d 个旧备份）' % removed
                                       if removed else ''),
            parent=self.win)

    def do_reseed(self):
        """修复：如果库里没有模式（空库或被破坏），重建演示数据。"""
        from tkinter import messagebox
        import kb_seed
        if kb_seed.is_empty(self.kb):
            okd = kb_seed.bootstrap(self.kb)
            if okd:
                messagebox.showinfo(
                    '已重建',
                    '演示数据已写入。\n\n'
                    '素材 %d 条 · 模式 %d 个'
                    % (len(self.kb.assets), len(self.kb.mode_list())),
                    parent=self.win)
                self.close()
                self.app.reload_kb()
            else:
                messagebox.showerror('重建失败', '无法写入数据',
                                     parent=self.win)
        else:
            messagebox.showinfo(
                '不需要重建',
                '库里已有 %d 个模式、%d 条素材，无需重建。\n\n'
                '如果一级分类不对，请点筛选栏的「+ 编辑」重新设置。'
                % (len(self.kb.mode_list()), len(self.kb.assets)),
                parent=self.win)

    def toggle_auto(self):
        """启动时自动备份开关（存在库的 meta 里）。"""
        val = '1' if self.auto_var.get() else '0'
        try:
            self.kb._meta_con().execute(
                "INSERT INTO kb_meta.kb_meta(k, v) VALUES('auto_backup', ?)"
                " ON CONFLICT(k) DO UPDATE SET v=excluded.v", (val,))
            self.kb._meta_con().commit()
        except Exception as e:
            # 保存失败要说出来，别让界面显示的和实际不一致
            self.auto_lbl.configure(text='保存失败', fg='#c92a2a')
            from tkinter import messagebox
            messagebox.showwarning('设置没保存',
                                   '自动备份设置没写进数据库：\n%s' % e,
                                   parent=self.win)
            return
        self.auto_lbl.configure(text='已开启' if val == '1' else '已关闭',
                                fg=self.theme.muted)


def auto_backup_on_start(kb):
    """启动时调用：如果开了自动备份，就备份一次。"""
    try:
        row = kb._meta_con().execute(
        "SELECT v FROM kb_meta.kb_meta WHERE k='auto_backup'").fetchone()
        if not row or row[0] != '1':
            return None
    except Exception:
        return None
    try:
        folder = kb_backup.default_backup_dir(kb)
        path, _ = kb_backup.auto_backup(kb, folder)
        return path
    except Exception:
        return None
