"""Colors and style of the window: night blue, teal and gold, like Oracle."""
import ctypes
import tkinter as tk
from tkinter import ttk

BACK = "#0c1522"      # window
PANEL = "#111f30"     # table, fields
STRIPE = "#15263a"    # every second row
LINE = "#26405a"      # borders
TEXT = "#dce8ea"
DIM = "#7f95a5"       # help
FAINT = "#546879"     # disabled and ended rules
DAY_TITLE = "#fff0bf"  # gold is too dark on the day banner
GOLD = "#dcb765"
TEAL = "#63dfe4"
SELECTED = "#1d5563"
RED = "#ff7a70"
# Consolas is part of Windows. Its license does not allow to put the font file in the project or the .exe
FONT = ("Consolas", 12)
TITLE_FONT = ("Consolas", 22, "bold")
CAPTION_FONT = ("Consolas", 10, "bold")
OTHERS = 0.7          # how much the rows of the other team and the other roles fade
GLOW_STEPS = 16       # from full light to normal, one step per tick of the window


def use(window):
    """Set the style of all widgets. Call it before making them."""
    window.configure(background=BACK)
    style = ttk.Style(window)
    style.theme_use("clam")  # the Windows theme can not change its colors
    window.tk.call("font", "configure", "TkTextFont", "-family", FONT[0], "-size", FONT[1])  # fields and their lists
    style.configure(".", background=BACK, foreground=TEXT, font=FONT, bordercolor=LINE, lightcolor=PANEL, darkcolor=PANEL,
                    troughcolor=BACK, fieldbackground=PANEL, insertcolor=TEXT, arrowcolor=GOLD,
                    selectbackground=SELECTED, selectforeground=TEXT, focuscolor=LINE)
    style.configure("Dim.TLabel", foreground=DIM)

    style.configure("TButton", background=STRIPE, lightcolor=STRIPE, darkcolor=STRIPE, padding=(12, 5), width=0)
    add_colors(style, "TButton", "#1f3b52", TEXT)
    style.configure("Icon.TButton", padding=(9, 6))
    style.configure("Gold.TButton", padding=(9, 6), background=GOLD, foreground=BACK, bordercolor=GOLD, lightcolor=GOLD, darkcolor=GOLD)
    add_colors(style, "Gold.TButton", "#f0d28a", BACK)
    style.configure("Red.TButton", padding=(9, 6), background="#5a2730", bordercolor=RED, lightcolor="#5a2730", darkcolor="#5a2730")
    add_colors(style, "Red.TButton", "#74323d", TEXT)

    for name in ["TCombobox", "TSpinbox", "TEntry"]:
        style.configure(name, padding=4, background=STRIPE)
        style.map(name, bordercolor=[("focus", TEAL)], lightcolor=[("focus", PANEL)], background=[("active", "#1f3b52")],
                  fieldbackground=[("readonly", PANEL)], foreground=[("readonly", TEXT)],
                  selectbackground=[("readonly", PANEL)], selectforeground=[("readonly", TEXT)])
    # opened list of a combobox
    for option, color in [("background", PANEL), ("foreground", TEXT), ("selectBackground", SELECTED), ("selectForeground", "#ffffff")]:
        window.option_add(f"*TCombobox*Listbox.{option}", color)

    style.configure("Treeview", background=PANEL, rowheight=32, borderwidth=0)
    style.layout("Treeview.Item", [("Treeitem.padding", {"sticky": "nswe", "children": [("Treeitem.image", {"sticky": ""})]})])
    style.configure("Treeview.Item", padding=(8, 0, 0, 0))  # checkboxes exactly below the one in the header
    style.map("Treeview", background=[], foreground=[])  # the tags of add_row_colors do it
    style.configure("Treeview.Heading", background=BACK, foreground=GOLD, font=("Consolas", 12, "bold"), padding=(6, 6, 0, 6),
                    bordercolor=LINE, lightcolor=BACK, darkcolor=BACK)
    style.map("Treeview.Heading", background=[("active", STRIPE)])

    for name in ["Vertical.TScrollbar", "Horizontal.TScrollbar"]:
        style.configure(name, background=LINE, bordercolor=BACK, lightcolor=LINE, darkcolor=LINE, gripcount=0, arrowsize=12)
        style.map(name, background=[("active", SELECTED)])


