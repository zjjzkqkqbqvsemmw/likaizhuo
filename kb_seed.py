# -*- coding: utf-8 -*-
"""首次运行时的初始化：建默认模式 + 写入演示数据

只在库为空（没有任何模式）时执行，之后绝不覆盖用户数据。
"""
import kb_core
from kb_core import T_ITEM, T_NOTE, T_SCHEDULE, T_EXPERIENCE, T_RUN


def is_empty(kb):
    """库需要初始化吗？

    以「有没有模式」为准：没有模式 = 从没用过（或库被破坏），
    此时应该写入演示数据。素材多少不影响判断，
    避免"库里有残留的几条素材但没模式"这种坏状态被跳过。
    """
    return not kb.mode_list()


def bootstrap(kb):
    """第一次启动：建结构 + 演示数据。返回是否有写入。"""
    if not is_empty(kb):
        return False

    # ---------- 1. 模式 ----------
    m_daily = kb.add_mode('日常')
    m_work = kb.add_mode('工作')
    mode = m_daily or (kb.mode_list()[0]['id'] if kb.mode_list() else None)
    if mode is None:
        return False

    # ---------- 2. 词条 ----------
    def add(name, content=''):
        return kb.add_item(name, T_ITEM, content)

    food = add('食物', '吃的东西')
    fruit = add('水果')
    veg = add('蔬菜')
    staple = add('主食')
    meat = add('肉蛋')
    sweet = add('甜')
    animal = add('动物')
    cat = add('猫')
    dog = add('狗')
    thing = add('物品')
    elec = add('电子')
    phone = add('手机')
    pc = add('电脑')
    home = add('家装')
    sofa = add('沙发')
    bed = add('床垫')
    apple = add('苹果')
    banana = add('香蕉')
    grape = add('葡萄')
    cabbage = add('白菜')
    rice = add('米饭')
    egg = add('鸡蛋')

    # ---------- 3. 关系 ----------
    rel = [
        (food, fruit), (food, veg), (food, staple), (food, meat),
        (fruit, apple), (fruit, banana), (fruit, grape), (fruit, sweet),
        (apple, sweet), (grape, sweet),
        (veg, cabbage), (staple, rice), (meat, egg),
        (animal, cat), (animal, dog),
        (thing, elec), (elec, phone), (elec, pc),
        (thing, home), (home, sofa), (home, bed),
    ]
    for a, b in rel:
        kb.add_relation(a, b)

    # ---------- 4. 一级分类 ----------
    kb.set_top(mode, [food, animal, thing, elec, home])

    # ---------- 5. 笔记 ----------
    n1 = kb.add_item('苹果怎么挑', T_NOTE,
                     "# 挑苹果的几个要点\n\n"
                     "买苹果主要看这几点：\n\n"
                     "- **表皮**：光滑、有自然光泽\n"
                     "- **手感**：拿起来沉，水分足\n"
                     "- **果脐**：凹得深的更甜\n\n"
                     "参考 [[冰箱收纳心得]] 里的保存方法。\n")
    n2 = kb.add_item('冰箱收纳心得', T_NOTE,
                     "# 冰箱收纳\n\n"
                     "## 分区\n\n"
                     "1. 上层：熟食、剩菜\n"
                     "2. 中层：蛋奶、豆制品\n"
                     "3. 下层：生肉、海鲜\n"
                     "4. 抽屉：蔬菜水果分开\n\n"
                     "别放冰箱：香蕉、土豆、洋葱\n")
    n3 = kb.add_item('本周待办', T_NOTE,
                     "- [ ] 周三体检（空腹）\n"
                     "- [ ] 买苹果、白菜、鸡蛋\n"
                     "- [ ] 整理冰箱\n")
    for a, b in ((n1, apple), (n1, fruit), (n2, food),
                 (n2, apple), (n2, cabbage), (n3, food), (n3, apple)):
        kb.add_relation(a, b)

    # ---------- 6. 日程 ----------
    s1 = kb.add_item('周末买菜', T_SCHEDULE, '苹果、白菜、鸡蛋',
                     '2026-12-05 09:30', '菜市场')
    s2 = kb.add_item('周三体检', T_SCHEDULE, '空腹，带体检表',
                     '2026-12-09 08:00', '市第一医院')
    for a, b in ((s1, food), (s2, food)):
        kb.add_relation(a, b)

    # ---------- 7. 经历 ----------
    e1 = kb.add_item('挑榴莲的经历', T_EXPERIENCE,
                     "第一次自己挑榴莲，被坑了。\n\n"
                     "**教训**：\n"
                     "1. 摇一摇，有轻微晃动说明熟了\n"
                     "2. 闻底部，有香味但不能太冲\n"
                     "3. 尖刺捏两根，能靠拢说明熟\n",
                     '2026-03', '水果店')
    kb.add_relation(e1, fruit)

    # ---------- 8. 运行 ----------
    r1 = kb.add_item('每日整理', T_RUN,
                     "items = ['苹果', '白菜', '鸡蛋']\n"
                     "print('今天要整理：')\n"
                     "for i, x in enumerate(items, 1):\n"
                     "    print('  %d. %s' % (i, x))\n"
                     "len(items)")
    kb.add_relation(r1, food)

    r2 = kb.add_item('pandas 示例', T_RUN,
                     "df = pd.DataFrame({'name': ['苹果', '香蕉'],\n"
                     "                   'price': [5.5, 3.2],\n"
                     "                   'qty': [10, 20]})\n"
                     "df['total'] = df['price'] * df['qty']\n"
                     "df")
    kb.add_relation(r2, food)

    kb.reload()
    return True
