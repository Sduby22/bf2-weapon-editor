"""解析器往返保真 & 编辑测试。"""

from __future__ import annotations

import os
import zipfile

import pytest

from bf2_weapon_editor import metadata as M
from bf2_weapon_editor.archive import decode_tweak
from bf2_weapon_editor.model import WeaponModel
from bf2_weapon_editor.tweak_parser import TweakDocument, split_physical_lines

# Real game archive (used read-only). Tests that need it skip when absent.
REAL_ZIP = r"D:\games\Battlefield 2\mods\bf2\Objects_server.zip"


# --------------------------------------------------------------------------
# split_physical_lines
# --------------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    "",
    "\n",
    "a",
    "a\n",
    "a\nb",
    "a\nb\n",
    "a\r\nb\r\n",
    "a\r\nb",
    "\n\n\n",
    "line1\nline2\r\nline3",
    "trailing spaces  \n\tindented\n",
])
def test_split_lines_roundtrip(text):
    parts = split_physical_lines(text)
    assert "".join(c + e for c, e in parts) == text


def test_crlf_detection():
    parts = split_physical_lines("a\r\nb\n")
    assert parts == [("a", "\r\n"), ("b", "\n")]


# --------------------------------------------------------------------------
# Document round-trip on synthetic content
# --------------------------------------------------------------------------
SAMPLE = (
    "rem *** Generated ***\r\n"
    "GeometryTemplate.compressVertexData 1\r\n"
    "ObjectTemplate.activeSafe GenericFireArm usrif_test\r\n"
    "rem ---BeginComp:SingleFireComp ---\r\n"
    "ObjectTemplate.createComponent SingleFireComp\r\n"
    "ObjectTemplate.fire.roundsPerMinute 900\r\n"
    "rem ---EndComp ---\r\n"
    "ObjectTemplate.createComponent DefaultAmmoComp\r\n"
    "ObjectTemplate.ammo.magSize 30\r\n"
    "ObjectTemplate.ammo.reloadTime 4.375\r\n"
    "\r\n"
    "ObjectTemplate.create GenericProjectile TestProjectile\r\n"
    "ObjectTemplate.damage 30\r\n"
    "ObjectTemplate.minDamage 1\r\n"
)


def test_document_roundtrip_identity():
    doc = TweakDocument.parse(SAMPLE)
    assert doc.to_text() == SAMPLE


def test_objects_parsed():
    doc = TweakDocument.parse(SAMPLE)
    assert len(doc.objects) == 2
    assert doc.objects[0].obj_type == "GenericFireArm"
    assert doc.objects[0].name == "usrif_test"
    assert doc.objects[0].role == "weapon"
    assert doc.objects[1].obj_type == "GenericProjectile"
    assert doc.objects[1].role == "projectile"


def test_primary_object_is_weapon():
    doc = TweakDocument.parse(SAMPLE)
    assert doc.primary_object().name == "usrif_test"


def test_find_field():
    doc = TweakDocument.parse(SAMPLE)
    rpm = doc.find(0, "fire.roundsPerMinute")
    assert len(rpm) == 1
    assert rpm[0].args == "900"


def test_edit_changes_only_one_line():
    doc = TweakDocument.parse(SAMPLE)
    doc.find(0, "fire.roundsPerMinute")[0].set_args("600")
    out = doc.to_text()
    assert "roundsPerMinute 600" in out
    assert "roundsPerMinute 900" not in out
    # Only that one line changed.
    orig_lines = SAMPLE.split("\r\n")
    new_lines = out.split("\r\n")
    diffs = [i for i, (a, b) in enumerate(zip(orig_lines, new_lines)) if a != b]
    assert len(diffs) == 1


def test_edit_preserves_crlf_and_encoding():
    doc = TweakDocument.parse(SAMPLE)
    doc.find(0, "ammo.reloadTime")[0].set_args("3.0")
    out = doc.to_text()
    assert "reloadTime 3.0\r\n" in out
    # every other line's terminator preserved
    assert out.count("\r\n") == SAMPLE.count("\r\n")


