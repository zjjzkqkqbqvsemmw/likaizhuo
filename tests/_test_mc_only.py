# -*- coding: utf-8 -*-
"""只测模式中心（不碰分类栏）"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg
from kb_gui_pkg.dialogs.mode_center import ModeCenter

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-46s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-46s got=%r want=%r' % (label, got, want))
        bad += 1


root = kb_gui_pkg.create_root()
_fixture = os.path.join(HERE, '_kb_tmp', 'fixture_data')
shutil.rmtree(_fixture, ignore_errors=True)
os.makedirs(_fixture, exist_ok=True)
app = kb_gui_pkg.App(root, _fixture, ask_mode=False)
import kb_seed as _seed_mod
_seed_mod.bootstrap(app.kb)
app.kb.reload()
app.s.switch_mode(app.kb.mode_list()[0]['id'])
app.refresh()
root.update()

# ---------- 模式中心主界面 ----------
d = ModeCenter(root, app)
for _ in range(6):
    root.update()
check('模式中心打开', d.win.winfo_exists() > 0, True)

cur = app.s.mode_id
modes = app.kb.mode_list()
check('当前模式存在', cur is not None, True)
print('    当前: %s（%d 个模式）' % (
    next((m['name'] for m in modes if m['id'] == cur), '?'), len(modes)))

# ---------- 相关模式窗口 ----------
before = set(app.kb.mode_links.get(cur, set()))
d.do_add_related()
for _ in range(10):
    root.update()

tops = [w for w in d.win.winfo_children()
        if isinstance(w, tk.Toplevel) and w.winfo_exists()]
check('相关模式窗口打开', len(tops), 1)
if tops:
    check('标题正确', '相关模式' in tops[0].title(), True)

    # 找到某个非当前的模式，模拟切换
    other = next((m for m in modes if m['id'] != cur), None)
    if other:
        print('    测试切换:', other['name'])
        # 直接调用底层逻辑（窗口里的 toggle 是闭包，用数据层验证）
        if other['id'] in before:
            app.kb.unlink_modes(cur, other['id'])
        else:
            app.kb.link_modes(cur, other['id'])
        now = set(app.kb.mode_links.get(cur, set()))
        check('关联切换生效', other['id'] in now,
              other['id'] not in before)
        # 还原
        if other['id'] in before:
            app.kb.link_modes(cur, other['id'])
        else:
            app.kb.unlink_modes(cur, other['id'])
        check('已还原', set(app.kb.mode_links.get(cur, set())), before)

d.close()

# ---------- 分类栏没被动 ----------
import hashlib
import io
for f in ('category_bar.py', 'filter_bar.py', 'item_page.py'):
    p = os.path.join(HERE, 'kb_gui_pkg', 'pages', f)
    if os.path.exists(p):
        h = hashlib.md5(io.open(p, 'rb').read()).hexdigest()[:8]
        print('    %-18s %s' % (f, h))

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
