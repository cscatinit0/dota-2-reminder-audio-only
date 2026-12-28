"""Window of the app. Run start.pyw. Edits the reminder files in %APPDATA%\\Dota2Reminder, the app reloads them itself."""
import ctypes
import math
import os
import re
import sys
import threading
import time
import tkinter as tk
from ctypes.wintypes import POINT
from pathlib import Path
from tkinter import messagebox, ttk

import files
import rune_reminder as app
import theme
import tts_options

HEROES = files.SRC / "heroes.txt"         # names for the hero list, inside the .exe too
LAST_HERO = files.ROOT / "last_hero.txt"  # chosen again at next start
LAST_TEAM = files.ROOT / "last_team.txt"  # radiant or dire
LAST_ROLE = files.ROOT / "last_role.txt"  # one of app.ROLES
BANNER_DAY = Path(__file__).parent / "banner_day.png"  # inside the .exe too
BANNER_NIGHT = Path(__file__).parent / "banner_night.png"
PLANETS = Path(__file__).parent / "planets.png"  # planets of the orrery in the banner: hour, minute, second
PLANET_STEPS = 4                               # rows of planets.png: moved by 1/4 pixel right (4 times) and down
PLANET_SIZE = 21                               # width and height of one planet picture
ORBITS = [13.5, 17.6, 21.5]                    # distance of the planets from the middle
MIDDLE = 50, 44                                # middle of the orrery in the banner
DIGITS = Path(__file__).parent / "digits.png"  # glowing Consolas digits: light on top, white digits below it
DIGIT_WIDTH, DIGIT_HEIGHT = 48, 68             # one digit with its light
DIGIT_STEP = 24                                # from one digit to the next, the light overlaps
SUN = Path(__file__).parent / "sun.png"
MOON = Path(__file__).parent / "moon.png"
ICONS = Path(__file__).parent / "icons.png"    # icons of the buttons: normal, dim, dark for gold buttons, red
ICON_NAMES = ["Add", "Duplicate", "Delete", "Undo", "Redo", "Save and apply", "Mute", "Unmute", "Reload voices", "Play", "Stop"]
ICON_SIZE = 20
MIXED = Path(__file__).parent / "mixed.png"    # check all box if only some rules are on
CHECKED = Path(__file__).parent / "checked.png"
UNCHECKED = Path(__file__).parent / "unchecked.png"
FADED = f"png -alpha {1 - theme.OTHERS:.1f}"  # pictures that let the color of the row through
HEADER = 36  # height of the table header
VOLUME_WIDTH = 140
GLOW_TIME = 4  # seconds that a rule glows after it played
TICK = 250     # milliseconds. How often the window looks for something new to draw
COLUMNS = ["reminder", "start", "end", "interval", "reading speed", "count", "TTS", "side", "volume", "role"]  # order in the file
SHOWN = ["reminder", "volume", "side", "role", "start", "interval", "end", "count", "TTS", "reading speed"]    # order in the window
USUAL = {"side": "common", "volume": "100%", "role": "common"}  # shown in the table for empty cells
HEADER_LINE = "reminder | start | end | interval | reading speed | count | TTS |"  # for files without a header line
ROW_ICONS = {"Duplicate": 20, "Delete": 54}  # icons at the end of each row, and their x
PLAY_WIDTH = 34  # column of the Play icons, after the reminder
WIDTHS = {"reminder": 232, "volume": 70, "side": 92, "role": 132, "start": 68, "interval": 84, "end": 74, "count": 72, "TTS": 236,
          "reading speed": 128}
HINTS = {  # shown while a cell is open
    "reminder": "text to speak, or [beep] or [ping] for a sound",
    "volume": "percent of the volume at the top, 0 to 100%",
    "side": "common, radiant or dire. Empty = common",
    "role": "common, or one of the roles in the list. Empty = common",
    "start": "first time, mm:ss, empty = 00:00",
    "interval": "play again after mm:ss, empty = once",
    "end": "last time, mm:ss or inf",
    "count": "times in a row, 1 to 20",
    "TTS": "voice, empty = default TTS",
    "reading speed": "like x1.5 or x2, empty = x1",
}
USER32 = ctypes.WinDLL("user32")
USER32.WindowFromPoint.argtypes = [POINT]
USER32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
USER32.WindowFromPoint.restype = USER32.GetAncestor.restype = ctypes.c_void_p


def hero_id(name):
    """"Nature's Prophet" -> "natures_prophet", the file name"""
    return re.sub(r"[ -]+", "_", name.strip().lower().replace("'", ""))


def hero_list():
    """Default, then heroes with their own file, then all other heroes."""
    names = HEROES.read_text(encoding="utf-8").splitlines()
    heroes = {hero_id(name): name for name in names if name.strip()}
    own = sorted(path.stem for path in app.REMINDERS.glob("*.txt") if path.stem != "default")
    mine = [heroes.pop(stem, stem) for stem in own]
    return ["Default"] + mine + list(heroes.values())


def split_row(line):
    """The 10 cells of a table line. Missing cells are empty, and so are side and role "common" and the volume "100%"."""
    cells = [cell.strip() for cell in line.split("|")] + [""] * 10
    side, role = ["" if cell.lower() == "common" else cell for cell in [cells[7], cells[9]]]
    return [cells[0].strip('"\u201c\u201d')] + cells[1:7] + [side, app.clean_percent(cells[8]), role]  # old files have quotes


def used_cells(cells):
    """The first 7 cells are always there, side, volume and role only if they or a later one are not empty."""
    return next((count for count in [10, 9, 8] if cells[count - 1]), 7)


def voice_id(text):
    """"3 Microsoft Zira Desktop" -> "3". A name without id stays a name."""
    first = text.split(" ")[0]
    return first if first.isdigit() else text


def voice_list():
    return [""] + [f"{number} {name}" for number, name in tts_options.read_options().items()]


def voice_name(text):
    """"3" -> "3 Microsoft Zira Desktop". Empty or unknown stays the same."""
    return next((voice for voice in voice_list() if voice and voice_id(voice) == text), text)


