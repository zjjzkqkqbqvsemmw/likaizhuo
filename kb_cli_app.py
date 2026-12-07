# -*- coding: utf-8 -*-
"""命令行版入口：PyInstaller 从这里打包成 知识库_cli.exe

和界面版共用同一份数据（data/），只是没有图形界面。
"""
import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)


def bootstrap_paths():
    dirs = []
    meipass = getattr(sys, '_MEIPASS', None)
    if meipass:
        dirs += [meipass, os.path.join(meipass, '_libs')]
    exe_dir = os.path.dirname(sys.executable)
    dirs += [os.path.join(exe_dir, '_internal'),
             os.path.join(exe_dir, '_libs'),
             os.path.join(APP_DIR, '_libs')]
    return [d for d in dirs if os.path.isdir(d)]


for d in bootstrap_paths():
    if d not in sys.path:
        sys.path.insert(0, d)

if __name__ == '__main__':
    import kb_cli
    sys.exit(kb_cli.main(sys.argv[1:]))
