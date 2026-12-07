# -*- coding: utf-8 -*-
"""数据备份与恢复（分库版）

现在是「一张表一个文件夹」，备份 = 打包整个 kb/ 目录。

    backup(kb, path)        备份到 path（.zip 文件）
    restore(kb, path)       从备份恢复到当前 data/kb/（会先保留当前库）
    auto_backup(dir)        自动备份，保留最近 N 份
    db_size(kb)             数据总大小
"""
import os
import shutil
import tempfile
import zipfile
from datetime import datetime

KEEP_AUTO = 10          # 自动备份保留份数


# ================= 内部：安全拷贝 =================
def _copy_tree_safe(src, dst):
    """把 src 目录复制到 dst，跳过正在被占用的文件（不中断）。"""
    os.makedirs(dst, exist_ok=True)
    skipped = 0
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        target_dir = os.path.join(dst, rel) if rel != '.' else dst
        os.makedirs(target_dir, exist_ok=True)
        for f in files:
            s = os.path.join(root, f)
            t = os.path.join(target_dir, f)
            try:
                shutil.copy2(s, t)
            except (PermissionError, OSError):
                skipped += 1
    return skipped


def _zip_dir(src_dir, out_zip):
    """把一个目录打成 zip。"""
    with zipfile.ZipFile(out_zip, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, _dirs, files in os.walk(src_dir):
            for f in files:
                p = os.path.join(root, f)
                arc = os.path.relpath(p, src_dir)
                try:
                    z.write(p, arc)
                except (PermissionError, OSError):
                    pass


# ================= 备份 =================
def backup(kb, path):
    """把整个 kb/ 目录备份成一个 .zip。返回备份文件路径。"""
    d = os.path.dirname(os.path.abspath(path))
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)

    # 先提交，保证改动落盘
    for con in (getattr(kb, 'con', None), getattr(kb, 'con_b', None)):
        try:
            con.commit()
        except Exception:
            pass

    _zip_dir(kb.path, path)
    return path


# ================= 恢复 =================
def restore(kb, path, keep_current=True):
    """用备份（.zip 或旧的 .db）恢复到当前库。

    返回 (成功, 说明文字)。
    """
    if not os.path.exists(path):
        return False, '备份文件不存在'

    is_zip = path.lower().endswith('.zip')
    # 兼容老的 .db 备份
    if not is_zip:
        return _restore_old_db(kb, path, keep_current)

    # 校验 zip 里有没有 kb_ 开头的东西
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
    except Exception as e:
        return False, '备份文件损坏：%s' % e
    if not any(n.startswith('kb_') or n.startswith('_idx')
               for n in names):
        return False, '备份里没有知识库数据'

    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    # 先把当前库另存
    if keep_current:
        try:
            old = kb.path + '.before_restore_%s' % stamp
            shutil.copytree(kb.path, old)
        except Exception:
            pass

    # 解压到临时目录，再整体替换
    tmp = tempfile.mkdtemp(prefix='kb_restore_')
    try:
        with zipfile.ZipFile(path) as z:
            z.extractall(tmp)
        # 关掉连接
        for c in (getattr(kb, 'con', None), getattr(kb, 'con_b', None)):
            try:
                c.close()
            except Exception:
                pass
        # 删掉旧目录，拷入新的
        shutil.rmtree(kb.path, ignore_errors=True)
        _copy_tree_safe(tmp, kb.path)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    return True, '已从备份恢复：%s' % os.path.basename(path)


def _restore_old_db(kb, path, keep_current):
    """兼容：从旧版单文件 .db 恢复（拆到分库结构）。"""
    import sqlite3
    try:
        probe = sqlite3.connect(path)
        names = {r[0] for r in probe.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        probe.close()
    except Exception as e:
        return False, '文件不是有效的数据库：%s' % e
    if 'kb_item' not in names:
        return False, '文件里没有知识库数据'

    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    if keep_current:
        try:
            backup(kb, os.path.join(os.path.dirname(kb.path),
                                    'before_restore_%s.zip' % stamp))
        except Exception:
            pass

    for c in (getattr(kb, 'con', None), getattr(kb, 'con_b', None)):
        try:
            c.close()
        except Exception:
            pass
    shutil.rmtree(kb.path, ignore_errors=True)
    # 放一个 kb.db 到 data/ 下，KB 打开时会自动拆库
    data_dir = os.path.dirname(kb.path)
    shutil.copyfile(path, os.path.join(data_dir, 'kb.db'))
    return True, '已从旧版备份恢复（会重新拆库）'


# ================= 自动备份 =================
def auto_backup(kb, folder, keep=KEEP_AUTO):
    """自动备份到 folder。返回 (备份路径, 删掉的旧备份数)。"""
    if not os.path.isdir(folder):
        os.makedirs(folder, exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    name = 'kb_%s.zip' % stamp
    path = os.path.join(folder, name)
    n = 2
    while os.path.exists(path):
        name = 'kb_%s_%d.zip' % (stamp, n)
        path = os.path.join(folder, name)
        n += 1
    backup(kb, path)

    # .zip 和旧的 .db 都算备份，一起参与清理
    files = sorted(
        (f for f in os.listdir(folder)
         if f.startswith('kb_')
         and (f.endswith('.zip') or f.endswith('.db'))),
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
    """列出 folder 里的备份（新的在前）。"""
    if not os.path.isdir(folder):
        return []
    out = []
    for f in os.listdir(folder):
        if not (f.startswith('kb_') and
                (f.endswith('.zip') or f.endswith('.db'))):
            continue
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
    """当前数据总大小（字节）。"""
    total = 0
    root = getattr(kb, 'data_dir', None) or os.path.dirname(kb.path)
    target = os.path.join(root, 'kb')
    if not os.path.isdir(target):
        return 0
    for r, _d, files in os.walk(target):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return total


def default_backup_dir(kb):
    """默认备份目录：程序目录下的 backups。"""
    import kb_core
    return os.path.join(kb_core.APP_DIR, 'backups')
