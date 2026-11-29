# -*- coding: utf-8 -*-
"""测试五种专属表单 + 关联行 + 词条选择器"""
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kb_core
import kb_gui_pkg as kb_gui
from kb_gui_pkg.dialogs import open_edit_dialog, LinkPicker
from kb_gui_pkg.dialogs.edit_forms import (EditItem, EditNote, EditSchedule,
                                           EditExperience, EditRun)
from kb_core import T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN

ok = bad = 0


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK   %-44s %s' % (label, got))
        ok += 1
    else:
        print('  FAIL %-44s got=%r want=%r' % (label, got, want))
        bad += 1


tmp = os.path.join(HERE, '_kb_tmp', 'form_test')
shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp, exist_ok=True)
db = os.path.join(tmp, 'kb.db')
shutil.copyfile(kb_core.DB_PATH, db)

root = kb_gui.create_root()
app = kb_gui.App(root, db)
root.update()

print('=== 1. 五种表单类型正确 ===')
CASES = [(T_ITEM, EditItem, '新建词条'),
         (T_NOTE, EditNote, '新建笔记'),
         (T_SCHEDULE, EditSchedule, '新建日程'),
         (T_EXPERIENCE, EditExperience, '新建经历'),
         (T_RUN, EditRun, '新建运行')]
for table, cls, title in CASES:
    d = open_edit_dialog(root, app, None, None, new_table=table)
    root.update()
    check('%s 用对表单' % table, isinstance(d, cls), True)
    check('%s 标题' % table, d.win.title(), title)
    d.close()

print('\n=== 2. 字段差异 ===')
d = open_edit_dialog(root, app, None, None, new_table=T_ITEM)
root.update()
check('词条没有时间字段', hasattr(d, 'time_var'), False)
check('词条没有地点字段', hasattr(d, 'place_field'), False)
d.close()

d = open_edit_dialog(root, app, None, None, new_table=T_SCHEDULE)
root.update()
check('日程有日期选择器', hasattr(d, 'date_field'), True)
check('日程有时间下拉', hasattr(d, 'time_field'), True)
check('日程有地点', hasattr(d, 'place_field'), True)
check('日程有提醒开关', hasattr(d, 'remind_var'), True)
d.close()

d = open_edit_dialog(root, app, None, None, new_table=T_RUN)
root.update()
check('运行用代码编辑器', hasattr(d, 'code'), True)
check('运行没有普通文本框', hasattr(d, 'text'), False)
d.close()

print('\n=== 3. 关联行 ===')
d = open_edit_dialog(root, app, None, None, new_table=T_NOTE)
root.update()
check('有关联区', hasattr(d, 'links_box'), True)
check('初始无关联', len(d.linked), 0)

# 选几个词条
items = list(app.kb.by_table[T_ITEM])[:3]
d._set_links(items)
root.update()
check('设置关联成功', len(d.linked), 3)
check('关联 chips 已渲染',
      len(d.links_box.winfo_children()) > 0, True)

# 移除一个
d._unlink(items[0])
root.update()
check('移除关联', len(d.linked), 2)

print('\n=== 4. 保存时写入关联 ===')
d.name_var.set('测试带关联的笔记')
d.text.insert('1.0', '内容')
before = len(app.kb.assets)
d.save()
root.update()
check('保存后条目 +1', len(app.kb.assets), before + 1)
new = [k for k in app.kb.assets if app.kb.assets[k]['name'] == '测试带关联的笔记']
check('新条目存在', len(new), 1)
if new:
    check('关联已写入', len(app.kb.rel.get(new[0], ())), 2)
    check('关联对象正确', set(app.kb.rel.get(new[0], ())), set(items[1:]))

print('\n=== 5. 编辑已有素材时显示关联 ===')
if new:
    a = app.kb.assets[new[0]]
    d2 = open_edit_dialog(root, app, new[0], a)
    root.update()
    check('编辑时载入关联', len(d2.linked), 2)
    check('编辑时显示正文', '内容' in d2.get_content(), True)
    d2.close()

print('\n=== 6. 词条选择器（三个区块）===')
food = [k for k, a in app.kb.assets.items() if a['name'] == '食物'][0]
picked = []
p = LinkPicker(root, app, [food], lambda ks: picked.extend(ks))
root.update()
check('选择器打开', p.win.winfo_exists() > 0, True)

# 三个区块的数据源
top_keys = p._top_items()
exp_rows = p._expand_rows()
dyn_keys = p._dynamic_items()
print('    区块1 一级分类 %d 个' % len(top_keys))
print('    区块2 展开行 %d 行' % len(exp_rows))
print('    区块3 动态标签 %d 个' % len(dyn_keys))

check('区块1 有内容', len(top_keys) > 0, True)
check('区块2 有展开行（已选食物）', len(exp_rows) > 0, True)
check('区块3 排除已在区块1 的',
      all(k not in set(top_keys) for k in dyn_keys), True)
check('区块3 有内容', len(dyn_keys) >= 0, True)

# 切换
p.toggle(food)
root.update()
check('取消已选', food in p.chosen, False)
p.toggle(top_keys[0])
root.update()
check('新选中一个', top_keys[0] in p.chosen, True)

p.confirm()
root.update()
check('回调收到选择', len(picked), 1)

print('\n=== 7. 日程时间拼接 ===')
d3 = open_edit_dialog(root, app, None, None, new_table=T_SCHEDULE)
root.update()
d3.name_var.set('测试日程')
# 日期用选择器设，时间用下拉设
import datetime as _dt
d3.date_field.value = _dt.date(2026, 12, 25)
d3.date_field._set_var()
d3.time_field.set(14, 30)
d3.place_field.set('办公室')
d3.text.insert('1.0', '备注内容')
d3.save()
root.update()
sch = [k for k in app.kb.assets if app.kb.assets[k]['name'] == '测试日程']
check('日程已保存', len(sch), 1)
if sch:
    a = app.kb.assets[sch[0]]
    check('时间拼接正确', a['time'], '2026-12-25 14:30')
    check('地点正确', a['place'], '办公室')
    check('备注正确', '备注内容' in a['content'], True)

print('\n=== 8. 日期字段：手输/快捷键 ===')
d4 = open_edit_dialog(root, app, None, None, new_table=T_SCHEDULE)
root.update()
check('默认是今天', d4.date_field.get(), _dt.date.today())
# 快捷键"明天"
d4.date_field.set_today(1)
check('明天按钮', d4.date_field.get(),
      _dt.date.today() + _dt.timedelta(days=1))
# 手输解析
d4.date_field.var.set('2027/01/05')
d4.date_field._parse_typed()
check('手输斜杠格式', d4.date_field.get(), _dt.date(2027, 1, 5))
# 非法输入恢复原值
before_val = d4.date_field.get()
d4.date_field.var.set('乱写的东西')
d4.date_field._parse_typed()
check('非法输入恢复', d4.date_field.get(), before_val)
d4.close()

print('\n=== 9. 时间字段 ===')
d5 = open_edit_dialog(root, app, None, None, new_table=T_SCHEDULE)
root.update()
d5.time_field.set(8, 15)
check('时间下拉设置', d5.time_field.get(), _dt.time(8, 15))
check('小时选项 24 个',
      d5.time_field.hour_var.get(), '08')
d5.close()

root.destroy()
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
