"""兵种装备（Kit）装载列表模型。

A kit ``.con`` defines ``ObjectTemplate.create Kit <name>`` followed by a block
of ``ObjectTemplate.addTemplate <weapon/item>`` lines — that block is the kit's
loadout.  This module exposes it as an editable, ordered list backed by the
parsed document, so add/remove/reorder map onto real line insert/remove/move
(untouched lines stay byte-identical).
"""

from __future__ import annotations

from dataclasses import dataclass

from .tweak_parser import Line, TweakDocument, TweakObject


@dataclass
class LoadoutItem:
    line: Line

    @property
    def name(self) -> str:
        return self.line.args.strip()


def find_kit_object(doc: TweakDocument) -> TweakObject | None:
    """Return the first ``Kit`` object in the document, if any."""
    for obj in doc.objects:
        if obj.obj_type.lower() == "kit":
            return obj
    return None


class KitLoadoutModel:
    """Editable loadout (addTemplate list) of one Kit object."""

    def __init__(self, doc: TweakDocument, kit: TweakObject):
        self.doc = doc
        self.kit = kit

    @property
    def kit_name(self) -> str:
        return self.kit.name

    def _addtemplate_lines(self) -> list[Line]:
        return [self.doc.lines[i] for i in self.kit.line_indices
                if self.doc.lines[i].kind == "statement"
                and self.doc.lines[i].namespace == "ObjectTemplate"
                and self.doc.lines[i].path == "addTemplate"]

    def items(self) -> list[LoadoutItem]:
        return [LoadoutItem(ln) for ln in self._addtemplate_lines()]

    # -- edits -------------------------------------------------------------
    def add(self, name: str) -> LoadoutItem:
        name = name.strip()
        if not name:
            raise ValueError("装备名称不能为空。")
        existing = self._addtemplate_lines()
        if existing:
            anchor = max(ln.index for ln in existing)
        else:
            # no items yet: insert right after the kit opener line
            anchor = self.kit.line_indices[0]
        new_line = self.doc.make_statement("ObjectTemplate.addTemplate", name)
        self.doc.insert_line(anchor + 1, new_line, object_index=self.kit.index)
        return LoadoutItem(new_line)

    def remove(self, item: LoadoutItem) -> None:
        self.doc.remove_line(item.line)

    def move(self, item: LoadoutItem, direction: int) -> bool:
        """Move item up (direction<0) or down (direction>0) within the loadout."""
        items = self.items()
        names = [id(i.line) for i in items]
        try:
            idx = names.index(id(item.line))
        except ValueError:
            return False
        target = idx + (1 if direction > 0 else -1)
        if not (0 <= target < len(items)):
            return False
        self.doc.move_line(item.line, items[target].line.index)
        return True


def load_kit(text: str) -> tuple[TweakDocument, KitLoadoutModel | None]:
    doc = TweakDocument.parse(text)
    kit = find_kit_object(doc)
    return doc, (KitLoadoutModel(doc, kit) if kit else None)
