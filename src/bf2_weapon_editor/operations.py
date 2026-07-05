"""武器克隆 / 重命名 —— 对象模板级别的安全数据变换。

These operations rewrite the *object-template names* a weapon defines while
leaving shared visual/audio assets (mesh, collision, animations, AI, sounds
files) referenced by their original names.  That lets a clone coexist with the
original and reuse its model, and lets a rename change only the identity that
kits reference.

Important honesty note: these are **data** transformations.  Whether the game
loads a brand-new cloned weapon also depends on client/server archive parity and
BF2's load order — see the notes surfaced in the GUI.  The transforms guarantee
valid, self-consistent files; in-game behaviour must be tested by the user.
"""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass

from .tweak_parser import TweakDocument

# ObjectTemplate statement paths whose argument is (an) object-template name(s)
# and therefore should be renamed when it matches an internally-defined object.
# Asset references (geometry, collisionMesh, aiTemplate, animationSystem*,
# soundFilename, setCollisionMesh, ...) are deliberately absent so they stay
# pointed at the shared originals.
_TEMPLATE_REF_PATHS = {
    "projectileTemplate",
    "addTemplate",
    "replaceItem",
    "detonatorObject",
    "tracerTemplate",
    "endEffectTemplate",
    "effectTemplate",
    "fire.detonatorObject",
}
_OPENERS = {"activeSafe", "create", "activeSafeReTemplate"}

_ID_RE = re.compile(r"^[A-Za-z0-9_]+$")


class OperationError(Exception):
    pass


def validate_new_id(new_id: str) -> None:
    if not new_id or not _ID_RE.match(new_id):
        raise OperationError("名称只能包含字母、数字和下划线，且不能为空。")


@dataclass
class CloneResult:
    new_id: str
    new_entries: list[str]


# --------------------------------------------------------------------------
# shared rename engine
# --------------------------------------------------------------------------
def _build_name_map(doc: TweakDocument, old_id: str, new_name: str, suffix: str) -> dict[str, str]:
    """Map every object template defined in *doc* to its renamed form."""
    m: dict[str, str] = {}
    for name in doc.all_object_names():
        if name.lower() == old_id.lower():
            m[name] = new_name
        else:
            m[name] = name + suffix
    return m


def _apply_object_renames(doc: TweakDocument, name_map: dict[str, str]) -> int:
    """Rename object-template names in openers and template-reference statements.

    Matching is case-insensitive because BF2 references a weapon's lowercase
    object name while file stems are often upper-cased.  Returns the number of
    statements changed.
    """
    lower_map = {k.lower(): v for k, v in name_map.items()}
    changed = 0
    for ln in doc.lines:
        if ln.kind != "statement" or ln.namespace != "ObjectTemplate":
            continue
        if ln.path in _OPENERS:
            toks = ln.args.split()
            if len(toks) >= 2 and toks[1].lower() in lower_map:
                toks[1] = lower_map[toks[1].lower()]
                ln.set_args(" ".join(toks))
                changed += 1
        elif ln.path in _TEMPLATE_REF_PATHS:
            val = ln.args.strip()
            if val.lower() in lower_map:
                ln.set_args(lower_map[val.lower()])
                changed += 1
    return changed


def _suffix_for(old_id: str, new_name: str) -> str:
    """Suffix appended to secondary objects (projectile, sounds) of a clone."""
    if new_name.lower().startswith(old_id.lower()) and len(new_name) > len(old_id):
        return new_name[len(old_id):]
    return "_" + new_name


def weapon_object_name(archive, weapon_entry) -> str:
    """The weapon's real object-template name (what kits reference).

    Derived by parsing the weapon's ``.tweak`` primary object — this can differ
    in case from the file-stem ``weapon_id`` (e.g. object ``usrif_m16a2`` vs file
    ``USRIF_M16A2.tweak``).  Falls back to the file stem if parsing finds nothing.
    """
    try:
        doc = TweakDocument.parse(archive.read_text(weapon_entry.entry_name))
        primary = doc.primary_object()
        if primary and primary.name:
            return primary.name
    except Exception:  # noqa: BLE001
        pass
    return weapon_entry.weapon_id


# --------------------------------------------------------------------------
# clone
# --------------------------------------------------------------------------
def _transform_clone_tweak(text: str, old_id: str, new_name: str, suffix: str) -> str:
    doc = TweakDocument.parse(text)
    name_map = _build_name_map(doc, old_id, new_name, suffix)
    _apply_object_renames(doc, name_map)
    return doc.to_text()


