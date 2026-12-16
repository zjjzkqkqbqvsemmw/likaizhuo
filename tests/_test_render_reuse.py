# -*- coding: utf-8 -*-
"""验证本次渲染优化：控件复用、防抖合并、子控件上的滚轮。"""
import os
import shutil
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg as kb_gui

ok = bad = 0


def check(name, got, want):
    global ok, bad
    if got == want:
        print('  OK  ', name, got)
        ok += 1
    else:
        print('  FAIL', name, 'got=%r want=%r' % (got, want))
        bad += 1


_fixture = os.path.join(HERE, '_kb_tmp', 'render_fixture')
shutil.rmtree(_fixture, ignore_errors=True)
os.makedirs(_fixture, exist_ok=True)
root = kb_gui.create_root()
app = kb_gui.App(root, _fixture, ask_mode=False)
import kb_seed as _seed_mod
_seed_mod.bootstrap(app.kb)
app.kb.reload()
app.s.switch_mode(app.kb.mode_list()[0]['id'])
app.goto('item')
root.update()
bar = app.pages['item'].cat_bar

# 0) 数据版本驱动视图缓存：同版本复用；只改正文（名字签名没变）也必须失效
from kb_core import T_ITEM
v1 = app.s.view(tables=[T_ITEM], per_page=10)
v1b = app.s.view(tables=[T_ITEM], per_page=10)
check('同版本同条件复用视图', v1b is v1, True)
target_key = v1['result']['rows'][0]['key']
old_content = app.kb.assets[target_key].get('content', '')
ver_before = app.kb.data_version
app.kb.update_item(target_key, content='数据版本失效测试内容')
check('改正文后数据版本递增', app.kb.data_version > ver_before, True)
v2 = app.s.view(tables=[T_ITEM], per_page=10)
check('版本变了旧视图缓存失效', v2 is not v1, True)
check('失效后详情拿到新正文',
      v2['details'].get(target_key, {}).get('content'),
      '数据版本失效测试内容')
app.kb.update_item(target_key, content=old_content)

fruit = next(k for k, a in app.kb.assets.items() if a['name'] == '水果')
# 第一次点击后产生展开行
bar.on_click(fruit)
time.sleep(0.15)
root.update()
check('点击标签后出现展开行', fruit in bar._exp_rows, True)

# 1) 分类栏 Chip 原地复用（状态变了，控件对象不变）
top_key = next(iter(bar._top_group.chips))
top_chip = bar._top_group.chips[top_key]
exp_row = bar._exp_rows[fruit]['bar']
head_chip = bar._exp_rows[fruit]['head_group'].chips[fruit]
bar.on_click(fruit)           # 交集 -> 并集；展开行仍在
time.sleep(0.15)
root.update()
check('一级分类 Chip 复用', bar._top_group.chips.get(top_key) is top_chip, True)
check('展开行容器复用', bar._exp_rows[fruit]['bar'] is exp_row, True)
check('展开行头部 Chip 复用',
      bar._exp_rows[fruit]['head_group'].chips[fruit] is head_chip, True)
check('状态已更新', head_chip.state, app.s.states.get(fruit))

# 2) 结果列表：同页重复刷新，行控件对象不变
page = app.pages['item']
app.refresh()
root.update()
rows_before = dict(page._row_widgets)
app.refresh()
root.update()
check('结果行控件复用',
      bool(rows_before) and all(page._row_widgets.get(k) is v
                                for k, v in rows_before.items()), True)

# 3) 连续点标签只刷新一轮（防抖）
bar.on_clear()
time.sleep(0.1)
root.update()
calls = []
_orig_refresh = app.refresh


def wrapped(*a, **k):
    calls.append(1)
    return _orig_refresh(*a, **k)


app.refresh = wrapped
for _ in range(4):
    bar.on_click(fruit)       # 4 次 = 最终状态 0（回到未选）
time.sleep(0.25)
root.update()
check('连续点标签合并成 1 次刷新', len(calls), 1)
check('画的是最后一轮状态', app.s.states.get(fruit, 0), 0)

# 4) 连续输入搜索只刷新一轮
calls.clear()
for text in ('水', '水果', '水果x'):
    app.search_var.set(text)
time.sleep(0.3)
root.update()
check('连续输入搜索合并成 1 次刷新', len(calls), 1)
check('搜索词是最后一轮', app.s.query, '水果x')
app.refresh = _orig_refresh
app.clear_search()

# 5) 滚轮在滚动区子控件上也能滚动
app.goto('note')
app.s.clear()
app.search_var.set('')
app.refresh()
root.update()
np = app.pages['note']
np.select(app.kb.by_table['note'][0])
root.update()
# 用长文本确保可滚动
app.kb.update_item(app.kb.by_table['note'][0], content='长文字 ' * 3000)
app.refresh()
root.update()
cv = np.canvas
cv.yview_moveto(0)
root.update()
before = cv.yview()
box = np.read_box
kids = box.winfo_children()
if kids:
    # 取画布可见区域里鼠标底下的那个子控件（内容很长，最后一个在屏幕外）
    px = cv.winfo_rootx() + cv.winfo_width() // 2
    py = cv.winfo_rooty() + cv.winfo_height() // 2
    target = root.winfo_containing(px, py)
    if target is None:
        target = kids[0]
    tx = max(1, min(px - target.winfo_rootx(),
                    max(1, target.winfo_width() - 1)))
    ty = max(1, min(py - target.winfo_rooty(),
                    max(1, target.winfo_height() - 1)))
    try:
        target.event_generate('<MouseWheel>', delta=-120,
                              x=tx, y=ty,
                              rootx=target.winfo_rootx() + tx,
                              rooty=target.winfo_rooty() + ty)
        root.update()
    except Exception as e:
        print('  event generate error:', e)
    after = cv.yview()
    check('滚轮在子控件上可滚动', after[0] > before[0], True)
else:
    check('阅读区有子控件', len(kids) > 0, True)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
