"""战地2 ``.tweak`` / ``.con`` 文件解析器（保真往返）。

BF2 uses the Refractor 2 engine's line-based object-definition language.  Each
meaningful line looks like::

    ObjectTemplate.fire.roundsPerMinute 900
    ObjectTemplate.createComponent WeaponHud
    rem ---BeginComp:WeaponHud ---

A single file can define several objects.  A new object context begins on::

    ObjectTemplate.activeSafe <Type> <Name>
    ObjectTemplate.create     <Type> <Name>

The parser's #1 requirement is **round-trip fidelity**: parsing a file and
serialising it back with *no* edits must reproduce the original file
byte-for-byte (including comments, blank lines, indentation and CRLF/LF line
endings).  When a value *is* edited only that single line is regenerated; every
other line is emitted exactly as it was read.  This matters because these are
real game files the user will load back into Battlefield 2.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Commands (the token after ``ObjectTemplate.``) that open a new object context.
_OBJECT_OPENERS = {"activeSafe", "create", "activeSafeReTemplate"}

_COMMAND_RE = re.compile(r"(\S+)(\s*)(.*)$", re.DOTALL)


def split_physical_lines(text: str) -> list[tuple[str, str]]:
    """Split *text* into ``(content, eol)`` pairs, preserving exact terminators.

    Only ``\\n`` is treated as a line boundary; a preceding ``\\r`` is folded
    into the eol so CRLF files round-trip.  A final line without a trailing
    newline yields an empty eol.  ``''.join(c + e for c, e in result) == text``
    always holds.
    """
    lines: list[tuple[str, str]] = []
    n = len(text)
    start = 0
    i = 0
    while i < n:
        if text[i] == "\n":
            content = text[start:i]
            eol = "\n"
            if content.endswith("\r"):
                content = content[:-1]
                eol = "\r\n"
            lines.append((content, eol))
            i += 1
            start = i
        else:
            i += 1
    if start < n:
        lines.append((text[start:], ""))
    return lines


@dataclass
class Line:
    """A single physical line of the file, parsed but reversible."""

    index: int
    content: str          # original content without the EOL terminator
    eol: str              # '', '\n' or '\r\n' (preserved verbatim)
    kind: str             # 'statement' | 'comment' | 'blank'

    # Populated for kind == 'statement':
    lead: str = ""        # leading whitespace (indentation)
    command: str = ""     # e.g. 'ObjectTemplate.fire.roundsPerMinute'
    sep: str = " "        # whitespace between command and args
    namespace: str = ""   # e.g. 'ObjectTemplate', 'GeometryTemplate'
    path: str = ""        # command minus namespace, e.g. 'fire.roundsPerMinute'
    args: str = ""        # argument text (this is the editable part)

    object_index: int = -1  # which TweakObject this line belongs to (-1 = preamble)
    _dirty: bool = False

    # -- editing -----------------------------------------------------------
    def set_args(self, new_args: str) -> None:
        """Replace this statement's argument text (marks the line dirty)."""
        if self.kind != "statement":
            raise ValueError("only statement lines have editable args")
        if new_args != self.args:
            self.args = new_args
            self._dirty = True

    @property
    def dirty(self) -> bool:
        return self._dirty

    def render(self) -> str:
        """Reproduce the line content (without EOL)."""
        if self.kind == "statement":
            return f"{self.lead}{self.command}{self.sep}{self.args}"
        return self.content


@dataclass
class TweakObject:
    """One object defined in the file (weapon, projectile, sound, ...)."""

    index: int
    obj_type: str            # e.g. 'GenericFireArm', 'GenericProjectile', 'Sound'
    name: str                # e.g. 'usrif_m16a2'
    opener: str              # 'activeSafe' or 'create'
    line_indices: list[int] = field(default_factory=list)

    @property
    def role(self) -> str:
        """Coarse classification used to order/group objects in the UI."""
        t = self.obj_type.lower()
        if "firearm" in t or "genericfirearm" in t:
            return "weapon"
        if "projectile" in t:
            return "projectile"
        if t == "sound":
            return "sound"
        return "other"


