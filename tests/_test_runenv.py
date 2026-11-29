# -*- coding: utf-8 -*-
"""测试代码执行：变量保留、pandas、DataFrame 显示、表达式回显"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
from kb_core import T_RUN

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-40s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-40s got=%r want=%r' % (label, got, want))
        bad += 1


db = os.path.join(HERE, '_kb_tmp', 'run_test.db')
if os.path.exists(db):
    os.remove(db)
kb = kb_core.KB(db)

k = kb.add_item('测试代码', T_RUN, 'x = 10')
kb.reload()

print('=== 1. 变量保留 ===')
ok1, out1 = kb.run_code(k)
check('第一段执行成功', ok1, True)

kb.update_item(k, content='y = x * 2\nprint(y)')
ok2, out2 = kb.run_code(k)
check('第二段能用到第一段的 x', out2.strip(), '20')

print('\n=== 2. 预导入 pandas ===')
kb.reset_namespace(k)
kb.update_item(k, content='print(pd.__version__)')
ok3, out3 = kb.run_code(k)
check('pd 已预导入', ok3 and out3.strip().startswith('3.'), True)
print('    pandas 版本:', out3.strip())

print('\n=== 3. DataFrame 显示 ===')
kb.update_item(k, content=(
    "df = pd.DataFrame({'name': ['苹果', '香蕉', '橘子'],\n"
    "                   'price': [5.5, 3.2, 4.0],\n"
    "                   'qty': [10, 20, 15]})\n"
    "df"))
ok4, out4 = kb.run_code(k)
print('--- 输出 ---')
print(out4)
print('--- 结束 ---')
check('DataFrame 有表头', 'name' in out4 and 'price' in out4, True)
check('DataFrame 有数据', '苹果' in out4, True)
check('显示行列数', '行 ×' in out4, True)

print('\n=== 4. 最后一行表达式回显 ===')
kb.update_item(k, content='2 + 3')
ok5, out5 = kb.run_code(k)
check('表达式回显 5', out5.strip(), '5')

print('\n=== 5. numpy 数组 ===')
kb.update_item(k, content='np.array([1, 2, 3]) * 2')
ok6, out6 = kb.run_code(k)
check('numpy 结果可读', 'array' in out6 and '2 4 6' in out6, True)

print('\n=== 6. 语法错误 ===')
kb.update_item(k, content='def f(:\n  pass')
ok7, out7 = kb.run_code(k)
check('语法错误被捕获', ok7, False)

print('\n=== 7. 运行时错误 ===')
kb.update_item(k, content='1/0')
ok8, out8 = kb.run_code(k)
check('除零错误被捕获', ok8, False)
check('有 traceback', 'ZeroDivisionError' in out8, True)

print('\n=== 8. 重置命名空间 ===')
kb.update_item(k, content='print(x)')
kb.reset_namespace(k)
ok9, out9 = kb.run_code(k)
check('重置后 x 不存在', ok9, False)

kb.close()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