class ReminderFile:
    """Lines of one file. Comments and other lines stay as they are."""

    def __init__(self, path, source):
        self.path = path  # source is default.txt if this hero has no file yet
        data = source.read_bytes()
        self.newline = "\r\n" if b"\r\n" in data else "\n"
        self.lines = data.decode("utf-8-sig").splitlines()
        self.read_rows()

    def read_rows(self):
        self.rows = {}  # line number -> cells
        self.disabled = set()  # line numbers of rows with // in front
        self.header = None
        self.tts = None
        # empty lines instead of comment blocks, so line numbers stay the same
        text = re.sub(r"/\*.*?\*/", lambda found: "\n" * found[0].count("\n"), "\n".join(self.lines), flags=re.DOTALL)
        for number, line in enumerate(text.split("\n")):
            line = line.strip()
            if not line:
                continue
            if line.startswith("//"):  # a comment, or a disabled row if it has all the cells
                if line.count("|") >= 6 and not app.HEADER.match(line[2:].strip()):
                    self.rows[number] = split_row(line[2:])
                    self.disabled.add(number)
                continue
            if app.HEADER.match(line):
                self.header = number
            elif line.upper().startswith("TTS:") and "|" not in line:
                self.tts = number
            else:
                self.rows[number] = split_row(line)

    def voice(self):
        return self.lines[self.tts].strip()[4:].strip() if self.tts is not None else ""

    def set_voice(self, voice):
        if self.tts is not None:
            self.lines[self.tts] = f"TTS: {voice}"
        else:
            place = self.header if self.header is not None else min(self.rows, default=len(self.lines))
            self.lines.insert(place, f"TTS: {voice}")
            self.read_rows()

    def make_line(self, cells):
        """Text of one row. Same column widths as the header line. Side, volume and role are only there if the row or the
        header line has them, so older files stay as they are."""
        header = self.lines[self.header] if self.header is not None else HEADER_LINE
        widths = [len(cell) for cell in header.split("|")] + [0] * 10
        count = max(header.count("|"), used_cells(cells))
        parts = [(" " + cell if i else cell).ljust(widths[i] - 1) + " " for i, cell in enumerate(cells[:count])]
        return "|".join(parts) + "|"

    def name_columns(self, wanted):
        """Older files have no side, volume and role: write the names of these columns in the header line."""
        line = self.lines[self.header].rstrip() if self.header is not None else ""
        count = line.count("|")
        if line.endswith("|") and 7 <= count < wanted:
            self.lines[self.header] = line + "".join([" side    |", " volume |", " role         |"][count - 7:wanted - 7])

    def end(self):
        """Line number below the last row."""
        places = list(self.rows) + ([self.header] if self.header is not None else [])
        return max(places) + 1 if places else len(self.lines)

    def add(self, number):
        """New row without text at this line. It is disabled, the app can not play it."""
        self.lines.insert(number, "//" + self.make_line(["", "00:00", "inf", "", "", "", "", "", "", ""]))
        self.read_rows()

    def edit(self, number, cells):
        """A row without text is always disabled. It turns on when it gets its text."""
        self.name_columns(used_cells(cells))
        had_text = self.rows[number][0]
        off = not cells[0] or number in self.disabled and had_text
        self.lines[number] = ("//" if off else "") + self.make_line(cells)
        self.read_rows()

    def move(self, number, place):
        """Put a row in front of another line."""
        line = self.lines.pop(number)
        self.lines.insert(place - (place > number), line)
        self.read_rows()

    def toggle(self, *numbers):
        """Disabled row = comment, the app skips it."""
        for number in numbers:
            line = self.lines[number].strip()
            if line.count("|") < 6:  # a short row needs all cells, or it looks like a comment
                line = self.make_line(self.rows[number])
            self.lines[number] = line[2:].lstrip() if number in self.disabled else "//" + line
        self.read_rows()

    def toggle_all(self):
        """All rules on. If they are all on already: all off. Rows without text stay off."""
        off = [number for number in self.disabled if self.rows[number][0]]
        self.toggle(*(off or [number for number in self.rows if number not in self.disabled]))

    def duplicate(self, number):
        self.lines.insert(number + 1, self.lines[number])
        self.read_rows()

    def delete(self, number):
        self.lines.pop(number)
        self.read_rows()

    def save(self):
        """Write a new file, then swap. So the app never reads half a file."""
        temp = self.path.with_suffix(".tmp")
        temp.write_bytes((self.newline.join(self.lines) + self.newline).encode("utf-8"))
        os.replace(temp, self.path)


class HeroBox(ttk.Combobox):
    """Hero list. Type a part of the name to search, then Enter or click."""

    def __init__(self, parent, on_choose):
        super().__init__(parent, width=20, postcommand=self.fill)
        self.fill()
        self.on_choose = on_choose
        self.chosen = "Default"
        self.found = tk.Listbox(self.winfo_toplevel(), height=8, activestyle="none", exportselection=False,
                                font=theme.FONT, relief="flat", highlightbackground=theme.TEAL, **theme.LIST_COLORS)
        self.bind("<<ComboboxSelected>>", lambda event: self.choose(self.get()))
        self.bind("<KeyRelease>", self.search)
        self.bind("<Return>", lambda event: self.choose_found())
        self.bind("<Down>", lambda event: self.move(1))
        self.bind("<Up>", lambda event: self.move(-1))
        self.bind("<Escape>", lambda event: self.close())
        self.bind("<FocusIn>", lambda event: self.fill() or self.select_range(0, "end"))
        self.bind("<FocusOut>", lambda event: self.close())
        self.found.bind("<Button-1>", self.click)

    def fill(self):
        """Read the names again. Only when the user opens the list or types, because it reads files."""
        self["values"] = hero_list()

    def search(self, event):
        if event.keysym in ["Up", "Down", "Return", "Escape", "Tab"]:
            return
        text = self.get().strip().lower()
        names = [name for name in self["values"] if text in name.lower()]
        names.sort(key=lambda name: not name.lower().startswith(text))  # "ma": Magnus before Anti-Mage
        self.found.delete(0, "end")
        self.found.insert("end", *names)
        if not names or not text or self.get() == self.chosen:
            self.found.place_forget()
            return
        self.found.selection_set(0)
        self.found.place(in_=self, x=0, rely=1, relwidth=1)
        self.found.lift()

    def move(self, step):
        if not self.found.winfo_manager():
            return None  # normal combobox: open the full list
        row = (self.found.curselection() or (0,))[0] + step
        row = max(0, min(self.found.size() - 1, row))
        self.found.selection_clear(0, "end")
        self.found.selection_set(row)
        self.found.see(row)
        return "break"

    def click(self, event):
        self.choose(self.found.get(self.found.nearest(event.y)))
        return "break"

    def choose_found(self):
        if self.found.winfo_manager():
            self.choose(self.found.get(self.found.curselection()[0]))

    def choose(self, name):
        self.found.place_forget()
        if name != self.chosen and self.on_choose(name):
            self.chosen = name
        self.close()

    def close(self):
        """Hide search and show the chosen hero again."""
        self.found.place_forget()
        self.set(self.chosen)
        self.selection_clear()


