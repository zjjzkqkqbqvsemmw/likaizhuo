# -*- coding: utf-8 -*-
"""分层时间筛选器：年 → 季 → 月 → 日（四状态公式）

和分类栏完全一致的公式：

    (交集的值同时满足) ∪ (并集的值满足之一) − (排除的值之一)

层与层之间是 ∩。
"""
import datetime
import tkinter as tk

from ..theme import tb, FONT, F9, OUTLINE, LINK, label
from ..widgets import Dialog, Chip

QUARTER_NAMES = ['第一季', '第二季', '第三季', '第四季']
STATE_NONE = 0
STATE_AND = 1
STATE_OR = 2
STATE_NOT = 3

LAYER_NAME = {'year': '年', 'quarter': '季', 'month': '月', 'day': '日'}


class LayerFilter:
    """筛选条件。每层是 {值: 状态}。"""

    LAYERS = ('year', 'quarter', 'month', 'day')

    def __init__(self):
        self.values = {k: {} for k in self.LAYERS}
        self.rng = None

    # ---------- 基本 ----------
    def clear(self):
        for k in self.LAYERS:
            self.values[k] = {}
        self.rng = None

    def clear_layer(self, layer):
        self.values[layer] = {}

    def cycle(self, layer, val):
        """未选 → ∪并集 → −排除 → 未选（不经过 ∩）"""
        book = self.values[layer]
        cur = book.get(val, STATE_NONE)
        nxt = {STATE_NONE: STATE_OR, STATE_AND: STATE_OR,
               STATE_OR: STATE_NOT, STATE_NOT: STATE_NONE}[cur]
        if nxt == STATE_NONE:
            book.pop(val, None)
        else:
            book[val] = nxt

    def set_state(self, layer, val, state):
        if state == STATE_NONE:
            self.values[layer].pop(val, None)
        else:
            self.values[layer][val] = state

    def state_of(self, layer, val):
        return self.values[layer].get(val, STATE_NONE)

    def any(self):
        return any(self.values[k] for k in self.LAYERS) or \
            self.rng is not None

    # ---------- 判断 ----------
    @staticmethod
    def _value(layer, d):
        if layer == 'year':
            return d.year
        if layer == 'quarter':
            return (d.month - 1) // 3
        if layer == 'month':
            return d.month
        return d.day

    def _pass(self, layer, d):
        book = self.values[layer]
        if not book:
            return True
        v = self._value(layer, d)
        ands = [k for k, s in book.items() if s == STATE_AND]
        ors = [k for k, s in book.items() if s == STATE_OR]
        nots = [k for k, s in book.items() if s == STATE_NOT]

        if v in nots:                       # 补集：命中即排除
            return False
        if ands and not all(v == x for x in ands):
            return False
        if not ands and not ors:
            return True                     # 只有补集
        return bool(ands) or (v in ors)

    def matches(self, d):
        if not self.any():
            return True
        if d is None:
            return False
        for layer in self.LAYERS:
            if not self._pass(layer, d):
                return False
        if self.rng is not None:
            a, b = self.rng
            if not (a <= d <= b):
                return False
        return True

    # ---------- 文字 ----------
    @staticmethod
    def fmt(layer, val):
        if layer == 'year':
            return str(val)
        if layer == 'quarter':
            return 'Q%d' % (val + 1)
        if layer == 'month':
            return '%d月' % val
        return '%d日' % val

    def summary(self, layer):
        """某一层的摘要，比如 `∪2024,2025 −2026`。"""
        book = self.values[layer]
        if not book:
            return ''
        g = {STATE_AND: [], STATE_OR: [], STATE_NOT: []}
        for val, st in book.items():
            g[st].append(self.fmt(layer, val))
        seg = []
        if g[STATE_AND]:
            seg.append('∩' + ','.join(g[STATE_AND]))
        if g[STATE_OR]:
            seg.append('∪' + ','.join(g[STATE_OR]))
        if g[STATE_NOT]:
            seg.append('−' + ','.join(g[STATE_NOT]))
        return ' '.join(seg)

    def worst_state(self, layer):
        book = self.values[layer]
        if not book:
            return STATE_NONE
        if any(s == STATE_NOT for s in book.values()):
            return STATE_NOT
        if any(s == STATE_OR for s in book.values()):
            return STATE_OR
        return STATE_AND

    def describe(self):
        parts = []
        for layer in self.LAYERS:
            s = self.summary(layer)
            if s:
                parts.append('%s %s' % (LAYER_NAME[layer], s))
        if self.rng is not None:
            a, b = self.rng
            parts.append('%s ~ %s' % (a.strftime('%Y-%m-%d'),
                                      b.strftime('%Y-%m-%d')))
        return '  '.join(parts) if parts else '全部'


