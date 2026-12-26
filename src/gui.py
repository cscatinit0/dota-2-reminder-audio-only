"""Window of the app. Run start.pyw. Edits the files in the reminders folder, the app reloads them itself."""
import ctypes
import os
import re
import sys
import tkinter as tk
from tkinter import messagebox, ttk

import rune_reminder as app
from tts_options import read_options

HEROES = app.ROOT / "heroes.txt"        # names for the hero list
LAST_HERO = app.ROOT / "last_hero.txt"  # chosen again at next start
COLUMNS = ["reminder", "start", "end", "interval", "reading speed", "count", "voice"]
WIDTHS = [260, 60, 60, 70, 100, 60, 60]
HELP = """beep or ping = sound, other text is spoken
time is mm:ss, end can be inf
empty: start = 00:00, end = inf, interval = once,
speed = x1, voice = voice of file
count = times in a row, 1 to 20"""


def hero_id(name):
    """"Nature's Prophet" -> "natures_prophet", the file name"""
    return re.sub(r"[ -]+", "_", name.strip().lower().replace("'", ""))


def hero_list():
    """Default, then heroes with their own file, then all other heroes."""
    names = HEROES.read_text(encoding="utf-8").splitlines() if HEROES.exists() else []
    heroes = {hero_id(name): name for name in names if name.strip()}
    files = sorted(path.stem for path in app.REMINDERS.glob("*.txt") if path.stem != "default")
    mine = [heroes.pop(stem, stem) for stem in files]
    return ["Default"] + mine + list(heroes.values())


def split_row(line):
    cells = [cell.strip() for cell in line.split("|")] + [""] * 7
    return cells[:7]


def add_quotes(text):
    """beep and ping stay sounds, other text gets quotes."""
    text = text.strip()
    if not text or text.lower() in app.SOUNDS or text[0] in '"\u201c':
        return text
    return f'"{text}"'


def voice_id(text):
    """"3 Microsoft Zira Desktop" -> "3". A name without id stays a name."""
    first = text.split(" ")[0]
    return first if first.isdigit() else text


def voice_list():
    return [""] + [f"{number} {name}" for number, name in read_options().items()]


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
            if line.startswith("//"):
                cells = split_row(line[2:])
                if "|" in line and (cells[0][:1] in ['"', "\u201c"] or cells[0].lower() in app.SOUNDS):
                    self.rows[number] = cells
                    self.disabled.add(number)
                continue
            if re.match(r"reminder\s*\|", line):
                self.header = number
            elif line.upper().startswith("TTS:"):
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
        """Text of one row. Same column widths as the header line."""
        header = self.lines[self.header] if self.header is not None else " | ".join(COLUMNS) + " |"
        widths = [len(cell) for cell in header.split("|")] + [0] * 7
        parts = [(" " + cell if i else cell).ljust(widths[i] - 1) + " " for i, cell in enumerate(cells)]
        return "|".join(parts) + "|"

    def add(self, cells):
        places = list(self.rows) + ([self.header] if self.header is not None else [])
        place = max(places) + 1 if places else len(self.lines)
        self.lines.insert(place, self.make_line(cells))
        self.read_rows()

    def edit(self, number, cells):
        self.lines[number] = ("//" if number in self.disabled else "") + self.make_line(cells)
        self.read_rows()

    def toggle(self, number):
        """Disabled row = comment, the app skips it."""
        line = self.lines[number].strip()
        self.lines[number] = line[2:].lstrip() if number in self.disabled else "//" + line
        self.read_rows()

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


class EditWindow(tk.Toplevel):
    def __init__(self, parent, title, cells, on_save):
        super().__init__(parent)
        self.withdraw()  # show it when it is in the right place
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.on_save = on_save
        choices = {"reminder": ["beep", "ping"], "end": ["inf"], "reading speed": ["", "x1.5", "x2", "x3"], "voice": voice_list()}
        self.fields = []
        for i, name in enumerate(COLUMNS):
            ttk.Label(self, text=name).grid(row=i, column=0, sticky="w", padx=8, pady=3)
            if name == "count":
                field = ttk.Spinbox(self, width=40, from_=1, to=20)
            elif name in choices:
                field = ttk.Combobox(self, width=40, values=choices[name])
            else:
                field = ttk.Entry(self, width=43)
            field.insert(0, cells[i] or ("1" if name == "count" else ""))
            field.grid(row=i, column=1, padx=8, pady=3)
            self.fields.append(field)
        ttk.Label(self, text=HELP, foreground="gray").grid(row=7, column=0, columnspan=2, sticky="w", padx=8)
        ttk.Button(self, text="OK", command=self.ok).grid(row=8, column=1, sticky="e", padx=8, pady=8)
        self.bind("<Return>", lambda event: self.ok())
        self.bind("<Escape>", lambda event: self.destroy())
        # middle of the main window
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 2
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.fields[0].focus()
        self.wait_visibility()  # grab_set fails on a window that is not visible yet
        self.grab_set()

    def ok(self):
        cells = [field.get().strip() for field in self.fields]
        cells[0] = add_quotes(cells[0])
        cells[5] = "" if cells[5] == "1" else cells[5]  # empty = 1
        cells[6] = voice_id(cells[6])
        try:
            if "|" in "".join(cells) or "/*" in "".join(cells):
                raise ValueError
            app.read_line("|".join(cells) + "|")
        except ValueError:
            messagebox.showerror("Wrong value", "Check the fields.\n\n" + HELP + "\n\n| and /* are not allowed.", parent=self)
            return
        self.destroy()
        self.on_save(cells)


