# -*- coding: utf-8 -*-
"""测试：保存一级分类后，界面筛选栏是否刷新"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import TopEditorDialog
from kb_gui_pkg.widgets import Chip
import tkinter as tk

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-46s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-46s got=%r want=%r' % (label, got, want))
        bad += 1


root = kb_gui.create_root()
_fixture = os.path.join(HERE, '_kb_tmp', 'fixture_data')
shutil.rmtree(_fixture, ignore_errors=True)
os.makedirs(_fixture, exist_ok=True)
app = kb_gui.App(root, _fixture)
import kb_seed as _seed_mod
_seed_mod.bootstrap(app.kb)
app.kb.reload()
app.s.switch_mode(app.kb.mode_list()[0]['id'])
app.refresh()

root.update()
app.goto('item')
root.update()
page = app.pages['item']
bar = page.cat_bar

def chips_in(wrap):
    """收集某个容器里的所有 Chip 的文本（要穿透 canvas 等中间层）。"""
    out = []
    for w in wrap.winfo_children():
        if isinstance(w, Chip):
            out.append(w.text.split()[0])
        else:
            out.extend(chips_in(w))
    return out

before = chips_in(bar.top_wrap)
print('保存前一级分类:', before)

# 找一个不在一级分类里的词条
top_keys = set(app.kb.mode_top.get(app.s.mode_id, []))
cand = next((k for k, a in app.kb.assets.items()
             if k[0] == 'item' and k not in top_keys), None)
print('新增:', app.kb.assets[cand]['name'])

d = TopEditorDialog(root, app)
root.update()
d.toggle(cand)
d.save()          # 内部会调 app.after_save()
root.update()
root.update()

after = chips_in(bar.top_wrap)
print('保存后一级分类:', after)

check('保存后筛选栏出现新标签',
      app.kb.assets[cand]['name'] in after, True)
check('筛选栏内容确实变了', after != before, True)

# 再删掉它，验证能取消
d2 = TopEditorDialog(root, app)
root.update()
d2.toggle(cand)
d2.save()
root.update()
root.update()
after2 = chips_in(bar.top_wrap)
check('取消后筛选栏移除', app.kb.assets[cand]['name'] not in after2, True)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