# ================= 选择窗口 =================

class _PickDialog(Dialog):
    """选某一层的值。点一下循环切换四状态。"""

    def __init__(self, parent, theme, title, layer, filter_obj, on_change,
                 base_value=None):
        self.layer = layer
        self.flt = filter_obj
        self.on_change = on_change
        super().__init__(parent, theme, title, size='520x520')
        th = theme

        label(self.body, '点一下切换：白 未选 → 绿 选中 → 红 排除 → 白',
              th, size=F9).pack(anchor='w', pady=(0, 4))
        label(self.body, '（同一层可选多个：绿的满足其一，红的排除）',
              th, size=F9).pack(anchor='w', pady=(0, 10))

        # 选项
        self.grid = tk.Frame(self.body, bg=th.bg)
        self.grid.pack(fill='both', expand=True)
        self.base_value = base_value
        self._render_options()

        # 底部
        foot = tk.Frame(self.body, bg=th.bg)
        foot.pack(fill='x', pady=(10, 0))
        tb.Button(foot, text='清空这一层', bootstyle=LINK,
                  command=self._clear, cursor='hand2').pack(side='left')

        self.add_buttons([('完成', self.close, OUTLINE)])

    def _render_options(self):
        th = self.theme
        from ..theme import clear
        clear(self.grid)
        vals = self._options(self.base_value)
        cols = 4 if len(vals) > 6 else 3
        for i in range(cols):
            self.grid.columnconfigure(i, weight=1, uniform='pk')
        for i, val in enumerate(vals):
            r, c = divmod(i, cols)
            st = self.flt.state_of(self.layer, val)
            cell = tk.Frame(self.grid, bg=th.bg)
            cell.grid(row=r, column=c, sticky='nsew', padx=2, pady=2)
            chip = Chip(cell, self._label(val), st,
                        lambda v=val: self._toggle(v), th.bg, size='md')
            chip.pack(pady=4)
            self.grid.rowconfigure(r, weight=1)

    def _options(self, base):
        if self.layer == 'year':
            t = datetime.date.today()
            b = base or t.year
            return list(range(b - 8, b + 9))
        if self.layer == 'quarter':
            return list(range(4))
        if self.layer == 'month':
            return list(range(1, 13))
        return list(range(1, 32))

    def _label(self, val):
        if self.layer == 'quarter':
            return QUARTER_NAMES[val]
        return self.flt.fmt(self.layer, val)

    def _toggle(self, val):
        """窗口里：未选 → ∪并集(绿) → −排除(红) → 未选。"""
        self.flt.cycle(self.layer, val)
        self._render_options()
        self.on_change()

    def _clear(self):
        self.flt.clear_layer(self.layer)
        self._render_options()
        self.on_change()


# ================= 主界面按钮条 =================

