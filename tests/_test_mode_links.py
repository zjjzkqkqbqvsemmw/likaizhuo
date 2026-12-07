# -*- coding: utf-8 -*-
"""测试模式关联的数据层"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_seed

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-42s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-42s got=%r want=%r' % (label, got, want))
        bad += 1


tmp = os.path.join(HERE, '_kb_tmp', 'modelink')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
kb = kb_core.KB(os.path.join(tmp, 'kb.db'))
kb_seed.bootstrap(kb)

m1 = kb.mode_list()[0]['id']
m2 = kb.add_mode('学习')
m3 = kb.add_mode('项目')

print('模式: %s' % [m['name'] for m in kb.mode_list()])

# ---------- 建关联 ----------
check('初始无关联', len(kb.related_modes(m1)), 0)
kb.link_modes(m1, m2)
check('m1 关联 m2 后', [m['name'] for m in kb.related_modes(m1)], ['学习'])
check('m2 反向也能看到 m1',
      [m['name'] for m in kb.related_modes(m2)],
      [kb.mode_list()[0]['name']])

# 多对多
kb.link_modes(m1, m3)
rel = [m['name'] for m in kb.related_modes(m1)]
check('m1 关联两个', len(rel), 2)
print('    ', rel)

# ---------- 重复关联不报错 ----------
kb.link_modes(m1, m2)
check('重复关联仍只有2个', len(kb.related_modes(m1)), 2)

# ---------- 取消关联 ----------
kb.unlink_modes(m1, m2)
check('取消后剩 1 个', len(kb.related_modes(m1)), 1)
check('m2 那边也取消了', len(kb.related_modes(m2)), 0)

# ---------- 批量设置 ----------
kb.set_mode_links(m1, [m2, m3])
check('批量设置后 2 个', len(kb.related_modes(m1)), 2)
kb.set_mode_links(m1, [m2])
check('批量减到 1 个', len(kb.related_modes(m1)), 1)

# ---------- 持久化 ----------
kb.reload()
check('重载后关联还在', len(kb.related_modes(m1)), 1)
check('重载后名字对', {m['name'] for m in kb.related_modes(m1)}, {'学习'})

# ---------- 不能关联自己 ----------
before = len(kb.related_modes(m1))
kb.link_modes(m1, m1)
check('不能关联自己', len(kb.related_modes(m1)), before)

kb.close()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
