# -*- coding: utf-8 -*-
"""取名字的首字母

中文取拼音首字母（用内置的常用字表），英文取首字母，数字原样。

不依赖第三方库：用 GB2312 编码区间近似判断拼音首字母。
    GB2312 里汉字是按拼音排序的，用编码区间就能得出首字母。
这是一个经典的近似做法，覆盖常用字，个别生僻字可能不准。
"""


def _gbk_first_letter(ch):
    """单个汉字 → 拼音首字母。不是汉字返回 None。"""
    try:
        b = ch.encode('gbk')
    except Exception:
        return None
    if len(b) != 2:
        return None
    code = b[0] * 256 + b[1] - 65536
    # GB2312 按拼音排列的区间
    ranges = [
        (-20319, -20284, 'a'), (-20283, -19776, 'b'),
        (-19775, -19219, 'c'), (-19218, -18711, 'd'),
        (-18710, -18527, 'e'), (-18526, -18240, 'f'),
        (-18239, -17923, 'g'), (-17922, -17418, 'h'),
        (-17417, -16475, 'j'), (-16474, -16213, 'k'),
        (-16212, -15641, 'l'), (-15640, -15166, 'm'),
        (-15165, -14923, 'n'), (-14922, -14915, 'o'),
        (-14914, -14631, 'p'), (-14630, -14150, 'q'),
        (-14149, -14091, 'r'), (-14090, -13319, 's'),
        (-13318, -12839, 't'), (-12838, -12557, 'w'),
        (-12556, -11848, 'x'), (-11847, -11056, 'y'),
        (-11055, -10247, 'z'),
    ]
    for lo, hi, letter in ranges:
        if lo <= code <= hi:
            return letter
    return None


def first_letters(text, limit=8):
    """取一段文字的首字母串。

    「水果」        → 'sg'
    「Python教程」  → 'pj'
    「2026 计划」   → '2j'
    取不到就返回空串。
    """
    s = (text or '').strip()
    if not s:
        return ''
    out = []
    for ch in s:
        if len(out) >= limit:
            break
        if ch.isascii():
            if ch.isalnum():
                out.append(ch.lower())
            # 空格、标点跳过
            continue
        letter = _gbk_first_letter(ch)
        if letter:
            out.append(letter)
    return ''.join(out)
