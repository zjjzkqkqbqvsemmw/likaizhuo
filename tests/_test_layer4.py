# -*- coding: utf-8 -*-
"""测试四状态公式"""
import datetime
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from kb_gui_pkg.pages.layer_filter import (LayerFilter, STATE_NONE,
                                           STATE_AND, STATE_OR, STATE_NOT)

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-50s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-50s got=%r want=%r' % (label, got, want))
        bad += 1


D = datetime.date

print('=== 未选择：全通过 ===')
f = LayerFilter()
check('全空', f.matches(D(2026, 3, 15)), True)

print('\n=== 交集 ∩ ===')
f = LayerFilter()
f.set_state('year', 2026, STATE_AND)
check('∩2026 → 2026 通过', f.matches(D(2026, 5, 1)), True)
check('∩2026 → 2025 不通过', f.matches(D(2025, 5, 1)), False)

print('\n=== 并集 ∪ ===')
f = LayerFilter()
f.set_state('year', 2024, STATE_OR)
f.set_state('year', 2025, STATE_OR)
check('∪2024,2025 → 2024 通过', f.matches(D(2024, 5, 1)), True)
check('∪2024,2025 → 2025 通过', f.matches(D(2025, 5, 1)), True)
check('∪2024,2025 → 2026 不通过', f.matches(D(2026, 5, 1)), False)

print('\n=== 补集 − ===')
f = LayerFilter()
f.set_state('year', 2026, STATE_NOT)
check('−2026 → 2025 通过', f.matches(D(2025, 5, 1)), True)
check('−2026 → 2026 不通过', f.matches(D(2026, 5, 1)), False)

print('\n=== 组合：∪ 且 − ===')
f = LayerFilter()
f.set_state('year', 2024, STATE_OR)
f.set_state('year', 2025, STATE_OR)
f.set_state('year', 2026, STATE_NOT)
check('∪2024,2025 −2026 → 2024 通过', f.matches(D(2024, 1, 1)), True)
check('∪2024,2025 −2026 → 2025 通过', f.matches(D(2025, 1, 1)), True)
check('∪2024,2025 −2026 → 2026 不通过', f.matches(D(2026, 1, 1)), False)
check('∪2024,2025 −2026 → 2023 不通过', f.matches(D(2023, 1, 1)), False)

print('\n=== 交集互斥：两个 ∩ 值 → 空 ===')
f = LayerFilter()
f.set_state('year', 2024, STATE_AND)
f.set_state('year', 2025, STATE_AND)
check('∩2024 ∩2025 → 2024 不通过', f.matches(D(2024, 1, 1)), False)
check('∩2024 ∩2025 → 2025 不通过', f.matches(D(2025, 1, 1)), False)

print('\n=== 层间是 ∩ ===')
f = LayerFilter()
f.set_state('year', 2026, STATE_AND)
f.set_state('quarter', 2, STATE_AND)      # Q3 = 7-9 月
check('2026 ∩ Q3 → 8月通过', f.matches(D(2026, 8, 1)), True)
check('2026 ∩ Q3 → 3月不通过', f.matches(D(2026, 3, 1)), False)

f = LayerFilter()
f.set_state('year', 2026, STATE_OR)
f.set_state('month', 12, STATE_OR)
check('∪2026 ∩ ∪12月 → 2026-12 通过', f.matches(D(2026, 12, 1)), True)
check('∪2026 ∩ ∪12月 → 2026-11 不通过', f.matches(D(2026, 11, 1)), False)
check('∪2026 ∩ ∪12月 → 2025-12 不通过', f.matches(D(2025, 12, 1)), False)

print('\n=== 只有补集：剩的都通过 ===')
f = LayerFilter()
f.set_state('month', 3, STATE_NOT)
check('−3月 → 1月通过', f.matches(D(2020, 1, 1)), True)
check('−3月 → 3月不通过', f.matches(D(2020, 3, 1)), False)

print('\n=== 范围 ===')
f = LayerFilter()
f.rng = (D(2026, 1, 1), D(2026, 6, 30))
check('范围内', f.matches(D(2026, 3, 1)), True)
check('范围外', f.matches(D(2026, 7, 1)), False)

print('\n=== 循环切换 ===')
f = LayerFilter()
seq = []
for _ in range(4):
    f.cycle('year', 2026)
    seq.append(f.state_of('year', 2026))
check('循环 ∪→−→无→∪', seq, [STATE_OR, STATE_NOT, STATE_NONE, STATE_OR])

print('\n=== 无日期 ===')
f = LayerFilter()
check('无筛选 None 通过', f.matches(None), True)
f.set_state('year', 2026, STATE_AND)
check('有筛选 None 不通过', f.matches(None), False)

print('\n=== 描述 ===')
f = LayerFilter()
f.set_state('year', 2024, STATE_OR)
f.set_state('year', 2025, STATE_OR)
f.set_state('year', 2026, STATE_NOT)
print('  ', f.describe())
check('描述含 ∪', '∪2024' in f.describe(), True)
check('描述含 −', '−2026' in f.describe(), True)

print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
