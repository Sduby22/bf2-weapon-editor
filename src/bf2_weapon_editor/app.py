"""PySide6 图形界面：武器列表 + 分类字段编辑器 + 保存回压缩包。"""

from __future__ import annotations

import argparse
import os
import sys

from PySide6.QtCore import Qt, QLocale, Signal
from PySide6.QtGui import QDoubleValidator, QIntValidator
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPushButton,
    QScrollArea, QSizePolicy, QSplitter, QStackedWidget, QToolButton,
    QVBoxLayout, QWidget,
)

from . import metadata as M
from . import operations as OP
from .archive import WeaponArchive, find_weapon_archives
from .kits import KitLoadoutModel, load_kit
from .model import EditableField, WeaponModel
from .theme import QSS
from .tweak_parser import TweakDocument

# Candidate BF2 install locations probed at startup (for convenience only).
_CANDIDATE_GAME_DIRS = [
    r"D:\games\Battlefield 2",
    r"C:\Program Files (x86)\EA GAMES\Battlefield 2",
    r"C:\Program Files (x86)\Electronic Arts\Battlefield 2",
    r"C:\Program Files (x86)\Steam\steamapps\common\Battlefield 2",
    r"D:\Steam\steamapps\common\Battlefield 2",
]


def _looks_numeric(val: str, is_int: bool) -> bool:
    val = val.strip()
    if not val:
        return False
    try:
        if is_int:
            int(val)
        else:
            float(val)
        return True
    except ValueError:
        return False


# --------------------------------------------------------------------------
# Collapsible section
# --------------------------------------------------------------------------
class CollapsibleSection(QWidget):
    def __init__(self, title: str, expanded: bool = True):
        super().__init__()
        self._title = title
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 6)
        layout.setSpacing(0)

        self.header = QToolButton()
        self.header.setObjectName("SectionHeader")
        self.header.setCheckable(True)
        self.header.setChecked(expanded)
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.header.clicked.connect(self._on_toggled)

        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(6, 4, 2, 8)
        self.body_layout.setSpacing(0)

        layout.addWidget(self.header)
        layout.addWidget(self.body)
        self.body.setVisible(expanded)
        self._refresh_header()

    def _on_toggled(self):
        self.body.setVisible(self.header.isChecked())
        self._refresh_header()

    def _refresh_header(self):
        arrow = "▾" if self.header.isChecked() else "▸"
        self.header.setText(f"  {arrow}  {self._title}")

    def add_row(self, w: QWidget):
        self.body_layout.addWidget(w)

    def set_expanded(self, on: bool):
        self.header.setChecked(on)
        self._on_toggled()


# --------------------------------------------------------------------------
# One editable field row
# --------------------------------------------------------------------------
class FieldRow(QWidget):
    def __init__(self, field: EditableField, on_changed):
        super().__init__()
        self.setObjectName("FieldRow")
        self.field = field
        self._on_changed = on_changed

        outer = QHBoxLayout(self)
        outer.setContentsMargins(8, 7, 8, 7)
        outer.setSpacing(10)

        # left: label + caption (original field name + explanation)
        left = QVBoxLayout()
        left.setSpacing(2)
        self.label = QLabel(field.label)
        self.label.setObjectName("FieldLabel")
        self.path_lbl = QLabel(field.full_command)
        self.path_lbl.setObjectName("FieldPath")
        self.path_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        caption_text = field.meta.desc
        self.caption = QLabel(caption_text)
        self.caption.setObjectName("FieldCaption")
        self.caption.setWordWrap(True)
        left.addWidget(self.label)
        left.addWidget(self.path_lbl)
        left.addWidget(self.caption)
        outer.addLayout(left, 1)

        # right: input widget (+ unit)
        self.input = self._build_input()
        outer.addWidget(self.input, 0, Qt.AlignmentFlag.AlignVCenter)
        if field.meta.unit:
            unit = QLabel(field.meta.unit)
            unit.setObjectName("Unit")
            outer.addWidget(unit, 0, Qt.AlignmentFlag.AlignVCenter)

        tip = f"{field.meta.label}\n原始字段: {field.full_command}\n{field.meta.desc}"
        if field.meta.unit:
            tip += f"\n单位: {field.meta.unit}"
        self.setToolTip(tip)
        self._refresh_dirty()

    def _build_input(self) -> QWidget:
        it = self.field.meta.input_type
        val = self.field.value

        if it == M.BOOL and val.strip() in ("0", "1"):
            w = QCheckBox()
            w.setChecked(val.strip() == "1")
            w.toggled.connect(lambda on: self._commit("1" if on else "0"))
            return w

        if it in (M.INT, M.FLOAT) and _looks_numeric(val, it == M.INT):
            w = QLineEdit(val)
            w.setFixedWidth(120)
            w.setAlignment(Qt.AlignmentFlag.AlignRight)
            if it == M.INT:
                w.setValidator(QIntValidator(-2_000_000_000, 2_000_000_000))
            else:
                dv = QDoubleValidator(-1e12, 1e12, 8)
                dv.setNotation(QDoubleValidator.Notation.StandardNotation)
                dv.setLocale(QLocale(QLocale.Language.C))
                w.setValidator(dv)
            w.textChanged.connect(lambda t: self._commit(t.strip()))
            return w

        # TEXT / multi-value / CRD strings
        w = QLineEdit(val)
        w.setMinimumWidth(260)
        w.textChanged.connect(lambda t: self._commit(t))
        return w

    def _commit(self, new_value: str):
        self.field.set_value(new_value)
        self._refresh_dirty()
        self._on_changed()

    def _refresh_dirty(self):
        if self.field.dirty:
            self.label.setText(f'<span style="color:{"#ffb454"}">● </span>{self.field.label}')
        else:
            self.label.setText(self.field.label)

    def matches(self, needle: str) -> bool:
        if not needle:
            return True
        n = needle.lower()
        return (n in self.field.label.lower()
                or n in self.field.full_command.lower()
                or n in self.field.meta.desc.lower())


