# How PyInstaller makes Dota2Reminder.exe. build.bat uses it.
# The .exe unpacks itself at every start: fewer files = faster start. So leave out what the app never uses.
a = Analysis(["gui.py"], datas=[("*.png", "."), ("*.txt", ".")], excludes=["_ssl", "_hashlib", "_bz2", "_lzma", "_zstd", "_decimal"])
# time zones, translations and logos of Tcl, and files that are part of Windows 10
skip = ("_tcl_data/tzdata", "_tcl_data/msgs", "_tk_data/msgs", "_tk_data/images", "api-ms-win", "ucrtbase")
files = [file for file in a.binaries + a.datas if not file[0].replace("\\", "/").startswith(skip)]
EXE(PYZ(a.pure), a.scripts, files, name="Dota2Reminder", console=False, upx=False, icon="../icon.ico")
