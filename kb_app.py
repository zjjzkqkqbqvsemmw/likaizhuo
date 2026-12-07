# -*- coding: utf-8 -*-
"""打包入口：PyInstaller 从这里启动。

必须先把 _libs（ttkbootstrap）挂进 sys.path，再导入 kb_gui，
否则 exe 里 ttkbootstrap 找不到，界面会退回普通 ttk 而报错。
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
    # 带参数 → 命令行模式（给 AI / 脚本用）；不带参数 → 正常开界面
    _argv = sys.argv[1:]
    if _argv:
        import kb_cli
        sys.exit(kb_cli.main(_argv))

    import kb_gui
    kb_gui.main()
