# -*- coding: utf-8 -*-
"""导出：Markdown / JSON

    export_markdown(kb, keys, out_dir)
        每种类型一个文件夹，每个素材一个 .md

    export_json(kb, keys, path)
        一个 JSON 文件，含全部字段和关联

keys 为 None 表示导出全部素材。
"""
import datetime
import json
import os
import re

from kb_core import TABLES, TABLE_LABEL, \
    T_EXPERIENCE, T_RUN

# 文件名里不能出现的字符
_BAD = re.compile(r'[\\/:*?"<>|]')


def safe_name(text, fallback='未命名'):
    """把素材名变成安全的文件名。"""
    s = _BAD.sub('_', (text or '').strip())
    s = s.strip('. ')
    if not s:
        s = fallback
    return s[:60]


def _pick_keys(kb, keys):
    """None → 全部；否则只留存在的。"""
    if keys is None:
        out = []
        for t in TABLES:
            out.extend(kb.by_table.get(t, []))
        return out
    return [k for k in keys if k in kb.assets]


# ================= Markdown =================
def export_markdown(kb, keys, out_dir):
    """每种类型一个文件夹，每个素材一个 .md。返回导出的文件数。"""
    os.makedirs(out_dir, exist_ok=True)
    picked = _pick_keys(kb, keys)
    used = {}           # 目录内去重
    count = 0

    for t in TABLES:
        items = [k for k in picked if k[0] == t]
        if not items:
            continue
        folder = os.path.join(out_dir, TABLE_LABEL[t])
        os.makedirs(folder, exist_ok=True)
        seen = set()

        for k in items:
            a = kb.assets[k]
            name = safe_name(a.get('name'))
            base = name
            n = 2
            while name.lower() in seen:
                name = '%s_%d' % (base, n)
                n += 1
            seen.add(name.lower())

            path = os.path.join(folder, name + '.md')
            text = _to_markdown(kb, k, a)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
            count += 1

    # 根目录放一个索引
    _write_index(kb, picked, out_dir)
    return count


def _to_markdown(kb, key, a):
    lines = ['# ' + (a.get('name') or '未命名'), '']

    meta = []
    if a.get('time'):
        meta.append('时间：%s' % a['time'])
    if a.get('repeat'):
        import kb_repeat
        meta.append('重复：%s' % kb_repeat.describe(a['repeat']))
    if a.get('done'):
        meta.append('状态：已完成')
    if a.get('updated_at'):
        meta.append('最后修改：%s' % a['updated_at'])
    if a.get('lastUsedAt'):
        meta.append('上次使用：%s' % a['lastUsedAt'])

    if meta:
        lines.extend('> ' + m for m in meta)
        lines.append('')

    content = (a.get('content') or '').strip()
    if content:
        lines.append(content)
        lines.append('')

    rels = [kb.assets[r] for r in kb.rel.get(key, ()) if r in kb.assets]
    if rels:
        lines.append('## 关联')
        lines.append('')
        for r in rels:
            lines.append('- [[%s]]（%s）' % (r['name'], r['type_label']))
        lines.append('')

    if a.get('result'):
        lines.append('## 运行输出')
        lines.append('')
        lines.append('```')
        lines.append(a['result'])
        lines.append('```')
        lines.append('')

    return '\n'.join(lines)


def _write_index(kb, picked, out_dir):
    by_type = {}
    for k in picked:
        by_type.setdefault(k[0], []).append(kb.assets[k])

    lines = ['# 知识库导出', '',
             '导出时间：%s' % datetime.datetime.now().strftime(
                 '%Y-%m-%d %H:%M'),
             '', '共 %d 条素材' % len(picked), '']

    for t in TABLES:
        items = by_type.get(t, [])
        if not items:
            continue
        lines.append('## %s（%d 条）' % (TABLE_LABEL[t], len(items)))
        lines.append('')
        for a in items:
            lines.append('- [[%s]]' % a['name'])
        lines.append('')

    path = os.path.join(out_dir, '索引.md')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    return path


# ================= JSON =================
def export_json(kb, keys, path):
    """把素材和关联写成一个 JSON 文件。返回导出的条数。"""
    picked = _pick_keys(kb, keys)
    picked_set = set(picked)

    items = []
    for k in picked:
        a = kb.assets[k]
        rels = []
        for r in kb.rel.get(k, ()):
            if r in picked_set:
                ra = kb.assets.get(r)
                if ra:
                    rels.append({'type': r[0], 'id': r[1],
                                 'name': ra['name']})
        items.append({
            'type': k[0],
            'type_label': a.get('type_label', ''),
            'id': k[1],
            'name': a.get('name', ''),
            'content': a.get('content', ''),
            'time': a.get('time', ''),
            'repeat': a.get('repeat', ''),
            'done': a.get('done', 0),
            'result': a.get('result', ''),
            'updated_at': a.get('updated_at', ''),
            'lastUsedAt': a.get('lastUsedAt', ''),
            'relations': rels,
        })

    data = {
        'app': '知识库',
        'version': 1,
        'exported_at': datetime.datetime.now().isoformat(timespec='seconds'),
        'count': len(items),
        'items': items,
    }

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return len(items)


# ================= 打包成一个 zip =================
def export_bundle(kb, keys, out_base, want_md=True, want_json=True):
    """导出到 out_base 目录。

    返回 (markdown 条数, json 条数, 目录)。
    """
    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M')
    out_dir = '%s_%s' % (out_base, stamp)
    os.makedirs(out_dir, exist_ok=True)

    md_n = export_markdown(kb, keys, out_dir) if want_md else 0
    js_n = 0
    if want_json:
        js_n = export_json(kb, keys, os.path.join(out_dir, '数据.json'))
    return md_n, js_n, out_dir
