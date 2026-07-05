"""读取 / 写回 BF2 mod 压缩包 (.zip) 中的武器数据。

Weapon definitions live inside the mod archives (e.g.
``mods/bf2/Objects_server.zip``) under ``Weapons/Handheld/<id>/<id>.tweak``.

Writing is the delicate part: a zip cannot be edited in place, so we repack the
whole archive into a temporary file — copying every untouched entry verbatim
(preserving its name, timestamp and compression type) and substituting only the
edited ``.tweak`` bytes — then atomically replace the original.  A one-time
pristine ``.bak`` backup is created on first save so the user can always revert.
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import datetime

# Text encoding used for BF2 script files.  latin-1 maps bytes 0..255 to the
# same code points, so decode/encode round-trips arbitrary bytes losslessly.
TWEAK_ENCODING = "latin-1"

_WEAPON_RE = re.compile(r"(?i)(?:^|/)weapons/([^/]+)/([^/]+)/([^/]+)\.tweak$")
_KIT_RE = re.compile(r"(?i)(?:^|/)kits/([^/]+)/([^/]+)\.con$")


@dataclass(frozen=True)
class WeaponEntry:
    """One weapon ``.tweak`` inside an archive."""

    entry_name: str      # exact path inside the zip (do not alter)
    weapon_id: str       # folder/base id, e.g. 'usrif_m16a2'
    category: str        # e.g. 'Handheld'

    @property
    def display(self) -> str:
        return self.weapon_id


@dataclass(frozen=True)
class KitFileEntry:
    """One kit ``.con`` inside an archive (a candidate kit loadout file)."""

    entry_name: str      # exact path inside the zip
    faction: str         # e.g. 'US', 'EU', 'Mec', 'ch'
    base: str            # filename stem, e.g. 'US_Medic'

    @property
    def display(self) -> str:
        return self.base


def decode_tweak(data: bytes) -> str:
    return data.decode(TWEAK_ENCODING)


def encode_tweak(text: str) -> bytes:
    try:
        return text.encode(TWEAK_ENCODING)
    except UnicodeEncodeError as exc:  # pragma: no cover - guarded in UI
        bad = text[exc.start:exc.start + 1]
        raise ValueError(
            f"字段值包含 BF2 无法保存的字符（第 {exc.start} 位: {bad!r}）。"
            "武器数值请使用 ASCII 字符。"
        ) from exc


class WeaponArchive:
    """A single mod archive that contains weapon ``.tweak`` files."""

    def __init__(self, zip_path: str):
        self.zip_path = os.path.abspath(zip_path)
        if not os.path.isfile(self.zip_path):
            raise FileNotFoundError(self.zip_path)
        self._weapons: list[WeaponEntry] = []
        self._kits: list[KitFileEntry] = []
        self._scan()

    # -- scanning ----------------------------------------------------------
    def _scan(self) -> None:
        weapons: list[WeaponEntry] = []
        kits: list[KitFileEntry] = []
        with zipfile.ZipFile(self.zip_path, "r") as zf:
            for name in zf.namelist():
                if name.endswith("/"):
                    continue
                mw = _WEAPON_RE.search(name)
                if mw:
                    category, _folder, base = mw.group(1), mw.group(2), mw.group(3)
                    weapons.append(WeaponEntry(entry_name=name, weapon_id=base, category=category))
                    continue
                mk = _KIT_RE.search(name)
                if mk:
                    faction, base = mk.group(1), mk.group(2)
                    kits.append(KitFileEntry(entry_name=name, faction=faction, base=base))
        weapons.sort(key=lambda w: (w.category.lower(), w.weapon_id.lower()))
        kits.sort(key=lambda k: (k.faction.lower(), k.base.lower()))
        self._weapons = weapons
        self._kits = kits

    @property
    def weapons(self) -> list[WeaponEntry]:
        return self._weapons

    @property
    def kits(self) -> list[KitFileEntry]:
        return self._kits

    def has_weapons(self) -> bool:
        return bool(self._weapons)

    def weapon_by_id(self, weapon_id: str) -> WeaponEntry | None:
        for w in self._weapons:
            if w.weapon_id.lower() == weapon_id.lower():
                return w
        return None

    def weapon_ids(self) -> list[str]:
        return [w.weapon_id for w in self._weapons]

    # -- reading -----------------------------------------------------------
    def read_text(self, entry_name: str) -> str:
        with zipfile.ZipFile(self.zip_path, "r") as zf:
            return decode_tweak(zf.read(entry_name))

    def list_entries(self) -> list[str]:
        with zipfile.ZipFile(self.zip_path, "r") as zf:
            return [n for n in zf.namelist() if not n.endswith("/")]

    def entries_under(self, prefix: str) -> list[str]:
        """All (case-insensitive) entries whose path starts with *prefix*."""
        low = prefix.lower()
        return [n for n in self.list_entries() if n.lower().startswith(low)]

    # -- writing -----------------------------------------------------------
    def backup_path(self) -> str:
        return self.zip_path + ".bak"

    def ensure_backup(self) -> str | None:
        """Create a one-time pristine ``.bak`` copy; returns its path if made."""
        bak = self.backup_path()
        if not os.path.exists(bak):
            shutil.copy2(self.zip_path, bak)
            return bak
        return None

    def timestamped_backup(self) -> str:
        """Always make a fresh timestamped backup of the current archive."""
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        bak = f"{self.zip_path}.{stamp}.bak"
        shutil.copy2(self.zip_path, bak)
        return bak

    def write_texts(
        self,
        replacements: dict[str, str] | None = None,
        additions: dict[str, str] | None = None,
        insert_after_prefix: str | None = None,
        make_backup: bool = True,
    ) -> None:
        """Write edits back into the archive (atomic repack).

        *replacements* maps existing ``entry_name`` -> new text (each must exist).
        *additions* maps NEW ``entry_name`` -> text (none may already exist).
        When *insert_after_prefix* is given, new entries are placed right after
        the last existing entry whose name starts with that prefix (used to keep
        a cloned weapon's load order right after its source).  Every untouched
        entry is copied byte-for-byte; a pristine ``.bak`` is made the first time.
        """
        replacements = replacements or {}
        additions = additions or {}
        if not replacements and not additions:
            return
        if make_backup:
            self.ensure_backup()

        byte_replacements = {n: encode_tweak(t) for n, t in replacements.items()}
        byte_additions = {n: encode_tweak(t) for n, t in additions.items()}
        pending_repl = set(byte_replacements)

        existing = set()
        with zipfile.ZipFile(self.zip_path, "r") as zin:
            existing = {i.filename for i in zin.infolist()}
        clash = existing & set(byte_additions)
        if clash:
            raise KeyError(f"要新增的条目已存在: {', '.join(sorted(clash))}")

        def emit_additions(zout):
            for name, data in byte_additions.items():
                info = zipfile.ZipInfo(filename=name, date_time=(2020, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                zout.writestr(info, data)

        # Index of the last existing entry matching the load-order prefix.
        last_prefix_idx = -1
        if insert_after_prefix:
            with zipfile.ZipFile(self.zip_path, "r") as zin:
                for i, item in enumerate(zin.infolist()):
                    if item.filename.startswith(insert_after_prefix):
                        last_prefix_idx = i

        out_dir = os.path.dirname(self.zip_path)
        fd, tmp_path = tempfile.mkstemp(dir=out_dir, suffix=".tmp")
        os.close(fd)
        emitted_additions = False
        try:
            with zipfile.ZipFile(self.zip_path, "r") as zin, \
                 zipfile.ZipFile(tmp_path, "w") as zout:
                for i, item in enumerate(zin.infolist()):
                    if item.filename in byte_replacements:
                        data = byte_replacements[item.filename]
                        pending_repl.discard(item.filename)
                    else:
                        data = zin.read(item.filename)
                    info = zipfile.ZipInfo(filename=item.filename, date_time=item.date_time)
                    info.compress_type = item.compress_type
                    info.external_attr = item.external_attr
                    info.internal_attr = item.internal_attr
                    info.create_system = item.create_system
                    info.comment = item.comment
                    zout.writestr(info, data)
                    if i == last_prefix_idx and byte_additions:
                        emit_additions(zout)
                        emitted_additions = True
                if byte_additions and not emitted_additions:
                    emit_additions(zout)  # prefix absent -> append at end
            if pending_repl:
                raise KeyError(f"归档中找不到条目: {', '.join(sorted(pending_repl))}")
            os.replace(tmp_path, self.zip_path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

        self._scan()


# ---- convenience: locating archives in a BF2 install -----------------------
# Big subtrees that never contain the weapon object archives; pruned from the
# startup scan so discovery stays fast on a full BF2 install.
_PRUNE_DIRS = {"levels", "movies", "music", "menu", "fonts", "shaders", "sound"}


def find_weapon_archives(root: str) -> list[str]:
    """Return every ``.zip`` under *root* that contains weapon ``.tweak`` files.

    Handy for a BF2 install root or a ``mods`` directory: we surface exactly the
    archives worth opening (typically ``Objects_server.zip`` per mod).
    """
    found: list[str] = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d.lower() not in _PRUNE_DIRS]
        for fn in files:
            if not fn.lower().endswith(".zip"):
                continue
            path = os.path.join(dirpath, fn)
            try:
                with zipfile.ZipFile(path, "r") as zf:
                    if any(_WEAPON_RE.search(n) for n in zf.namelist()):
                        found.append(path)
            except (zipfile.BadZipFile, OSError):
                continue
    found.sort()
    return found


def guess_bf2_mods_root(game_dir: str) -> str | None:
    """Return ``<game_dir>/mods`` if it exists."""
    mods = os.path.join(game_dir, "mods")
    return mods if os.path.isdir(mods) else None
