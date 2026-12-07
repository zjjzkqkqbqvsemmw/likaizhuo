# -*- coding: utf-8 -*-
"""知识库 · 启动入口

真正的界面在 kb_gui_pkg 包里：
    theme      主题色与样式
    widgets    可复用组件
    dnd        拖放支持
    app        主窗口
    dialogs    五个业务弹窗

运行：python kb_gui.py
数据：本程序同目录下 data/kb.db
"""
import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)


def _lib_dirs():
    """ttkbootstrap / tkinterdnd2 可能所在的位置。

    源码运行：程序目录下的 _libs
    打包运行：PyInstaller 把文件放到 _MEIPASS 或 exe 同级的 _internal
    """
    dirs = []
    meipass = getattr(sys, '_MEIPASS', None)
    if meipass:
        dirs += [meipass, os.path.join(meipass, '_libs')]
    exe_dir = os.path.dirname(sys.executable)
    dirs += [os.path.join(exe_dir, '_internal'),
             os.path.join(exe_dir, '_libs'),
             os.path.join(APP_DIR, '_libs')]
    return [d for d in dirs if os.path.isdir(d)]


for _d in _lib_dirs():
    if _d not in sys.path:
        sys.path.insert(0, _d)

import kb_gui_pkg


def main():
    kb_gui_pkg.main()


if __name__ == '__main__':
    main()
