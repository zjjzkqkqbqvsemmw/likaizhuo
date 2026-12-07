# -*- coding: utf-8 -*-
"""测试导入：各种文件类型、md 拆代码块、VS Code snippets、文件夹批量"""
import json
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_import
from kb_core import T_NOTE, T_RUN

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-42s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-42s got=%r want=%r' % (label, got, want))
        bad += 1


# ---------- 准备测试文件 ----------
tmp = os.path.join(HERE, '_kb_tmp', 'import_src')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(os.path.join(tmp, 'sub'), exist_ok=True)

# 1. Markdown 带代码块
with open(os.path.join(tmp, 'py笔记.md'), 'w', encoding='utf-8') as f:
    f.write('# Python 技巧\n\n这是正文段落。\n\n'
            '```python\nprint("hello")\n```\n\n'
            '```python\nfor i in range(3):\n    print(i)\n```\n')
# 2. 纯代码文件
with open(os.path.join(tmp, 'backup.py'), 'w', encoding='utf-8') as f:
    f.write('import shutil\nshutil.copy("a", "b")\n')
# 3. 纯文本
with open(os.path.join(tmp, '随手记.txt'), 'w', encoding='utf-8') as f:
    f.write('今天想到一件事：把常用命令存起来。\n')
# 4. bash 脚本（放子目录）
with open(os.path.join(tmp, 'sub', 'deploy.sh'), 'w', encoding='utf-8') as f:
    f.write('#!/bin/bash\necho deploying\n')
# 5. VS Code snippets
with open(os.path.join(tmp, 'my.code-snippets'), 'w', encoding='utf-8') as f:
    json.dump({
        '打印日志': {'prefix': 'log', 'body': ['console.log($1)'],
                 'description': '快速打印'},
        '读文件': {'prefix': 'rf', 'body': ['with open($1) as f:', '    pass']},
    }, f, ensure_ascii=False)
# 6. 不应导入的文件
with open(os.path.join(tmp, 'image.png'), 'wb') as f:
    f.write(b'\x89PNG\r\n')


# ---------- 测试 ----------
db = os.path.join(HERE, '_kb_tmp', 'import_test.db')
# 分库结构：清掉整个 data 目录，避免多次运行累积
import shutil as _sh
_clean = os.path.join(HERE, '_kb_tmp', 'import_test')
_sh.rmtree(_clean, ignore_errors=True)
os.makedirs(_clean, exist_ok=True)
db = os.path.join(_clean, 'kb.db')
kb = kb_core.KB(db)

print('=== 预览 ===')
preview = kb_import.preview_folder(tmp)
print('  会处理 %d 个文件: %s' % (len(preview),
                              [os.path.basename(p) for p, _k in preview]))
check('预览找到 5 个文件', len(preview), 5)   # png 不算

print('\n=== 批量导入 ===')
res = kb_import.import_folder(kb, tmp)
print(res.summary())

check('总导入条数', res.total, 8)   # 2 笔记 + 6 运行
notes = [a for a in kb.assets.values() if a['table'] == T_NOTE]
runs = [a for a in kb.assets.values() if a['table'] == T_RUN]
print('  笔记 %d 条: %s' % (len(notes), [n['name'] for n in notes]))
print('  运行 %d 条: %s' % (len(runs), [r['name'] for r in runs]))

check('Markdown 标题被用作笔记名',
      any(n['name'] == 'Python 技巧' for n in notes), True)
check('Markdown 代码块拆成运行条目',
      sum(1 for r in runs if '代码' in r['name']), 2)
check('py 文件成运行条目', any(r['name'] == 'backup.py' for r in runs), True)
check('sh 文件成运行条目', any(r['name'] == 'deploy.sh' for r in runs), True)
check('txt 成笔记', any(n['name'] == '随手记' for n in notes), True)
check('snippets 拆成两条', sum(1 for r in runs if '打印日志' in r['name']
                            or '读文件' in r['name']), 2)
check('代码内容正确',
      any('shutil.copy' in r['content'] for r in runs), True)
check('snippet 带 prefix 注释',
      any('# prefix: log' in r['content'] for r in runs), True)

# ---------- 单个文件导入 ----------
print('\n=== 单文件导入 ===')
res2 = kb_import.ImportResult()
n = kb_import.import_file(kb, os.path.join(tmp, 'backup.py'), res2)
check('单文件导入返回 1', n, 1)

# 不支持的后缀
res3 = kb_import.ImportResult()
n2 = kb_import.import_file(kb, os.path.join(tmp, 'image.png'), res3)
check('不支持的后缀跳过', n2, 0)
check('跳过有记录', len(res3.skipped), 1)

kb.close()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
