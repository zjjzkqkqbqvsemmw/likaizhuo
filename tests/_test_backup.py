# -*- coding: utf-8 -*-
"""测试备份与恢复"""
import os
import shutil
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_backup

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-42s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-42s got=%r want=%r' % (label, got, want))
        bad += 1


tmp = os.path.join(HERE, '_kb_tmp', 'bk_test')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
# 分库结构：复制整个 kb/ 目录
src_kb = os.path.join(kb_core.DATA_DIR, 'kb')
if os.path.isdir(src_kb):
    shutil.copytree(src_kb, os.path.join(tmp, 'kb'))
db = os.path.join(tmp, 'kb.db')

kb = kb_core.KB(db)
origin = len(kb.assets)
print('原始条目:', origin)

# ---------- 手动备份 ----------
bk_path = os.path.join(tmp, 'manual.zip')
kb_backup.backup(kb, bk_path)
check('备份文件已生成', os.path.exists(bk_path), True)
check('备份大小 > 0', os.path.getsize(bk_path) > 0, True)

# ---------- 改数据后恢复 ----------
kb.add_item('临时垃圾条目', 'note', '这条应该被恢复覆盖掉')
kb.reload()
check('加了一条', len(kb.assets), origin + 1)

good, msg = kb_backup.restore(kb, bk_path)
check('恢复成功', good, True)
print('    ', msg)

kb2 = kb_core.KB(db)
check('恢复后条目数复原', len(kb2.assets), origin)
check('垃圾条目已消失',
      any(a['name'] == '临时垃圾条目' for a in kb2.assets.values()), False)
kb2.close()

# ---------- 恢复后留了当前库的快照 ----------
snaps = [f for f in os.listdir(tmp) if '.before_restore_' in f]
check('恢复前自动留了快照', len(snaps) >= 1, True)

# ---------- 非法文件不能恢复 ----------
bad_file = os.path.join(tmp, 'notadb.txt')
open(bad_file, 'w').write('这不是数据库')
kb3 = kb_core.KB(db)
ok3, msg3 = kb_backup.restore(kb3, bad_file)
check('非法文件被拒绝', ok3, False)
print('    ', msg3)

# ---------- 自动备份 ----------
kb_backup.auto_backup(kb3, tmp, keep=3)
time.sleep(1.1)
p2, _ = kb_backup.auto_backup(kb3, tmp, keep=3)
time.sleep(1.1)
p3, _ = kb_backup.auto_backup(kb3, tmp, keep=3)
time.sleep(1.1)
p4, removed = kb_backup.auto_backup(kb3, tmp, keep=3)
lst = kb_backup.list_backups(tmp)
check('自动备份只保留 3 份', len(lst), 3)
check('旧备份被清理', removed >= 1, True)
check('最新备份在最前', lst[0]['path'], p4)

# ---------- 大小统计 ----------
check('db_size 可用', kb_backup.db_size(kb3) > 0, True)

kb3.close()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
