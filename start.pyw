"""Double click to start the app. No console window."""
import runpy
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))
runpy.run_path(str(SRC / "gui.py"), run_name="__main__")
