# -*- coding: utf-8 -*-
"""测试本地模型模块（没启动 Ollama 时自动跳过）"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from kb_local_ai import Ollama, is_alive, DEFAULT_MODEL

ok = bad = skip = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-40s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-40s got=%r want=%r' % (label, got, want))
        bad += 1


ai = Ollama()

print('=== 服务状态 ===')
alive = ai.alive()
print('  Ollama 在运行:', alive)
if not alive:
    print('  （没启动 Ollama，跳过在线测试）')
    print('\n结果：0 通过 / 0 失败（跳过）')
    sys.exit(0)

print('\n=== 模型列表 ===')
mods = ai.models()
print('  ', mods)
check('有模型可用', len(mods) > 0, True)
check('pick_model 返回名字', bool(ai.pick_model()), True)

print('\n=== 调用 ===')
out = ai.ask('用两个字回答：你是谁？')
check('ask 有返回', len(out) > 0, True)
print('   回答:', out[:60])

print('\n=== 摘要 ===')
s = ai.summarize('苹果是水果。香蕉也是水果。水果很甜。')
check('summarize 有返回', len(s) > 0, True)
print('   摘要:', s[:100])

print('\n=== 标签 ===')
t = ai.tag('今天用 pandas 分析了销售数据并画了柱状图')
check('tag 有返回', len(t) > 0, True)
print('   标签:', t[:80])

print('\n=== 出错不抛异常 ===')
bad_ai = Ollama(base='http://127.0.0.1:1')     # 不存在的端口
check('连不上返回空', bad_ai.ask('测试'), '')
check('连不上 alive=False', bad_ai.alive(), False)

print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
