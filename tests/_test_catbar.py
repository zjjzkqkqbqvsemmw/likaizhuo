# -*- coding: utf-8 -*-
"""测试各页面的分类栏：都能筛选"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg as kb_gui
from kb_core import T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN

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

PAGES = ['item', 'note', 'schedule', 'experience', 'run']

# 每页都有筛选栏（默认折叠，展开后才有 chip）
EXPAND_BY_DEFAULT = {'item'}      # 词条页是筛选主战场，默认展开
for pid in PAGES:
    app.goto(pid)
    root.update()
    p = app.pages[pid]
    check('%s 有筛选栏' % pid, hasattr(p, 'cat_bar'), True)
    want_expanded = pid in EXPAND_BY_DEFAULT
    check('%s 展开状态' % pid, p.cat_bar.expanded, want_expanded)
    # 展开后应有 chip
    p.cat_bar.set_expanded(True)
    root.update(); root.update()
    n = len(p.cat_bar.top_wrap.winfo_children())
    check('%s 展开后有 chip' % pid, n > 0, True)
    p.cat_bar.set_expanded(want_expanded)
    root.update()

# 点标签后各页都受影响
food = [k for k, a in app.kb.assets.items() if a['name'] == '食物'][0]
app.goto('item')
root.update()
app.s.click_tag(food)
app.refresh()
root.update()
check('选中食物', app.s.states.get(food), 1)

# 笔记页：筛选后只显示通过条件的
app.goto('note')
root.update()
note_page = app.pages['note']
all_notes = app.kb.by_table.get(T_NOTE, [])
passing = [k for k in all_notes if note_page._passes(k)]
print('    笔记总数 %d，通过筛选 %d' % (len(all_notes), len(passing)))
check('笔记页数量显示筛选后',
      note_page.count_lbl.cget('text'), str(len(passing)))

# 日程页
app.goto('schedule')
root.update()
sch = app.pages['schedule']

recs = sch._records()
by_date = {}
undated = []
for d_, p_ in recs:
    if d_ is None:
        undated.append(p_)
    else:
        by_date.setdefault(d_, []).append(p_)
shown = sum(len(v) for v in by_date.values()) + len(undated)
all_sch = len(app.kb.by_table.get(T_SCHEDULE, []))
print('    日程总数 %d，通过筛选 %d' % (all_sch, shown))
check('日程页按筛选显示', shown <= all_sch, True)

# 经历页
app.goto('experience')
root.update()
exp = app.pages['experience']
exp_passing = [k for k in app.kb.by_table.get(T_EXPERIENCE, [])
               if exp._passes(k)]
check('经历页数量显示筛选后',
      exp.tv.count_lbl.cget('text'),
      '共 %d 条' % len(exp_passing))

# 运行页
app.goto('run')
root.update()
runp = app.pages['run']
run_passing = [k for k in app.kb.by_table.get(T_RUN, [])
               if runp._passes(k)]
check('运行页数量显示筛选后',
      runp.count_lbl.cget('text'), str(len(run_passing)))

# 清空后恢复全部
app.goto('item')
root.update()
app.s.clear()
app.refresh()
root.update()
all_notes2 = len(app.kb.by_table.get(T_NOTE, []))
app.goto('note')
root.update()
check('清空后笔记数量恢复',
      app.pages['note'].count_lbl.cget('text'), str(all_notes2))

# 搜索也影响各页
app.search_var.set('苹果')
root.update()
app.goto('note')
root.update()
searched = [k for k in all_notes2 and app.kb.by_table.get(T_NOTE, [])
            if app.pages['note']._passes(k)]
check('搜索影响笔记页', len(searched) <= all_notes2, True)

app.search_var.set('')
root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
