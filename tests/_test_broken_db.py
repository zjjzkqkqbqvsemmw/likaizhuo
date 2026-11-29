# -*- coding: utf-8 -*-
"""测试坏库能否被自动修复"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_seed

tmp = os.path.join(HERE, '_kb_tmp', 'broken_test')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')

# 造一个坏库：有素材，但没模式（复现用户的状态）
kb = kb_core.KB(db)
kb.con.execute('DELETE FROM kb_modes')
kb.con.execute('DELETE FROM kb_top')
kb.con.execute("INSERT INTO kb_item(name) VALUES('残留数据')")
kb.con.commit()
kb.reload()

print('=== 坏库状态 ===')
print('  模式数:', len(kb.mode_list()))
print('  素材数:', len(kb.assets))
print('  is_empty:', kb_seed.is_empty(kb))

done = kb_seed.bootstrap(kb)
print('\n=== 初始化后 ===')
print('  执行了初始化:', done)
print('  模式数:', len(kb.mode_list()))
if kb.mode_list():
    mid = kb.mode_list()[0]['id']
    tops = [kb.assets[c]['name'] for c in kb.mode_top.get(mid, [])
            if c in kb.assets]
    print('  一级分类:', tops)
print('  素材数:', len(kb.assets))
print('  关联数:', len(kb._rel_rows))
print('  残留数据还在:', any(a['name'] == '残留数据'
                            for a in kb.assets.values()))
kb.close()
