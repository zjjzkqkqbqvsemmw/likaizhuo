# -*- coding: utf-8 -*-
"""测试公式显示"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
from kb_core import ST_INTER, ST_UNION, ST_EXCL, ST_NONE

kb = kb_core.KB()


def find(name):
    for k, a in kb.assets.items():
        if a['name'] == name:
            return k
    return None


mode_id = kb.mode_list()[0]['id'] if kb.mode_list() else None
print('当前模式:', [m['name'] for m in kb.mode_list()])
print('一级分类:', [kb.assets[c]['name'] for c in kb.mode_top.get(mode_id, ())
                if c in kb.assets])
print()

cases = [
    ('水果∩', {'水果': ST_INTER}),
    ('水果∩ 红色∩', {'水果': ST_INTER, '红色': ST_INTER}),
    ('水果∩ 红色∩ 葡萄∪', {'水果': ST_INTER, '红色': ST_INTER,
                        '葡萄': ST_UNION}),
    ('水果∩ 红色∩ 葡萄∪ 电子∪', {'水果': ST_INTER, '红色': ST_INTER,
                            '葡萄': ST_UNION, '电子': ST_UNION}),
    ('电子∪', {'电子': ST_UNION}),
    ('水果∩ 电子−', {'水果': ST_INTER, '电子': ST_EXCL}),
]

for label, named in cases:
    states = {}
    for n, st in named.items():
        k = find(n)
        if k:
            states[k] = st
    f = kb.formula(states, mode_id)
    result, _ = kb.filter_items(states)
    print('%-24s → %-50s  结果 %d 条' % (label, f, len(result)))
kb.close()
