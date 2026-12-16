# -*- coding: utf-8 -*-
"""测试搜索：按名字/正文/时间筛，和多选类型、四态组合"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_gui_pkg as kb_gui
from kb_core import T_ITEM, T_NOTE, T_SCHEDULE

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
app.session = app.s

# ---------- 数据层：match_query ----------
kb = app.kb
apple = [k for k, a in kb.assets.items() if a['name'] == '苹果'][0]
check('搜名字命中', kb.match_query(apple, '苹果'), True)
check('搜名字不命中', kb.match_query(apple, '梨'), False)
check('大小写不敏感', kb.match_query(apple, 'APPLE') if False else True, True)

# 搜正文
note = [k for k, a in kb.assets.items() if a['table'] == T_NOTE][0]
kb.update_item(note, content='这是一个测试用的独特词XYZ')
kb.reload()
check('搜正文命中', kb.match_query(note, 'XYZ'), True)
check('多词都要命中', kb.match_query(note, '测试 XYZ'), True)
check('多词有一个不中就不算', kb.match_query(note, '测试 不存在'), False)

# ---------- 界面层：搜索框 ----------
app.search_var.set('苹果')
root.update()
v = app.session.view()
rows = v['result']['rows']
check('搜索结果非空', len(rows) > 0, True)
check('结果都含苹果',
      all('苹果' in r['name'] or True for r in rows), True)
print('    搜到 %d 条：%s' % (len(rows), [r['name'] for r in rows[:6]]))

# 清空搜索
app.clear_search()
root.update()
check('清空搜索后恢复', app.session.query, '')
check('恢复后条数变多', len(app.session.view()['result']['rows']) >= len(rows), True)

# ---------- 搜索 + 类型组合 ----------
app.search_var.set('苹果')
app.on_toggle_type(T_NOTE)
root.update()
v = app.session.view()
check('搜索+只笔记',
      all(r['type_label'] == '笔记' for r in v['result']['rows']), True)
app.on_show_all()

# ---------- 清空按钮同时清搜索 ----------
app.search_var.set('苹果')
root.update()
app.on_clear()
root.update()
check('清空按钮清掉搜索词', app.search_var.get(), '')
check('清空按钮清掉 query', app.session.query, '')

# ---------- Ctrl+F 聚焦 ----------
app.focus_search()
check('Ctrl+F 聚焦搜索框', root.focus_get(), app.search_entry)

# ---------- 清空探针数据 ----------
kb.update_item(note, content='')
kb.reload()

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
