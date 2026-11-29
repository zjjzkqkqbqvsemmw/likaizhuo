# -*- coding: utf-8 -*-
"""知识库 · 界面包

    from kb_gui_pkg import App, create_root, main

模块：
    theme      主题色、样式名、label/badge 等小工具
    widgets    HScroll（横向滚动）、Dialog（弹窗骨架）
    dnd        拖放支持（可选）
    app        主窗口
    dialogs    五个业务弹窗
"""
import os
import sys
import tkinter as tk

from .theme import (HAS_TB, TB_IMPORT_ERR, THEME, Theme,
                    label, badge, clear, make_row)
from .widgets import HScroll, Dialog
from .app import App

__all__ = ['App', 'create_root', 'main', 'Theme', 'HScroll', 'Dialog',
           'label', 'badge', 'clear', 'make_row', 'lib_dirs',
           'HAS_TB', 'TB_IMPORT_ERR']


def lib_dirs():
    """ttkbootstrap / tkinterdnd2 可能所在的位置。"""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dirs = []
    meipass = getattr(sys, '_MEIPASS', None)
    if meipass:
        dirs += [meipass, os.path.join(meipass, '_libs')]
    exe_dir = os.path.dirname(sys.executable)
    dirs += [os.path.join(exe_dir, '_internal'),
             os.path.join(exe_dir, '_libs'),
             os.path.join(here, '_libs')]
    return [d for d in dirs if os.path.isdir(d)]


def icon_path():
    """程序图标的绝对路径；找不到返回 None。"""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    meipass = getattr(sys, '_MEIPASS', None)
    exe_dir = os.path.dirname(sys.executable)
    for d in [meipass, exe_dir, os.path.join(exe_dir, '_internal'), here]:
        if not d:
            continue
        p = os.path.join(d, 'icon.ico')
        if os.path.exists(p):
            return p
    return None


def apply_icon(root):
    """给窗口设置图标（标题栏 + 任务栏）。"""
    p = icon_path()
    if not p:
        return
    try:
        root.iconbitmap(default=p)
    except Exception:
        try:
            root.iconbitmap(p)
        except Exception:
            pass


def create_root():
    """建根窗口：优先 ttkbootstrap，其次 tkinterdnd2，最后普通 tk。"""
    from .theme import tb
    root = None
    if HAS_TB:
        try:
            root = tb.Window(themename=THEME)
        except Exception:
            root = None
    if root is None:
        from .dnd import HAS_DND, DND
        if HAS_DND:
            try:
                root = DND.TkinterDnD.Tk()
            except Exception:
                root = None
    if root is None:
        root = tk.Tk()
    apply_icon(root)
    return root


def main():
    from tkinter import messagebox
    import kb_core

    log_path = os.path.join(kb_core.APP_DIR, '_kb_error.log')
    try:
        if os.path.exists(log_path):
            os.remove(log_path)
    except OSError:
        pass

    def log_exc(t, e, tb_):
        import traceback
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write('---- %s ----\n' % t.__name__)
            traceback.print_exception(t, e, tb_, file=f)
        sys.__excepthook__(t, e, tb_)

    sys.excepthook = log_exc
    try:
        if not HAS_TB:
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror(
                '知识库 · 启动失败',
                '缺少 ttkbootstrap 组件，界面无法启动。\n\n'
                '查找过的位置：\n  ' + '\n  '.join(lib_dirs() or ['（无）']) +
                '\n\n详细错误：\n' + (TB_IMPORT_ERR or '(无)'))
            r.destroy()
            return
        root = create_root()
        App(root)
        root.mainloop()
    except Exception:
        import traceback
        with open(log_path, 'a', encoding='utf-8') as f:
            traceback.print_exc(file=f)
        raise
