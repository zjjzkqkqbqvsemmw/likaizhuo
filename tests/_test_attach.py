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
check('版本 5', kb_core.KB.SCHEMA_VERSION, 5)
import sqlite3
con = sqlite3.connect(db)
tables = [r[0] for r in con.execute(
    "SELECT name FROM sqlite_master WHERE type='table'")]
con.close()
check('有 kb_attachment 表', 'kb_attachment' in tables, True)

print('\n=== 添加附件 ===')
# 造一个测试文件
src = os.path.join(tmp, '测试文件.txt')
with open(src, 'w', encoding='utf-8') as f:
    f.write('这是附件内容')

note = kb.add_item('带附件的笔记', 'note', '正文')
kb.reload()
check('素材创建', note in kb.assets, True)
check('初始没附件', len(kb.attachments(note)), 0)

att = kb.add_attachment(note, src)
check('添加成功', att is not None, True)
if att:
    check('原文件名', att['name'], '测试文件.txt')
    check('文件已拷贝', os.path.isfile(att['full']), True)
    check('大小记录', att['size'] > 0, True)

atts = kb.attachments(note)
check('查询到 1 个', len(atts), 1)

print('\n=== 重名处理 ===')
att2 = kb.add_attachment(note, src)
check('第二个也加上', att2 is not None, True)
if att2:
    check('文件名自动加序号', att2['name'] == '测试文件.txt', True)
    check('存储路径不同', att2['path'] != att['path'], True)
    print('   路径1:', att['path'])
    print('   路径2:', att2['path'])

check('现在共 2 个', len(kb.attachments(note)), 2)

print('\n=== 删除附件 ===')
kb.delete_attachment(att['id'])
check('剩 1 个', len(kb.attachments(note)), 1)
check('文件也删了', os.path.isfile(att['full']), False)

print('\n=== 删素材连带删附件 ===')
att3 = kb.add_attachment(note, src)
check('先加了 1 个', len(kb.attachments(note)), 2)
kb.delete_item(note)
for a in kb.attachments(note):
    check('附件文件应已删', os.path.isfile(a['full']), False)

kb.close()
shutil.rmtree(tmp, ignore_errors=True)

print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
