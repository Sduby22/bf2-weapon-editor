"""克隆 / 重命名 / 兵种装载编辑 —— 数据正确性测试（合成归档，无需游戏文件）。"""

from __future__ import annotations

import os
import zipfile

import pytest

from bf2_weapon_editor import kits as K
from bf2_weapon_editor import operations as OP
from bf2_weapon_editor.archive import WeaponArchive
from bf2_weapon_editor.tweak_parser import TweakDocument

GUN_CON = (
    "GeometryTemplate.create BundledMesh test_gun\r\n"
    "CollisionManager.createTemplate test_gun\r\n"
    "ObjectTemplate.create GenericFireArm test_gun\r\n"
    "ObjectTemplate.geometry test_gun\r\n"
    "ObjectTemplate.collisionMesh test_gun\r\n"
    "include test_gun.tweak\r\n"
)
GUN_TWEAK = (
    "ObjectTemplate.activeSafe GenericFireArm test_gun\r\n"
    "ObjectTemplate.createComponent SingleFireComp\r\n"
    "ObjectTemplate.fire.roundsPerMinute 900\r\n"
    "ObjectTemplate.aiTemplate test_gun\r\n"
    "ObjectTemplate.setCollisionMesh test_gun\r\n"
    "ObjectTemplate.projectileTemplate TestProjectile\r\n"
    "ObjectTemplate.addTemplate e_muzz_x\r\n"
    "ObjectTemplate.addTemplate S_test_gun_Fire\r\n"
    "ObjectTemplate.create GenericProjectile TestProjectile\r\n"
    "ObjectTemplate.damage 30\r\n"
    "ObjectTemplate.activeSafe Sound S_test_gun_Fire\r\n"
    'ObjectTemplate.soundFilename "x.wav"\r\n'
)
KIT_CON = (
    "ObjectTemplate.create Kit US_Test\r\n"
    "ObjectTemplate.kitType Assault\r\n"
    "ObjectTemplate.addTemplate test_gun\r\n"
    "ObjectTemplate.addTemplate kni_knife\r\n"
    "ObjectTemplate.create ItemContainer UnlockX\r\n"
    "ObjectTemplate.addTemplate test_gun\r\n"
    "ObjectTemplate.replaceItem test_gun\r\n"
)


def _make_archive(path):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Weapons/Handheld/test_gun/test_gun.con", GUN_CON)
        zf.writestr("Weapons/Handheld/test_gun/test_gun.tweak", GUN_TWEAK)
        zf.writestr("Weapons/Handheld/test_gun/Meshes/test_gun.bundledMesh", b"\x00binary\x01")
        zf.writestr("Weapons/Handheld/zzz_other/zzz_other.tweak",
                    "ObjectTemplate.activeSafe GenericFireArm zzz_other\r\n")
        zf.writestr("Kits/US/US_Test.con", KIT_CON)


@pytest.fixture()
def archive(tmp_path):
    zp = os.path.join(tmp_path, "Objects_server.zip")
    _make_archive(zp)
    return WeaponArchive(zp)


# --------------------------------------------------------------------------
# scanning
# --------------------------------------------------------------------------
def test_scan_weapons_and_kits(archive):
    assert archive.weapon_by_id("test_gun") is not None
    assert [k.base for k in archive.kits] == ["US_Test"]
    assert archive.kits[0].faction == "US"


def test_weapon_object_name(archive):
    w = archive.weapon_by_id("test_gun")
    assert OP.weapon_object_name(archive, w) == "test_gun"


# --------------------------------------------------------------------------
# clone
# --------------------------------------------------------------------------
def test_clone_creates_independent_weapon(archive):
    w = archive.weapon_by_id("test_gun")
    res = OP.clone_weapon(archive, w, "test_gun_copy")
    assert res.new_id == "test_gun_copy"
    assert archive.weapon_by_id("test_gun_copy") is not None

    ct = archive.read_text("Weapons/Handheld/test_gun_copy/test_gun_copy.tweak")
    doc = TweakDocument.parse(ct)
    names = [o.name for o in doc.objects]
    assert doc.primary_object().name == "test_gun_copy"
    assert "TestProjectile_copy" in names            # projectile renamed
    assert "S_test_gun_Fire_copy" in names           # sound renamed
    assert "projectileTemplate TestProjectile_copy" in ct
    assert "addTemplate S_test_gun_Fire_copy" in ct
    assert "addTemplate e_muzz_x" in ct              # external effect untouched
    assert "aiTemplate test_gun" in ct               # shared asset kept
    assert "setCollisionMesh test_gun" in ct         # shared asset kept


def test_clone_con_shares_geometry(archive):
    w = archive.weapon_by_id("test_gun")
    OP.clone_weapon(archive, w, "test_gun_copy")
    cc = archive.read_text("Weapons/Handheld/test_gun_copy/test_gun_copy.con")
    assert "GenericFireArm test_gun_copy" in cc
    assert "include test_gun_copy.tweak" in cc
    assert "GeometryTemplate.create" not in cc       # dropped -> share original
    assert "CollisionManager.createTemplate" not in cc
    assert "ObjectTemplate.geometry test_gun" in cc  # references original mesh


