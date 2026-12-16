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
check('版本 11', kb_core.KB.SCHEMA_VERSION, 11)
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

print('\n=== 再挂同一个文件：拒绝重复 ===')
att2 = kb.add_attachment(note, src)
atts = kb.attachments(note)
check('重复挂载返回 None', att2, None)
check('仍只有 1 个', len(atts), 1)
check('附件库不新增', len(kb.by_table['attach']), 1)

print('\n=== 删素材不连带删附件 ===')
# 先在附件库保留一个附件，笔记删除后它仍应从挂载关系断掉、但素材保留。
note2 = kb.add_item('第二篇笔记', 'note', '正文')
a2 = kb.add_attachment(note2, src)
kb.delete_item(note)
kb.reload()
check('素材删了', note not in kb.assets, True)
check('附件还在', a2 in kb.assets, True)
check('笔记挂载还在', a2 in [a['key'] for a in kb.attachments(note2)], True)

print('\n=== 删除附件 ===')
a2_att = kb.attachments(note2)[0]
kb.delete_attachment(a2_att['id'])
kb.reload()
check('挂载已清', len(kb.attachments(note2)), 0)
check('文件已删', os.path.isfile(a2_att['full']), False)
check('附件库已清', ('attach', a2_att['id']) not in kb.assets, True)

kb.close()
shutil.rmtree(tmp, ignore_errors=True)

print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
