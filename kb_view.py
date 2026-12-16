# -*- coding: utf-8 -*-
"""知识库 · 视图层

把界面需要的四块（模式控件 / 分类栏 / 条件行 / 结果列表）一次性组织好。
界面层照着画即可，不自己算任何东西。

    from kb_view import Session
    s = Session(kb, mode_id)
    s.click_tag(key).view()
"""
import kb_core
from kb_core import (ST_NONE, PAGE_SIZE,
                     DYN_SCAN_N, DYN_RENDER_INIT, DYN_RENDER_STEP, T_ITEM)

_DEFAULT_TABLES = object()


def build_view(kb, mode_id, states, page_no=1, dyn_shown=None, dyn_folded=False,
               scan_n=DYN_SCAN_N, tables=None, query='', per_page=None):
    """tables: 只显示这些素材类型（None/空 = 全部，即「首页」）。
    query : 搜索词，只保留命中的素材（空 = 不过滤）。
    per_page: 每页条数（None = 用默认 PAGE_SIZE）。
    """
    states = dict(states or {})
    pg = kb.page(states, page_no, tables, query, per_page=per_page)

    # ---------- 模式控件 ----------
    modes = kb.mode_list()
    cur = next((m for m in modes if m['id'] == mode_id), None)
    mode_block = {'current': cur, 'options': modes,
                  'title': cur['name'] if cur else '（未选模式）'}

    # ---------- 侧边栏：各类型数量 ----------
    counts = kb.type_counts(states, query)
    sidebar = {
        'counts': counts,
        'selected': set(tables) if tables else set(),
        'all_selected': not tables,     # 没勾任何一类 = 首页（显示全部）
        'query': query,
    }

    # ---------- 分类栏 · 第 1 块 ----------
    top = []
    for a in kb.top_categories(mode_id):
        st = states.get(a['key'], ST_NONE)
        top.append({'key': a['key'], 'name': a['name'], 'state': st,
                    'badge': kb.state_label(st), 'expanded': st != ST_NONE})

    # ---------- 分类栏 · 第 2 块 ----------
    top_keys = {t['key'] for t in top}
    order = [t['key'] for t in top] + [
        k for k, s in states.items() if s != ST_NONE and k not in top_keys]
    expand_rows, seen = [], set()
    for k in order:
        st = states.get(k, ST_NONE)
        if st == ST_NONE or k not in kb.assets or k in seen:
            continue
        seen.add(k)
        rels = []
        for a in kb.related_categories(k):
            rst = states.get(a['key'], ST_NONE)
            rels.append({'key': a['key'], 'name': a['name'],
                         'state': rst, 'badge': kb.state_label(rst)})
        expand_rows.append({
            'head': {'key': k, 'name': kb.assets[k]['name'],
                     'state': st, 'badge': kb.state_label(st)},
            'related': rels,
        })

    # ---------- 分类栏 · 第 3 块 ----------
    dyn_all = kb.dynamic_categories(pg['all_rows'], states, mode_id, scan_n)
    limit = dyn_shown if dyn_shown is not None else DYN_RENDER_INIT
    visible = dyn_all[:limit]
    dyn_block = {
        'hidden': len(dyn_all) == 0,
        'folded': dyn_folded,
        'items': [{'key': a['key'], 'name': a['name'],
                   'state': states.get(a['key'], ST_NONE),
                   'badge': kb.state_label(states.get(a['key'], ST_NONE))}
                  for a in visible],
        'total': len(dyn_all),
        'shown': len(visible),
        'more': max(0, len(dyn_all) - len(visible)),
        'more_step': DYN_RENDER_STEP,
        'scan_n': scan_n,
        'scope': len(pg['all_rows']),
    }

    # ---------- 条件行 ----------
    condition = {
        'text': kb.formula(states, mode_id),
        'hint': kb.empty_hint(states, pg['meta']),
        'is_empty': pg['meta'].get('empty_kind') is not None,
        'can_clear': any(s != ST_NONE for s in states.values()),
    }

    # ---------- 结果列表：名字 + 类型 + 权重（不带时间） ----------
    result = {
        'rows': [{'key': r['key'], 'name': r['name'],
                  'type_label': r['type_label'], 'weight': r['weight']}
                 for r in pg['rows']],
        # 完整结果（不分页），词条页分组用
        'all_keys': [r['key'] for r in pg['all_rows']],
        'total': pg['total'],
        'pages': pg['pages'],
        'page_no': pg['page_no'],
        'page_size': PAGE_SIZE,
        'prev_disabled': pg['meta'] is not None and pg['page_no'] <= 1,
        'next_disabled': pg['page_no'] >= pg['pages'],
        'show_pager': pg['pages'] > 0,
    }

    # ---------- 每行展开后的详情（点开才算，这里只给数据） ----------
    details = {}
    for r in pg['rows']:
        details[r['key']] = build_detail(kb, r['key'])

    diag = {'invalid_relations': len(kb.invalid_relations),
            'details': kb.invalid_relations}

    return {'mode': mode_block,
            'sidebar': sidebar,
            'bar': {'top': top, 'expand_rows': expand_rows, 'dynamic': dyn_block},
            'condition': condition, 'result': result, 'diag': diag,
            'details': details,
            'session': {'mode_id': mode_id, 'states': states,
                        'page_no': pg['page_no'],
                        'tables': set(tables) if tables else set()}}


