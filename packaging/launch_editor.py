"""PyInstaller entry point for the weapon-editor GUI.

A standalone script (not a relative-import module) so PyInstaller can freeze it.
"""

import sys

from bf2_weapon_editor.app import run

if __name__ == "__main__":
    sys.exit(run())
