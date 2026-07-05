"""压缩包读写 / 备份 / 原子替换测试（使用合成小 zip，不触碰游戏文件）。"""

from __future__ import annotations

import os
import zipfile

import pytest

from bf2_weapon_editor.archive import WeaponArchive, decode_tweak

TWEAK_BODY = (
    "ObjectTemplate.activeSafe GenericFireArm test_gun\r\n"
    "ObjectTemplate.fire.roundsPerMinute 900\r\n"
)
OTHER_BODY = b"some other unrelated entry\x00\x01\x02"


def _make_archive(path: str) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Weapons/Handheld/test_gun/test_gun.tweak", TWEAK_BODY)
        zf.writestr("Weapons/Handheld/test_gun/test_gun.con", "rem con\r\n")
        zf.writestr("SomeOther/data.bin", OTHER_BODY)


@pytest.fixture()
def archive(tmp_path):
    zp = os.path.join(tmp_path, "Objects_server.zip")
    _make_archive(zp)
    return WeaponArchive(zp)


def test_scan_finds_weapon(archive):
    assert archive.has_weapons()
    ids = [w.weapon_id for w in archive.weapons]
    assert ids == ["test_gun"]
    assert archive.weapons[0].category.lower() == "handheld"
    assert archive.weapons[0].entry_name == "Weapons/Handheld/test_gun/test_gun.tweak"


def test_read_text(archive):
    text = archive.read_text(archive.weapons[0].entry_name)
    assert "roundsPerMinute 900" in text
    assert text == TWEAK_BODY  # exact bytes preserved through decode


def test_write_creates_backup_and_edits(archive):
    entry = archive.weapons[0].entry_name
    new_text = TWEAK_BODY.replace("900", "600")
    archive.write_texts({entry: new_text})

    # backup created
    assert os.path.exists(archive.backup_path())
    # edit landed
    assert "roundsPerMinute 600" in archive.read_text(entry)


def test_write_preserves_other_entries_byte_identical(archive):
    entry = archive.weapons[0].entry_name
    archive.write_texts({entry: TWEAK_BODY.replace("900", "600")})
    with zipfile.ZipFile(archive.zip_path) as zf:
        assert zf.read("SomeOther/data.bin") == OTHER_BODY
        assert decode_tweak(zf.read("Weapons/Handheld/test_gun/test_gun.con")) == "rem con\r\n"


def test_backup_is_pristine_original(archive):
    entry = archive.weapons[0].entry_name
    archive.write_texts({entry: TWEAK_BODY.replace("900", "600")})
    # second write must NOT overwrite the pristine backup
    archive.write_texts({entry: TWEAK_BODY.replace("900", "123")})
    with zipfile.ZipFile(archive.backup_path()) as zf:
        assert "roundsPerMinute 900" in decode_tweak(
            zf.read("Weapons/Handheld/test_gun/test_gun.tweak"))


def test_write_preserves_entry_order_and_names(archive):
    entry = archive.weapons[0].entry_name
    with zipfile.ZipFile(archive.zip_path) as zf:
        before = zf.namelist()
    archive.write_texts({entry: TWEAK_BODY.replace("900", "600")})
    with zipfile.ZipFile(archive.zip_path) as zf:
        after = zf.namelist()
    assert before == after


def test_write_unknown_entry_raises(archive):
    with pytest.raises(KeyError):
        archive.write_texts({"Weapons/Handheld/nope/nope.tweak": "x"})


def test_empty_replacements_is_noop(archive):
    # no backup, no change
    archive.write_texts({})
    assert not os.path.exists(archive.backup_path())
