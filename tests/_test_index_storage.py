# -*- coding: utf-8 -*-
"""只验证本次存储改动：索引即数据、只写索引、关联为录入前提、CLI 拦截。"""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import kb_core
import kb_cli

TMP = ROOT / 'tests' / '_kb_tmp' / 'index_storage_test'
ok = bad = 0


def check(name, got, want):
    global ok, bad
    if got == want:
        print('  OK  ', name, got)
        ok += 1
    else:
        print('  FAIL', name, 'got=%r want=%r' % (got, want))
        bad += 1


def leaf_schemas(root):
    schemas = set()
    for p in (root / 'kb').glob('kb_*/_idx/*/*/*/*.db'):
        con = sqlite3.connect(str(p))
        schemas.add(tuple(r[1] for r in con.execute('PRAGMA table_info(idx)')))
        con.close()
    return schemas


def all_index_rows(root):
    homes, pointers = [], []
    for p in (root / 'kb').glob('kb_*/_idx/*/*/*/*.db'):
        con = sqlite3.connect(str(p))
        for ot, oi, home, data in con.execute(
                'SELECT owner_table, owner_id, home_term, data FROM idx'):
            if data is not None:
                homes.append((ot, oi, home, json.loads(data)))
            else:
                pointers.append((ot, oi, home))
        con.close()
    return homes, pointers


shutil.rmtree(TMP, ignore_errors=True)
TMP.mkdir(parents=True)
old_data_dir = kb_core.DATA_DIR
try:
    kb = kb_core.KB(str(TMP))
    a = kb.add_item('测试词条甲', 'item', '甲说明')
    b = kb.add_item('测试词条乙', 'item', '乙说明')
    check('两条词条都在内存', a in kb.assets and b in kb.assets, True)
    kb.add_relation(a, b)
    kb.reload()
    check('互相词条关联后两条都持久化', a in kb.assets and b in kb.assets, True)

    n = kb.add_item('存储测试笔记', 'note', '旧正文')
    kb.add_relation(n, a)
    kb.reload()
    check('新增笔记并关联词条后 reload 仍在', n in kb.assets, True)
    check('新增笔记的 rel_names', kb.assets[n].get('rel_names'), '测试词条甲')

    # 索引结构 / 主体记录 / 指针
    check('叶子表结构四列', leaf_schemas(TMP),
          {('owner_table', 'owner_id', 'home_term', 'data')})
    homes, pointers = all_index_rows(TMP)
    check('每条素材恰好一份主体记录', sorted([(o, i) for o, i, _h, _d in homes]),
          sorted([(k[0], k[1]) for k in kb.assets]))
    check('主体记录 JSON 的 home_term 与桶一致',
          all(d.get('home_term') == h for _o, _i, h, d in homes), True)
    check('其他索引条目只有编号和主词条',
          all(bool(h) for _o, _i, h in pointers) and len(pointers) > 0, True)

    # 修改
    kb.update_item(n, content='新正文', name='存储测试笔记改名')
    kb.reload()
    check('改正文与名字后 reload 仍在', n in kb.assets, True)
    check('改内容已写入索引', kb.assets[n].get('content'), '新正文')
    check('改名后名字已写入索引', kb.assets[n].get('name'), '存储测试笔记改名')

    # 无关联：不能成为持久素材
    ghost = kb.add_item('无关联草稿', 'note', 'x')
    kb.reload()
    check('无关联素材 reload 后不存在', ghost in kb.assets, False)

    # 先建草稿，再关联，reload 仍可
    m = kb.add_item('先建后关联笔记', 'note', 'm')
    kb.add_relation(m, b)
    kb.reload()
    check('先建草稿再关联词条可持久化', m in kb.assets, True)

    # 删除
    kb.delete_item(m)
    kb.reload()
    check('删除只写索引后 reload 消失', m in kb.assets, False)

    # 附件跟随关联词条
    f = TMP / '索引测试附件.txt'
    f.write_text('附件内容', encoding='utf-8')
    att = kb.add_attachment(None, str(f), link_keys=[a])
    kb.reload()
    check('附件关联词条后可持久化', att in kb.assets, True)
    check('附件 rel_names', kb.assets.get(att, {}).get('rel_names'), '测试词条甲')
    kb.delete_attachment(att[1])
    kb.reload()
    check('删除附件后 reload 消失', att in kb.assets, False)

    # 定时提醒状态也走索引
    s = kb.add_item('测试日程', 'schedule', '日程')
    kb.add_relation(s, a)
    kb.mark_reminded(s)
    kb.reload()
    check('提醒标记写入索引可读回', kb.assets[s].get('reminded'), 1)
    kb.close()

    # CLI --add 必须有 --link-to
    kb_core.DATA_DIR = str(TMP)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = kb_cli.main(['--add-note', '无关联CLI测试', '正文'])
    check('CLI 无 --link-to 被拒绝', rc, 1)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = kb_cli.main(['--add-note', '有关联CLI测试', '正文',
                          '--link-to', 'item:%s' % a[1], '--json'])
    check('CLI 带 --link-to 可新增', rc, 0)
    kb = kb_core.KB(str(TMP))
    cli_key = next((k for k, v in kb.assets.items()
                    if v.get('name') == '有关联CLI测试'), None)
    check('CLI 新增后 reload 可读回', bool(cli_key), True)
    kb.close()
finally:
    kb_core.DATA_DIR = old_data_dir
    shutil.rmtree(TMP, ignore_errors=True)

print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
