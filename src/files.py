"""Where the files are. All that the user or the app changes is in %APPDATA%\\Dota2Reminder, so the app works in any folder."""
import os
import shutil
import sys
from pathlib import Path

SRC = Path(__file__).parent  # pictures, heroes.txt and default.txt, inside the .exe too
PROJECT = Path(sys.executable).parent if getattr(sys, "frozen", False) else SRC.parent  # folder of the .exe, or one above src
ROOT = Path(os.environ.get("APPDATA", ".")) / "Dota2Reminder"


def prepare(folder=ROOT, project=PROJECT):
    """Make the folder at the first start. Older versions had these files in the project: copy them, never replace newer ones."""
    reminders = folder / "reminders"
    if not reminders.exists():
        reminders.mkdir(parents=True)
        for path in (project / "reminders").glob("*.txt"):
            shutil.copyfile(path, reminders / path.name)
        for name in ["TTS_options.txt", "last_hero.txt", "volume.txt"]:
            if (project / name).exists() and not (folder / name).exists():
                shutil.copyfile(project / name, folder / name)
    if not (reminders / "default.txt").exists():
        shutil.copyfile(SRC / "default.txt", reminders / "default.txt")
