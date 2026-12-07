# -*- coding: utf-8 -*-
"""界面层 · 各类型专属页面

每个页面就是一类素材的独立工作区：
    首页 home       总览
    词条 item       分类栏 + 集合运算
    笔记 note       列表 + Markdown 阅读
    日程 schedule   月历视图
    经历 experience 时间线卡片
    运行 run        代码编辑器 + 输出
    分屏 split      划线 → 卡片
    数据表 table    按表格看（占位）
    附件 attach     全部附件汇总（占位）
"""
from .base import Page
from .home_page import HomePage
from .item_page import ItemPage
from .note_page import NotePage
from .schedule_page import SchedulePage
from .experience_page import ExperiencePage
from .run_page import RunPage
from .split_page import SplitPage
from .table_page import TablePage
from .attach_page import AttachPage

#: 页面 id → 类（侧边栏按这个顺序）
PAGES = {
    'home': HomePage,
    'item': ItemPage,
    'note': NotePage,
    'schedule': SchedulePage,
    'experience': ExperiencePage,
    'run': RunPage,
    'split': SplitPage,
    'table': TablePage,
    'attach': AttachPage,
}

__all__ = ['Page', 'HomePage', 'ItemPage', 'NotePage', 'SchedulePage',
           'ExperiencePage', 'RunPage', 'SplitPage', 'TablePage',
           'AttachPage', 'PAGES']
