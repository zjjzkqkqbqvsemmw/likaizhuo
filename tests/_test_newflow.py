# -*- coding: utf-8 -*-
"""测试新建流程：先选类型 → 再填内容"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import TypeChooser, EditDialog
from kb_core import T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN
from kb_gui_pkg.theme import ALL_TABLES, TABLE_LABEL

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-44s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-44s got=%r want=%r' % (label, got, want))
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

# ---------- 第一步：类型选择器 ----------
picked = []
tc = TypeChooser(root, app, lambda t: picked.append(t))
root.update()
check('类型选择器打开', tc.win.winfo_exists() > 0, True)
check('标题说明是选类型', '先选类型' in tc.win.title(), True)

# 五个类型卡片都在
cards = []
for w in tc.body.winfo_children():
    if w.winfo_children():
        for sub in w.winfo_children():
            for inner in sub.winfo_children():
                for lbl in inner.winfo_children():
                    txt = lbl.cget('text')
                    if txt in TABLE_LABEL.values():
                        cards.append(txt)
print('    卡片上的类型:', cards)
check('五个类型都列出', len(cards), 5)

# 选「笔记」
tc.pick(T_NOTE)
root.update()
check('选择器已关闭', tc.win.winfo_exists() == 0, True)
check('回调收到 note', picked, [T_NOTE])

# ---------- 第二步：编辑窗口带预设类型 ----------
d = EditDialog(root, app, None, None, new_table=T_NOTE)
root.update()
check('编辑窗口标题带类型', d.win.title(), '新建笔记')
from kb_gui_pkg.dialogs.edit_forms import EditNote, EditRun
check('新建笔记用笔记表单', isinstance(d, EditNote), True)
check('笔记用文本框', hasattr(d, 'text') and not hasattr(d, 'code'), True)
d.close()

# 选「运行」→ 应该是代码编辑器
d2 = EditDialog(root, app, None, None, new_table=T_RUN)
root.update()
check('运行标题正确', d2.win.title(), '新建运行')
check('运行用代码编辑器', hasattr(d2, 'code') and not hasattr(d2, 'text'), True)
check('运行窗口更高', int(d2.win.geometry().split('x')[1].split('+')[0]) > 700,
      True)
d2.close()

# 每个类型都能开
for t in ALL_TABLES:
    dlg = EditDialog(root, app, None, None, new_table=t)
    root.update()
    okk = dlg.win.winfo_exists() > 0
    dlg.close()
    check('新建%s可打开' % TABLE_LABEL[t], okk, True)

# ---------- 实际保存一条 ----------
before = len(app.kb.assets)
d3 = EditDialog(root, app, None, None, new_table=T_NOTE)
root.update()
d3.name_var.set('测试新建笔记')
d3.text.insert('1.0', '# 测试内容\n\n这是测试。')
d3.save()
root.update()
check('保存后条目 +1', len(app.kb.assets), before + 1)
new = [a for a in app.kb.assets.values() if a['name'] == '测试新建笔记']
check('新条目类型正确', new[0]['table'] if new else None, T_NOTE)
check('新条目内容正确', '测试内容' in (new[0]['content'] if new else ''), True)

# 清理
if new:
    app.kb.con.execute('DELETE FROM kb_note.kb_note WHERE id=?', (new[0]['id'],))
    app.kb.con.commit()
    app.kb.reload()
check('清理后恢复', len(app.kb.assets), before)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
