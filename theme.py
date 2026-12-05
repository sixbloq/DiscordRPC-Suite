"""Tema oscuro (estilo Discord) para tkinter/ttk, sin dependencias extra."""
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import common

BG = "#1e1f22"
PANEL = "#2b2d31"
FIELD = "#383a40"
FG = "#dbdee1"
MUTED = "#949ba4"
ACCENT = "#5865f2"
ACCENT_H = "#4752c4"
BORDER = "#43454b"
BTN = "#404249"
BTN_H = "#4e5058"
GREEN = "#3ba55d"
YELLOW = "#f0b232"
RED = "#f23f43"


def font_family():
    return "Segoe UI" if common.IS_WIN else None


def apply(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    root.configure(bg=BG)
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
        try:
            f = tkfont.nametofont(name)
            f.configure(size=10, **({"family": font_family()} if font_family() else {}))
        except tk.TclError:
            pass
    fam = font_family() or tkfont.nametofont("TkDefaultFont").actual("family")

    style.configure(".", background=BG, foreground=FG, fieldbackground=FIELD, bordercolor=BORDER,
                    darkcolor=BG, lightcolor=BG, troughcolor=PANEL, focuscolor=BG,
                    selectbackground=ACCENT, selectforeground="white", insertcolor=FG)
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=PANEL)
    style.configure("TLabel", background=BG, foreground=FG)
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Title.TLabel", font=(fam, 12, "bold"))

    style.configure("TButton", background=BTN, foreground=FG, borderwidth=0, relief="flat",
                    padding=(12, 6), focuscolor=BTN)
    style.map("TButton", background=[("active", BTN_H), ("disabled", PANEL)],
              foreground=[("disabled", MUTED)])
    style.configure("Accent.TButton", background=ACCENT, foreground="white", focuscolor=ACCENT)
    style.map("Accent.TButton", background=[("active", ACCENT_H), ("disabled", PANEL)])
    style.configure("Danger.TButton", background="#da373c", foreground="white", focuscolor="#da373c")
    style.map("Danger.TButton", background=[("active", "#a12828")])

    for w in ("TEntry", "TSpinbox", "TCombobox"):
        style.configure(w, fieldbackground=FIELD, foreground=FG, bordercolor=BORDER,
                        insertcolor=FG, padding=6, arrowcolor=FG)
        style.map(w, bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
                  darkcolor=[("focus", ACCENT)],
                  fieldbackground=[("readonly", FIELD), ("disabled", PANEL)],
                  foreground=[("disabled", MUTED)])
    style.configure("TCombobox", background=BTN, arrowsize=14)
    style.configure("TSpinbox", background=BTN, arrowsize=12)
    root.option_add("*TCombobox*Listbox.background", FIELD)
    root.option_add("*TCombobox*Listbox.foreground", FG)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", "white")
    root.option_add("*Menu.background", FIELD)
    root.option_add("*Menu.foreground", FG)
    root.option_add("*Menu.activeBackground", ACCENT)
    root.option_add("*Menu.activeForeground", "white")
    root.option_add("*Menu.borderWidth", 0)

    style.configure("TCheckbutton", background=BG, foreground=FG, focuscolor=BG,
                    indicatorbackground=FIELD, indicatorforeground="white",
                    upperbordercolor=BORDER, lowerbordercolor=BORDER)
    style.map("TCheckbutton", indicatorbackground=[("selected", ACCENT), ("active", BTN_H)],
              background=[("active", BG)])

    style.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 0, 0, 0))
    style.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(16, 8),
                    borderwidth=0, focuscolor=PANEL)
    style.map("TNotebook.Tab", background=[("selected", FIELD), ("active", BTN)],
              foreground=[("selected", "white"), ("active", FG)])

    style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG,
                    rowheight=28, borderwidth=0)
    style.configure("Treeview.Heading", background=FIELD, foreground=FG, relief="flat",
                    padding=(8, 6), font=(fam, 10, "bold"))
    style.map("Treeview", background=[("selected", ACCENT)], foreground=[("selected", "white")])
    style.map("Treeview.Heading", background=[("active", BTN)])

    style.configure("TLabelframe", background=BG, bordercolor=BORDER, relief="solid")
    style.configure("TLabelframe.Label", background=BG, foreground=MUTED, font=(fam, 10, "bold"))
    style.configure("TSeparator", background=BORDER)
    style.configure("Vertical.TScrollbar", background=FIELD, troughcolor=PANEL, arrowcolor=FG,
                    bordercolor=PANEL)
    style.map("Vertical.TScrollbar", background=[("active", BTN_H)])
    style.configure("TMenubutton", background=BTN, foreground=FG, padding=(12, 6), borderwidth=0,
                    arrowcolor=FG)
    style.map("TMenubutton", background=[("active", BTN_H)])


def dark_titlebar(win):
    """Barra de título oscura en Windows 10/11 (si falla, no pasa nada)."""
    if not common.IS_WIN:
        return
    try:
        import ctypes
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        val = ctypes.c_int(1)
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val),
                                                         ctypes.sizeof(val)) == 0:
                break
    except Exception:
        pass
