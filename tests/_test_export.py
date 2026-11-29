# -*- coding: utf-8 -*-
"""测试导出"""
import json
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_export

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-46s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-46s got=%r want=%r' % (label, got, want))
        bad += 1


out = os.path.join(HERE, '_kb_tmp', 'export_test')
shutil.rmtree(out, ignore_errors=True)

# 用临时库，自己造数据（不依赖真实库内容）
tmp_db = os.path.join(HERE, '_kb_tmp', 'export_db', 'kb.db')
os.makedirs(os.path.dirname(tmp_db), exist_ok=True)
if os.path.exists(tmp_db):
    os.remove(tmp_db)
kb = kb_core.KB(tmp_db)

items = [kb.add_item('词条%d' % i, 'item') for i in range(3)]
kb.add_item('一条笔记', 'note', '笔记正文')
kb.add_item('一个日程', 'schedule', '', '2026-03-15 09:00')
kb.add_item('一段经历', 'experience', '经历正文', '2026-03-01')
kb.add_item('一个脚本', 'run', 'print(1)')
kb.add_relation(items[0], items[1])
kb.reload()

total = sum(len(kb.by_table[t]) for t in kb_core.TABLES)
print('素材总数:', total)

print('\n=== Markdown 导出 ===')
md_n = kb_export.export_markdown(kb, None, out)
check('导出条数 = 总数', md_n, total)

# 检查目录结构
for t in kb_core.TABLES:
    label = kb_core.TABLE_LABEL[t]
    d = os.path.join(out, label)
    n = len(kb.by_table.get(t, []))
    if n:
        exists = os.path.isdir(d)
        files = len([f for f in os.listdir(d) if f.endswith('.md')]) \
            if exists else 0
        print('  %-4s 目录存在=%s 文件数=%d' % (label, exists, files))
        check('%s 文件数对' % label, files, n)

check('有索引', os.path.exists(os.path.join(out, '索引.md')), True)

print('\n=== JSON 导出 ===')
jp = os.path.join(out, '数据.json')
js_n = kb_export.export_json(kb, None, jp)
check('JSON 条数 = 总数', js_n, total)

with open(jp, encoding='utf-8') as f:
    data = json.load(f)
check('JSON 有 items', len(data['items']), total)
check('JSON 有导出时间', 'exported_at' in data, True)
check('JSON count 对', data['count'], total)

# 检查一条带关联的
with_rel = [i for i in data['items'] if i['relations']]
print('  有 1 条以上关联的素材: %d 条' % len(with_rel))
check('关联写进了 JSON', len(with_rel) > 0, True)

print('\n=== 只导出筛选结果 ===')
some = kb.by_table['item'][:2]
n2 = kb_export.export_json(kb, some, os.path.join(out, '部分.json'))
check('只导 2 条', n2, 2)

print('\n=== 文件名安全 ===')
check('斜杠被替换', kb_export.safe_name('a/b'), 'a_b')
check('空名有兜底', kb_export.safe_name(''), '未命名')
check('长名被截断', len(kb_export.safe_name('x' * 100)), 60)

kb.close()

print('\n=== 抽查一个 md 文件内容 ===')
d = os.path.join(out, kb_core.TABLE_LABEL[kb_core.T_NOTE])
if os.path.isdir(d):
    fs = [f for f in os.listdir(d) if f.endswith('.md')]
    if fs:
        print('  文件名:', fs[0])
        with open(os.path.join(d, fs[0]), encoding='utf-8') as f:
            content = f.read()
        print('  内容前 3 行:')
        for line in content.split('\n')[:3]:
            print('    ', line)
        check('md 以 # 开头', content.startswith('#'), True)

shutil.rmtree(out, ignore_errors=True)
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
