# -*- coding: utf-8 -*-
"""测试结构迁移：新库建版本、老库补版本、补列、幂等（分库版）"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-40s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-40s got=%r want=%r' % (label, got, want))
        bad += 1


def version(kb):
    row = kb._meta_con().execute(
            "SELECT v FROM kb_meta.kb_meta WHERE k='schema_version'").fetchone()
    return int(row[0]) if row else None


tmp = os.path.join(HERE, '_kb_tmp', 'mig_test')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)

# 1. 新库
kb = kb_core.KB(tmp)
check('新库版本号', version(kb), kb_core.KB.SCHEMA_VERSION)

kb.add_mode('测试模式')
kb.add_item('苹果', 'item', '红富士')
kb.reload()
check('加了一条素材', len(kb.assets), 1)
kb.close()

# 2. 模拟老库：删掉 meta 表的内容（相当于从没版本号）
kb_tmp = kb_core.KB(tmp)
kb_tmp._meta_con().execute("DELETE FROM kb_meta.kb_meta")
kb_tmp._meta_con().commit()
kb_tmp.close()

kb2 = kb_core.KB(tmp)
check('老库被补上版本号', version(kb2), kb_core.KB.SCHEMA_VERSION)
check('数据没丢', len(kb2.assets), 1)
check('内容还在', list(kb2.assets.values())[0]['content'], '红富士')
kb2.close()

# 3. 模拟更老的库：删掉一个列（reminded）
kb3 = kb_core.KB(tmp)
try:
    kb3.con.execute('ALTER TABLE kb_schedule.kb_schedule DROP COLUMN reminded')
    kb3.con.commit()
except Exception:
    pass
kb3._meta_con().execute("DELETE FROM kb_meta.kb_meta")
kb3._meta_con().commit()
kb3.close()

kb4 = kb_core.KB(tmp)
cols = {r[1] for r in kb4.con.execute(
    'PRAGMA kb_schedule.table_info(kb_schedule)')}
check('缺的列被补回', 'reminded' in cols, True)
check('补列后版本号正确', version(kb4), kb_core.KB.SCHEMA_VERSION)
kb4.close()

# 4. 迁移可重复执行（幂等）
kb5 = kb_core.KB(tmp)
check('再开一次不报错', version(kb5), kb_core.KB.SCHEMA_VERSION)
check('数据仍完整', len(kb5.assets), 1)
kb5.close()

shutil.rmtree(tmp, ignore_errors=True)
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
