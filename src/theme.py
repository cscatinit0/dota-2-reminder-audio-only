"""Colors and style of the window: night blue, teal and gold, like Oracle."""
import ctypes
from tkinter import ttk

BACK = "#0c1522"      # window
PANEL = "#111f30"     # table, fields
STRIPE = "#15263a"    # every second row
LINE = "#26405a"      # borders
TEXT = "#dce8ea"
DIM = "#7f95a5"       # help, disabled rows
GOLD = "#dcb765"
TEAL = "#63dfe4"
SELECTED = "#1d5563"
RED = "#ff7a70"
FONT = ("Segoe UI", 10)
TITLE_FONT = ("Palatino Linotype", 20, "bold")
CLOCK_FONT = ("Segoe UI Semibold", 22)


def use(window):
    """Set the style of all widgets. Call it before making them."""
    window.configure(background=BACK)
    style = ttk.Style(window)
    style.theme_use("clam")  # the Windows theme can not change its colors
    style.configure(".", background=BACK, foreground=TEXT, font=FONT, bordercolor=LINE, lightcolor=PANEL, darkcolor=PANEL,
                    troughcolor=BACK, fieldbackground=PANEL, insertcolor=TEXT, arrowcolor=GOLD,
                    selectbackground=SELECTED, selectforeground=TEXT, focuscolor=LINE)
    style.configure("Dim.TLabel", foreground=DIM)

    style.configure("TButton", background=STRIPE, lightcolor=STRIPE, darkcolor=STRIPE, padding=(12, 5), width=0)
    add_colors(style, "TButton", "#1f3b52", TEXT)
    style.configure("Gold.TButton", background=GOLD, foreground=BACK, bordercolor=GOLD, lightcolor=GOLD, darkcolor=GOLD)
    add_colors(style, "Gold.TButton", "#f0d28a", BACK)
    style.configure("Red.TButton", background="#5a2730", bordercolor=RED, lightcolor="#5a2730", darkcolor="#5a2730")
    add_colors(style, "Red.TButton", "#74323d", TEXT)

    for name in ["TCombobox", "TSpinbox", "TEntry"]:
        style.configure(name, padding=4, background=STRIPE)
        style.map(name, bordercolor=[("focus", TEAL)], lightcolor=[("focus", PANEL)], background=[("active", "#1f3b52")],
                  fieldbackground=[("readonly", PANEL)], foreground=[("readonly", TEXT)],
                  selectbackground=[("readonly", PANEL)], selectforeground=[("readonly", TEXT)])
    # opened list of a combobox
    for option, color in [("background", PANEL), ("foreground", TEXT), ("selectBackground", SELECTED), ("selectForeground", "#ffffff")]:
        window.option_add(f"*TCombobox*Listbox.{option}", color)

    style.configure("Treeview", background=PANEL, rowheight=28, borderwidth=0)
    style.map("Treeview", background=[("selected", SELECTED)], foreground=[("selected", "#ffffff")])
    style.configure("Treeview.Heading", background=BACK, foreground=GOLD, font=("Segoe UI Semibold", 10), padding=(6, 6),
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


def dark_title(window):
    """Dark title bar. Call it while the window is hidden. Old Windows versions ignore it."""
    window.update_idletasks()
    on = ctypes.c_int(1)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(int(window.wm_frame(), 16)), 20, ctypes.byref(on), 4)
