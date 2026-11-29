# -*- coding: utf-8 -*-
"""测试代码编辑区：高亮、行号、缩进、读写"""
import sys
import os
import tkinter as tk

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from kb_gui_pkg.code_editor import CodeEditor, HAS_PYGMENTS, color_of
from kb_gui_pkg.theme import Theme

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-42s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-42s got=%r want=%r' % (label, got, want))
        bad += 1


CODE = '\n'.join([
    'def hello(name):',
    '    # 这是注释',
    '    msg = "你好 " + name',
    '    print(msg)',
    '    return 42',
])

root = tk.Tk()
root.withdraw()
theme = Theme()

check('Pygments 可用', HAS_PYGMENTS, True)

ed = CodeEditor(root, theme, height=8, lang='python')
ed.set_text(CODE)
root.update()

check('读回内容一致', ed.get_text(), CODE)
check('行号到第 5 行', ed.gutter.get('1.0', 'end-1c').strip(),
      '1\n2\n3\n4\n5')

tags = [t for t in ed.text.tag_names() if t.startswith('tok_')]
check('配置了高亮标签', len(tags) > 0, True)

for tag in ('tok_Keyword', 'tok_Comment', 'tok_Literal_String',
            'tok_Literal_Number'):
    rng = ed.text.tag_ranges(tag)
    print('    %-24s 段数=%d' % (tag, len(rng) // 2))

check('关键字有高亮', len(ed.text.tag_ranges('tok_Keyword')) > 0, True)
check('注释有高亮', len(ed.text.tag_ranges('tok_Comment')) > 0, True)
check('字符串有高亮', len(ed.text.tag_ranges('tok_Literal_String')) > 0, True)
check('数字有高亮', len(ed.text.tag_ranges('tok_Literal_Number')) > 0, True)

# 换语言
ed2 = CodeEditor(root, theme, height=6, lang='sql')
ed2.set_text('SELECT * FROM t WHERE id = 1;')
root.update()
check('SQL 关键字有高亮',
      len(ed2.text.tag_ranges('tok_Keyword')) > 0, True)

# 空内容不报错
ed3 = CodeEditor(root, theme, height=4, lang='python')
ed3.set_text('')
root.update()
check('空内容不崩', ed3.get_text(), '')

# 未知语言降级
ed4 = CodeEditor(root, theme, height=4, lang='unknownlang')
ed4.set_text('abc')
root.update()
check('未知语言不崩', ed4.get_text(), 'abc')

# 语言别名
check('py 别名映射', ed.lang, 'python')

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
