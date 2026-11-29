# -*- coding: utf-8 -*-
"""验证新建模式默认继承分类"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_seed

tmp = os.path.join(HERE, '_kb_tmp', 'modetop')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
kb = kb_core.KB(os.path.join(tmp, 'kb.db'))
kb_seed.bootstrap(kb)

first = kb.mode_list()[0]
src_tops = [kb.assets[c]['name'] for c in kb.mode_top.get(first['id'], [])
            if c in kb.assets]
print('原模式「%s」的分类: %s' % (first['name'], src_tops))

new_id = kb.add_mode('测试模式')
new_tops = [kb.assets[c]['name'] for c in kb.mode_top.get(new_id, [])
            if c in kb.assets]
print('新模式「测试模式」的分类: %s' % new_tops)
print('继承成功:', new_tops == src_tops)

kb.close()