class LayerBar(tk.Frame):
    """四层筛选按钮：年 / 季 / 月 / 日 + 范围。

    每颗按钮显示该层的摘要，颜色按最高状态。
    """

    LAYERS = ('year', 'quarter', 'month', 'day')

    def __init__(self, parent, page, on_change):
        super().__init__(parent, bg=page.theme.bg)
        self.page = page
        self.app = page.app
        self.theme = page.theme
        self.flt = LayerFilter()
        self.on_change = on_change

        th = self.theme
        self.chips = {}
        for key in self.LAYERS:
            holder = tk.Frame(self, bg=th.bg)
            holder.pack(side='left', padx=(0, 6))
            self.chips[key] = holder

        self.range_holder = tk.Frame(self, bg=th.bg)
        self.range_holder.pack(side='left', padx=(6, 0))

        self.clear_btn = tk.Button(self, text='× 清除', relief='flat',
                                   bd=0, bg=th.bg, fg=th.accent,
                                   font=(FONT, 9), cursor='hand2',
                                   command=self.clear_all)
        self.refresh_labels()

    def _layer_tip(self, key, summary):
        """时间层按钮的悬停提示。"""
        name = LAYER_NAME[key]
        book = self.flt.values[key]
        if not book:
            cur = '未选'
            nxt = '选中'
        else:
            has_not = any(s == STATE_NOT for s in book.values())
            cur = ('已排除（%s）' % summary) if has_not \
                else ('已选中（%s）' % summary)
            nxt = '未选' if has_not else '排除'
        return '%s：%s\n点一下 → %s\n再点一下 → 打开选择窗口' % (name, cur,
                                                                nxt)

    def refresh_labels(self):
        th = self.theme
        for key in self.LAYERS:
            holder = self.chips[key]
            for w in holder.winfo_children():
                w.destroy()
            s = self.flt.summary(key)
            text = (LAYER_NAME[key] + ' ' + s) if s else LAYER_NAME[key]
            st = self.flt.worst_state(key)
            c = Chip(holder, text, st, lambda k=key: self.on_layer_click(k),
                     th.bg, size='sm', tip=self._layer_tip(key, s))
            c.pack()

        # 范围
        for w in self.range_holder.winfo_children():
            w.destroy()
        if self.flt.rng is None:
            text, st = '范围', STATE_NONE
        else:
            a, b = self.flt.rng
            text = '%s~%s' % (a.strftime('%m-%d'), b.strftime('%m-%d'))
            st = STATE_AND
        Chip(self.range_holder, text, st, self.pick_range, th.bg,
             size='sm').pack()

        if self.flt.any():
            self.clear_btn.pack(side='left', padx=(8, 0))
        else:
            self.clear_btn.pack_forget()

    # ---------- 点击：第 1 下切状态，第 2 下进窗口 ----------
    def on_layer_click(self, key):
        """外面那排按钮的点击逻辑。

        第 1 下：切换状态（未选 → ∩ → ∪ → − → 未选）
        第 2 下：打开该层的选择窗口
        """
        now = datetime.datetime.now()
        last = getattr(self, '_last_click', {})
        prev_key, prev_time = last.get(key, (None, None))
        quick = (prev_key == key and prev_time is not None
                 and (now - prev_time).total_seconds() < 3.0
                 and self.flt.values[key])

        self._last_click = dict(getattr(self, '_last_click', {}))
        if quick:
            # 第 2 下 → 进窗口
            self._last_click[key] = (None, None)
            self.pick_layer(key)
        else:
            # 第 1 下 → 切状态
            self._last_click[key] = (key, now)
            self.cycle_layer_state(key)

    def cycle_layer_state(self, key):
        """给这一层一个"代表值"并切状态。"""
        today = datetime.date.today()
        book = self.flt.values[key]
        # 已有值时，切第一个值的状态
        if book:
            val = next(iter(book))
            self.flt.cycle(key, val)
        else:
            # 没有值时，用今天对应的值作为起点
            val = {'year': today.year,
                   'quarter': (today.month - 1) // 3,
                   'month': today.month,
                   'day': today.day}[key]
            self.flt.cycle(key, val)
        self._changed()

    # ---------- 选择窗口 ----------
    def pick_layer(self, key):
        today = datetime.date.today()
        base = None
        if key == 'year':
            years = list(self.flt.values['year'].keys())
            base = years[0] if years else today.year
        elif key == 'month':
            months = list(self.flt.values['month'].keys())
            base = months[0] if months else today.month
        _PickDialog(self.app.root, self.theme,
                    '选%s' % LAYER_NAME[key], key, self.flt,
                    self._changed, base)

    def _changed(self):
        self.refresh_labels()
        self.on_change()

    def pick_range(self):
        from ..dialogs.range_dialog import RangeDialog
        cur = self.flt.rng
        a = cur[0] if cur else None
        b = cur[1] if cur else None

        def done(x, y):
            self.flt.rng = (x, y)
            self._changed()

        RangeDialog(self.app.root, self.theme, done, start=a, end=b)

    def clear_all(self):
        self.flt.clear()
        self._changed()

    # ---------- 给外部 ----------
    def matches(self, d):
        return self.flt.matches(d)

    def describe(self):
        return self.flt.describe()

    def any_filter(self):
        return self.flt.any()
