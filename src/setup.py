"""Run setup.bat, not this file. Safe to run again."""
import os
import re
import shutil
import winreg

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # project folder, one above src
CONFIG = "gamestate_integration_runes.cfg"
OPTION = "-gamestateintegration"
STARTUP = os.path.join(os.environ["APPDATA"], r"Microsoft\Windows\Start Menu\Programs\Startup")


def read(path):
    with open(path, encoding="utf-8", errors="replace") as file:
        return file.read()


def find_steam():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
        return os.path.normpath(winreg.QueryValueEx(key, "SteamPath")[0])


def find_dota(steam):
    """Look in all Steam library folders. Return Dota cfg folder or empty string."""
    libraries = [steam]
    path = os.path.join(steam, "steamapps", "libraryfolders.vdf")
    if os.path.exists(path):
        for found in re.findall(r'"path"\s+"([^"]+)"', read(path)):
            libraries.append(found.replace("\\\\", "\\"))
    for library in libraries:
        cfg = os.path.join(library, "steamapps", "common", "dota 2 beta", "game", "dota", "cfg")
        if os.path.isdir(cfg):
            return cfg
    return ""


def has_launch_option(steam):
    """Only reads Steam settings, never changes them."""
    users = os.path.join(steam, "userdata")
    if not os.path.isdir(users):
        return False
    for user in os.listdir(users):
        path = os.path.join(users, user, "config", "localconfig.vdf")
        if os.path.exists(path) and OPTION in read(path):
            return True
    return False


def install_config(cfg):
    folder = os.path.join(cfg, "gamestate_integration")
    os.makedirs(folder, exist_ok=True)
    shutil.copy(os.path.join(HERE, CONFIG), folder)
    print("OK    Dota config:", os.path.join(folder, CONFIG))


def set_autostart():
    path = os.path.join(STARTUP, "rune-reminder.pyw")  # .pyw opens without a console window
    old = os.path.join(STARTUP, "rune-reminder.bat")
    if os.path.exists(old):
        os.remove(old)
    answer = input("Start with Windows? y/N (Enter = no): ").strip().lower()
    if answer == "y":
        with open(path, "w", encoding="utf-8") as file:
            file.write(f"import os\nos.startfile({os.path.join(HERE, 'start.pyw')!r})\n")
        print("OK    autostart is ON")
    else:
        if os.path.exists(path):
            os.remove(path)
        print("OK    autostart is OFF")


def main():
    try:
        steam = find_steam()
    except OSError:
        steam = ""
    cfg = find_dota(steam) if steam else ""
    if cfg:
        install_config(cfg)
    else:
        print("ERROR Dota 2 not found. Copy", CONFIG, "by hand to:")
        print(r"      dota 2 beta\game\dota\cfg\gamestate_integration")
    if steam and has_launch_option(steam):
        print("OK    launch option", OPTION)
    else:
        print("TODO  Steam > Dota 2 > Properties > Launch Options, add:", OPTION)
    set_autostart()
    print("Done. Restart Dota, then run start.pyw")


main()