class HeroBox(ttk.Combobox):
    """Hero list. Type a part of the name to search, then Enter or click."""

    def __init__(self, parent, on_choose):
        super().__init__(parent, width=24)
        self.on_choose = on_choose
        self.chosen = "Default"
        self.found = tk.Listbox(self.winfo_toplevel(), height=8, activestyle="none", exportselection=False)
        self.bind("<<ComboboxSelected>>", lambda event: self.choose(self.get()))
        self.bind("<KeyRelease>", self.search)
        self.bind("<Return>", lambda event: self.choose_found())
        self.bind("<Down>", lambda event: self.move(1))
        self.bind("<Up>", lambda event: self.move(-1))
        self.bind("<Escape>", lambda event: self.close())
        self.bind("<FocusIn>", lambda event: self.select_range(0, "end"))
        self.bind("<FocusOut>", lambda event: self.close())
        self.found.bind("<Button-1>", self.click)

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
        self.geometry("1020x420")
        self.file = None
        self.file_time = None  # (file on disk, its last change) that the table shows
        self.changed = False   # True = not saved yet
        self.saved = []        # lines of the file on disk
        self.undo_list = []    # older versions of the lines
        self.redo_list = []
        self.edit_window = None

        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="Hero").pack(side="left")
        self.hero_box = HeroBox(top, self.choose_hero)
        self.hero_box.pack(side="left", padx=6)
        ttk.Label(top, text="Voice of file").pack(side="left", padx=(12, 0))
        self.voice_box = ttk.Combobox(top, state="readonly", width=32)
        self.voice_box.pack(side="left", padx=6)
        self.voice_box.bind("<<ComboboxSelected>>", lambda event: self.change_voice())

        self.mute_button = ttk.Button(top, text="Mute", command=self.mute)
        self.mute_button.pack(side="right")

        bottom = ttk.Frame(self, padding=8)
        bottom.pack(side="bottom", fill="x")
        for text, command in [("Add", self.add), ("Edit", self.edit), ("Duplicate", self.duplicate), ("Delete", self.delete)]:
            ttk.Button(bottom, text=text, command=command).pack(side="left", padx=(0, 6))
        self.toggle_button = ttk.Button(bottom, text="Disable", command=self.toggle)
        self.toggle_button.pack(side="left")
        self.undo_button = ttk.Button(bottom, text="Undo", command=self.undo)
        self.undo_button.pack(side="left", padx=(12, 6))
        self.redo_button = ttk.Button(bottom, text="Redo", command=self.redo)
        self.redo_button.pack(side="left")
        self.bind("<Control-z>", lambda event: self.undo())
        self.bind("<Control-y>", lambda event: self.redo())
        self.save_button = ttk.Button(bottom, text="Save and apply", command=self.save)
        self.save_button.pack(side="left", padx=(12, 0))
        self.status = ttk.Label(bottom)
        self.status.pack(side="right")

        middle = ttk.Frame(self, padding=(8, 0))
        middle.pack(fill="both", expand=True)
        self.table = ttk.Treeview(middle, columns=COLUMNS, show="headings", selectmode="browse")
        for name, width in zip(COLUMNS, WIDTHS):
            self.table.heading(name, text=name, anchor="w")
            self.table.column(name, width=width, stretch=name == "reminder")
        bar = ttk.Scrollbar(middle, command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)
        self.table.tag_configure("bad", foreground="red")
        self.table.tag_configure("disabled", foreground="gray")
        self.table.bind("<<TreeviewSelect>>", lambda event: self.show_toggle())
        self.table.bind("<Double-1>", lambda event: self.table.identify_row(event.y) and self.edit())
        self.table.bind("<Delete>", lambda event: self.delete())
        self.table.focus_set()

        last = LAST_HERO.read_text(encoding="utf-8").strip() if LAST_HERO.exists() else ""
        if last in hero_list():
            self.hero_box.chosen = last
            app.state["hero"] = hero_id(last)
        self.hero_box.set(self.hero_box.chosen)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.update_window()

    def set_icon(self):
        """Icon of all windows and the taskbar. The .exe has the icon inside."""
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Dota2Reminder")  # not the Python icon in the taskbar
        icon = sys.executable if getattr(sys, "frozen", False) else str(app.ROOT / "icon.ico")
        try:
            self.iconbitmap(default=icon)  # all windows
            self.iconbitmap(icon)  # this window directly, for the taskbar
        except tk.TclError:  # icon file is missing
            pass

    def update_window(self):
        """Every half second: show the clock, and changes made in another editor."""
        self.hero_box["values"] = hero_list()
        clock = app.state["clock"]
        if clock is None:
            text = "Waiting for match..."
        else:
            minutes, seconds = divmod(abs(clock), 60)
            text = f"{'-' if clock < 0 else ''}{minutes:02}:{seconds:02}"
        muted = "MUTED   " if app.state["muted"] else ""
        self.status["text"] = f"{muted}{text}   uses {app.find_file(app.state['hero'])[0].name}"
        editing = self.edit_window and self.edit_window.winfo_exists()
        if not self.changed and not editing:  # never throw away unsaved work
            self.load_file()
        self.after(500, self.update_window)

    def choose_hero(self, name):
        """The app uses this hero at once. Return False if the user stays on the old one."""
        if not self.can_leave():
            return False
        app.state["hero"] = hero_id(name)
        LAST_HERO.write_text(name, encoding="utf-8")
        self.changed = False
        self.load_file()
        self.table.focus_set()
        return True

    def load_file(self):
        """Read the file, only if it is new or changed."""
        file_time = (app.state["hero"], app.find_file(app.state["hero"]))
        if file_time == self.file_time:
            return
        path = app.REMINDERS / f"{app.state['hero']}.txt"
        try:
            self.file = ReminderFile(path, file_time[1][0])
            self.file_time = file_time
        except (OSError, UnicodeDecodeError) as error:
            self.file = self.file_time = None
            self.status["text"] = f"Can not read {file_time[1][0].name}: {type(error).__name__}"
        self.saved = list(self.file.lines) if self.file else []
        self.undo_list.clear()
        self.redo_list.clear()
        self.show_file()

    def show_file(self):
        """Fill the table."""
        self.changed = bool(self.file) and self.file.lines != self.saved
        self.undo_button["state"] = "normal" if self.undo_list else "disabled"
        self.redo_button["state"] = "normal" if self.redo_list else "disabled"
        self.save_button["state"] = "normal" if self.changed else "disabled"
        self.title("Dota 2 reminders" + (" - not saved" if self.changed else ""))
        selected = self.table.selection()
        self.table.delete(*self.table.get_children())
        if not self.file:
            return
        for number, cells in self.file.rows.items():
            if number in self.file.disabled:
                tags = ["disabled"]
            else:
                tags = [] if self.is_good(self.file.lines[number]) else ["bad"]
            self.table.insert("", "end", iid=str(number), values=cells, tags=tags)
        if selected and self.table.exists(selected[0]):
            self.table.selection_set(selected[0])
        self.show_toggle()
        voices = voice_list()
        self.voice_box["values"] = voices[1:]
        voice = self.file.voice()
        self.voice_box.set(next((item for item in voices if voice_id(item) == voice), voice))

    def is_good(self, line):
        try:
            app.read_line(line.strip())
            return True
        except ValueError:
            return False

    def change(self, action, *values):
        """Change the table only. The file changes with Save and apply."""
        self.undo_list.append(list(self.file.lines))
        self.redo_list.clear()
        action(*values)
        self.show_file()

    def undo(self):
        self.go_back(self.undo_list, self.redo_list)

    def redo(self):
        self.go_back(self.redo_list, self.undo_list)

    def go_back(self, from_list, to_list):
        if from_list:
            to_list.append(self.file.lines)
            self.file.lines = from_list.pop()
            self.file.read_rows()
            self.show_file()

    def selected(self):
        """Line number of the selected row, or None."""
        return int(self.table.selection()[0]) if self.table.selection() else None

    def add(self):
        if self.file:
            self.edit_window = EditWindow(self, "Add reminder", ["", "00:00", "inf", "", "", "", ""],
                                          lambda cells: self.change(self.file.add, cells))

    def edit(self):
        number = self.selected()
        if number is not None:
            self.edit_window = EditWindow(self, "Edit reminder", self.file.rows[number],
                                          lambda cells: self.change(self.file.edit, number, cells))

    def show_toggle(self):
        """Text of the button fits the selected row."""
        disabled = self.file and self.selected() in self.file.disabled
        self.toggle_button["text"] = "Enable" if disabled else "Disable"

    def toggle(self):
        number = self.selected()
        if number is not None:
            self.change(self.file.toggle, number)

    def mute(self):
        """Works at once, for all sounds and speech. Reminders missed while muted are not played later."""
        app.state["muted"] = not app.state["muted"]
        self.mute_button["text"] = "Unmute" if app.state["muted"] else "Mute"

    def duplicate(self):
        number = self.selected()
        if number is not None:
            self.change(self.file.duplicate, number)
            self.table.selection_set(str(number + 1))  # ready to edit the copy

    def delete(self):
        number = self.selected()
        if number is not None:
            self.change(self.file.delete, number)

    def change_voice(self):
        if self.file:
            self.change(self.file.set_voice, voice_id(self.voice_box.get()))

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


if __name__ == "__main__":
    if not app.start_server():
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Dota 2 reminders", "Already running, or port is used by another program.")
        sys.exit()
    Window().mainloop()