def test_untouched_value_stays_byte_identical():
    doc = TweakDocument.parse(SAMPLE)
    # touch nothing
    assert not doc.dirty
    assert doc.to_text() == SAMPLE


# --------------------------------------------------------------------------
# Model / metadata
# --------------------------------------------------------------------------
def test_model_groups_fields():
    doc = TweakDocument.parse(SAMPLE)
    model = WeaponModel(doc, "usrif_test")
    cats = {c.key for c in model.categories()}
    assert "fire" in cats
    assert "ammo" in cats
    assert "projectile" in cats  # damage/minDamage land here


def test_model_field_has_chinese_label_and_desc():
    doc = TweakDocument.parse(SAMPLE)
    model = WeaponModel(doc, "usrif_test")
    rpm = next(f for f in model.fields if f.path == "fire.roundsPerMinute")
    assert rpm.meta.label == "射速 (RPM)"
    assert "每分钟" in rpm.meta.desc
    assert rpm.full_command == "ObjectTemplate.fire.roundsPerMinute"
    assert rpm.known is True


def test_metadata_unknown_field_gets_default():
    meta = M.get_meta("fire.someMadeUpField")
    assert meta.category == "fire"          # derived from prefix
    assert meta.input_type == M.TEXT
    assert not M.is_known("fire.someMadeUpField")


def test_metadata_categories_cover_all_field_categories():
    known_cats = {c.key for c in M.CATEGORIES}
    for meta in M.FIELD_METADATA.values():
        assert meta.category in known_cats


# --------------------------------------------------------------------------
# Round-trip against every real weapon file (skipped if game not present)
# --------------------------------------------------------------------------
# --------------------------------------------------------------------------
# structural editing (insert / remove / move)
# --------------------------------------------------------------------------
def test_dominant_eol():
    assert TweakDocument.parse("a\r\nb\r\n").dominant_eol() == "\r\n"
    assert TweakDocument.parse("a\nb\n").dominant_eol() == "\n"
    assert TweakDocument.parse("").dominant_eol() == "\r\n"


def test_insert_line_updates_object_membership():
    doc = TweakDocument.parse(SAMPLE)
    kit_like = doc.objects[0]  # weapon object
    new = doc.make_statement("ObjectTemplate.addTemplate", "foo")
    anchor = doc.find(0, "fire.roundsPerMinute")[0].index
    doc.insert_line(anchor + 1, new, object_index=kit_like.index)
    assert doc.dirty
    assert new.index in doc.objects[0].line_indices
    assert "ObjectTemplate.addTemplate foo" in doc.to_text()


def test_remove_and_move_roundtrip():
    src = ("ObjectTemplate.create Kit K\r\n"
           "ObjectTemplate.addTemplate a\r\n"
           "ObjectTemplate.addTemplate b\r\n"
           "ObjectTemplate.addTemplate c\r\n")
    doc = TweakDocument.parse(src)
    adds = [l for l in doc.lines if l.path == "addTemplate"]
    doc.move_line(adds[2], adds[0].index)  # move c up to a's slot
    order = [l.args for l in doc.lines if l.path == "addTemplate"]
    assert order == ["c", "a", "b"]
    doc.remove_line(adds[1])  # remove b
    order = [l.args for l in doc.lines if l.path == "addTemplate"]
    assert order == ["c", "a"]
    doc.mark_clean()
    assert not doc.dirty


@pytest.mark.skipif(not os.path.isfile(REAL_ZIP), reason="BF2 未安装/找不到 Objects_server.zip")
def test_roundtrip_all_real_weapons():
    with zipfile.ZipFile(REAL_ZIP) as zf:
        names = [n for n in zf.namelist()
                 if n.lower().startswith("weapons/handheld/") and n.lower().endswith(".tweak")]
        assert names, "在归档中未找到武器 .tweak"
        for name in names:
            text = decode_tweak(zf.read(name))
            doc = TweakDocument.parse(text)
            assert doc.to_text() == text, f"往返不一致: {name}"
