"""命令行入口：``uv run bf2-weapon-editor`` 或 ``python -m bf2_weapon_editor``。"""

from __future__ import annotations

from .app import run


def main() -> int:
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