def build_detail(kb, key):
    """某条素材的详情：基本信息 + 一级关联（可点）+ 它自己的素材内容。"""
    a = kb.assets.get(key)
    if not a:
        return None
    rels = []
    for k in sorted(kb.rel.get(key, ()),
                    key=lambda x: kb.order_index.get(x, 0)):
        b = kb.assets.get(k)
        if b:
            rels.append({'key': b['key'], 'name': b['name'],
                         'type': b['table'], 'type_label': b['type_label']})
    # 素材内容：和它有关联的非词条素材（笔记/日程/经历/运行），以及其他词条
    materials, others = [], []
    for r in rels:
        (others if r['type'] == T_ITEM else materials).append(r)
    return {
        'key': key,
        'name': a['name'],
        'type': a['table'],
        'type_label': a['type_label'],
        'content': a.get('content', ''),
        'time': a.get('time', ''),
        'related': rels,          # 一级关联，可点
        'materials': materials,   # 它的素材（笔记/日程/经历/运行）
        'others': others,         # 关联的其它词条
    }


def build_relation_editor(kb, mode_id, target_key, selected=None):
    """编辑关联用的分类栏：和分类栏同一结构，但只有两态（已关联/未关联）。

    selected 为 None 时，取该素材当前的一级关联。
    """
    sel = set(kb.rel.get(target_key, ())) if selected is None else set(selected)

    top, top_keys = [], set()
    for a in kb.top_categories(mode_id):
        k = a['key']
        top_keys.add(k)
        top.append({'key': k, 'name': a['name'], 'linked': k in sel,
                    'expanded': k in sel})

    rows = []
    seen = set()
    order = list(top_keys) + [k for k in sel if k not in top_keys]
    for k in order:
        if k in seen or k not in kb.assets or k not in sel:
            continue
        seen.add(k)
        rels = []
        for a in kb.related_categories(k):
            rels.append({'key': a['key'], 'name': a['name'],
                         'linked': a['key'] in sel})
        rows.append({'head': kb.assets[k]['name'], 'key': k,
                     'related': rels})
    return {'target': target_key, 'selected': sel, 'top': top, 'rows': rows}


class Session:
    """一次界面会话的全部状态。点标签、翻页、切模式、更多都走这里。"""

    def __init__(self, kb, mode_id=None, dyn_shown=None):
        self.kb = kb
        modes = kb.mode_list()
        self.mode_id = (mode_id if mode_id is not None
                        else (modes[0]['id'] if modes else None))
        self.states = {}
        self.page_no = 1
        self.dyn_shown = dyn_shown
        self.dyn_folded = False
        self.tables = set()          # 侧边栏勾选的素材类型；空 = 首页（全部）
        self.query = ''              # 搜索词
        self._view_cache = {}
        self._view_cache_version = None

    def set_query(self, text):
        """改搜索词：页码回 1，重算动态标签。"""
        text = (text or '').strip()
        if text == self.query:
            return self
        self.query = text
        self.page_no = 1
        self.dyn_shown = None
        return self

    def toggle_type(self, table):
        """侧边栏勾选/取消某一类素材。全不勾 = 首页（显示全部）。"""
        self.tables ^= {table}
        self.page_no = 1
        self.dyn_shown = None
        return self

    def show_all_types(self):
        """回到首页：显示全部五种。"""
        self.tables.clear()
        self.page_no = 1
        self.dyn_shown = None
        return self

    def click_tag(self, key):
        """点标签：未选→∩→∪→−→未选，然后页码回 1、重算动态标签。"""
        nxt = kb_core._next_state(self.states.get(key, ST_NONE))
        if nxt == ST_NONE:
            self.states.pop(key, None)
        else:
            self.states[key] = nxt
        self.page_no = 1
        self.dyn_shown = None
        return self

    def click_row_head(self, key):
        """点行首：切回未选中，该行收起。"""
        if self.states.pop(key, None) is not None:
            self.page_no = 1
            self.dyn_shown = None
        return self

    def clear(self):
        self.states.clear()
        self.page_no = 1
        self.dyn_shown = None
        self.dyn_folded = False
        return self

    def go_page(self, delta):
        """翻页：不重算、不写任何时间。"""
        self.page_no = max(1, self.page_no + delta)
        return self

    def switch_mode(self, mode_id):
        """切模式：清四态、重取一级、页码回 1。"""
        if mode_id == self.mode_id:
            return self
        self.mode_id = mode_id
        self.states.clear()
        self.page_no = 1
        self.dyn_shown = None
        self.dyn_folded = False
        return self

    def more(self):
        cur = self.dyn_shown if self.dyn_shown is not None else DYN_RENDER_INIT
        self.dyn_shown = cur + DYN_RENDER_STEP
        return self

    def toggle_dyn(self):
        self.dyn_folded = not self.dyn_folded
        return self

    def view(self, per_page=None, tables=_DEFAULT_TABLES):
        """取视图；同一数据版本 + 同一查询条件直接复用上一次结果。

        数据写入由 KB.data_version 驱动缓存失效，不再用名字/顺序签名猜。
        tables 传明确列表时覆盖当前会话勾选（词条页固定只看 item）。
        """
        use_tables = (self.tables or None) if tables is _DEFAULT_TABLES else tables
        ver = getattr(self.kb, 'data_version', None)
        if self._view_cache_version != ver:
            self._view_cache = {}
            self._view_cache_version = ver
        frozen_tables = frozenset(use_tables) if use_tables else frozenset()
        key = (self.mode_id, tuple(sorted(self.states.items())),
               self.page_no, self.dyn_shown, self.dyn_folded,
               frozen_tables, self.query, per_page)
        cached = self._view_cache.get(key)
        if cached is not None:
            return cached
        val = build_view(self.kb, self.mode_id, self.states, self.page_no,
                         self.dyn_shown, self.dyn_folded,
                         tables=use_tables, query=self.query,
                         per_page=per_page)
        if len(self._view_cache) >= 16:
            self._view_cache.clear()
        self._view_cache[key] = val
        return val