# --------------------------------------------------------------------------
# Right-hand editor panel
# --------------------------------------------------------------------------
class WeaponEditor(QWidget):
    fieldChanged = Signal()

    def __init__(self):
        super().__init__()
        self.model: WeaponModel | None = None
        self._sections: list[tuple[CollapsibleSection, list[FieldRow]]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 10, 10)
        layout.setSpacing(10)

        self.title = QLabel("未选择武器")
        self.title.setObjectName("WeaponTitle")
        self.subtitle = QLabel("从左侧列表中选择一把武器开始编辑")
        self.subtitle.setObjectName("WeaponSub")
        layout.addWidget(self.title)
        layout.addWidget(self.subtitle)

        self.filter = QLineEdit()
        self.filter.setObjectName("Search")
        self.filter.setPlaceholderText("🔍  搜索字段（中文名 / 原始字段 / 说明）…")
        self.filter.textChanged.connect(self._apply_filter)
        layout.addWidget(self.filter)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.container = QWidget()
        self.container.setObjectName("Root")
        self.vbox = QVBoxLayout(self.container)
        self.vbox.setContentsMargins(0, 0, 6, 0)
        self.vbox.setSpacing(8)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll, 1)

        self._show_placeholder("请选择或打开一个包含武器数据的压缩包。")

    def _clear(self):
        while self.vbox.count():
            item = self.vbox.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self._sections = []

    def _show_placeholder(self, text: str):
        self._clear()
        ph = QLabel(text)
        ph.setObjectName("Placeholder")
        ph.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ph.setWordWrap(True)
        self.vbox.addWidget(ph)
        self.vbox.addStretch(1)

    def load(self, model: WeaponModel, entry_name: str):
        self.model = model
        self._clear()
        primary = model.doc.primary_object()
        obj_name = primary.name if primary and primary.name else model.weapon_id
        obj_desc = primary.obj_type if primary else "?"
        self.title.setText(obj_name)
        self.subtitle.setText(
            f"{obj_desc} · 文件 {model.weapon_id} · 共 {len(model.fields)} 字段 · {entry_name}")

        for cat in model.categories():
            section = CollapsibleSection(f"{cat.title}   ({len(cat.fields)})", cat.expanded)
            rows: list[FieldRow] = []
            for field in cat.fields:
                row = FieldRow(field, on_changed=self.fieldChanged.emit)
                section.add_row(row)
                rows.append(row)
            self.vbox.addWidget(section)
            self._sections.append((section, rows))
        self.vbox.addStretch(1)
        self.filter.clear()

    def _apply_filter(self, text: str):
        needle = text.strip()
        for section, rows in self._sections:
            any_visible = False
            for row in rows:
                ok = row.matches(needle)
                row.setVisible(ok)
                any_visible = any_visible or ok
            section.setVisible(any_visible)
            if needle and any_visible:
                section.set_expanded(True)


