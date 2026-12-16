# -*- coding: utf-8 -*-
"""命令行接口：让 AI（或其他程序）直接操作知识库

用法（同一个 exe，带参数就是命令行模式）：

    知识库.exe --query "水果"              按关键词搜索
    知识库.exe --list item                 列出某类素材
    知识库.exe --get item:1                看某条详情
    知识库.exe --add-note "标题" "内容"     新增笔记
    知识库.exe --add-item "名称"            新增词条
    知识库.exe --edit item:1 --name "新名"  修改
    知识库.exe --delete item:1             删除
    知识库.exe --json ...                  以 JSON 输出（方便程序解析）
    知识库.exe --help                      看帮助

素材类型名：item / note / schedule / experience / run / attach
"""
import json
import sys

TYPE_ALIAS = {
    'item': 'item', '词条': 'item',
    'note': 'note', '笔记': 'note',
    'schedule': 'schedule', '日程': 'schedule',
    'experience': 'experience', '经历': 'experience',
    'run': 'run', '运行': 'run',
    'attach': 'attach', 'attachment': 'attach', '附件': 'attach',
}

HELP = __doc__


def _out(obj, as_json=False):
    """输出：普通模式给人看，json 模式给程序看。"""
    if as_json:
        print(json.dumps(obj, ensure_ascii=False, indent=2))
        return
    if isinstance(obj, list):
        if not obj:
            print('（没有内容）')
            return
        for x in obj:
            print(_line(x))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            print('%s: %s' % (k, v))
    else:
        print(obj)


def _line(a):
    """一条素材显示成一行。"""
    if not isinstance(a, dict):
        return str(a)
    key = a.get('key') or ''
    if isinstance(key, (list, tuple)):
        key = '%s:%s' % (key[0], key[1])
    return '[%s] %-20s %s' % (key, a.get('name', ''),
                              (a.get('time') or '')[:16])


def _brief(a):
    """素材 → 精简字典（给 AI 看）。"""
    if not isinstance(a, dict):
        return a
    return {
        'key': '%s:%s' % (a['table'], a['id']),
        'type': a.get('type_label', ''),
        'name': a.get('name', ''),
        'content': a.get('content', ''),
        'time': a.get('time', ''),
        'relations': a.get('rel_names', ''),
        'updated_at': a.get('updated_at', ''),
        'initial': a.get('initial', ''),
    }


def parse_key(text):
    """'item:1' → ('item', 1)"""
    if not text or ':' not in text:
        return None
    t, _, rid = text.partition(':')
    t = TYPE_ALIAS.get(t.strip().lower(), t.strip().lower())
    try:
        return (t, int(rid))
    except ValueError:
        return None


