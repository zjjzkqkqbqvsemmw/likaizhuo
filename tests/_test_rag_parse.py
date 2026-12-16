# -*- coding: utf-8 -*-
"""测试模型输出解析：模拟各种畸形输出"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from kb_rag import parse_classify, parse_tags

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-46s %r' % (label, got))
        ok += 1
    else:
        print('  FAIL %-46s got=%r want=%r' % (label, got, want))
        bad += 1


print('=== 标准输出 ===')
check('标准 JSON', parse_classify('{"type":"note","name":"装修心得"}'),
      ('note', '装修心得'))

print('\n=== 带代码块 ===')
check('markdown 包裹',
      parse_classify('```json\n{"type":"schedule","name":"体检"}\n```'),
      ('schedule', '体检'))

print('\n=== 前后有废话 ===')
check('前后有文字',
      parse_classify('好的，分类如下：{"type":"item","name":"水果"} 完成'),
      ('item', '水果'))

print('\n=== 中文类型 ===')
check('中文 type 笔记', parse_classify('{"type":"笔记","name":"日记"}'),
      ('note', '日记'))
check('中文 type 闲聊', parse_classify('{"type":"闲聊","name":""}'),
      ('chat', ''))

print('\n=== 畸形输出 ===')
check('空字符串', parse_classify(''), ('chat', ''))
check('None', parse_classify(None), ('chat', ''))
check('纯文字', parse_classify('这是一段闲聊'), ('chat', ''))
check('残缺 JSON', parse_classify('{"type":"note"'), ('note', ''))
check('非法类型降级', parse_classify('{"type":"????","name":"x"}'),
      ('chat', ''))
check('列表不是字典', parse_classify('[1,2,3]'), ('chat', ''))
check('数字 type', parse_classify('{"type":123,"name":"x"}'), ('chat', ''))

print('\n=== 宽松匹配 ===')
check('引号包裹',
      parse_classify('"type": "experience", "name": "爬山"'),
      ('experience', '爬山'))

print('\n=== 名称清洗 ===')
check('名称带引号',
      parse_classify('{"type":"note","name":"「书本」"}'), ('note', '书本'))
check('超长名称截断',
      len(parse_classify('{"type":"note","name":"%s"}' % ('长' * 100))[1]),
      40)

print('\n=== 标签解析 ===')
check('逗号分隔', parse_tags('装修,预算,瓷砖'), ['装修', '预算', '瓷砖'])
check('中文逗号', parse_tags('装修，预算'), ['装修', '预算'])
check('带序号', parse_tags('1. 装修 2. 预算'), ['装修', '预算'])
check('带方括号', parse_tags('["装修", "预算"]'), ['装修', '预算'])
check('空', parse_tags(''), [])
check('None', parse_tags(None), [])
check('去重', parse_tags('装修,装修,预算'), ['装修', '预算'])
check('超长丢弃', parse_tags('这是一个特别特别特别长的标签名超过限制'), [])

print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
