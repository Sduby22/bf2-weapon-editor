"""GUI 冒烟测试（offscreen）：构建编辑器、各类输入控件、编辑标脏、过滤。

Runs headless via the Qt 'offscreen' platform. Skipped if PySide6 cannot start.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QCheckBox, QLineEdit  # noqa: E402

from bf2_weapon_editor.model import WeaponModel  # noqa: E402
from bf2_weapon_editor.tweak_parser import TweakDocument  # noqa: E402

SAMPLE = (
    "ObjectTemplate.activeSafe GenericFireArm usrif_test\r\n"
    "ObjectTemplate.createComponent SingleFireComp\r\n"
    "ObjectTemplate.fire.roundsPerMinute 900\r\n"          # INT
    "ObjectTemplate.fire.fireInCameraDof 1\r\n"            # BOOL
    "ObjectTemplate.createComponent DefaultAmmoComp\r\n"
    "ObjectTemplate.ammo.magSize 30\r\n"                   # INT
    "ObjectTemplate.ammo.reloadTime 4.375\r\n"             # FLOAT
    "ObjectTemplate.createComponent SoldierBasedRecoilComp\r\n"
    "ObjectTemplate.recoil.recoilForceUp CRD_UNIFORM/0.1/0.6/0\r\n"  # TEXT
    "ObjectTemplate.deviation.setFireDev 2 0.2 0.05\r\n"   # TEXT (multi-number)
    "ObjectTemplate.velocity 1000\r\n"                     # FLOAT
    "ObjectTemplate.create GenericProjectile TestProjectile\r\n"
    "ObjectTemplate.damage 30\r\n"                         # FLOAT
    "ObjectTemplate.activeSafe Sound S_usrif_test_Fire1P\r\n"
    'ObjectTemplate.soundFilename "objects/x.wav"\r\n'     # TEXT (secondary object)
    "ObjectTemplate.volume 0.7\r\n"
)


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture()
def editor(qapp):
    from bf2_weapon_editor.app import WeaponEditor
    doc = TweakDocument.parse(SAMPLE)
    model = WeaponModel(doc, "usrif_test")
    ed = WeaponEditor()
    ed.load(model, "Weapons/Handheld/usrif_test/usrif_test.tweak")
    return ed


def _all_rows(editor):
    rows = []
    for _section, section_rows in editor._sections:
        rows.extend(section_rows)
    return rows


def test_editor_builds_sections_and_rows(editor):
    assert editor._sections, "应至少有一个分类"
    rows = _all_rows(editor)
    paths = {r.field.path for r in rows}
    assert "fire.roundsPerMinute" in paths
    assert "damage" in paths
    assert "soundFilename" in paths


def test_input_widget_types(editor):
    rows = {r.field.path: r for r in _all_rows(editor)}
    assert isinstance(rows["fire.fireInCameraDof"].input, QCheckBox)   # BOOL
    assert isinstance(rows["fire.roundsPerMinute"].input, QLineEdit)   # INT
    assert isinstance(rows["recoil.recoilForceUp"].input, QLineEdit)   # TEXT
    # numeric fields are width-limited; text fields are wider
    assert rows["ammo.magSize"].input.maximumWidth() == 120
    assert rows["velocity"].input.maximumWidth() == 120
    assert rows["recoil.recoilForceUp"].input.minimumWidth() == 260


def test_secondary_object_label_prefixed(editor):
    rows = {r.field.path: r for r in _all_rows(editor)}
    # sound object field should carry an object tag prefix
    assert "·" in rows["soundFilename"].field.label


def test_editing_lineedit_marks_dirty(editor):
    row = next(r for r in _all_rows(editor) if r.field.path == "fire.roundsPerMinute")
    assert not row.field.dirty
    row.input.setText("600")
    assert row.field.dirty
    assert row.field.value == "600"
    assert editor.model.doc.to_text().count("roundsPerMinute 600") == 1


def test_editing_checkbox_marks_dirty(editor):
    row = next(r for r in _all_rows(editor) if r.field.path == "fire.fireInCameraDof")
    row.input.setChecked(False)
    assert row.field.value == "0"
    assert row.field.dirty


def test_unedited_document_roundtrips_after_build(editor):
    # Building the UI must not mutate the document.
    assert editor.model.doc.to_text() == SAMPLE
    assert not editor.model.doc.dirty


def test_filter_hides_nonmatching(editor):
    editor._apply_filter("射速")
    # use isHidden() (explicit flag) since the window is never shown offscreen
    visible = [r for r in _all_rows(editor) if not r.isHidden()]
    assert visible, "过滤后应至少剩下匹配项"
    assert any(r.field.path == "fire.roundsPerMinute" for r in visible)
    assert all(r.matches("射速") for r in visible)

    editor._apply_filter("")  # clearing restores all rows
    assert all(not r.isHidden() for r in _all_rows(editor))


# --------------------------------------------------------------------------
# KitEditor
# --------------------------------------------------------------------------
KIT = (
    "ObjectTemplate.create Kit US_Test\r\n"
    "ObjectTemplate.addTemplate usrif_m16a2\r\n"
    "ObjectTemplate.addTemplate kni_knife\r\n"
)


@pytest.fixture()
def kit_editor(qapp):
    from bf2_weapon_editor.app import KitEditor
    from bf2_weapon_editor.kits import load_kit
    doc, model = load_kit(KIT)
    ed = KitEditor()
    ed.set_pool(["usrif_m16a2", "chrif_type95", "uspis_92fs"])
    ed.load(model, "Kits/US/US_Test.con")
    return ed, model


def test_kit_editor_lists_items(kit_editor):
    ed, model = kit_editor
    labels = [ed.item_list.item(i).data(Qt.ItemDataRole.UserRole)
              for i in range(ed.item_list.count())]
    assert labels == ["usrif_m16a2", "kni_knife"]


def test_kit_editor_add(kit_editor):
    ed, model = kit_editor
    ed.add_combo.setCurrentText("chrif_type95")
    ed._add()
    assert [i.name for i in model.items()] == ["usrif_m16a2", "kni_knife", "chrif_type95"]


def test_kit_editor_remove_and_move(kit_editor):
    ed, model = kit_editor
    ed.item_list.setCurrentRow(1)   # kni_knife
    ed._remove()
    assert [i.name for i in model.items()] == ["usrif_m16a2"]
    ed.add_combo.setCurrentText("uspis_92fs")
    ed._add()
    ed.item_list.setCurrentRow(0)
    ed._move(1)                     # move usrif_m16a2 down
    assert [i.name for i in model.items()] == ["uspis_92fs", "usrif_m16a2"]