def main(argv):
    """返回退出码。argv 是 -- 后面的参数列表。"""
    # 输出统一用 UTF-8 字节（调用方按 UTF-8 解码即可，避免 Windows 控制台乱码）
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

    import kb_core

    as_json = '--json' in argv
    argv = [a for a in argv if a != '--json']

    if not argv or '--help' in argv or '-h' in argv:
        print(HELP)
        return 0

    kb = kb_core.KB()

    try:
        # ---------- 查询 ----------
        if argv[0] == '--query':
            q = argv[1] if len(argv) > 1 else ''
            rows, _meta = kb.sorted_items({}, None, q)
            out = []
            for r in rows:
                k = r.get('key') if isinstance(r, dict) else r
                a = kb.assets.get(k) if k else None
                if a:
                    out.append(_brief(a))
            _out(out, as_json)
            return 0

        if argv[0] == '--list':
            t = TYPE_ALIAS.get(argv[1].lower(), argv[1].lower()) \
                if len(argv) > 1 else None
            keys = kb.by_table.get(t, []) if t else list(kb.assets)
            _out([_brief(kb.assets[k]) for k in keys], as_json)
            return 0

        if argv[0] == '--get':
            key = parse_key(argv[1] if len(argv) > 1 else '')
            a = kb.assets.get(key) if key else None
            if not a:
                print('找不到：%s' % (argv[1] if len(argv) > 1 else ''))
                return 1
            _out(_brief(a), as_json)
            return 0

        # ---------- 新增 ----------
        if argv[0].startswith('--add-'):
            t = TYPE_ALIAS.get(argv[0][6:].lower(), argv[0][6:].lower())
            if t not in kb_core.TABLES:
                print('不认识的类型：%s' % argv[0])
                return 1
            rest = argv[1:]
            link_to = []
            vals = []
            i = 0
            while i < len(rest):
                if rest[i] == '--link-to' and i + 1 < len(rest):
                    lk = parse_key(rest[i + 1])
                    if lk:
                        link_to.append(lk)
                    i += 2
                else:
                    vals.append(rest[i])
                    i += 1
            name = vals[0] if len(vals) > 0 else ''
            content = vals[1] if len(vals) > 1 else ''
            if not name:
                print('要给个名字')
                return 1
            if kb.name_taken(name):
                print('名字重复：%s' % name)
                return 1
            if not link_to:
                print('没有关联词条，不能录入；请用 --link-to item:N 指定关联词条')
                return 1
            for lk in link_to:
                if lk[0] != 'item' or lk not in kb.assets:
                    print('--link-to 需要已存在的词条，如 item:35')
                    return 1
            key = kb.add_item(name, t, content)
            for lk in link_to:
                kb.add_relation(key, lk)
            kb.reload()
            _out({'key': '%s:%s' % key, 'name': name}, as_json)
            return 0

        # ---------- 修改 ----------
        if argv[0] == '--edit':
            key = parse_key(argv[1] if len(argv) > 1 else '')
            if not key or key not in kb.assets:
                print('找不到：%s' % (argv[1] if len(argv) > 1 else ''))
                return 1
            kw = {}
            i = 2
            while i + 1 < len(argv):
                flag, val = argv[i], argv[i + 1]
                if flag == '--name':
                    if kb.name_taken(val, exclude=key):
                        print('名字重复：%s' % val)
                        return 1
                    kw['name'] = val
                elif flag == '--content':
                    kw['content'] = val
                elif flag == '--time':
                    kw['time'] = val
                i += 2
            if not kw:
                print('没有要改的（用 --name / --content / --time）')
                return 1
            kb.update_item(key, **kw)
            kb.reload()
            _out({'ok': True, 'key': '%s:%s' % key}, as_json)
            return 0

        # ---------- 删除 ----------
        if argv[0] == '--delete':
            key = parse_key(argv[1] if len(argv) > 1 else '')
            if not key or key not in kb.assets:
                print('找不到：%s' % (argv[1] if len(argv) > 1 else ''))
                return 1
            okd = kb.delete_item(key)
            _out({'ok': okd}, as_json)
            return 0 if okd else 1

        # ---------- 关联 ----------
        if argv[0] == '--link':
            a = parse_key(argv[1] if len(argv) > 1 else '')
            b = parse_key(argv[2] if len(argv) > 2 else '')
            if not a or not b:
                print('关联要两条：--link item:1 item:2')
                return 1
            okd = kb.add_relation(a, b)
            kb.reload()
            _out({'ok': okd}, as_json)
            return 0

        if argv[0] == '--unlink':
            a = parse_key(argv[1] if len(argv) > 1 else '')
            b = parse_key(argv[2] if len(argv) > 2 else '')
            if not a or not b:
                print('解除关联要两条：--unlink item:1 item:2')
                return 1
            okd = kb.delete_relation(a, b)
            kb.reload()
            _out({'ok': okd}, as_json)
            return 0

        # ---------- 统计 ----------
        if argv[0] == '--stats':
            data = {kb_core.TABLE_LABEL[t]: len(kb.by_table.get(t, []))
                    for t in kb_core.TABLES}
            data['关联'] = len(kb._rel_rows)
            data['模式'] = [m['name'] for m in kb.mode_list()]
            _out(data, as_json)
            return 0

        print('不认识的参数：%s' % argv[0])
        print('用 --help 看用法')
        return 1
    finally:
        try:
            kb.close()
        except Exception:
            pass
