"""Launcher used by the packaged (PyInstaller) build; during development use `python -m lost_expedition.gui`."""
import sys

from lost_expedition.gui.app import main

if __name__ == "__main__":
    sys.exit(main())