# --------------------------------------------------------------------------
# Kit loadout editor (right-hand panel in Kits mode)
# --------------------------------------------------------------------------
class KitEditor(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.model: KitLoadoutModel | None = None
        self.weapon_pool: list[str] = []
        self._pool_lower: set[str] = set()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 12, 12)
        layout.setSpacing(10)

        self.title = QLabel("未选择兵种")
        self.title.setObjectName("WeaponTitle")
        self.subtitle = QLabel("从左侧选择一个兵种以编辑其武器/装备列表")
        self.subtitle.setObjectName("WeaponSub")
        layout.addWidget(self.title)
        layout.addWidget(self.subtitle)

        hdr = QLabel("装备 / 武器列表（顺序即兵种携带顺序）")
        hdr.setObjectName("PanelHeader")
        layout.addWidget(hdr)

        self.item_list = QListWidget()
        self.item_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        layout.addWidget(self.item_list, 1)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.up_btn = QPushButton("↑ 上移")
        self.down_btn = QPushButton("↓ 下移")
        self.remove_btn = QPushButton("✕ 移除")
        self.up_btn.clicked.connect(lambda: self._move(-1))
        self.down_btn.clicked.connect(lambda: self._move(1))
        self.remove_btn.clicked.connect(self._remove)
        controls.addWidget(self.up_btn)
        controls.addWidget(self.down_btn)
        controls.addWidget(self.remove_btn)
        controls.addStretch(1)
        layout.addLayout(controls)

        add_row = QHBoxLayout()
        add_row.setSpacing(8)
        self.add_combo = QComboBox()
        self.add_combo.setEditable(True)
        self.add_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.add_combo.setToolTip("选择或输入要加入的武器/物品对象名")
        add_btn = QPushButton("＋ 添加到该兵种")
        add_btn.setObjectName("Primary")
        add_btn.clicked.connect(self._add)
        add_row.addWidget(QLabel("添加武器/物品："))
        add_row.addWidget(self.add_combo, 1)
        add_row.addWidget(add_btn)
        layout.addLayout(add_row)

        self._show_placeholder()

    def _show_placeholder(self):
        self.item_list.clear()
        self.up_btn.setEnabled(False)
        self.down_btn.setEnabled(False)
        self.remove_btn.setEnabled(False)

    def set_pool(self, weapon_ids: list[str]):
        self.weapon_pool = sorted(weapon_ids, key=str.lower)
        self._pool_lower = {w.lower() for w in self.weapon_pool}
        self.add_combo.clear()
        self.add_combo.addItems(self.weapon_pool)
        self.add_combo.setCurrentText("")

    def load(self, model: KitLoadoutModel, entry: str):
        self.model = model
        self.title.setText(model.kit_name or "(未命名兵种)")
        self.subtitle.setText(f"归档条目: {entry}")
        self.up_btn.setEnabled(True)
        self.down_btn.setEnabled(True)
        self.remove_btn.setEnabled(True)
        self._refresh_items()

    def _refresh_items(self, select_name: str | None = None):
        self.item_list.blockSignals(True)
        self.item_list.clear()
        if self.model:
            for it in self.model.items():
                is_weapon = it.name.lower() in self._pool_lower
                label = it.name if is_weapon else f"{it.name}   ·非武器条目"
                item = QListWidgetItem(label)
                item.setData(Qt.ItemDataRole.UserRole, it.name)
                if not is_weapon:
                    item.setForeground(Qt.GlobalColor.gray)
                self.item_list.addItem(item)
        self.item_list.blockSignals(False)
        if select_name:
            for i in range(self.item_list.count()):
                if self.item_list.item(i).data(Qt.ItemDataRole.UserRole) == select_name:
                    self.item_list.setCurrentRow(i)
                    break

    def _selected_item(self):
        row = self.item_list.currentRow()
        items = self.model.items() if self.model else []
        if 0 <= row < len(items):
            return items[row]
        return None

    def _add(self):
        if not self.model:
            return
        name = self.add_combo.currentText().strip()
        if not name:
            return
        try:
            self.model.add(name)
        except ValueError as exc:
            QMessageBox.warning(self, "无法添加", str(exc))
            return
        self.add_combo.setCurrentText("")
        self._refresh_items(select_name=name)
        self.changed.emit()

    def _remove(self):
        item = self._selected_item()
        if not item or not self.model:
            return
        self.model.remove(item)
        self._refresh_items()
        self.changed.emit()

    def _move(self, direction: int):
        item = self._selected_item()
        if not item or not self.model:
            return
        name = item.name
        if self.model.move(item, direction):
            self._refresh_items(select_name=name)
            self.changed.emit()


