@echo off
rem Makes Dota2Reminder.exe in this folder. Close the app first.
cd /d "%~dp0"
python --version || (echo Install Python from python.org first & pause & exit /b 1)
rem PyInstaller goes to build\venv, not to the normal Python
if not exist build\venv\Scripts\python.exe python -m venv build\venv
build\venv\Scripts\python -m pip install --quiet --disable-pip-version-check pyinstaller || (pause & exit /b 1)
build\venv\Scripts\python -m PyInstaller --noconfirm --log-level WARN --onefile --windowed --name Dota2Reminder --icon "%~dp0icon.ico" --add-data "%~dp0src\banner.png;." --add-data "%~dp0src\hands.png;." --add-data "%~dp0src\ring.png;." --distpath . --workpath build\work --specpath build src\gui.py || (echo Build failed. If the app is open, close it and try again. & pause & exit /b 1)
rem Explorer remembers old icons, this refreshes them
python -c "import ctypes, os; n = ctypes.windll.shell32.SHChangeNotify; n(0x2000, 0x1005, ctypes.c_wchar_p(os.path.abspath('Dota2Reminder.exe')), None); n(0x08000000, 0x1000, None, None)"
echo Done: Dota2Reminder.exe
pause