class TweakDocument:
    """Parsed representation of one ``.tweak``/``.con`` file."""

    def __init__(self, lines: list[Line], objects: list[TweakObject]):
        self.lines = lines
        self.objects = objects
        self._dirty_struct = False  # set when lines are inserted/removed

    # -- construction ------------------------------------------------------
    @classmethod
    def parse(cls, text: str) -> "TweakDocument":
        lines: list[Line] = []
        objects: list[TweakObject] = []
        current_obj = -1

        for idx, (content, eol) in enumerate(split_physical_lines(text)):
            stripped = content.strip()
            if not stripped:
                lines.append(Line(idx, content, eol, "blank", object_index=current_obj))
                continue

            lead = content[: len(content) - len(content.lstrip())]
            rest = content[len(lead):]
            m = _COMMAND_RE.match(rest)
            command, sep, args = m.group(1), m.group(2), m.group(3)

            # 'rem' is the comment command in the Refractor language.
            if command.lower() == "rem":
                lines.append(Line(idx, content, eol, "comment", object_index=current_obj))
                continue

            namespace, _, path = command.partition(".")
            line = Line(
                idx, content, eol, "statement",
                lead=lead, command=command, sep=sep or " ", args=args,
                namespace=namespace, path=path, object_index=current_obj,
            )

            # Object-context switch?
            if namespace == "ObjectTemplate" and path in _OBJECT_OPENERS:
                parts = args.split()
                obj_type = parts[0] if parts else ""
                obj_name = parts[1] if len(parts) > 1 else ""
                obj = TweakObject(
                    index=len(objects), obj_type=obj_type, name=obj_name,
                    opener=path,
                )
                objects.append(obj)
                current_obj = obj.index
                line.object_index = current_obj

            lines.append(line)
            if current_obj >= 0:
                objects[current_obj].line_indices.append(idx)

        return cls(lines, objects)

    # -- serialisation -----------------------------------------------------
    def to_text(self) -> str:
        return "".join(ln.render() + ln.eol for ln in self.lines)

    @property
    def dirty(self) -> bool:
        return self._dirty_struct or any(ln.dirty for ln in self.lines)

    def mark_clean(self) -> None:
        """Clear all dirty flags (call after a successful save)."""
        self._dirty_struct = False
        for ln in self.lines:
            ln._dirty = False

    # -- structural editing (line insert / delete / move) ------------------
    def dominant_eol(self) -> str:
        counts: dict[str, int] = {}
        for ln in self.lines:
            if ln.eol:
                counts[ln.eol] = counts.get(ln.eol, 0) + 1
        if not counts:
            return "\r\n"  # BF2 files are Windows-authored
        return max(counts, key=counts.get)

    def make_statement(self, command: str, args: str, eol: str | None = None) -> Line:
        """Build a new statement line (not yet inserted)."""
        namespace, _, path = command.partition(".")
        ln = Line(
            index=-1, content="", eol=eol if eol is not None else self.dominant_eol(),
            kind="statement", lead="", command=command, sep=" ", args=args,
            namespace=namespace, path=path, object_index=-1,
        )
        ln._dirty = True
        return ln

    def _reindex(self) -> None:
        for i, ln in enumerate(self.lines):
            ln.index = i
        for obj in self.objects:
            obj.line_indices = []
        for ln in self.lines:
            if 0 <= ln.object_index < len(self.objects):
                self.objects[ln.object_index].line_indices.append(ln.index)

    def insert_line(self, position: int, line: Line, object_index: int | None = None) -> None:
        if object_index is not None:
            line.object_index = object_index
        self.lines.insert(position, line)
        self._dirty_struct = True
        self._reindex()

    def remove_line(self, line: Line) -> None:
        self.lines.remove(line)
        self._dirty_struct = True
        self._reindex()

    def move_line(self, line: Line, new_position: int) -> None:
        self.lines.remove(line)
        self.lines.insert(new_position, line)
        self._dirty_struct = True
        self._reindex()

    # -- queries -----------------------------------------------------------
    def object_lines(self, object_index: int) -> list[Line]:
        return [self.lines[i] for i in self.objects[object_index].line_indices]

    def find(self, object_index: int, path: str) -> list[Line]:
        """All statement lines with *path* inside object *object_index*."""
        return [
            ln for ln in self.object_lines(object_index)
            if ln.kind == "statement" and ln.namespace == "ObjectTemplate" and ln.path == path
        ]

    def primary_object(self) -> TweakObject | None:
        """The main weapon object, else the first object."""
        for obj in self.objects:
            if obj.role == "weapon":
                return obj
        return self.objects[0] if self.objects else None

    def objects_of_type(self, obj_type: str) -> list[TweakObject]:
        return [o for o in self.objects if o.obj_type.lower() == obj_type.lower()]

    def all_object_names(self) -> list[str]:
        return [o.name for o in self.objects if o.name]
