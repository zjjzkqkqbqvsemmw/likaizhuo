# -*- coding: utf-8 -*-
"""测试侧边栏导航：六个页面切换、数量显示、页面独立"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg as kb_gui

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-40s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-40s got=%r want=%r' % (label, got, want))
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

check('启动在首页', app.current_page, 'home')
check('侧边栏有 9 项', len(app.nav_rows), 9)
check('首页显示总数', app.nav_rows['home']['cnt'].cget('text'),
      str(len(app.kb.assets)))

for pid, title in (('item', '词条'), ('note', '笔记'),
                   ('schedule', '日程'), ('experience', '经历'),
                   ('run', '运行'), ('home', '首页')):
    app.goto(pid)
    root.update()
    check('切到 %s' % title, app.page_title.cget('text'), title)
    check('%s 页已创建' % title, pid in app.pages, True)

page_of = {'item': 'item', 'note': 'note', 'schedule': 'schedule',
           'experience': 'experience', 'run': 'run'}
for pid, table in page_of.items():
    expect = str(len(app.kb.by_table.get(table, [])))
    check('%s 数量显示' % pid, app.nav_rows[pid]['cnt'].cget('text'), expect)

# 筛选项跨页保留（数据层不因切页丢失）
app.goto('item')
root.update()
food = [k for k, a in app.kb.assets.items() if a['name'] == '食物'][0]
app.on_click(food)
root.update()
check('词条页选中食物', app.s.states.get(food), 1)

app.goto('note')
root.update()
check('切页后筛选保留', app.s.states.get(food), 1)
check('笔记页有选中笔记', app.pages['note'].current is not None, True)

# 各页核心控件
app.goto('run')
root.update()
check('运行页有预览区', hasattr(app.pages['run'], 'code_preview'), True)
check('运行页有输出区', hasattr(app.pages['run'], 'output'), True)

app.goto('schedule')
root.update()
check('日程页有月历', hasattr(app.pages['schedule'], 'grid'), True)

app.goto('note')
root.update()
check('笔记页有阅读区', hasattr(app.pages['note'], 'read_box'), True)

app.goto('experience')
root.update()
check('经历页有卡片区', hasattr(app.pages['experience'].tv, 'list_box'),
      True)

app.goto('home')
root.update()
check('首页有统计卡片', hasattr(app.pages['home'], 'stats_row'), True)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