def test_clone_skips_binary_and_keeps_original(archive):
    w = archive.weapon_by_id("test_gun")
    orig = archive.read_text("Weapons/Handheld/test_gun/test_gun.tweak")
    OP.clone_weapon(archive, w, "test_gun_copy")
    # no mesh copied into the clone folder
    entries = archive.entries_under("Weapons/Handheld/test_gun_copy/")
    assert not any(e.lower().endswith(".bundledmesh") for e in entries)
    # original unchanged
    assert archive.read_text("Weapons/Handheld/test_gun/test_gun.tweak") == orig


def test_clone_load_order_after_source(archive):
    w = archive.weapon_by_id("test_gun")
    OP.clone_weapon(archive, w, "test_gun_copy")
    with zipfile.ZipFile(archive.zip_path) as zf:
        order = zf.namelist()
    i_src = max(i for i, n in enumerate(order) if n.startswith("Weapons/Handheld/test_gun/"))
    i_clone = min(i for i, n in enumerate(order) if n.startswith("Weapons/Handheld/test_gun_copy/"))
    assert i_clone == i_src + 1


def test_clone_does_not_touch_kits(archive):
    w = archive.weapon_by_id("test_gun")
    before = archive.read_text("Kits/US/US_Test.con")
    OP.clone_weapon(archive, w, "test_gun_copy")
    assert archive.read_text("Kits/US/US_Test.con") == before


def test_unique_clone_name(archive):
    assert OP.unique_clone_name(archive, "test_gun") == "test_gun_copy"


def test_clone_rejects_bad_names(archive):
    w = archive.weapon_by_id("test_gun")
    with pytest.raises(OP.OperationError):
        OP.clone_weapon(archive, w, "bad name!")
    with pytest.raises(OP.OperationError):
        OP.clone_weapon(archive, w, "test_gun")  # same name


# --------------------------------------------------------------------------
# rename
# --------------------------------------------------------------------------
def test_rename_updates_weapon_and_kits(archive):
    w = archive.weapon_by_id("test_gun")
    res = OP.rename_weapon(archive, w, "supergun")
    assert res.new_id == "supergun"
    assert res.kit_refs_updated == 1

    tw = archive.read_text("Weapons/Handheld/test_gun/test_gun.tweak")
    doc = TweakDocument.parse(tw)
    assert doc.primary_object().name == "supergun"
    assert "aiTemplate test_gun" in tw               # asset kept
    assert "setCollisionMesh test_gun" in tw
    # projectile/sound NOT renamed by a rename
    assert "projectileTemplate TestProjectile" in tw

    cc = archive.read_text("Weapons/Handheld/test_gun/test_gun.con")
    assert "GenericFireArm supergun" in cc
    assert "GeometryTemplate.create BundledMesh test_gun" in cc  # asset create kept
    assert "include test_gun.tweak" in cc            # file not renamed

    kit = archive.read_text("Kits/US/US_Test.con")
    assert kit.count("addTemplate supergun") == 2    # kit + unlock container
    assert "replaceItem supergun" in kit
    assert "test_gun" not in kit


def test_rename_rejects_existing(archive):
    w = archive.weapon_by_id("test_gun")
    with pytest.raises(OP.OperationError):
        OP.rename_weapon(archive, w, "zzz_other")    # existing weapon id


# --------------------------------------------------------------------------
# kit loadout model
# --------------------------------------------------------------------------
def test_kit_loadout_list(archive):
    doc, model = K.load_kit(archive.read_text("Kits/US/US_Test.con"))
    assert model is not None
    # only the Kit object's addTemplate lines (not the ItemContainer's)
    assert [i.name for i in model.items()] == ["test_gun", "kni_knife"]


def test_kit_add_remove_move_roundtrip(archive):
    text = archive.read_text("Kits/US/US_Test.con")
    doc, model = K.load_kit(text)
    model.add("new_rifle")
    assert [i.name for i in model.items()] == ["test_gun", "kni_knife", "new_rifle"]
    model.remove(next(i for i in model.items() if i.name == "kni_knife"))
    assert [i.name for i in model.items()] == ["test_gun", "new_rifle"]
    model.move(model.items()[0], +1)
    assert [i.name for i in model.items()] == ["new_rifle", "test_gun"]
    # untouched lines (ItemContainer block) preserved
    out = doc.to_text()
    assert "ObjectTemplate.create ItemContainer UnlockX" in out
    assert "ObjectTemplate.replaceItem test_gun" in out


def test_kit_non_kit_file_returns_none():
    doc, model = K.load_kit("ObjectTemplate.create GenericFireArm foo\r\n")
    assert model is None
