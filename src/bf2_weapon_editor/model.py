"""把解析结果 + 字段含义组装成 UI 可直接使用的分组字段模型。

Bridges :mod:`tweak_parser` and :mod:`metadata`: walks the parsed objects,
turns every value-bearing statement into an :class:`EditableField` (carrying its
Chinese label, explanation and the exact source line), and groups them by
category in the order defined in :mod:`metadata`.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import metadata as M
from .tweak_parser import Line, TweakDocument, TweakObject

# Statement paths that are structural scaffolding rather than editable values.
_SKIP_PATHS = {"activeSafe", "create", "activeSafeReTemplate", "createComponent"}


@dataclass
class EditableField:
    line: Line                 # the exact source line (editing it marks dirty)
    meta: M.FieldMeta
    label: str                 # display label (may be prefixed by object context)
    path: str                  # original engine field path, e.g. 'fire.roundsPerMinute'
    full_command: str          # full original command, e.g. 'ObjectTemplate.fire.roundsPerMinute'
    object_name: str           # owning object, e.g. 'usrif_m16a2'
    object_role: str           # 'weapon' | 'projectile' | 'sound' | 'other'
    known: bool                # True if the field is in the curated dictionary

    @property
    def value(self) -> str:
        return self.line.args

    def set_value(self, new_value: str) -> None:
        self.line.set_args(new_value)

    @property
    def dirty(self) -> bool:
        return self.line.dirty


@dataclass
class Category:
    key: str
    title: str
    expanded: bool
    fields: list[EditableField]


def _short_object_name(obj: TweakObject, weapon_id: str) -> str:
    """A compact tag for a secondary object, e.g. sound 'S_m16_Fire1P' -> 'Fire1P'."""
    name = obj.name or obj.obj_type or "?"
    for prefix in (f"S_{weapon_id}_", f"{weapon_id}_", "S_"):
        if name.startswith(prefix):
            return name[len(prefix):]
    # Also strip a trailing/leading weapon id occurrence.
    if weapon_id and weapon_id in name and name != weapon_id:
        return name.replace(weapon_id, "").strip("_") or name
    return name


class WeaponModel:
    """All editable fields of one weapon ``.tweak`` file, grouped by category."""

    def __init__(self, doc: TweakDocument, weapon_id: str):
        self.doc = doc
        self.weapon_id = weapon_id
        self.fields: list[EditableField] = []
        self._build()

    def _build(self) -> None:
        primary = self.doc.primary_object()
        primary_index = primary.index if primary else -1
        # The single projectile object (if any) is also a "main" object.
        projectile_indices = {o.index for o in self.doc.objects if o.role == "projectile"}

        for obj in self.doc.objects:
            is_main = obj.index == primary_index or obj.index in projectile_indices
            for li in obj.line_indices:
                line = self.doc.lines[li]
                if line.kind != "statement":
                    continue
                if line.namespace not in ("ObjectTemplate", "GeometryTemplate"):
                    continue
                if line.path in _SKIP_PATHS:
                    continue
                if not line.args.strip():
                    continue

                meta = M.get_meta(line.path)
                known = M.is_known(line.path)
                category = "structure" if line.namespace == "GeometryTemplate" else meta.category

                # Disambiguate secondary objects (sounds etc.) by prefixing.
                if is_main:
                    label = meta.label
                else:
                    tag = _short_object_name(obj, self.weapon_id)
                    label = f"{tag} · {meta.label}"

                self.fields.append(EditableField(
                    line=line,
                    meta=M.FieldMeta(meta.label, meta.desc, meta.input_type, meta.unit, category),
                    label=label,
                    path=line.path,
                    full_command=line.command,
                    object_name=obj.name or obj.obj_type,
                    object_role=obj.role,
                    known=known,
                ))

    # -- grouping ----------------------------------------------------------
    def categories(self) -> list[Category]:
        """Return non-empty categories in the canonical order."""
        buckets: dict[str, list[EditableField]] = {}
        for f in self.fields:
            buckets.setdefault(f.meta.category, []).append(f)

        result: list[Category] = []
        for cat in M.CATEGORIES:
            fields = buckets.get(cat.key)
            if not fields:
                continue
            result.append(Category(cat.key, cat.title, cat.expanded, fields))
        # Any category not in the canonical list (shouldn't happen) -> 'other'.
        known_keys = {c.key for c in M.CATEGORIES}
        leftovers = [f for k, fs in buckets.items() if k not in known_keys for f in fs]
        if leftovers:
            result.append(Category("other", M.CATEGORY_TITLES["other"], False, leftovers))
        return result

    @property
    def dirty(self) -> bool:
        return self.doc.dirty

    def dirty_count(self) -> int:
        return sum(1 for f in self.fields if f.dirty)
