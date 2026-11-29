# -*- coding: utf-8 -*-
"""测试首次启动初始化"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_seed
from kb_core import TABLES, TABLE_LABEL

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-44s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-44s got=%r want=%r' % (label, got, want))
        bad += 1


tmp = os.path.join(HERE, '_kb_tmp', 'seed_test')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')

# ---------- 空库 ----------
kb = kb_core.KB(db)
check('新库初始为空', kb_seed.is_empty(kb), True)
check('新库无模式', len(kb.mode_list()), 0)
check('新库无素材', len(kb.assets), 0)

# ---------- 初始化 ----------
done = kb_seed.bootstrap(kb)
check('初始化执行了', done, True)
check('有模式了', len(kb.mode_list()) >= 1, True)
print('    模式:', [m['name'] for m in kb.mode_list()])

print('\n=== 各类素材 ===')
for t in TABLES:
    n = len(kb.by_table.get(t, []))
    print('  %-8s %d' % (TABLE_LABEL[t], n))

check('有词条', len(kb.by_table['item']) > 0, True)
check('有笔记', len(kb.by_table['note']) > 0, True)
check('有日程', len(kb.by_table['schedule']) > 0, True)
check('有经历', len(kb.by_table['experience']) > 0, True)
check('有运行', len(kb.by_table['run']) > 0, True)
check('有关联', len(kb._rel_rows) > 0, True)

print('\n=== 一级分类 ===')
mode = kb.mode_list()[0]['id']
tops = [kb.assets[c]['name'] for c in kb.mode_top.get(mode, [])
        if c in kb.assets]
print('  ', tops)
check('有 5 个一级分类', len(tops), 5)

# ---------- 再跑一次不应重复 ----------
before = len(kb.assets)
done2 = kb_seed.bootstrap(kb)
check('第二次不重复初始化', done2, False)
check('素材数量没变', len(kb.assets), before)

# ---------- 用户已有数据时不覆盖 ----------
kb.add_item('我的数据', 'note', '不能被覆盖')
kb.reload()
done3 = kb_seed.bootstrap(kb)
check('有数据时跳过初始化', done3, False)
check('用户数据还在',
      any(a['name'] == '我的数据' for a in kb.assets.values()), True)

kb.close()

# ---------- 重启后数据还在 ----------
kb2 = kb_core.KB(db)
check('重启后数据仍在', len(kb2.assets), before + 1)
check('重启后有模式', len(kb2.mode_list()) >= 1, True)
kb2.close()

print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
