# -*- coding: utf-8 -*-
"""拖放支持（可选）。

tkinterdnd2 提供 Windows 原生拖放，用来把经历/笔记拖到别的软件。
没装就自动降级，界面其余功能不受影响。
"""
try:
    import tkinterdnd2 as DND
    HAS_DND = True
except Exception:
    DND = None
    HAS_DND = False

# 拖出时提供的格式
DND_TEXT = getattr(DND, 'DND_TEXT', 'DND_Text') if HAS_DND else 'DND_Text'
DND_COPY = getattr(DND, 'COPY', 'copy') if HAS_DND else 'copy'


def supports_dnd(root):
    """根窗口是否支持登记拖放源。"""
    return HAS_DND and hasattr(root, 'drag_source_register')


def DND_CREATE(root):
    return root
