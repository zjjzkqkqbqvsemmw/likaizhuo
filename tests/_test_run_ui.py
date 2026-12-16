# -*- coding: utf-8 -*-
"""测试界面里的运行：变量保留、重置、reload 不清变量"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_gui_pkg as kb_gui
from kb_core import T_RUN

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-42s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-42s got=%r want=%r' % (label, got, want))
        bad += 1


root = kb_gui.create_root()
_fixture = os.path.join(HERE, '_kb_tmp', 'fixture_data')
shutil.rmtree(_fixture, ignore_errors=True)
os.makedirs(_fixture, exist_ok=True)
app = kb_gui.App(root, _fixture)
import kb_seed as _seed_mod
_seed_mod.bootstrap(app.kb)
app.kb.reload()
app.s.switch_mode(app.kb.mode_list()[0]['id'])
app.refresh()

root.update()
kb = app.kb

k = kb.by_table[T_RUN][0]
kb.update_item(k, content='a = 100')
kb.reset_namespace(k)
ok1, _ = kb.run_code(k)
check('第一段跑通', ok1, True)

# 界面跑第二段
kb.update_item(k, content='print(a * 2)')
ok2, out2 = kb.run_code(k)
check('第二段能用到 a', out2.strip(), '200')

# reload 之后变量还在
kb.reload()
ok3, out3 = kb.run_code(k)
check('reload 后变量保留', out3.strip(), '200')

# 界面的 on_run 不改掉变量
app.on_run(k)
root.update()
ok4, out4 = kb.run_code(k)
check('界面上跑一次后变量还在', out4.strip(), '200')

# 重置
app.on_reset_env(k)
root.update()
ok5, out5 = kb.run_code(k)
check('重置后 a 不存在', ok5, False)

# DataFrame 在界面里也能跑
kb.update_item(k, content=(
    "df = pd.DataFrame({'a': [1, 2, 3], 'b': [4, 5, 6]})\n"
    "df.describe()"))
ok6, out6 = kb.run_code(k)
check('DataFrame.describe 可读', ok6 and 'mean' in out6, True)

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
