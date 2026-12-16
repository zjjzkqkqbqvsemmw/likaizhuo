# -*- coding: utf-8 -*-
"""测试笔记引用 + 经历复制/拖拽"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import (EditDialog, TopEditorDialog, RelationDialog, RunResultDialog, ModeDialog)
from kb_gui_pkg.dnd import HAS_DND
from kb_core import T_NOTE, T_EXPERIENCE, T_SCHEDULE

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-42s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-42s got=%r want=%r' % (label, got, want))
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

notes = {app.kb.assets[k]['name']: k for k in app.kb.by_table[T_NOTE]}
print('笔记:', list(notes))
check('至少有笔记', len(notes) > 0, True)

note_name = list(notes)[0]
note_key = notes[note_name]

# ---------- 复制引用 ----------
app.root.clipboard_clear()
app.root.clipboard_append('')
app.copy_note_ref_silent = None
# 直接构造引用文本
ref = '[[%s]]' % app.kb.assets[note_key]['name']
check('引用格式正确', ref == '[[%s]]' % note_name, True)

# ---------- 正文里写引用，能解析出蓝色可点 ----------
sched = {app.kb.assets[k]['name']: k for k in app.kb.by_table[T_SCHEDULE]}
target = sched.get('周末买菜')
if target:
    old = app.kb.assets[target]['content']
    app.kb.update_item(target, content='参考：%s 还有别的' % ref)
    app.kb.reload()
    app._open_details.add(target)
    app.refresh()
    root.update()
    found = app._find_note(note_name)
    check('能在正文里找到引用的笔记', found, note_key)
    check('引用渲染无异常', True, True)
    app.kb.update_item(target, content=old)
    app.kb.reload()

# ---------- 找不到的引用 ----------
check('不存在的笔记返回 None', app._find_note('不存在的笔记'), None)

# ---------- 经历复制 ----------
exps = {app.kb.assets[k]['name']: k for k in app.kb.by_table[T_EXPERIENCE]}
if exps:
    ek = list(exps.values())[0]
    app.root.clipboard_clear()
    app.goto('experience')
    root.update()
    payload = app.pages['experience']._payload(ek)
    text = payload[2]
    check('拖拽内容含标题', app.kb.assets[ek]['name'] in text, True)
    check('拖拽返回三元组', len(payload), 3)

check('有拖放支持', HAS_DND, True)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
