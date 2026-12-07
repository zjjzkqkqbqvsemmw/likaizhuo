# -*- coding: utf-8 -*-
"""导入：把外面的文件导进知识库

支持（自动按后缀和内容识别）：
    .md / .markdown   → 笔记（有 ``` 代码块就拆成运行条目）
    .txt              → 笔记
    .py .js .ts .sh .sql .bat .ps1 .c .cpp .go .rs .java ...
                      → 运行（可执行的代码）
    .code-snippets    → VS Code 代码片段（一条 snippet 一个运行条目）
    .json             → 尝试当 VS Code snippet，不行就当笔记

不建关联：一条条独立导入。
"""
import json
import os
import re

from kb_core import T_NOTE, T_RUN, T_ITEM

# 后缀 → 素材类型
CODE_EXT = {
    '.py', '.js', '.mjs', '.cjs', '.ts', '.tsx', '.jsx', '.sh', '.bash',
    '.zsh', '.sql', '.bat', '.cmd', '.ps1', '.c', '.h', '.cpp', '.hpp',
    '.go', '.rs', '.java', '.kt', '.rb', '.php', '.pl', '.lua', '.r',
    '.yaml', '.yml', '.toml', '.ini', '.conf',
}
TEXT_EXT = {'.md', '.markdown', '.txt', '.rst', '.org', '.log'}
SNIPPET_EXT = {'.code-snippets'}
SKIP_DIRS = {'.git', '.svn', 'node_modules', '__pycache__', '.obsidian',
             '.venv', 'venv', '.idea', '.vscode'}
MAX_FILE = 2 * 1024 * 1024      # 单个文件最大 2MB


class ImportResult:
    """导入结果统计。"""

    def __init__(self):
        self.created = []      # [(table, id, name)]
        self.skipped = []      # [(path, reason)]

    @property
    def total(self):
        return len(self.created)

    def summary(self):
        lines = ['导入完成：新增 %d 条' % self.total]
        by = {}
        for t, _i, _n in self.created:
            by[t] = by.get(t, 0) + 1
        for t, c in by.items():
            lines.append('  %s %d 条' % (LABEL.get(t, t), c))
        if self.skipped:
            lines.append('跳过 %d 个：' % len(self.skipped))
            for p, why in self.skipped[:10]:
                lines.append('  %s（%s）' % (os.path.basename(p), why))
            if len(self.skipped) > 10:
                lines.append('  …')
        return '\n'.join(lines)


LABEL = {T_ITEM: '词条', T_NOTE: '笔记', T_RUN: '运行'}