# --------------------------------------------------------------------------
# Main window
# --------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self, archive_path: str | None = None, game_dir: str | None = None):
        super().__init__()
        self.setWindowTitle("战地2 武器数据编辑器")
        self.resize(1220, 800)

        self.archive: WeaponArchive | None = None
        self.mode = "weapons"                      # 'weapons' | 'kits'
        # entry_name -> (doc, model)
        self.open_docs: dict[str, tuple[TweakDocument, WeaponModel]] = {}
        self.open_kits: dict[str, tuple[TweakDocument, KitLoadoutModel]] = {}
        self.current_entry: str | None = None      # weapon entry
        self.current_kit: str | None = None        # kit entry
        self._base_title = "战地2 武器数据编辑器"

        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_topbar())

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._build_left_panel())

        self.stack = QStackedWidget()
        self.editor = WeaponEditor()
        self.editor.fieldChanged.connect(self._on_field_changed)
        self.kit_editor = KitEditor()
        self.kit_editor.changed.connect(self._on_kit_changed)
        self.stack.addWidget(self.editor)       # index 0
        self.stack.addWidget(self.kit_editor)   # index 1
        splitter.addWidget(self.stack)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([310, 890])
        outer.addWidget(splitter, 1)

        self.status = self.statusBar()
        self.status.showMessage("就绪")

        self._discovered: list[str] = []
        self._discover(game_dir)
        if archive_path:
            self._open_archive(archive_path)
        elif self._discovered:
            self._open_archive(self._discovered[0])
        self._update_save_state()

    # -- UI construction ---------------------------------------------------
    def _build_topbar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("TopBar")
        h = QHBoxLayout(bar)
        h.setContentsMargins(14, 10, 14, 10)
        h.setSpacing(10)

        title = QLabel("⚙  战地2 武器数据编辑器")
        title.setObjectName("AppTitle")
        h.addWidget(title)
        h.addSpacing(8)

        # mode toggle: weapons / kits
        self.mode_group = QButtonGroup(self)
        self.btn_weapons = QPushButton("武器")
        self.btn_kits = QPushButton("兵种")
        for b, m in ((self.btn_weapons, "weapons"), (self.btn_kits, "kits")):
            b.setCheckable(True)
            b.setObjectName("ModeBtn")
            b.clicked.connect(lambda _=False, mode=m: self._set_mode(mode))
            self.mode_group.addButton(b)
            h.addWidget(b)
        self.btn_weapons.setChecked(True)
        h.addSpacing(12)

        self.archive_combo = QComboBox()
        self.archive_combo.setToolTip("选择要编辑的武器压缩包")
        self.archive_combo.activated.connect(self._on_combo_changed)
        h.addWidget(self.archive_combo, 1)

        open_btn = QPushButton("打开压缩包…")
        open_btn.clicked.connect(self._on_open_clicked)
        h.addWidget(open_btn)

        self.revert_btn = QPushButton("还原当前")
        self.revert_btn.setToolTip("放弃当前项目的未保存改动，从压缩包重新载入")
        self.revert_btn.clicked.connect(self._revert_current)
        h.addWidget(self.revert_btn)

        self.save_btn = QPushButton("保存")
        self.save_btn.setObjectName("Primary")
        self.save_btn.setToolTip("将所有改动写回压缩包（首次保存会生成 .bak 备份）")
        self.save_btn.clicked.connect(self._save)
        h.addWidget(self.save_btn)

        about_btn = QPushButton("说明")
        about_btn.clicked.connect(self._about)
        h.addWidget(about_btn)
        return bar

    def _build_left_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("LeftPanel")
        panel.setMinimumWidth(250)
        v = QVBoxLayout(panel)
        v.setContentsMargins(12, 14, 12, 12)
        v.setSpacing(8)

        self.list_header = QLabel("武器列表")
        self.list_header.setObjectName("PanelHeader")
        v.addWidget(self.list_header)

        self.list_search = QLineEdit()
        self.list_search.setObjectName("Search")
        self.list_search.setPlaceholderText("🔍  搜索…")
        self.list_search.textChanged.connect(self._filter_list)
        v.addWidget(self.list_search)

        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._on_list_selected)
        v.addWidget(self.list, 1)

        # weapon operations (visible only in weapons mode)
        self.op_row = QWidget()
        op = QHBoxLayout(self.op_row)
        op.setContentsMargins(0, 0, 0, 0)
        op.setSpacing(8)
        self.clone_btn = QPushButton("克隆所选")
        self.clone_btn.setToolTip("复制所选武器为一把独立的新武器（默认 _copy）")
        self.clone_btn.clicked.connect(self._clone_weapon)
        self.rename_btn = QPushButton("重命名")
        self.rename_btn.setToolTip("修改所选武器的对象名，并同步更新引用它的兵种")
        self.rename_btn.clicked.connect(self._rename_weapon)
        op.addWidget(self.clone_btn)
        op.addWidget(self.rename_btn)
        v.addWidget(self.op_row)

        self.count_lbl = QLabel("")
        self.count_lbl.setObjectName("WeaponSub")
        v.addWidget(self.count_lbl)
        return panel

    # -- mode --------------------------------------------------------------
    def _set_mode(self, mode: str):
        self.mode = mode
        is_weapons = mode == "weapons"
        self.stack.setCurrentIndex(0 if is_weapons else 1)
        self.op_row.setVisible(is_weapons)
        self.list_header.setText("武器列表" if is_weapons else "兵种列表")
        self.list_search.setPlaceholderText("🔍  搜索武器…" if is_weapons else "🔍  搜索兵种…")
        self.btn_weapons.setChecked(is_weapons)
        self.btn_kits.setChecked(not is_weapons)
        self.list_search.clear()
        self._populate_list()
        self._update_save_state()

    # -- archive discovery / open ------------------------------------------
    def _discover(self, game_dir: str | None):
        roots: list[str] = []
        if game_dir:
            roots.append(game_dir)
        roots.extend(_CANDIDATE_GAME_DIRS)
        found: list[str] = []
        seen = set()
        for root in roots:
            mods = os.path.join(root, "mods")
            scan_root = mods if os.path.isdir(mods) else (root if os.path.isdir(root) else None)
            if not scan_root:
                continue
            for path in find_weapon_archives(scan_root):
                key = os.path.normcase(os.path.abspath(path))
                if key not in seen:
                    seen.add(key)
                    found.append(path)
        self._discovered = found
        self.archive_combo.blockSignals(True)
        self.archive_combo.clear()
        for path in found:
            self.archive_combo.addItem(self._archive_label(path), path)
        if not found:
            self.archive_combo.addItem("（未发现武器压缩包，请点击“打开压缩包…”）", None)
        self.archive_combo.blockSignals(False)

    @staticmethod
    def _archive_label(path: str) -> str:
        # e.g.  bf2 / Objects_server.zip
        parts = os.path.normpath(path).split(os.sep)
        tail = parts[-1]
        mod = parts[-2] if len(parts) >= 2 else ""
        if len(parts) >= 3 and parts[-2].lower() != "mods":
            mod = parts[-2]
        return f"{mod} / {tail}" if mod else tail

    def _on_combo_changed(self, index: int):
        path = self.archive_combo.itemData(index)
        if path:
            self._open_archive(path)

    def _on_open_clicked(self):
        start = os.path.dirname(self.archive.zip_path) if self.archive else ""
        path, _ = QFileDialog.getOpenFileName(
            self, "打开武器压缩包", start, "压缩包 (*.zip)")
        if path:
            self._open_archive(path)

    def _open_archive(self, path: str):
        if not self._confirm_discard_if_dirty():
            return
        try:
            archive = WeaponArchive(path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "打开失败", f"无法打开压缩包:\n{path}\n\n{exc}")
            return
        if not archive.has_weapons() and not archive.kits:
            QMessageBox.warning(
                self, "未找到数据",
                f"该压缩包内没有找到武器 (.tweak) 或兵种 (Kits) 数据:\n{path}\n\n"
                "提示：武器/兵种数据通常在各 mod 的 Objects_server.zip 中，"
                "而不是 Common_server.zip。")
            return
        self.archive = archive
        self.open_docs.clear()
        self.open_kits.clear()
        self.current_entry = None
        self.current_kit = None

        idx = self.archive_combo.findData(os.path.abspath(path))
        if idx < 0:
            idx = self.archive_combo.findData(path)
        if idx < 0:
            self.archive_combo.addItem(self._archive_label(path), path)
            idx = self.archive_combo.count() - 1
        self.archive_combo.setCurrentIndex(idx)

        self._load_all_kits()
        self.kit_editor.set_pool(archive.weapon_ids())
        self._populate_list()
        self.editor._show_placeholder("请从左侧选择一把武器。")
        self.kit_editor._show_placeholder()
        self._base_title = f"战地2 武器数据编辑器 — {self._archive_label(path)}"
        self._update_save_state()

    def _load_all_kits(self):
        """Parse every kit ``.con`` once; keep only files with a real Kit object."""
        self.open_kits.clear()
        for kit in self.archive.kits:
            try:
                doc, model = load_kit(self.archive.read_text(kit.entry_name))
            except Exception:  # noqa: BLE001
                continue
            if model is not None:
                self.open_kits[kit.entry_name] = (doc, model)

    # -- list population ---------------------------------------------------
    def _populate_list(self):
        self.list.blockSignals(True)
        self.list.clear()
        if self.mode == "weapons":
            cats = {w.category for w in self.archive.weapons}
            multi = len(cats) > 1
            for w in self.archive.weapons:
                text = f"[{w.category}] {w.weapon_id}" if multi else w.weapon_id
                item = QListWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, w.entry_name)
                item.setData(Qt.ItemDataRole.UserRole + 1, text)
                self.list.addItem(item)
            self.count_lbl.setText(f"共 {self.list.count()} 把武器")
        else:
            kit_entries = [k for k in self.archive.kits if k.entry_name in self.open_kits]
            for k in kit_entries:
                _doc, model = self.open_kits[k.entry_name]
                text = f"[{k.faction}] {model.kit_name or k.base}"
                item = QListWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, k.entry_name)
                item.setData(Qt.ItemDataRole.UserRole + 1, text)
                self.list.addItem(item)
            self.count_lbl.setText(f"共 {self.list.count()} 个兵种")
        self.list.blockSignals(False)
        self._filter_list(self.list_search.text())
        self._refresh_all_markers()

    def _filter_list(self, text: str):
        n = text.strip().lower()
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(bool(n) and n not in item.text().lower())

    # -- selection ---------------------------------------------------------
    def _on_list_selected(self, current: QListWidgetItem | None, _prev=None):
        if current is None or self.archive is None:
            return
        entry = current.data(Qt.ItemDataRole.UserRole)
        if self.mode == "weapons":
            self.current_entry = entry
            try:
                _doc, model = self._get_doc(entry)
            except Exception as exc:  # noqa: BLE001
                QMessageBox.critical(self, "读取失败", f"无法读取武器数据:\n{entry}\n\n{exc}")
                return
            self.editor.load(model, entry)
        else:
            self.current_kit = entry
            doc_model = self.open_kits.get(entry)
            if doc_model:
                self.kit_editor.load(doc_model[1], entry)
        self._update_save_state()

    def _get_doc(self, entry: str) -> tuple[TweakDocument, WeaponModel]:
        if entry not in self.open_docs:
            text = self.archive.read_text(entry)
            doc = TweakDocument.parse(text)
            weapon_id = next((w.weapon_id for w in self.archive.weapons
                              if w.entry_name == entry), entry)
            model = WeaponModel(doc, weapon_id)
            self.open_docs[entry] = (doc, model)
        return self.open_docs[entry]

    def _on_field_changed(self):
        self._update_save_state()
        self._refresh_all_markers()

    def _on_kit_changed(self):
        self._update_save_state()
        self._refresh_all_markers()

    def _current_doc_for_mode(self, entry: str):
        cache = self.open_docs if self.mode == "weapons" else self.open_kits
        return cache.get(entry)

    def _refresh_all_markers(self):
        for i in range(self.list.count()):
            item = self.list.item(i)
            entry = item.data(Qt.ItemDataRole.UserRole)
            base = item.data(Qt.ItemDataRole.UserRole + 1)
            dm = self._current_doc_for_mode(entry)
            dirty = bool(dm and dm[0].dirty)
            item.setText(f"● {base}" if dirty else base)

    # -- dirty tracking ----------------------------------------------------
    def _dirty_weapon_entries(self) -> list[str]:
        return [e for e, (doc, _) in self.open_docs.items() if doc.dirty]

    def _dirty_kit_entries(self) -> list[str]:
        return [e for e, (doc, _) in self.open_kits.items() if doc.dirty]

    def _any_dirty(self) -> bool:
        return bool(self._dirty_weapon_entries() or self._dirty_kit_entries())

    def _update_save_state(self):
        dw = self._dirty_weapon_entries()
        dk = self._dirty_kit_entries()
        self.save_btn.setEnabled(bool(dw or dk))

        cur = self.current_entry if self.mode == "weapons" else self.current_kit
        dm = self._current_doc_for_mode(cur) if cur else None
        self.revert_btn.setEnabled(bool(dm and dm[0].dirty))
        # clone/rename require a selected weapon
        has_weapon = self.mode == "weapons" and self.current_entry is not None
        self.clone_btn.setEnabled(has_weapon)
        self.rename_btn.setEnabled(has_weapon)

        self.setWindowTitle(self._base_title + (" *" if (dw or dk) else ""))
        if self.archive is None:
            self.status.showMessage("就绪")
        elif dw or dk:
            parts = []
            if dw:
                n = sum(self.open_docs[e][1].dirty_count() for e in dw)
                parts.append(f"{len(dw)} 个武器 / {n} 处字段")
            if dk:
                parts.append(f"{len(dk)} 个兵种")
            self.status.showMessage("待保存：" + "，".join(parts))
        else:
            self.status.showMessage(f"已载入：{self.archive.zip_path}")

    # -- save / revert -----------------------------------------------------
    def _save(self):
        if self.archive is None:
            return
        dw = self._dirty_weapon_entries()
        dk = self._dirty_kit_entries()
        if not dw and not dk:
            return
        replacements = {e: self.open_docs[e][0].to_text() for e in dw}
        replacements.update({e: self.open_kits[e][0].to_text() for e in dk})
        try:
            first_backup = not os.path.exists(self.archive.backup_path())
            self.archive.write_texts(replacements=replacements)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "保存失败", f"写回压缩包时出错:\n{exc}")
            return
        for e in dw:
            self.open_docs[e][0].mark_clean()
        for e in dk:
            self.open_kits[e][0].mark_clean()
        self._refresh_all_markers()
        self._update_save_state()
        msg = f"已保存 {len(dw)} 个武器、{len(dk)} 个兵种的改动到:\n{self.archive.zip_path}"
        if first_backup:
            msg += f"\n\n已创建原始备份:\n{self.archive.backup_path()}"
        QMessageBox.information(self, "保存成功", msg)

    def _revert_current(self):
        cur = self.current_entry if self.mode == "weapons" else self.current_kit
        dm = self._current_doc_for_mode(cur) if cur else None
        if not dm or not dm[0].dirty:
            return
        if QMessageBox.question(
                self, "还原", "放弃当前项目的未保存改动？") != QMessageBox.StandardButton.Yes:
            return
        if self.mode == "weapons":
            del self.open_docs[cur]
            _doc, model = self._get_doc(cur)
            self.editor.load(model, cur)
        else:
            doc, model = load_kit(self.archive.read_text(cur))
            self.open_kits[cur] = (doc, model)
            self.kit_editor.load(model, cur)
        self._on_field_changed()

    # -- clone / rename ----------------------------------------------------
    def _current_weapon_entry(self):
        if self.mode != "weapons" or self.current_entry is None:
            return None
        for w in self.archive.weapons:
            if w.entry_name == self.current_entry:
                return w
        return None

    def _ensure_clean_for_op(self) -> bool:
        if not self._any_dirty():
            return True
        res = QMessageBox.question(
            self, "需要先保存",
            "克隆 / 重命名会立即写入压缩包。\n请先保存当前的未保存改动。\n\n是否现在保存全部改动并继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if res != QMessageBox.StandardButton.Yes:
            return False
        self._save()
        return not self._any_dirty()

    _CLIENT_NOTE = (
        "<br><br><b>提示：</b>这是对当前（服务端）压缩包的数据操作。若要让新武器在游戏中"
        "完整显示，通常还需对同目录的 <code>Objects_client.zip</code> 做同样的克隆；"
        "多人游戏需客户端/服务端一致。请务必在游戏内测试。")

    def _clone_weapon(self):
        w = self._current_weapon_entry()
        if w is None:
            return
        if not self._ensure_clean_for_op():
            return
        real = OP.weapon_object_name(self.archive, w)
        default = OP.unique_clone_name(self.archive, real)
        name, ok = QInputDialog.getText(
            self, "克隆武器", f"从『{real}』克隆为新武器。\n新武器对象名（仅字母/数字/下划线）：",
            text=default)
        if not ok:
            return
        try:
            res = OP.clone_weapon(self.archive, w, name.strip())
        except OP.OperationError as exc:
            QMessageBox.warning(self, "克隆失败", str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "克隆失败", f"{exc}")
            return
        self._reload_after_structural(select_weapon_id=res.new_id)
        QMessageBox.information(
            self, "克隆成功",
            f"已创建克隆武器：<b>{res.new_id}</b><br><br>新增文件：<br>"
            + "<br>".join(res.new_entries) + self._CLIENT_NOTE)

    def _rename_weapon(self):
        w = self._current_weapon_entry()
        if w is None:
            return
        if not self._ensure_clean_for_op():
            return
        real = OP.weapon_object_name(self.archive, w)
        name, ok = QInputDialog.getText(
            self, "重命名武器",
            f"当前对象名：{real}\n新对象名（仅字母/数字/下划线；将同步更新引用它的兵种）：",
            text=real)
        if not ok:
            return
        entry = w.entry_name
        try:
            res = OP.rename_weapon(self.archive, w, name.strip())
        except OP.OperationError as exc:
            QMessageBox.warning(self, "重命名失败", str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "重命名失败", f"{exc}")
            return
        # folder/file unchanged -> re-select the same entry
        self._reload_after_structural(select_entry=entry)
        QMessageBox.information(
            self, "重命名成功",
            f"武器对象名已改为：<b>{res.new_id}</b><br>"
            f"已同步更新 <b>{res.kit_refs_updated}</b> 个引用它的兵种。" + self._CLIENT_NOTE)

    def _reload_after_structural(self, select_weapon_id: str | None = None,
                                 select_entry: str | None = None):
        """After clone/rename: caches are stale (disk changed) — reload cleanly."""
        self.open_docs.clear()
        self.open_kits.clear()
        self.current_entry = None
        self.current_kit = None
        self._load_all_kits()
        self.kit_editor.set_pool(self.archive.weapon_ids())
        # switch to weapons view so the result is visible
        self._set_mode("weapons")
        target = select_entry
        if target is None and select_weapon_id:
            we = self.archive.weapon_by_id(select_weapon_id)
            target = we.entry_name if we else None
        if target:
            for i in range(self.list.count()):
                if self.list.item(i).data(Qt.ItemDataRole.UserRole) == target:
                    self.list.setCurrentRow(i)
                    break
        self._update_save_state()

    def _confirm_discard_if_dirty(self) -> bool:
        if not self._any_dirty():
            return True
        res = QMessageBox.question(
            self, "未保存的改动",
            "有未保存的改动，切换/打开其他压缩包将丢失这些改动。是否继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        return res == QMessageBox.StandardButton.Yes

    def closeEvent(self, event):
        if self._any_dirty() and not self._confirm_discard_if_dirty():
            event.ignore()
            return
        event.accept()

    def _about(self):
        QMessageBox.information(
            self, "关于 / 说明",
            "<b>战地2 武器数据可视化编辑器</b><br><br>"
            "• 直接读写 mod 压缩包中的武器 <code>.tweak</code> 数据。<br>"
            "• 每个字段同时显示<b>原始引擎字段名</b>与<b>中文含义解释</b>。<br>"
            "• <b>克隆</b>：复制武器为一把独立的新武器（共用原模型/动画）。<br>"
            "• <b>重命名</b>：修改武器对象名并同步更新引用它的兵种。<br>"
            "• <b>兵种模式</b>：查看/编辑每个兵种的武器与装备列表。<br>"
            "• 保存时自动创建一次性 <code>.bak</code> 备份，未改动内容字节不变。<br><br>"
            "<b>注意：</b>武器/兵种数据位于各 mod 的 <code>Objects_server.zip</code>，"
            "而非 <code>Common_server.zip</code>。克隆/重命名为数据操作，"
            "游戏内效果（尤其客户端显示与多人一致性）请自行测试。<br><br>"
            "修改游戏数据请自行备份，并仅在单机/授权环境使用。")


# --------------------------------------------------------------------------
def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="战地2 武器数据可视化编辑器")
    parser.add_argument("--archive", help="直接打开指定的武器压缩包 (.zip)")
    parser.add_argument("--game-dir", help="BF2 游戏根目录（用于自动发现武器压缩包）")
    args = parser.parse_args(argv)

    app = QApplication(sys.argv[:1])
    app.setStyleSheet(QSS)
    win = MainWindow(archive_path=args.archive, game_dir=args.game_dir)
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(run())
