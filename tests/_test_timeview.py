# -*- coding: utf-8 -*-
"""测试分层时间筛选（四状态）"""
import datetime
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
import kb_gui_pkg
from kb_gui_pkg.pages.layer_filter import (LayerFilter, STATE_AND,
                                           STATE_OR, STATE_NOT)

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-46s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-46s got=%r want=%r' % (label, got, want))
        bad += 1


D = datetime.date

print('=== 单层 ===')
f = LayerFilter()
check('全空时全通过', f.matches(D(2026, 3, 15)), True)

f.set_state('year', 2026, STATE_AND)
check('∩2026：2026 通过', f.matches(D(2026, 3, 15)), True)
check('∩2026：2025 不通过', f.matches(D(2025, 3, 15)), False)

f.clear()
f.set_state('quarter', 2, STATE_AND)
check('∩Q3：8月通过', f.matches(D(2026, 8, 1)), True)
check('∩Q3：3月不通过', f.matches(D(2026, 3, 1)), False)

f.clear()
f.set_state('month', 11, STATE_AND)
check('∩11月：任何年', f.matches(D(2020, 11, 5)), True)
check('∩11月：12月不通过', f.matches(D(2020, 12, 5)), False)

f.clear()
f.set_state('day', 28, STATE_AND)
check('∩28日：每月 28', f.matches(D(2030, 5, 28)), True)
check('∩28日：27日不通过', f.matches(D(2030, 5, 27)), False)

print('\n=== 并集 ===')
f = LayerFilter()
f.set_state('year', 2024, STATE_OR)
f.set_state('year', 2025, STATE_OR)
check('∪2024,2025：2024 通过', f.matches(D(2024, 1, 1)), True)
check('∪2024,2025：2025 通过', f.matches(D(2025, 1, 1)), True)
check('∪2024,2025：2026 不通过', f.matches(D(2026, 1, 1)), False)

print('\n=== 补集 ===')
f = LayerFilter()
f.set_state('year', 2026, STATE_NOT)
check('−2026：2025 通过', f.matches(D(2025, 1, 1)), True)
check('−2026：2026 不通过', f.matches(D(2026, 1, 1)), False)

print('\n=== 叠加（层内公式）===')
f = LayerFilter()
f.set_state('year', 2024, STATE_OR)
f.set_state('year', 2025, STATE_OR)
f.set_state('year', 2026, STATE_NOT)
check('∪24,25 −26：2024 通过', f.matches(D(2024, 1, 1)), True)
check('∪24,25 −26：2026 不通过', f.matches(D(2026, 1, 1)), False)
check('∪24,25 −26：2023 不通过', f.matches(D(2023, 1, 1)), False)

print('\n=== 层间 ===')
f = LayerFilter()
f.set_state('year', 2026, STATE_AND)
f.set_state('month', 3, STATE_AND)
check('2026∩3月：正中', f.matches(D(2026, 3, 15)), True)
check('2026∩3月：2026-04', f.matches(D(2026, 4, 1)), False)
check('2026∩3月：2025-03', f.matches(D(2025, 3, 1)), False)

f = LayerFilter()
f.set_state('year', 2026, STATE_AND)
f.set_state('quarter', 2, STATE_AND)
check('2026∩Q3：8月通过', f.matches(D(2026, 8, 1)), True)
check('2026∩Q3：2月不通过', f.matches(D(2026, 2, 1)), False)

print('\n=== 跳过某层 ===')
f = LayerFilter()
f.set_state('month', 11, STATE_AND)
f.set_state('day', 28, STATE_AND)
check('跳过年：2019-11-28', f.matches(D(2019, 11, 28)), True)
check('跳过年：2019-11-27', f.matches(D(2019, 11, 27)), False)

print('\n=== 无日期 ===')
f = LayerFilter()
check('无筛选 None 通过', f.matches(None), True)
f.set_state('year', 2026, STATE_AND)
check('有筛选 None 不通过', f.matches(None), False)

print('\n=== 描述 ===')
f = LayerFilter()
check('全空', f.describe(), '全部')
f.set_state('year', 2026, STATE_AND)
check('只年', f.describe(), '年 ∩2026')
f.clear()
f.set_state('year', 2026, STATE_AND)
f.set_state('month', 3, STATE_AND)
check('年月', f.describe(), '年 ∩2026  月 ∩3月')

print('\n=== 范围 ===')
f = LayerFilter()
f.rng = (D(2026, 1, 1), D(2026, 6, 30))
check('范围内', f.matches(D(2026, 3, 15)), True)
check('范围外', f.matches(D(2026, 7, 1)), False)

print('\n=== 界面 ===')
root = kb_gui_pkg.create_root()
app = kb_gui_pkg.App(root, ask_mode=False)
root.update()
app.goto('experience')
for _ in range(6):
    root.update()
tv = app.pages['experience'].tv
lb = tv.layer_bar
lb.flt.set_state('year', 2026, STATE_AND)
lb._changed()
for _ in range(3):
    root.update()
check('界面筛选生效', lb.flt.state_of('year', 2026), STATE_AND)
check('条件行有年份', '2026' in tv.cond_lbl.cget('text'), True)
lb.clear_all()
for _ in range(3):
    root.update()
check('清除后无筛选', lb.any_filter(), False)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