# ---------------- 按后缀判断 ----------------
def kind_of(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in SNIPPET_EXT:
        return 'snippet'
    if ext in CODE_EXT:
        return 'code'
    if ext in TEXT_EXT:
        return 'text'
    if ext == '.json':
        return 'snippet-or-text'
    return None


def read_text(path):
    for enc in ('utf-8', 'utf-8-sig', 'gbk', 'latin-1'):
        try:
            with open(path, 'r', encoding=enc) as f:
                return f.read()
        except (UnicodeDecodeError, LookupError):
            continue
    return None


# ---------------- Markdown 拆分 ----------------
CODE_FENCE = re.compile(r'```([\w+-]*)\n(.*?)```', re.S)


def split_markdown(text):
    """把 md 拆成 (正文, [代码块...])。代码块从正文里移除。"""
    blocks = []

    def take(m):
        lang = (m.group(1) or '').strip()
        code = m.group(2).rstrip('\n')
        if code.strip():
            blocks.append((lang, code))
        return '\n'

    prose = CODE_FENCE.sub(take, text)
    return prose.strip(), blocks


def title_of(path, text=''):
    """取标题：优先第一个 # 标题，其次文件名。"""
    for line in (text or '').split('\n')[:5]:
        line = line.strip()
        if line.startswith('# '):
            return line[2:].strip()
    return os.path.splitext(os.path.basename(path))[0]


# ---------------- 单个文件导入 ----------------
def import_file(kb, path, result, overwrite_names=True):
    """导入一个文件，返回新增的条目数。"""
    size = os.path.getsize(path)
    if size > MAX_FILE:
        result.skipped.append((path, '超过 2MB'))
        return 0
    kind = kind_of(path)
    if kind is None:
        result.skipped.append((path, '不支持的后缀'))
        return 0

    raw = read_text(path)
    if raw is None:
        result.skipped.append((path, '读不出文本'))
        return 0

    if kind == 'snippet':
        return _import_vscode_snippets(kb, path, raw, result)
    if kind == 'snippet-or-text':
        n = _import_vscode_snippets(kb, path, raw, result, quiet=True)
        if n:
            return n
        kind = 'text'          # 不是 snippet，当普通文本处理

    if kind == 'code':
        name = os.path.basename(path)
        key = kb.add_item(name, T_RUN, raw.strip())
        result.created.append((T_RUN, key[1], name))
        return 1

    # 文本类
    if path.lower().endswith(('.md', '.markdown')):
        prose, blocks = split_markdown(raw)
        name = title_of(path, prose)
        if prose.strip():
            key = kb.add_item(name, T_NOTE, prose.strip())
            result.created.append((T_NOTE, key[1], name))
            n = 1
        else:
            n = 0
        # 代码块各成一个运行条目
        for i, (lang, code) in enumerate(blocks, 1):
            cname = '%s · 代码 %d' % (name, i) if len(blocks) > 1 else name + ' · 代码'
            if lang:
                cname += ' (%s)' % lang
            key = kb.add_item(cname, T_RUN, code)
            result.created.append((T_RUN, key[1], cname))
            n += 1
        return n

    # 普通 txt
    name = os.path.splitext(os.path.basename(path))[0]
    key = kb.add_item(name, T_NOTE, raw.strip())
    result.created.append((T_NOTE, key[1], name))
    return 1


# ---------------- VS Code 代码片段 ----------------
def _import_vscode_snippets(kb, path, raw, result, quiet=False):
    """解析 .code-snippets / snippets JSON。

    形如 {"名字": {"prefix": "x", "body": ["...", "..."], "description": "..."}}
    """
    try:
        data = json.loads(raw)
    except Exception:
        if not quiet:
            result.skipped.append((path, 'JSON 解析失败'))
        return 0
    if not isinstance(data, dict):
        return 0
    # 判断是不是 snippet 格式：每个值都是 dict 且带 body
    entries = [(k, v) for k, v in data.items()
               if isinstance(v, dict) and 'body' in v]
    if not entries:
        return 0

    count = 0
    for name, v in entries:
        body = v.get('body')
        if isinstance(body, list):
            code = '\n'.join(str(x) for x in body)
        else:
            code = str(body or '')
        code = code.strip()
        if not code:
            continue
        desc = v.get('description') or ''
        prefix = v.get('prefix') or ''
        full = name
        if desc:
            full = '%s · %s' % (name, desc)
        if prefix:
            code = '# prefix: %s\n' % prefix + code
        key = kb.add_item(full, T_RUN, code)
        result.created.append((T_RUN, key[1], full))
        count += 1
    return count


# ---------------- 文件夹批量导入 ----------------
def import_folder(kb, folder, result=None, progress=None):
    """递归导入一个文件夹。progress(done, total, path) 用于界面更新。"""
    result = result or ImportResult()
    files = []
    for root, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in names:
            p = os.path.join(root, n)
            if kind_of(p):
                files.append(p)

    total = len(files)
    for i, p in enumerate(files, 1):
        try:
            import_file(kb, p, result)
        except Exception as e:
            result.skipped.append((p, '出错：%s' % e))
        if progress:
            progress(i, total, p)
    kb.reload()
    return result


def preview_folder(folder):
    """先看看会导入什么，不实际导入。返回 [(path, kind, count_est)]"""
    out = []
    for root, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in names:
            p = os.path.join(root, n)
            k = kind_of(p)
            if k:
                out.append((p, k))
    return out