LIST_COLORS = {"background": PANEL, "foreground": TEXT, "selectbackground": SELECTED, "selectforeground": "#ffffff"}


def add_colors(style, name, hover, text):
    """Colors of a button under the mouse, and when it can not be pressed."""
    off = [("disabled", BACK)]
    style.map(name, background=off + [("active", hover)], lightcolor=off + [("active", hover)], darkcolor=off + [("active", hover)],
              bordercolor=[("disabled", STRIPE), ("focus", TEAL)], foreground=[("disabled", "#4a6072"), ("active", text)])


def mix(color, other, part):
    """Color between two colors. part 0 = color, 1 = other."""
    pairs = zip(bytes.fromhex(color[1:]), bytes.fromhex(other[1:]))
    return "#" + "".join(f"{round(a + (b - a) * part):02x}" for a, b in pairs)


def add_row_colors(table):
    """Tags for the rows of a table. If a row has more tags, the first one here wins."""
    for step in range(1, GLOW_STEPS + 1):  # glow16 = full gold light
        part = step / GLOW_STEPS
        for name, back, text in [("glow", PANEL, TEXT), ("glow_selected", SELECTED, "#ffffff")]:
            table.tag_configure(f"{name}{step}", background=mix(back, GOLD, part), foreground=mix(text, BACK, min(1, part * 1.6)))
    table.tag_configure("selected", background=SELECTED, foreground="#ffffff")
    table.tag_configure("selected_dim", background=SELECTED, foreground="#8fa9b3")
    # rules of the other team or another role: the whole row fades. Their icons are pictures that let 30% through
    table.tag_configure("selected_other", background=SELECTED, foreground=mix("#ffffff", SELECTED, OTHERS))
    table.tag_configure("other", background=BACK, foreground=mix(TEXT, BACK, OTHERS))
    table.tag_configure("stripe", background=STRIPE)
    table.tag_configure("bad", foreground=RED)
    table.tag_configure("disabled", foreground=FAINT)
    table.tag_configure("ended", foreground=FAINT)


class Tip:
    """Small text under a button while the mouse is on it, because the buttons show only icons."""

    def __init__(self, button, text=""):
        self.button = button
        self.text = text  # empty = text of the button
        self.window = self.timer = None
        button.bind("<Enter>", self.wait, add=True)
        button.bind("<Leave>", self.hide, add=True)
        button.bind("<ButtonPress>", self.hide, add=True)

    def wait(self, event=None):
        self.hide()
        self.timer = self.button.after(400, self.show)

    def show(self):
        self.window = tk.Toplevel(self.button, background=GOLD)
        self.window.overrideredirect(True)
        tk.Label(self.window, text=self.text or self.button["text"], background=PANEL, foreground=TEXT, font=("Consolas", 11), padx=7, pady=3).pack(padx=1, pady=1)
        self.window.update_idletasks()
        x = min(self.button.winfo_rootx(), self.button.winfo_toplevel().winfo_rootx() + self.button.winfo_toplevel().winfo_width() - self.window.winfo_reqwidth())
        self.window.geometry(f"+{x}+{self.button.winfo_rooty() + self.button.winfo_height() + 4}")

    def hide(self, event=None):
        if self.timer:
            self.button.after_cancel(self.timer)
        if self.window:
            self.window.destroy()
        self.window = self.timer = None


def dark_title(window):
    """Dark title bar. Call it while the window is hidden. Old Windows versions ignore it."""
    window.update_idletasks()
    on = ctypes.c_int(1)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(window.wm_frame(), 16)), 20, ctypes.byref(on), 4)
