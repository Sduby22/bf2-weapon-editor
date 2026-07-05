"""PyInstaller entry point for the material damage-table visualiser (CLI)."""

import sys

from bf2_weapon_editor.material_table import main

if __name__ == "__main__":
    sys.exit(main())
