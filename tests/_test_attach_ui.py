# -*- coding: utf-8 -*-
"""测试附件 UI 流程"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg
from kb_gui_pkg.dialogs.edit_forms import open_edit_dialog

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-46s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-46s got=%r want=%r' % (label, got, want))
        bad += 1


# 用临时库
tmp = os.path.join(HERE, '_kb_tmp', 'attach_ui')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')

root = kb_gui_pkg.create_root()
app = kb_gui_pkg.App(root, db, ask_mode=False)
root.update()

# 造测试文件
src = os.path.join(tmp, '附件测试.png')
with open(src, 'wb') as f:
    f.write(b'\x89PNG\r\n\x1a\n' + b'0' * 100)

print('=== 新建笔记 + 附件 ===')
d = open_edit_dialog(root, app, None, None, new_table='note')
for _ in range(6):
    root.update()
d.name_var.set('带附件的笔记')
d.text.insert('1.0', '正文内容')
# 新流程：先把文件加入附件库，再记下它的 key
_att_key = app.kb.add_attachment(None, src)
app.kb.reload()
d._pending_att_keys = {_att_key} if _att_key else set()
d.save()
for _ in range(8):
    root.update()

notes = [k for k, a in app.kb.assets.items() if a['name'] == '带附件的笔记']
check('笔记已保存', len(notes), 1)
if notes:
    atts = app.kb.attachments(notes[0])
    check('附件已写入', len(atts), 1)
    if atts:
        check('文件存在', os.path.isfile(atts[0]['full']), True)

print('\n=== 阅读区显示 ===')
app.s.clear()
app.goto('note')
app.refresh()
for _ in range(10):
    root.update()
p = app.pages['note']
if notes:
    p.select(notes[0])
    for _ in range(8):
        root.update()


def texts(w, out):
    for c in w.winfo_children():
        try:
            t = c.cget('text')
            if t:
                out.append(str(t))
        except Exception:
            pass
        texts(c, out)


o = []
texts(p.read_box, o)
check('阅读区显示「附件」', any('附件' in x for x in o), True)
check('显示文件名', any('附件测试.png' in x for x in o), True)
check('显示大小', any('B' in x or 'KB' in x for x in o), True)

root.destroy()
shutil.rmtree(tmp, ignore_errors=True)
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
