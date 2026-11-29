# -*- coding: utf-8 -*-
"""数据备份与恢复

    backup(path)        把当前库导出成一个 .db 文件
    restore(path)       用备份文件覆盖当前库（会先自动备份当前库）
    auto_backup(dir)    自动备份：按日期命名，保留最近 N 份

备份就是拷贝 sqlite 文件；用 sqlite 的 backup API 保证一致性（正在写的库也能拷）。
"""
import os
import shutil
import sqlite3
from datetime import datetime

KEEP_AUTO = 10          # 自动备份保留份数


def backup(kb, path):
    """把 kb 当前数据库完整备份到 path（会覆盖）。返回备份文件路径。"""
    d = os.path.dirname(os.path.abspath(path))
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    # 先提交，保证内存里的改动都落盘
    try:
        kb.con.commit()
    except Exception:
        pass
    target = sqlite3.connect(path)
    try:
        kb.con.backup(target)
    finally:
        target.close()
    return path


def restore(kb, path, keep_current=True):
    """用 path 覆盖当前库。

    keep_current=True 时会先把当前库另存为一份 .before-restore 备份。
    返回 (成功, 说明文字)。
    """
    if not os.path.exists(path):
        return False, '备份文件不存在'
    # 校验：是不是一个能打开的 sqlite 库，且含 kb_items 表
    try:
        probe = sqlite3.connect(path)
        names = {r[0] for r in probe.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        probe.close()
    except Exception as e:
        return False, '文件不是有效的数据库：%s' % e
    if 'kb_item' not in names:
        return False, '文件里没有知识库数据'

    current = kb.path
    if keep_current and os.path.exists(current):
        try:
            stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup(kb, current + '.before_restore_%s' % stamp)
        except Exception:
            pass

    try:
        kb.con.close()
    except Exception:
        pass
    shutil.copyfile(path, current)
    # 让调用方重新建立 KB 实例
    return True, '已从备份恢复：%s' % os.path.basename(path)


def auto_backup(kb, folder, keep=KEEP_AUTO):
    """自动备份到 folder，文件名带日期。保留最近 keep 份，旧的删掉。

    返回 (备份文件路径, 删掉的旧文件数)。
    """
    if not os.path.isdir(folder):
        os.makedirs(folder, exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    name = 'kb_%s.db' % stamp
    path = os.path.join(folder, name)
    # 同一秒内多次备份不覆盖，加序号
    n = 2
    while os.path.exists(path):
        name = 'kb_%s_%d.db' % (stamp, n)
        path = os.path.join(folder, name)
        n += 1
    backup(kb, path)

    # 清理旧备份
    files = sorted(
        (f for f in os.listdir(folder)
         if f.startswith('kb_') and f.endswith('.db')),
        reverse=True)
    removed = 0
    for old in files[keep:]:
        try:
            os.remove(os.path.join(folder, old))
            removed += 1
        except OSError:
            pass
    return path, removed


def list_backups(folder):
    """列出 folder 里的备份文件（新的在前）。"""
    if not os.path.isdir(folder):
        return []
    out = []
    for f in os.listdir(folder):
        if f.startswith('kb_') and f.endswith('.db'):
            p = os.path.join(folder, f)
            try:
                st = os.stat(p)
            except OSError:
                continue
            out.append({'name': f, 'path': p, 'size': st.st_size,
                        'mtime': st.st_mtime})
    out.sort(key=lambda x: x['mtime'], reverse=True)
    return out


def db_size(kb):
    """当前库文件大小（字节）。"""
    try:
        return os.path.getsize(kb.path)
    except OSError:
        return 0


def default_backup_dir(kb):
    """默认备份目录：程序目录下的 backups。"""
    import kb_core
    return os.path.join(kb_core.APP_DIR, 'backups')