def _transform_clone_con(text: str, old_id: str, new_name: str, suffix: str) -> str:
    doc = TweakDocument.parse(text)
    name_map = _build_name_map(doc, old_id, new_name, suffix)
    # Drop asset-creation lines so the clone shares the original's mesh/collision
    # (created by the original's .con, which loads first).
    for ln in [l for l in doc.lines
               if l.kind == "statement" and l.namespace in ("GeometryTemplate", "CollisionManager")]:
        doc.remove_line(ln)
    _apply_object_renames(doc, name_map)
    # Point the include at the clone's own tweak file.
    for ln in doc.lines:
        if ln.kind == "statement" and ln.command.lower() == "include":
            newfn = re.sub(re.escape(old_id) + r"(\.tweak)$", new_name + r"\1",
                           ln.args, flags=re.IGNORECASE)
            if newfn == ln.args:
                newfn = new_name + ".tweak"
            ln.set_args(newfn)
    return doc.to_text()


def clone_weapon(archive, weapon_entry, new_name: str) -> CloneResult:
    """Clone *weapon_entry* into a new coexisting weapon named *new_name*.

    Creates ``Weapons/<cat>/<new_name>/<new_name>.{con,tweak}`` in *archive*,
    renaming the weapon/projectile/sound object templates so the clone is fully
    independent while reusing the original's model/animation/AI assets.
    """
    validate_new_id(new_name)
    old_id = weapon_object_name(archive, weapon_entry)           # real object name
    if new_name.lower() == old_id.lower():
        raise OperationError("克隆名称不能与原武器相同。")

    folder = posixpath.dirname(weapon_entry.entry_name)          # Weapons/Handheld/usrif_m16a2
    parent = posixpath.dirname(folder)                           # Weapons/Handheld
    new_folder = f"{parent}/{new_name}"

    existing_lower = {e.lower() for e in archive.list_entries()}
    if any(e.startswith(new_folder.lower() + "/") for e in existing_lower):
        raise OperationError(f"目标文件夹已存在: {new_folder}")

    suffix = _suffix_for(old_id, new_name)
    additions: dict[str, str] = {}
    for entry in archive.entries_under(folder + "/"):
        base = posixpath.basename(entry)
        ext = base.rsplit(".", 1)[-1].lower() if "." in base else ""
        if ext not in ("con", "tweak"):
            continue  # binary/asset files are shared by reference, not copied
        text = archive.read_text(entry)
        new_entry = f"{new_folder}/{new_name}.{ext}"
        if ext == "tweak":
            additions[new_entry] = _transform_clone_tweak(text, old_id, new_name, suffix)
        else:
            additions[new_entry] = _transform_clone_con(text, old_id, new_name, suffix)

    if not additions:
        raise OperationError(f"源武器文件夹中未找到 .con/.tweak: {folder}")

    archive.write_texts(additions=additions, insert_after_prefix=folder + "/")
    return CloneResult(new_id=new_name, new_entries=list(additions))


def unique_clone_name(archive, old_id: str) -> str:
    """Pick an unused ``<old_id>_copy[/2/3...]`` name."""
    existing = {w.weapon_id.lower() for w in archive.weapons}
    candidate = f"{old_id}_copy"
    if candidate.lower() not in existing:
        return candidate
    n = 2
    while f"{old_id}_copy{n}".lower() in existing:
        n += 1
    return f"{old_id}_copy{n}"


# --------------------------------------------------------------------------
# rename
# --------------------------------------------------------------------------
def _transform_rename(text: str, old_id: str, new_name: str) -> str:
    """Rename only the main weapon object template; keep every asset reference."""
    doc = TweakDocument.parse(text)
    _apply_object_renames(doc, {old_id: new_name})
    return doc.to_text()


@dataclass
class RenameResult:
    new_id: str
    changed_entries: list[str]
    kit_refs_updated: int


def rename_weapon(archive, weapon_entry, new_name: str, update_kits: bool = True) -> RenameResult:
    """Rename a weapon's object-template identity (used by kits) to *new_name*.

    Updates the weapon's ``.con``/``.tweak`` and, optionally, every kit that
    references the weapon by its old name.  Shared assets and the folder/file
    names are left unchanged.
    """
    validate_new_id(new_name)
    old_id = weapon_object_name(archive, weapon_entry)          # real object name
    if new_name.lower() == old_id.lower():
        raise OperationError("新名称与当前名称相同。")
    if archive.weapon_by_id(new_name) is not None:
        raise OperationError(f"已存在同名武器: {new_name}")

    folder = posixpath.dirname(weapon_entry.entry_name)
    replacements: dict[str, str] = {}
    for entry in archive.entries_under(folder + "/"):
        ext = entry.rsplit(".", 1)[-1].lower() if "." in entry else ""
        if ext in ("con", "tweak"):
            replacements[entry] = _transform_rename(archive.read_text(entry), old_id, new_name)

    kit_refs = 0
    if update_kits:
        for kit in archive.kits:
            text = archive.read_text(kit.entry_name)
            new_text = _transform_rename(text, old_id, new_name)
            if new_text != text:
                replacements[kit.entry_name] = new_text
                kit_refs += 1

    archive.write_texts(replacements=replacements)
    return RenameResult(new_id=new_name, changed_entries=list(replacements), kit_refs_updated=kit_refs)
