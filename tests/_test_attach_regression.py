# -*- coding: utf-8 -*-
"""V1.2 附件收尾：实际选择/编辑、刷新、改名、删除、同名重建、CLI/MCP。"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tkinter import filedialog, messagebox

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import kb_core
import kb_gui_pkg
from kb_gui_pkg.dialogs.attach_picker import AttachPicker
from kb_gui_pkg.dialogs.detail_dialog import DetailDialog
from kb_gui_pkg.dialogs.edit_forms import open_edit_dialog

ok = bad = 0
dlg_orig_init = AttachPicker.__init__


def check(label, got, want):
    global ok, bad
    if got == want:
        print('  OK  ', label, got)
        ok += 1
    else:
        print('  FAIL', label, 'got=%r want=%r' % (got, want))
        bad += 1


def text_of(w):
    result = [text_of(c) for c in w.winfo_children()]
    try:
        if w.winfo_class() in ('Label', 'Button', 'TButton'):
            result.append(str(w.cget('text')))
    except Exception:
        pass
    return '\n'.join(result)


def snapshot(path):
    db = kb_core.KB(str(path))
    try:
        return {'names': [(k, a['name']) for k, a in db.assets.items()],
                'mounts': {k: [a['key'] for a in db.attachments(k)]
                           for k in db.by_table.get('note', [])},
                'relations': [list(r) for r in db._rel_rows]}
    finally:
        db.close()


def source_db(path):
    db = kb_core.KB(str(path))
    db.close()


def open_existing_new_open(app):
    # 取真实类型弹窗交付给 App 的回调入参 table='note'（见 TypeChooser._card）。
    from kb_gui_pkg.dialogs.type_chooser import TypeChooser
    original = TypeChooser.__init__
    chosen = []
    def init(self, *a, **kw):
        original(self, *a, **kw)
        chosen.append(self)
    TypeChooser.__init__ = init
    try:
        app.open_new()
    finally:
        TypeChooser.__init__ = original
    dlg = chosen[-1]
    dlg.close()
    return dlg.on_pick


def choose(app, callback, files=(), select=()):
    """只替换原生文件对话框和提交观察者，保留模态释放、筛选、确定和取消。"""
    dialogs = []
    original_init = dlg_orig_init
    original = filedialog.askopenfilenames
    def init(self, *a, **kw):
        original_init(self, *a, **kw)
        dialogs.append(self)
    AttachPicker.__init__ = init
    filedialog.askopenfilenames = lambda **kw: tuple(str(f) for f in files)
    try:
        callback()
        assert dialogs, '未进入真实附件选择器'
        picker = dialogs[-1]
        if files:
            picker._add_files()
            app.root.update()
        for k in select:
            # 用户点原生行或复选框时最终回到同一个 _toggle；从实际复选框取变量。
            row = picker._rows[k]
            cb = next(c for c in row.winfo_children() if c.winfo_class() == 'Checkbutton')
            cb.invoke()  # 走真实复选框命令（内部用 BooleanVar 调 _toggle）
        return picker
    finally:
        AttachPicker.__init__ = original_init
        filedialog.askopenfilenames = original


root = None
tmp_root = Path(ROOT / 'tests' / '_kb_tmp') / 'attach_v12_regression'
try:
    shutil.rmtree(tmp_root, ignore_errors=True)
    tmp_root.mkdir(parents=True)
    tmp = tmp_root / 'data'
    sources = tmp_root / 'source'
    sources.mkdir()
    file = sources / '原始.txt'
    file.write_text('原始附件内容', encoding='utf-8')
    source_db(tmp)
    root = kb_gui_pkg.create_root()
    app = kb_gui_pkg.App(root, str(tmp), ask_mode=False)
    root.update()
    attachments = Path(app.kb.attachments_dir())
    from kb_gui_pkg.dialogs import edit_forms
    from kb_gui_pkg import app as app_module
    original_factory = open_edit_dialog

    # 在应用真实的新建类型选择之后取得源工厂；并恢复测试前的模块符号。
    print('=== 真实选文件创建笔记，取消不落库，保存立即可见 ===')
    app.goto('note')
    root.update()
    pick = open_existing_new_open(app)
    before = snapshot(tmp)
    orig_open = app_module.open_edit_dialog
    edit_forms.open_edit_dialog = original_factory
    assert orig_open is original_factory
    from kb_gui_pkg.dialogs import edit_forms
    captured = []
    original_note_form = edit_forms.BY_TABLE['note']
    def make_note_form(*args, **kwargs):
        result = original_note_form(*args, **kwargs)
        captured.append(result)
        return result
    edit_forms.BY_TABLE['note'] = make_note_form
    try:
        pick('note')
    finally:
        edit_forms.BY_TABLE['note'] = original_note_form
    d = captured[-1]
    assert d is not None and d.table == 'note'
    d.name_var.set('附件流程测试笔记')
    before = snapshot(tmp)
    p = choose(app, d._pick_attachment, files=(file,))
    check('真实选择器添加新文件草稿', len(p.chosen), 1)
    p.close()
    root.update()
    check('草稿取消不会增加已选记录', snapshot(tmp), before)
    check('取消选择不动外部源文件', file.is_file(), True)
    p = choose(app, d._pick_attachment, files=(file,))
    p._ok()
    root.update()
    draft = next(iter(p.chosen))
    check('保存前不把草稿当成已挂', snapshot(tmp)['mounts'], {})
    d.text.insert('1.0', '正文：[[附件流程测试笔记]]\n')
    d.save()
    root.update()
    note = next(k for k, a in app.kb.assets.items()
                if a['table'] == 'note' and a['name'] == '附件流程测试笔记')
    state = snapshot(tmp)
    check('保存后仅挂选中的附件', state['mounts'][note], [draft])
    check('保存后阅读区立刻显示挂载', '原始.txt' in text_of(app.pages['note'].read_box), True)
    app.goto('attach')
    root.update()
    check('附件页刷新显示所属笔记', '附件流程测试笔记' in text_of(app.pages['attach'].list_box), True)
    before_relations = state['relations']

    print('=== 改名、移除挂载、再挂回，分别验证两个视图 ===')
    app.goto('note')
    root.update()
    d = open_edit_dialog(root, app, draft, app.kb.assets[draft])
    root.update()
    d.name_var.set('改名后的附件.txt')
    d.save()
    root.update()
    state = snapshot(tmp)
    check('改名后挂同一个 ID', state['mounts'][note], [draft])
    check('跨连接读到新附件名', [name for k, name in state['names'] if k == draft], ['改名后的附件.txt'])
    check('当前阅读区直接刷新，不切笔记也跟随改名', '改名后的附件.txt' in text_of(app.pages['note'].read_box), True)
    check('挂载改名不伪造普通关联', state['relations'], before_relations)
    detail = DetailDialog(root, app, draft)
    root.update()
    check('新建附件详情展示最后修改时间', '最后修改' in detail._fields(app.kb.assets[draft])[0], False)
    check('空正文附件详情仍正常', any(x[0] == '文件' and x[1] == '原始.txt' for x in detail._fields(app.kb.assets[draft])), True)
    detail.close()

    d = open_edit_dialog(root, app, note, app.kb.assets[note])
    root.update()
    d._remove_attachment({'name': '改名后的附件.txt'})
    root.update()
    check('表单移除挂载后立刻在阅读区反映', '改名后的附件.txt' not in text_of(app.pages['note'].read_box), True)
    check('移除挂载不改附件库或外部文件', draft in app.kb.assets and file.is_file(), True)
    d.close()
    root.update()
    state = snapshot(tmp)
    check('取消整条笔记编辑也保留已保存的挂载变更', state['mounts'][note], [])
    check('只移除挂载时附件文件仍在', any(attachments.iterdir()), True)
    d = open_edit_dialog(root, app, note, app.kb.assets[note])
    root.update()
    p = choose(app, d._pick_attachment, select=(draft,))
    check('真实选择器可再选已有附件', p.chosen, {draft})
    p._ok()
    root.update()
    d.close()
    root.update()
    state = snapshot(tmp)
    check('选框确定后挂载可见，源码列表与视图共用同一结果', state['mounts'][note], [draft])
    app.goto('attach')
    root.update()
    check('改挂回后附件列表显示所属笔记', '附件流程测试笔记' in text_of(app.pages['attach'].list_box), True)

    print('=== 删除附件不修改源文件；同名重建使用新 ID ===')
    original_ask = messagebox.askyesno
    messagebox.askyesno = lambda *a, **k: True
    try:
        app.pages['attach']._delete(draft)
        root.update()
    finally:
        messagebox.askyesno = original_ask
    state = snapshot(tmp)
    check('删除后附件记录消失', draft in app.kb.assets, False)
    check('删除后挂载消失', state['mounts'][note], [])
    check('删除后源文件不动', file.read_text(encoding='utf-8'), '原始附件内容')
    check('附件页空态刷新', '没有符合条件的附件' in text_of(app.pages['attach'].list_box), True)
    file.write_text('同名重建的新内容', encoding='utf-8')
    new = app.kb.add_attachment(None, str(file))
    check('同名重建成为新可挂载记录', new is not None and new in app.kb.assets, True)
    check('重建后的附件名', app.kb.assets[new]['name'], '原始.txt')
    # 取消编辑/编辑备注不得提前改变已保存挂载。
    d = open_edit_dialog(root, app, note, app.kb.assets[note])
    root.update()
    initial = list(snapshot(tmp)['mounts'][note])
    d._set_links([])
    d.close()
    root.update()
    check('编辑取消不误将此前保存的附件丢掉', snapshot(tmp)['mounts'][note], initial)
    app.reload_all()
    root.update()
    check('同名新文件不会暗中挂到旧笔记', snapshot(tmp)['mounts'][note], [])
    d = open_edit_dialog(root, app, note, app.kb.assets[note])
    root.update()
    p = choose(app, d._pick_attachment, files=(attachments / '原始.txt',))
    check('真实选择同名新文件时绑定新记录', p.chosen, {new})
    d._remove_attachment(app.kb.assets[new])
    p = choose(app, d._pick_attachment, select=(new,))
    p._ok()
    root.update()
    d.close()
    app.goto('note')
    root.update()
    state = snapshot(tmp)
    check('手工重新挂选后仍是新 ID', state['mounts'][note], [new])
    check('重建内容是实际新文件', Path(app.kb.attachments(note)[0]['full']).read_text(encoding='utf-8'), '同名重建的新内容')
    app.goto('attach')
    root.update()
    check('附件页刷新显示同名新附件所属笔记', '附件流程测试笔记' in text_of(app.pages['attach'].list_box), True)

    print('=== 独立进程的真实 CLI/MCP 入口，核对改名挂载同步与 GUI 刷新 ===')
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1',
               PYTHONPATH=str(ROOT))
    # kb_core 默认用脚本目录下 data/；测试在进程内显式指向隔离目录。
    def cli_proc(code, args=()):
        return subprocess.run(
            [sys.executable, '-X', 'utf8', '-c', code, str(tmp), *args],
            capture_output=True, env=env, cwd=str(ROOT), timeout=45)
    cli_code = (
        'import sys, kb_core; sys.path.insert(0, r"%s"); '
        'kb_core.DATA_DIR = sys.argv[1]; import kb_cli; '
        'sys.exit(kb_cli.main(sys.argv[2:]))' % ROOT)
    p = cli_proc(cli_code, ['--get', '%s:%s' % note, '--json'])
    check('真实 CLI 读临时库成功', p.returncode == 0, True)
    got = json.loads(p.stdout.decode('utf-8')) if p.returncode == 0 else {}
    check('CLI 读到的笔记名', got.get('name'), '附件流程测试笔记')

    # 经 CLI 编辑附件改名：notes.挂载 名字快照要跟着迁移，GUI 刷新显示新名。
    p = cli_proc(cli_code, ['--edit', '%s:%s' % new, '--name', 'CLI改名.txt'])
    check('真实 CLI 执行附件改名', p.returncode == 0, True)
    fresh = kb_core.KB(str(tmp))
    check('CLI 改名后挂载名同步到笔记', [a['name'] for a in fresh.attachments(note)], ['CLI改名.txt'])
    fresh.close()
    app.reload_all()
    app.goto('note')
    root.update()
    check('GUI 刷新后显示 CLI 改名后的挂载', 'CLI改名.txt' in text_of(app.pages['note'].read_box), True)
    # 再通过 CLI 修改笔记正文，挂载保留。
    p = cli_proc(cli_code, ['--edit', '%s:%s' % note, '--content', 'CLI 改写的正文', '--json'])
    check('真实 CLI 改写笔记正文', p.returncode == 0, True)
    app.reload_all()
    app.goto('note')
    root.update()
    check('CLI 改正文后挂载不变', 'CLI改名.txt' in text_of(app.pages['note'].read_box), True)
    check('GUI 刷新看到 CLI 写的正文', 'CLI 改写的正文' in app.kb.assets[note]['content'], True)

    # 经 MCP 的实际处理入口（同格式 run_cli 调 CLI）读取并核对结果。
    mcp_code = (
        'import sys, subprocess\n'
        'sys.path.insert(0, r"%s")\n'
        'import kb_core\n'
        'kb_core.DATA_DIR = sys.argv[1]\n'
        'import kb_mcp_server\n'
        'cli_code = sys.argv[2]\n'
        'def run(args, timeout=60):\n'
        '    r = subprocess.run([sys.executable, "-c", cli_code, sys.argv[1]] + list(args),\n'
        '                       capture_output=True, text=True, timeout=timeout)\n'
        '    return r.returncode == 0, (r.stdout or r.stderr).strip()\n'
        'kb_mcp_server.run_cli = run\n'
        'print("NOTE:", kb_mcp_server.handle_tool("kb_get", {"key": sys.argv[3]}))\n'
        'print("ATTACH:", kb_mcp_server.handle_tool("kb_list", {"type": "attach"}))\n'
        % (ROOT,))
    p = subprocess.run(
        [sys.executable, '-X', 'utf8', '-c', mcp_code, str(tmp), cli_code,
         '%s:%s' % note], capture_output=True, env=env, cwd=str(ROOT), timeout=60)
    mcp_out = p.stdout.decode('utf-8', 'replace')
    check('MCP 处理器读到笔记', '附件流程测试笔记' in mcp_out, True)
    check('MCP 处理器读到 CLI 改名后的附件记录', 'CLI改名.txt' in mcp_out, True)
    if p.returncode:
        print('   ', p.stderr.decode('utf-8', 'replace')[:300])
    print('   V1.2 收尾回归完成')
finally:
    if root is not None:
        root.destroy()
    shutil.rmtree(tmp_root, ignore_errors=True)
print('\n结果：%d 通过 / %d 失败' % (ok, bad))
sys.exit(1 if bad else 0)
