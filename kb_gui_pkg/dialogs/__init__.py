# -*- coding: utf-8 -*-
"""kb_gui_pkg.dialogs 包"""
from .edit import EditDialog
from .top_editor import TopEditorDialog
from .relations import RelationDialog
from .run_result import RunResultDialog
from .modes import ModeDialog
from .import_dialog import ImportDialog
from .type_chooser import TypeChooser
from .data_dialog import DataDialog, auto_backup_on_start
from .about import AboutDialog, VERSION
from .edit_forms import open_edit_dialog, BY_TABLE as EDIT_FORMS
from .link_picker import LinkPicker
from .mode_chooser import ModeChooser


class EditDialog:
    """兼容旧调用：EditDialog(...) 现在按类型自动选用对应表单。"""

    def __new__(cls, parent, app, key, asset, new_table=None):
        return open_edit_dialog(parent, app, key, asset, new_table)


__all__ = ['EditDialog', 'TopEditorDialog', 'RelationDialog',
           'RunResultDialog', 'ModeDialog', 'ImportDialog', 'TypeChooser',
           'DataDialog', 'auto_backup_on_start', 'AboutDialog', 'VERSION',
           'open_edit_dialog', 'EDIT_FORMS', 'LinkPicker', 'ModeChooser']