class Window(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Dota 2 reminders")
        self.set_icon()
        self.withdraw()  # show it when it is ready
        theme.use(self)
        self.geometry("1382x640")
        self.minsize(1138, 380)
        self.file = None
        self.file_time = None  # (file on disk, its last change) that the table shows
        self.changed = False   # True = not saved yet
        self.saved = []        # lines of the file on disk
        self.undo_list = []    # older versions of the lines
        self.redo_list = []
        self.editor = None  # field over a cell while the user edits it
        self.drag = None    # (line number, y) of the row under the pressed mouse button
        self.icons = {}  # name -> pictures of the button
        self.red_icons = {}
        self.faded_icons = {}  # for the rows of the other team and the other roles

        self.banner = tk.Canvas(self, height=88, background=theme.BACK, highlightthickness=0)
        self.banner.pack(fill="x")
        self.day_picture = tk.PhotoImage(file=BANNER_DAY)
        self.night_picture = tk.PhotoImage(file=BANNER_NIGHT)
        self.sky = self.banner.create_image(0, 0, image=self.night_picture, anchor="nw")
        sheet = tk.PhotoImage(file=PLANETS)
        self.planet_pictures = [[tk.PhotoImage(width=PLANET_SIZE, height=PLANET_SIZE) for row in range(PLANET_STEPS ** 2)] for orbit in ORBITS]
        for column, pictures in enumerate(self.planet_pictures):
            for row, picture in enumerate(pictures):
                self.copy_picture(sheet, column, row, PLANET_SIZE, PLANET_SIZE, picture)
        self.planets = {self.banner.create_image(MIDDLE): None for orbit in ORBITS}  # with place
        self.hero_text = self.banner.create_text(104, 34, anchor="w", font=theme.TITLE_FONT, fill=theme.GOLD)
        self.file_text = self.banner.create_text(105, 63, anchor="w", font=theme.FONT, fill=theme.DIM)
        # game clock with a sun or moon on its left. All have the tag "clock" and stay on the right
        digits = tk.PhotoImage(file=DIGITS)
        self.digits = {}  # (0 = light or 1 = digit, character) -> picture
        for row in [0, 1]:
            for column, char in enumerate("0123456789:-"):
                self.digits[row, char] = tk.PhotoImage(width=DIGIT_WIDTH, height=DIGIT_HEIGHT)
                self.copy_picture(digits, column, row, DIGIT_WIDTH, DIGIT_HEIGHT, self.digits[row, char])
        self.sun = tk.PhotoImage(file=SUN)
        self.moon = tk.PhotoImage(file=MOON)
        self.clock_shown = ""
        self.day_shown = None
        self.clock_caption = self.banner.create_text(0, 18, anchor="e", font=theme.CAPTION_FONT, fill=theme.GOLD, tags="clock")
        # 7 places for characters, from right to left. Light of all digits is behind the digits
        self.places = [[self.banner.create_image(-DIGIT_STEP * i - DIGIT_STEP // 2, 51, tags="clock") for i in range(7)] for row in [0, 1]]
        self.day_icon = self.banner.create_image(0, 51, tags="clock")
        self.banner.bind("<Configure>", lambda event: self.banner.move(
            "clock", event.width - 24 - self.banner.coords(self.clock_caption)[0], 0))

        top = ttk.Frame(self, padding=(12, 10))
        top.pack(fill="x")
        ttk.Label(top, text="Hero").pack(side="left")
        self.hero_box = HeroBox(top, self.choose_hero)
        self.hero_box.pack(side="left", padx=6)
        app.state["team"] = "dire" if LAST_TEAM.exists() and LAST_TEAM.read_text(encoding="utf-8").strip() == "dire" else "radiant"
        role = LAST_ROLE.read_text(encoding="utf-8").strip() if LAST_ROLE.exists() else ""
        app.state["role"] = role if role in app.ROLES else app.ROLES[0]
        self.team_box = self.choice_box(top, "Side", ["radiant", "dire"], app.state["team"], self.choose_team)
        self.role_box = self.choice_box(top, "Role", app.ROLES, app.state["role"], self.choose_role)
        ttk.Label(top, text="Default TTS").pack(side="left", padx=(12, 0))
        voices = ttk.Frame(top)  # gets smaller in a narrow window, because it is packed last
        self.voice_box = ttk.Combobox(voices, state="readonly", width=28, style="Voice.TCombobox", postcommand=self.widen_voices)
        self.voice_box.bind("<<ComboboxSelected>>", lambda event: self.change_voice())
        self.reload_button = self.icon_button(voices, "Reload voices", self.reload_voices)
        self.reload_button.pack(side="right")
        self.voice_box.pack(side="left", padx=6, fill="x", expand=True)
        self.voices_found = None  # True or False when the search is ready

        self.mute_button = self.icon_button(top, "Mute", self.mute)
        self.mute_button.pack(side="right")
        self.volume_text = ttk.Label(top, width=5, anchor="e", style="Dim.TLabel")
        self.volume_text.pack(side="right", padx=(0, 10))
        self.volume_bar = tk.Canvas(top, width=VOLUME_WIDTH, height=24, background=theme.BACK, highlightthickness=0, cursor="hand2")
        self.volume_bar.pack(side="right")
        self.set_volume(app.state["volume"])
        self.volume_bar.bind("<Button-1>", self.drag_volume)
        self.volume_bar.bind("<B1-Motion>", self.drag_volume)
        self.volume_bar.bind("<ButtonRelease-1>", lambda event: self.save_volume())
        self.volume_bar.bind("<MouseWheel>", self.wheel_volume)
        theme.Tip(self.volume_bar, "Volume")
        voices.pack(side="left")

        bottom = ttk.Frame(self, padding=(12, 10))
        bottom.pack(side="bottom", fill="x")
        self.icon_button(bottom, "Add", self.add).pack(side="left")
        self.undo_button = self.icon_button(bottom, "Undo", self.undo)
        self.undo_button.pack(side="left", padx=(12, 6))
        self.redo_button = self.icon_button(bottom, "Redo", self.redo)
        self.redo_button.pack(side="left")
        self.bind("<Control-z>", lambda event: self.undo())
        self.bind("<Control-y>", lambda event: self.redo())
        self.save_button = self.icon_button(bottom, "Save and apply", self.save, "Gold.TButton")
        self.save_button.pack(side="left", padx=(12, 0))
        self.status = ttk.Label(bottom, foreground=theme.RED)
        self.status.pack(side="right")

        middle = ttk.Frame(self, padding=(12, 0))
        middle.pack(fill="both", expand=True)
        self.table = ttk.Treeview(middle, columns=COLUMNS + ["play"], displaycolumns=["reminder", "play"] + SHOWN[1:], show="tree headings", selectmode="browse")
        self.checked = tk.PhotoImage(file=CHECKED)
        self.unchecked = tk.PhotoImage(file=UNCHECKED)
        self.header_boxes = [self.header_box(file) for file in [CHECKED, MIXED, UNCHECKED]]
        self.faded_checked = tk.PhotoImage(file=CHECKED, format=FADED)
        self.faded_unchecked = tk.PhotoImage(file=UNCHECKED, format=FADED)
        self.table.heading("#0", image=self.header_boxes[0], command=self.toggle_all)
        self.table.column("#0", width=42, minwidth=42, stretch=False)  # checkbox
        for name, width in WIDTHS.items():
            self.table.heading(name, text=name, anchor="w")
            self.table.column(name, width=width, minwidth=40, stretch=False)  # free to resize
        self.table.column("play", width=PLAY_WIDTH, minwidth=PLAY_WIDTH, stretch=False)
        bar = ttk.Scrollbar(middle, command=self.table.yview)
        wide_bar = ttk.Scrollbar(middle, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=lambda *place: self.show_bar(bar, *place),
                             xscrollcommand=lambda *place: self.show_bar(wide_bar, *place))
        middle.rowconfigure(0, weight=1)
        middle.columnconfigure(0, weight=1)
        self.table.grid(row=0, column=0, sticky="nsew")
        # a table can show pictures only in its first column, so Play is on a canvas over the empty column "play"
        self.play_icons = tk.Canvas(self.table, width=PLAY_WIDTH, background=theme.PANEL, highlightthickness=0, cursor="hand2")
        self.play_icons.bind("<Motion>", self.point_icon)
        self.play_icons.bind("<Leave>", self.point_icon)
        self.play_icons.bind("<Button-1>", self.click_icon)
        self.play_icons.bind("<MouseWheel>", lambda event: self.table.yview_scroll(-1 if event.delta > 0 else 1, "units"))
        # the other icons are on a canvas beside the table
        self.row_icons = tk.Canvas(middle, width=74, background=theme.PANEL, highlightthickness=0)
        self.row_icons.grid(row=0, column=1, sticky="ns")
        self.row_icons.bind("<Motion>", self.point_icon)
        self.row_icons.bind("<Leave>", self.point_icon)
        self.row_icons.bind("<Button-1>", self.click_icon)
        self.row_icons.bind("<Configure>", lambda event: self.draw_icons())
        self.row_icons.bind("<MouseWheel>", lambda event: self.table.yview_scroll(-1 if event.delta > 0 else 1, "units"))
        self.pointed = ("", "")  # row and icon under the mouse
        bar.grid(row=0, column=2, sticky="ns")
        wide_bar.grid(row=1, column=0, sticky="ew")
        theme.add_row_colors(self.table)
        self.glowing = {}  # line number -> time when the rule played
        self.playing = None  # line number of the rule that plays because the user clicked on Play
        self.rules = {}    # line number -> rule as the app reads it, None = disabled or bad
        self.table.bind("<<TreeviewSelect>>", lambda event: self.show_selected())
        self.drop_line = tk.Frame(self.table, height=2, background=theme.GOLD)  # shows where a dragged row goes
        self.bind("<Button-1>", lambda event: event.widget != self.editor and self.finish_edit())  # click beside the open cell
        self.table.bind("<Button-1>", self.click)
        self.table.bind("<B1-Motion>", self.drag_row)
        self.table.bind("<ButtonRelease-1>", self.drop_row)
        self.table.bind("<Return>", lambda event: self.edit())
        self.table.bind("<space>", lambda event: self.toggle())
        self.table.bind("<Delete>", lambda event: self.delete())
        self.table.focus_set()

        last = LAST_HERO.read_text(encoding="utf-8").strip() if LAST_HERO.exists() else ""
        if last in self.hero_box["values"]:
            self.hero_box.chosen = last
            app.state["hero"] = hero_id(last)
        self.hero_box.set(self.hero_box.chosen)
        self.banner.itemconfigure(self.hero_text, text=self.hero_box.chosen)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.draw()
        theme.dark_title(self)
        self.deiconify()
        if not tts_options.FILE.exists():  # first start
            self.reload_voices()
        self.after(TICK, self.tick)

    def icon_button(self, parent, name, command, style="Icon.TButton"):
        """Button with an icon. The text shows only as a tip under the mouse."""
        if not self.icons:
            sheet = tk.PhotoImage(master=self, file=ICONS)
            faded = tk.PhotoImage(master=self, file=ICONS, format=FADED)
            for column, icon in enumerate(ICON_NAMES):
                pictures = [tk.PhotoImage(master=self, width=ICON_SIZE, height=ICON_SIZE) for row in range(4)]
                for row, picture in enumerate(pictures):
                    self.copy_picture(sheet, column, row, ICON_SIZE, ICON_SIZE, picture)
                normal, dim, dark, self.red_icons[icon] = pictures
                self.faded_icons[icon] = tk.PhotoImage(master=self, width=ICON_SIZE, height=ICON_SIZE)
                self.copy_picture(faded, column, 0, ICON_SIZE, ICON_SIZE, self.faded_icons[icon])
                self.icons[icon] = (dark if icon == "Save and apply" else normal, "disabled", dim)
        button = ttk.Button(parent, text=name, image=self.icons[name], compound="image", style=style, command=command)
        theme.Tip(button, {"Undo": "Undo (Ctrl+Z)", "Redo": "Redo (Ctrl+Y)"}.get(name, ""))
        return button

    def show_bar(self, bar, first, last):
        """Show a scrollbar only if there is something to scroll."""
        self.after_idle(self.place_editor)
        self.after_idle(self.draw_icons)
        bar.set(first, last)
        if float(first) <= 0 and float(last) >= 1:
            bar.grid_remove()
        else:
            bar.grid()

    def set_icon(self):
        """Icon of all windows and the taskbar. The .exe has the icon inside."""
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Dota2Reminder")  # not the Python icon in the taskbar
        icon = sys.executable if getattr(sys, "frozen", False) else str(files.PROJECT / "icon.ico")
        try:
            self.iconbitmap(default=icon)  # all windows
            self.iconbitmap(icon)  # this window directly, for the taskbar
        except tk.TclError:  # icon file is missing
            pass

    def tick(self):
        """Four times per second. Draws nothing while nobody can see the window, because Dota needs the CPU."""
        wait = app.next_second()  # look right after the game clock changed, so it is never late
        self.after(TICK if wait is None else min(TICK, int(wait * 1000) + 20), self.tick)
        while app.fired:
            rule = app.fired.pop(0)
            self.glowing.update({number: time.monotonic() for number in self.rules if self.rules[number] == rule})
        if self.voices_found is not None:
            self.show_voices()
        if not app.state["preview"]:
            self.show_playing(None)
        if not self.is_covered():
            self.draw()

    def is_covered(self):
        """True if the window is minimized, or one other window, like Dota, is on all 4 corners."""
        if self.state() == "iconic":
            return True
        left, top = self.winfo_rootx(), self.winfo_rooty()
        right, bottom = left + self.winfo_width() - 1, top + self.winfo_height() - 1
        windows = {USER32.GetAncestor(USER32.WindowFromPoint(POINT(x, y)), 2) for x in [left, right] for y in [top, bottom]}
        return len(windows) == 1 and windows.isdisjoint([None, int(self.wm_frame(), 16)])  # None = outside of the screen

    def draw(self):
        """Draw only what changed since last time."""
        self.move_planets()
        self.update_idletasks()  # draw the planets now, or Tk draws everything between them and the clock too
        self.show_clock()
        self.glow()
        if not self.changed and not self.editor:  # never throw away unsaved work
            self.load_file()

    def move_planets(self):
        """The orrery in the banner is a clock: its planets are hour, minute and second of the PC. 12 is at the top.
        Tkinter can not show icon.svg, so it uses pictures. It draws them only on whole pixels, and then the planet of the
        seconds wiggles. So there are pictures for the places between the pixels."""
        now = time.time()
        clock = time.localtime(now)
        second = clock.tm_sec + now % 1
        minute = clock.tm_min + second / 60
        hour = clock.tm_hour % 12 + minute / 60
        for planet, pictures, orbit, part in zip(self.planets, self.planet_pictures, ORBITS, [hour / 12, minute / 60, second / 60]):
            angle = part * 2 * math.pi
            place = [round((MIDDLE[0] + math.sin(angle) * orbit) * PLANET_STEPS), round((MIDDLE[1] - math.cos(angle) * orbit) * PLANET_STEPS)]
            if place != self.planets[planet]:
                self.planets[planet] = place
                (x, right), (y, down) = [divmod(steps, PLANET_STEPS) for steps in place]
                self.banner.coords(planet, x, y)
                self.banner.itemconfigure(planet, image=pictures[right * PLANET_STEPS + down])

    def show_clock(self):
        """Game clock in glowing digits, sun or moon beside it, and the banner of day or night. No match = night."""
        clock, day, old = app.state["clock"], app.state["day"], self.clock_shown
        text = "--:--"
        if clock is not None:
            minutes, seconds = divmod(abs(clock), 60)
            text = f"{'-' if clock < 0 else ''}{minutes:02}:{seconds:02}"
        if text != old:
            self.clock_shown = text
            for i, (char, old_char) in enumerate(zip(text[::-1].ljust(7), old[::-1].ljust(7))):
                if char != old_char:
                    for row in [0, 1]:
                        self.banner.itemconfigure(self.places[row][i], image=self.digits.get((row, char), ""))
            if len(text) != len(old):
                self.banner.coords(self.day_icon, self.banner.coords(self.clock_caption)[0] - len(text) * DIGIT_STEP - 30, 51)
            if clock is None or old in ["", "--:--"]:
                self.banner.itemconfigure(self.clock_caption, text="WAITING FOR MATCH" if clock is None else "GAME TIME")
            self.show_ended()
        if day != self.day_shown:
            self.day_shown = day
            self.banner.itemconfigure(self.sky, image=self.day_picture if day else self.night_picture)
            self.banner.itemconfigure(self.hero_text, fill=theme.DAY_TITLE if day else theme.GOLD)
            self.banner.itemconfigure(self.clock_caption, fill=theme.DAY_TITLE if day else theme.GOLD)
            self.banner.itemconfigure(self.file_text, fill=theme.TEXT if day else theme.DIM)
            self.banner.itemconfigure(self.day_icon, image={True: self.sun, False: self.moon, None: ""}[day])

    def draw_icons(self):
        """Icons of all rows that are visible now, with the color of their row."""
        self.row_icons.delete("all")
        self.play_icons.delete("all")
        place = None  # x, top and bottom of the Play column
        width = self.row_icons.winfo_width()
        for row in self.table.get_children():
            box = self.table.bbox(row)
            if box:
                icons = self.faded_icons if self.is_for_others(int(row)) else {name: icon[0] for name, icon in self.icons.items()}
                self.row_icons.create_rectangle(0, box[1], width, box[1] + box[3], width=0, tags=("back", f"row{row}"))
                for name, x in ROW_ICONS.items():
                    picture = self.red_icons[name] if self.pointed == (row, name) and name == "Delete" else icons[name]
                    self.row_icons.create_image(x, box[1] + box[3] // 2, image=picture)
                cell = self.table.bbox(row, "play")
                if cell:
                    place = cell[0], place[1] if place else box[1], box[1] + box[3]
                    y = box[1] - place[1]
                    self.play_icons.create_rectangle(0, y, PLAY_WIDTH, y + box[3], width=0, tags=("back", f"row{row}"))
                    picture = self.red_icons["Stop"] if int(row) == self.playing else icons["Play"]
                    self.play_icons.create_image(PLAY_WIDTH // 2, y + box[3] // 2, image=picture)
                self.color_icons(row)
        if place:
            self.play_icons.place(x=place[0], y=place[1], width=PLAY_WIDTH, height=place[2] - place[1])
        else:
            self.play_icons.place_forget()
        self.row_icons.create_rectangle(0, 0, width, HEADER, width=0, fill=theme.BACK)  # beside the header
        self.row_icons.create_line(0, HEADER, width, HEADER, fill=theme.LINE)

    def color_icons(self, row):
        tags = self.table.item(row, "tags")
        tag = next((tag for kind in ["glow", "selected", "other", "stripe"] for tag in tags if tag.startswith(kind)), None)
        for canvas in [self.row_icons, self.play_icons]:
            canvas.itemconfigure(f"row{row}", fill=self.table.tag_configure(tag, "background") if tag else theme.PANEL)

    def point_icon(self, event):
        """Mouse over an icon: show its name, and the bin in red."""
        if event.widget == self.play_icons:
            row, name = self.table.identify_row(event.y + self.play_icons.winfo_y()), "Play"
        else:
            row = self.table.identify_row(event.y) if event.y > HEADER else ""
            name = next((name for name, x in ROW_ICONS.items() if abs(event.x - x) < 16), "")
        pointed = (row, name) if row and name and str(event.type) != "Leave" else ("", "")
        if pointed != self.pointed:
            self.pointed = pointed
            self.row_icons["cursor"] = "hand2" if pointed[0] else ""
            self.draw_icons()
            if not self.editor:
                self.show_status(hint=self.icon_hint())

    def icon_hint(self):
        """Name of the icon under the mouse."""
        row, name = self.pointed
        return "Stop" if name == "Play" and int(row) == self.playing else name

    def click_icon(self, event):
        if not self.finish_edit():
            return "break"  # wrong value, stay in the cell
        self.point_icon(event)
        row, name = self.pointed
        if row:
            self.table.selection_set(row)
            self.table.focus_set()
            {"Play": self.play, "Duplicate": self.duplicate, "Delete": self.delete}[name]()
        return "break"

    def play(self):
        """Read the text of the selected rule now, once, also if the rule is off or not saved. If it plays already: stop it."""
        number = self.selected()
        stop = number == self.playing
        self.stop_playing()
        if stop:
            return
        if app.state["muted"]:
            self.show_status("MUTED")
            return
        rule = self.read_rule("|".join(self.file.rows[number]))
        if not rule:
            self.show_status("Can not play this rule")
            return
        rule["count"] = 1
        try:
            rule["voice"] = rule["voice"] or app.read_voice(self.file.voice())
        except ValueError:  # unknown id: voice of Windows
            pass
        app.start_preview(rule)
        self.show_playing(number)

    def stop_playing(self):
        app.stop_preview()
        self.show_playing(None)

    def show_playing(self, number):
        """Stop instead of Play on the icon of this line."""
        if number != self.playing:
            self.playing = number
            self.draw_icons()
            if self.pointed[1] == "Play" and not self.editor:
                self.show_status(hint=self.icon_hint())

    def cell_at(self, event):
        """(row, column name) under the mouse. The checkbox is the column "#0"."""
        column = int(self.table.identify_column(event.x)[1:] or 0)
        names = ["#0", "reminder", "play"] + SHOWN[1:]
        return self.table.identify_row(event.y), names[column] if column < len(names) else ""

    def click(self, event):
        """Checkbox: rule on or off. Other cells: the row can be dragged, or the cell opens when the button is released."""
        self.drag = None
        if self.editor and not self.finish_edit():
            return "break"  # wrong value, stay in the cell
        row, column = self.cell_at(event)
        if not row:
            return None
        self.table.selection_set(row)
        self.table.focus_set()
        if column == "#0":
            self.toggle()
            return "break"
        self.drag = int(row), event.y
        return None

    def drop_place(self, y):
        """(line number, y of the gold line) where a row goes if the mouse button is released here."""
        for row in self.table.get_children():
            box = self.table.bbox(row)
            if box and y < box[1] + box[3] / 2:
                return int(row), box[1]
            bottom = box[1] + box[3] if box else 0
        return self.file.end(), bottom

    def drag_row(self, event):
        if self.drag and (self.drop_line.winfo_manager() or abs(event.y - self.drag[1]) > 6):
            if event.y < 30 or event.y > self.table.winfo_height():
                self.table.yview_scroll(-1 if event.y < 30 else 1, "units")
            self.drop_line.place(x=0, y=self.drop_place(event.y)[1] - 1, relwidth=1)
            self.table["cursor"] = "fleur"

    def drop_row(self, event):
        if self.drag and self.drop_line.winfo_manager():
            number, place = self.drag[0], self.drop_place(event.y)[0]
            rows = list(self.file.rows) + [self.file.end()]
            if place not in [number, rows[rows.index(number) + 1]]:  # not the same place
                self.change(self.file.move, number, place)
                self.select(place - (place > number))
        elif self.drag:  # a click without dragging
            row, column = self.cell_at(event)
            if row == str(self.drag[0]) and column in SHOWN:
                self.edit(column)
        self.drag = None
        self.drop_line.place_forget()
        self.table["cursor"] = ""

    def select(self, number):
        self.table.selection_set(str(number))
        self.table.see(str(number))

    def glow(self):
        """Rules that just played shine gold and fade out."""
        for number, start in list(self.glowing.items()):
            step = round((1 - (time.monotonic() - start) / GLOW_TIME) * theme.GLOW_STEPS)
            if step > 0:
                self.set_tag(number, "glow", f"glow{'_selected' if number == self.selected() else ''}{step}")
            else:
                self.set_tag(number, "glow", "")
                del self.glowing[number]

    def set_tag(self, number, kind, tag):
        """Give a row this tag instead of its old tag of the same kind. Only if it is new: every change draws the whole table."""
        old = list(self.table.item(number, "tags"))
        new = [item for item in old if not item.startswith(kind)] + ([tag] if tag else [])
        if new != old:
            self.table.item(number, tags=new)
            self.color_icons(number)

    def header_box(self, file):
        """Checkbox of the header, with space on its right. So it is exactly above the ones of the rows."""
        box = tk.PhotoImage(file=file)
        picture = tk.PhotoImage(width=box.width() + 6, height=box.height())
        self.copy_picture(box, 0, 0, box.width(), box.height(), picture)
        return picture

    def copy_picture(self, sheet, column, row, width, height, target):
        """Copy one small picture out of a sheet."""
        x, y = column * width, row * height
        self.tk.call(target, "copy", sheet, "-from", x, y, x + width, y + height)

    def choose_hero(self, name):
        """The app uses this hero at once. Return False if the user stays on the old one."""
        if not self.can_leave():
            return False
        app.state["hero"] = hero_id(name)
        LAST_HERO.write_text(name, encoding="utf-8")
        self.changed = False
        self.banner.itemconfigure(self.hero_text, text=name)
        self.load_file()
        self.table.focus_set()
        return True

    def choice_box(self, parent, name, items, chosen, choose):
        """Combobox at the top with its name."""
        ttk.Label(parent, text=name).pack(side="left", padx=(12, 0))
        box = ttk.Combobox(parent, values=items, state="readonly", width=max(map(len, items)))
        box.set(chosen)
        box.bind("<<ComboboxSelected>>", lambda event: choose())
        box.pack(side="left", padx=6)
        return box

    def choose_team(self):
        """Rules of the other team do not play. Works at once, also with unsaved changes, and is remembered for the next start."""
        self.choose("team", self.team_box.get(), LAST_TEAM)

    def choose_role(self):
        """The same for the role: rules of other roles do not play."""
        self.choose("role", self.role_box.get(), LAST_ROLE)

    def choose(self, kind, name, path):
        if name == app.state[kind]:
            return
        app.state[kind] = name
        try:
            path.write_text(name, encoding="utf-8")
        except OSError as error:
            print(f"{kind.capitalize()} ERROR:", error, flush=True)
        self.show_others()
        self.show_selected()
        self.draw_icons()

    def is_for_others(self, number):
        """The rule is for the other team or another role. This does not change its checkbox, and it can still be edited."""
        if not self.rules[number] and number not in self.file.disabled:
            return False  # bad rows stay red
        side, role = self.file.rows[number][7].lower(), self.file.rows[number][9].lower()
        return side in ["radiant", "dire"] and side != app.state["team"] or role in app.ROLES and role != app.state["role"]

    def show_others(self):
        """Fade the rows of the other team and the other roles."""
        for number in self.rules:
            other, off = self.is_for_others(number), number in self.file.disabled
            boxes = (self.faded_checked, self.faded_unchecked) if other else (self.checked, self.unchecked)
            self.table.item(number, image=boxes[off])
            self.set_tag(number, "other", "other" if other else "")

    def widen_voices(self):
        """The list needs space for the names, also if its field is small."""
        more = max(0, 255 - self.voice_box.winfo_width())
        ttk.Style(self).configure("Voice.TCombobox", postoffset=(0, 0, more, 0))

    def load_file(self):
        """Read the file, only if it is new or changed."""
        file_time = (app.state["hero"], app.find_file(app.state["hero"]))
        if file_time == self.file_time:
            return
        self.stop_playing()
        path = app.REMINDERS / f"{app.state['hero']}.txt"
        try:
            self.file = ReminderFile(path, file_time[1][0])
            self.file_time = file_time
            self.show_status()
        except (OSError, UnicodeDecodeError) as error:
            self.file = self.file_time = None
            self.show_status(f"Can not read {file_time[1][0].name}: {type(error).__name__}")
        self.saved = list(self.file.lines) if self.file else []
        self.undo_list.clear()
        self.redo_list.clear()
        self.glowing.clear()  # other lines now
        self.show_file()

    def show_file(self):
        """Fill the table."""
        self.close_editor()
        self.after_idle(self.draw_icons)
        self.changed = bool(self.file) and self.file.lines != self.saved
        self.undo_button["state"] = "normal" if self.undo_list else "disabled"
        self.redo_button["state"] = "normal" if self.redo_list else "disabled"
        self.save_button["state"] = "normal" if self.changed else "disabled"
        self.title("Dota 2 reminders" + (" - not saved" if self.changed else ""))
        self.banner.itemconfigure(self.file_text, text=f"uses {app.find_file(app.state['hero'])[0].name}")
        selected = self.table.selection()
        self.table.delete(*self.table.get_children())
        self.rules = {}
        if not self.file:
            return
        for i, (number, cells) in enumerate(self.file.rows.items()):
            self.rules[number] = None if number in self.file.disabled else self.read_rule(self.file.lines[number])
            if number in self.file.disabled:
                tags = ["disabled"]
            else:
                tags = [] if self.rules[number] else ["bad"]
            if i % 2:
                tags.append("stripe")
            self.table.insert("", "end", iid=str(number), values=[self.shown(cells, name) for name in COLUMNS], tags=tags)
        self.show_others()
        self.glowing = {number: start for number, start in self.glowing.items() if number in self.rules}
        if selected and self.table.exists(selected[0]):
            self.table.selection_set(selected[0])
        off = len(self.file.disabled)
        self.table.heading("#0", image=self.header_boxes[0 if not off else 2 if off == len(self.file.rows) else 1])
        self.show_ended()
        voices = voice_list()
        self.voice_box["values"] = voices[1:]
        voice = self.file.voice()
        self.voice_box.set(next((item for item in voices if voice_id(item) == voice), voice))

    @staticmethod
    def shown(cells, column):
        """Text of a cell in the table."""
        cell = cells[COLUMNS.index(column)]
        return voice_name(cell) if column == "TTS" else cell or USUAL.get(column, "")

    def read_rule(self, line):
        """The rule as the app reads it, or None if the line is bad."""
        try:
            return app.read_line(line.strip())
        except ValueError:
            return None

    def change(self, action, *values):
        """Change the table only. The file changes with Save and apply."""
        self.stop_playing()  # the line numbers change
        self.undo_list.append(list(self.file.lines))
        self.redo_list.clear()
        action(*values)
        self.show_file()

    def undo(self):
        self.go_back(self.undo_list, self.redo_list)

    def redo(self):
        self.go_back(self.redo_list, self.undo_list)

    def go_back(self, from_list, to_list):
        if self.editor:  # Ctrl+Z in an open cell only closes it
            self.close_editor()
        elif from_list:
            self.stop_playing()
            to_list.append(self.file.lines)
            self.file.lines = from_list.pop()
            self.file.read_rows()
            self.show_file()

    def selected(self):
        """Line number of the selected row, or None."""
        return int(self.table.selection()[0]) if self.table.selection() else None

    def add(self):
        """New empty rule below the selected one, or at the end."""
        if self.file:
            number = self.selected()
            place = self.file.end() if number is None else number + 1
            self.change(self.file.add, place)
            self.select(place)
            self.edit()

    def edit(self, column="reminder"):
        """Open one cell of the selected row, one click does it. Enter = ready, Tab = next cell, Escape = cancel."""
        number = self.selected()
        if number is None:
            return
        self.close_editor()
        text = self.shown(self.file.rows[number], column)
        lists = {"reminder": ["[beep]", "[ping]"], "side": ["common", "radiant", "dire"], "role": ["common"] + app.ROLES,
                 "volume": [f"{percent}%" for percent in range(100, 0, -10)], "end": ["inf"], "reading speed": ["", "x1.5", "x2", "x3"], "TTS": voice_list()}
        if column == "count":
            self.editor = ttk.Spinbox(self.table, from_=1, to=20)
        elif column in lists:
            self.editor = ttk.Combobox(self.table, values=lists[column])
            self.editor.bind("<<ComboboxSelected>>", lambda event: self.finish_edit())
        else:
            self.editor = ttk.Entry(self.table)
        self.editor.cell = number, column
        self.editor.insert(0, text or ("1" if column == "count" else ""))
        self.editor.select_range(0, "end")
        self.editor.bind("<Return>", lambda event: self.finish_edit())
        self.editor.bind("<Escape>", lambda event: self.close_editor())
        self.editor.bind("<Tab>", lambda event: self.next_cell(1))
        self.editor.bind("<Shift-Tab>", lambda event: self.next_cell(-1))
        self.table.see(str(number))
        self.place_editor()
        self.editor.focus_set()
        self.show_status(hint=HINTS[column])

    def place_editor(self):
        """Keep the open field over its cell, also after scrolling."""
        if self.editor:
            box = self.table.bbox(*self.editor.cell)
            if box:
                self.editor.place(x=box[0], y=box[1], width=box[2], height=box[3])
            else:
                self.editor.place_forget()

    def close_editor(self):
        if self.editor:
            self.editor.destroy()
            self.editor = None
            self.table.focus_set()
            self.show_status()

    def next_cell(self, step):
        column = SHOWN.index(self.editor.cell[1]) + step
        if self.finish_edit() and 0 <= column < len(SHOWN):
            self.edit(SHOWN[column])
        return "break"

    def finish_edit(self):
        """Put the text of the open field in the table. Return False if it is wrong."""
        if not self.editor:
            return True
        number, column = self.editor.cell
        text = self.editor.get().strip()
        if column == "TTS":
            text = voice_id(text)
        elif column == "count" and text == "1":
            text = ""  # empty = 1
        elif column in ["side", "role"]:
            text = "" if text.lower() == "common" else text.lower()
        elif column == "volume":
            text = app.clean_percent(text)
        test = ["text"] + [""] * 9
        test[COLUMNS.index(column)] = text or ("text" if column == "reminder" else "")
        if "|" in text or "/*" in text or text.startswith("//") or not self.read_rule("|".join(test)):
            self.show_status(f"Wrong {column}: {HINTS[column]}")
            return False
        cells = list(self.file.rows[number])
        cells[COLUMNS.index(column)] = text
        if cells == self.file.rows[number]:
            self.close_editor()
        else:
            self.change(self.file.edit, number, cells)
        return True

    def show_ended(self):
        """Dim the rules that will not play again in this match."""
        for number, rule in self.rules.items():
            self.set_tag(number, "ended", "ended" if rule and app.is_ended(rule, app.state["clock"]) else "")
        self.show_selected()

    def show_selected(self):
        """Color of the selected row. A tag, because a new style draws the whole window."""
        selected = self.selected()
        for number in self.rules:
            tags = self.table.item(number, "tags")
            color = "selected_other" if "other" in tags else "selected_dim" if "disabled" in tags or "ended" in tags else "selected"
            self.set_tag(number, "selected", color if number == selected else "")

    def toggle_all(self):
        if self.file and self.file.rows:
            self.change(self.file.toggle_all)

    def toggle(self):
        number = self.selected()
        if number is None:
            return
        if self.file.rows[number][0]:
            self.change(self.file.toggle, number)
        else:
            self.edit()  # needs a text first

    def mute(self):
        """Works at once, for all sounds and speech. Reminders missed while muted are not played later."""
        app.state["muted"] = not app.state["muted"]
        if app.state["muted"]:
            app.stop_speech()
        self.mute_button["text"] = "Unmute" if app.state["muted"] else "Mute"
        self.mute_button["image"] = self.icons[self.mute_button["text"]]
        self.mute_button["style"] = "Red.TButton" if app.state["muted"] else "Icon.TButton"
        self.show_status()

    def set_volume(self, volume):
        """Draw the bar. The next sound or text uses the new volume."""
        app.state["volume"] = volume = max(0, min(100, round(volume)))
        self.volume_text["text"] = f"{volume}%"
        x = 8 + (VOLUME_WIDTH - 16) * volume / 100
        self.volume_bar.delete("all")
        self.volume_bar.create_line(8, 12, VOLUME_WIDTH - 8, 12, width=6, capstyle="round", fill=theme.LINE)
        self.volume_bar.create_line(8, 12, x, 12, width=6, capstyle="round", fill=theme.GOLD)
        self.volume_bar.create_oval(x - 6, 6, x + 6, 18, fill=theme.TEXT, outline=theme.BACK)

    def drag_volume(self, event):
        self.set_volume(100 * (event.x - 8) / (VOLUME_WIDTH - 16))

    def wheel_volume(self, event):
        self.set_volume(app.state["volume"] + (5 if event.delta > 0 else -5))
        self.save_volume()

    def save_volume(self):
        """Keep it for the next start, and beep to hear how loud it is."""
        if app.state["volume"] != app.read_volume():
            app.VOLUME.write_text(str(app.state["volume"]), encoding="utf-8")
            threading.Thread(target=app.play, args=(app.BEEP_SOUND,), daemon=True).start()

    def show_status(self, problem="", hint=""):
        self.status["text"] = problem or hint or ("MUTED" if app.state["muted"] else "")
        self.status["foreground"] = theme.DIM if hint else theme.RED

    def duplicate(self):
        number = self.selected()
        if number is not None:
            self.change(self.file.duplicate, number)
            self.select(number + 1)  # ready to edit the copy

    def delete(self):
        number = self.selected()
        if number is not None and messagebox.askyesno(
                "Delete rule", f"Delete this rule?\n\n{self.file.rows[number][0] or '(empty)'}", default="no", parent=self):
            self.change(self.file.delete, number)

    def change_voice(self):
        if self.file:
            self.change(self.file.set_voice, voice_id(self.voice_box.get()))

    def reload_voices(self):
        """Look for the voices of Windows again. It takes some seconds, so the window does not wait for it."""
        self.reload_button["state"] = "disabled"
        self.show_status(hint="Looking for voices...")
        threading.Thread(target=self.find_voices, daemon=True).start()

    def find_voices(self):
        try:
            found = tts_options.main()
            if found:
                app.reload_voices()
        except OSError as error:
            print("Voices ERROR:", error, flush=True)
            found = False
        self.voices_found = found  # tick() shows it

    def show_voices(self):
        """Put the new voices in all lists and in the table. A cell that the user edits stays open."""
        found, self.voices_found = self.voices_found, None
        self.reload_button["state"] = "normal"
        cell, text = (self.editor.cell, self.editor.get()) if self.editor else (None, "")
        self.show_file()
        if cell:
            self.edit(cell[1])
            self.editor.delete(0, "end")
            self.editor.insert(0, text)
        if found:
            self.show_status(hint=f"{len(voice_list()) - 1} voices found")
        else:
            self.show_status("Can not load the voices")

    def save(self):
        """Write the file. The app loads it with the next Dota data. Return True if saved."""
        if not self.changed:
            return True
        if app.find_file(app.state["hero"]) != self.file_time[1] and not messagebox.askyesno(
                "File changed", "This file was changed in another program. Overwrite it?", parent=self):
            return False
        try:
            self.file.save()
        except OSError as error:
            messagebox.showerror("Not saved", str(error), parent=self)
            return False
        self.saved = list(self.file.lines)
        self.file_time = (app.state["hero"], app.find_file(app.state["hero"]))
        self.show_file()
        return True

    def can_leave(self):
        """Ask about unsaved changes. Return False on Cancel."""
        if not self.changed:
            return True
        answer = messagebox.askyesnocancel("Not saved", "Save changes?", parent=self)
        return self.save() if answer else answer is False

    def close(self):
        if self.can_leave():
            self.destroy()


def show_error(text):
    """Show it and stop the app."""
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("Dota 2 reminders", text)
    sys.exit(1)


if __name__ == "__main__":
    try:
        files.prepare()
    except OSError as error:
        show_error(f"Can not make the folder {files.ROOT}\n\n{error}")
    if not app.start_server():
        show_error("Already running, or port is used by another program.")
    Window().mainloop()
