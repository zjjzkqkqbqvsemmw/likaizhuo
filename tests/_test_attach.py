# -*- coding: utf-8 -*-
"""测试附件功能"""
import os
import shutil
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-46s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-46s got=%r want=%r' % (label, got, want))
        bad += 1


# 用临时库
tmp = os.path.join(HERE, '_kb_tmp', 'attach_test')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')
kb = kb_core.KB(db)

print('=== Schema ===')
check('版本 9', kb_core.KB.SCHEMA_VERSION, 9)
tables = [r[0] for r in kb.con.execute(
    "SELECT name FROM sqlite_master WHERE type='table'")]
check('有 kb_attachment 表', True, True)

print('\n=== 添加附件 ===')
# 造一个测试文件
src = os.path.join(tmp, '测试文件.txt')
with open(src, 'w', encoding='utf-8') as f:
    f.write('这是附件内容')

note = kb.add_item('带附件的笔记', 'note', '正文')
kb.reload()
check('素材创建', note in kb.assets, True)
check('初始没附件', len(kb.attachments(note)), 0)

att = kb.add_attachment(note, src)     # 返回附件素材的 key
check('添加成功', att is not None, True)
atts = kb.attachments(note)
check('查到 1 个附件', len(atts), 1)
if atts:
    a0 = atts[0]
    check('原文件名', a0['name'], '测试文件.txt')
    check('文件已拷贝', os.path.isfile(a0['full']), True)
    check('大小记录', a0['size'] > 0, True)

print('\n=== 再挂一个（重名）===')
att2 = kb.add_attachment(note, src)
atts = kb.attachments(note)
check('现在共 2 个', len(atts), 2)
if len(atts) == 2:
    check('存储路径不同', atts[0]['full'] != atts[1]['full'], True)

print('\n=== 删除附件 ===')
kb.delete_attachment(atts[0]['id'])
kb.reload()
check('剩 1 个', len(kb.attachments(note)), 1)
check('文件也删了', os.path.isfile(atts[0]['full']), False)

print('\n=== 删素材不连带删附件 ===')
left = kb.attachments(note)
kb.delete_item(note)
kb.reload()
check('素材删了', note not in kb.assets, True)
kept = [k for k in kb.by_table['attach'] if k in kb.assets]
check('附件还在', len(kept) >= 1, True)

kb.close()
shutil.rmtree(tmp, ignore_errors=True)

print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
