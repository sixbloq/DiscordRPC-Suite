"""Interfaz de configuración e instalación de Discord Rich Presence."""
import io
import json
import os
import subprocess
import sys
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

import autostart
import common
import engine
import netinfo
import theme

try:
    from PIL import Image, ImageColor, ImageDraw, ImageOps, ImageTk
    HAVE_PIL = True
except ImportError:
    HAVE_PIL = False

PORTAL_URL = "https://discord.com/developers/applications"

TEMPLATES = [
    ("Visual Studio Code", "code", "Programando", "en {app}"),
    ("Unity", "unity, unity hub", "Desarrollando", "en {app}"),
    ("VRChat", "vrchat", "En {app}", "{hora}"),
    ("Albion Online", "albion-online", "Jugando {app}", "CPU {cpu} · RAM {ram}"),
    ("OBS Studio", "obs, obs64", "Transmitiendo", "con {app}"),
    ("Wireshark", "wireshark", "Analizando tráfico", "en {app}"),
]


def dep_versions():
    from importlib.metadata import PackageNotFoundError, version
    out = {}
    for name in ("pypresence", "psutil", "Pillow"):
        try:
            out[name] = version(name)
        except PackageNotFoundError:
            out[name] = None
    return out


def center(win, parent):
    win.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - win.winfo_reqwidth()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - win.winfo_reqheight()) // 3
    win.geometry(f"+{max(0, x)}+{max(0, y)}")


# ---------------------------------------------------------------- diálogos
class Dialog(tk.Toplevel):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.configure(bg=theme.BG)
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.result = None
        self._parent = parent
        self._target = None

    def track(self, entry):
        entry.bind("<FocusIn>", lambda _e: setattr(self, "_target", entry), add="+")

    def var_bar(self, parent):
        bar = ttk.Frame(parent)
        ttk.Label(bar, text="Insertar variable:", style="Muted.TLabel").pack(side="left", padx=(0, 6))
        for name, _desc in engine.VARIABLES:
            ttk.Button(bar, text="{" + name + "}", padding=(6, 2),
                       command=lambda n=name: self._insert(n)).pack(side="left", padx=2)
        return bar

    def _insert(self, name):
        if self._target is not None:
            self._target.insert("insert", "{" + name + "}")
            self._target.focus_set()

    def run(self):
        theme.dark_titlebar(self)
        center(self, self._parent)
        self.bind("<Escape>", lambda _e: self.destroy())
        self.grab_set()
        self.wait_window()
        return self.result


class MessageDialog(Dialog):
    def __init__(self, parent, title, details="", state=""):
        super().__init__(parent, title)
        self.v_details = tk.StringVar(value=details)
        self.v_state = tk.StringVar(value=state)
        f = ttk.Frame(self, padding=16)
        f.grid()
        ttk.Label(f, text="Línea 1 (details)").grid(row=0, column=0, sticky="w", pady=5)
        e1 = ttk.Entry(f, textvariable=self.v_details, width=46)
        e1.grid(row=0, column=1, pady=5, padx=(10, 0))
        ttk.Label(f, text="Línea 2 (state)").grid(row=1, column=0, sticky="w", pady=5)
        e2 = ttk.Entry(f, textvariable=self.v_state, width=46)
        e2.grid(row=1, column=1, pady=5, padx=(10, 0))
        self.track(e1)
        self.track(e2)
        self._target = e1
        self.var_bar(f).grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 2))
        ttk.Label(f, text="Cada línea: entre 2 y 128 caracteres, o vacía.", style="Muted.TLabel"
                  ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(2, 10))
        b = ttk.Frame(f)
        b.grid(row=4, column=0, columnspan=2, sticky="e")
        ttk.Button(b, text="Cancelar", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(b, text="Aceptar", style="Accent.TButton", command=self._ok).pack(side="right")
        self.bind("<Return>", lambda _e: self._ok())
        e1.focus_set()
        self.run_ready = True

    def _ok(self):
        d, s = self.v_details.get().strip(), self.v_state.get().strip()
        for val in (d, s):
            if val and not (2 <= len(val) <= 128):
                messagebox.showwarning("Mensaje", "Cada línea debe tener entre 2 y 128 caracteres.", parent=self)
                return
        if not d and not s:
            messagebox.showwarning("Mensaje", "Escribe al menos una línea.", parent=self)
            return
        self.result = {"details": d, "state": s}
        self.destroy()


class ProcessPicker(Dialog):
    def __init__(self, parent):
        super().__init__(parent, "Procesos en ejecución")
        self.names = engine.process_display_names()
        self.q = tk.StringVar()
        f = ttk.Frame(self, padding=16)
        f.grid()
        ttk.Label(f, text="Elige uno o varios procesos (Ctrl o Mayús para varios).",
                  style="Muted.TLabel").grid(row=0, column=0, sticky="w")
        e = ttk.Entry(f, textvariable=self.q, width=40)
        e.grid(row=1, column=0, sticky="ew", pady=(8, 6))
        box = ttk.Frame(f)
        box.grid(row=2, column=0, sticky="nsew")
        self.lb = tk.Listbox(box, selectmode="extended", height=14, width=44, bg=theme.FIELD,
                             fg=theme.FG, selectbackground=theme.ACCENT, selectforeground="white",
                             highlightthickness=0, bd=0, activestyle="none")
        sb = ttk.Scrollbar(box, command=self.lb.yview)
        self.lb.config(yscrollcommand=sb.set)
        self.lb.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        b = ttk.Frame(f)
        b.grid(row=3, column=0, sticky="e", pady=(10, 0))
        ttk.Button(b, text="Cancelar", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(b, text="Usar seleccionados", style="Accent.TButton", command=self._ok).pack(side="right")
        self.q.trace_add("write", lambda *_: self._fill())
        self._fill()
        e.focus_set()

    def _fill(self):
        q = self.q.get().strip().lower()
        self.lb.delete(0, "end")
        for n in self.names:
            if q in n.lower():
                self.lb.insert("end", n)

    def _ok(self):
        self.result = [self.lb.get(i) for i in self.lb.curselection()]
        self.destroy()


class RuleDialog(Dialog):
    FIELDS = [("name", "Nombre"), ("match", "Procesos"), ("details", "Línea 1"), ("state", "Línea 2"),
              ("large_image", "Imagen grande"), ("large_text", "Texto imagen grande"),
              ("small_image", "Imagen pequeña"), ("small_text", "Texto imagen pequeña")]

    def __init__(self, parent, title, rule=None):
        super().__init__(parent, title)
        rule = rule or {}
        self.vars = {k: tk.StringVar(value=rule.get(k, "")) for k, _ in self.FIELDS}
        f = ttk.Frame(self, padding=16)
        f.grid()
        self.entries = {}
        for r, (k, label) in enumerate(self.FIELDS):
            ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", pady=4)
            e = ttk.Entry(f, textvariable=self.vars[k], width=44)
            e.grid(row=r, column=1, pady=4, padx=(10, 0))
            self.entries[k] = e
            if k in ("details", "state", "large_text", "small_text"):
                self.track(e)
        ttk.Button(f, text="Elegir…", command=self.pick).grid(row=1, column=2, padx=(8, 0))
        ttk.Label(f, text="Procesos: nombres separados por coma; admite * (por ejemplo: chrome*). "
                          "Sin distinguir mayúsculas ni .exe.",
                  style="Muted.TLabel", wraplength=470, justify="left"
                  ).grid(row=len(self.FIELDS), column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Label(f, text="Las imágenes vacías usan las de la pestaña General.", style="Muted.TLabel"
                  ).grid(row=len(self.FIELDS) + 1, column=0, columnspan=3, sticky="w")
        self.var_bar(f).grid(row=len(self.FIELDS) + 2, column=0, columnspan=3, sticky="w", pady=(8, 2))
        b = ttk.Frame(f)
        b.grid(row=len(self.FIELDS) + 3, column=0, columnspan=3, sticky="e", pady=(10, 0))
        ttk.Button(b, text="Cancelar", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(b, text="Aceptar", style="Accent.TButton", command=self._ok).pack(side="right")
        self._target = self.entries["details"]
        self.entries["name"].focus_set()

    def pick(self):
        if engine.psutil is None:
            messagebox.showwarning("Procesos", "Falta instalar psutil (Sistema > Instalar dependencias).",
                                   parent=self)
            return
        names = ProcessPicker(self).run()
        if names:
            cur = [t.strip() for t in self.vars["match"].get().split(",") if t.strip()]
            for n in names:
                if n.lower() not in [c.lower() for c in cur]:
                    cur.append(n)
            self.vars["match"].set(", ".join(cur))
            if not self.vars["name"].get().strip():
                base = names[0]
                self.vars["name"].set(base[:-4] if base.lower().endswith(".exe") else base)

    def _ok(self):
        rule = {k: v.get().strip() for k, v in self.vars.items()}
        if not rule["name"] or not rule["match"]:
            messagebox.showwarning("Regla", "El nombre y los procesos son obligatorios.", parent=self)
            return
        for k in ("details", "state"):
            if rule[k] and len(rule[k]) < 2:
                messagebox.showwarning("Regla", "Cada línea debe tener al menos 2 caracteres.", parent=self)
                return
        for k in ("details", "state", "large_text", "small_text"):
            if len(rule[k]) > 128:
                messagebox.showwarning("Regla", "Los textos admiten hasta 128 caracteres.", parent=self)
                return
        if not rule["details"] and not rule["state"]:
            messagebox.showwarning("Regla", "Escribe al menos una línea.", parent=self)
            return
        self.result = rule
        self.destroy()


# ---------------------------------------------------------------- vista previa
def _rounded(img, size, radius, circle=False):
    img = ImageOps.fit(img, (size, size))
    k = 4
    mask = Image.new("L", (size * k, size * k), 0)
    d = ImageDraw.Draw(mask)
    box = (0, 0, size * k - 1, size * k - 1)
    if circle:
        d.ellipse(box, fill=255)
    else:
        d.rounded_rectangle(box, radius=radius * k, fill=255)
    mask = mask.resize((size, size), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out


def compose_icon(large, small, want_small):
    """Imagen grande redondeada con la pequeña superpuesta abajo a la derecha."""
    bg = ImageColor.getrgb(theme.PANEL) + (255,)
    canvas = Image.new("RGBA", (92, 92), bg)
    if large is None:
        large = Image.new("RGBA", (80, 80), ImageColor.getrgb(theme.FIELD) + (255,))
    canvas.alpha_composite(_rounded(large, 80, 12), (0, 0))
    if want_small:
        ring = Image.new("RGBA", (34, 34), (0, 0, 0, 0))
        ImageDraw.Draw(ring).ellipse((0, 0, 33, 33), fill=bg)
        canvas.alpha_composite(ring, (58, 58))
        if small is None:
            small = Image.new("RGBA", (26, 26), ImageColor.getrgb(theme.BTN) + (255,))
        canvas.alpha_composite(_rounded(small, 26, 13, circle=True), (62, 62))
    return canvas


class PreviewCard(tk.Frame):
    def __init__(self, parent):
        fam = theme.font_family()
        f = lambda size, bold=False: (fam, size, "bold") if bold else (fam, size)  # noqa: E731
        super().__init__(parent, bg=theme.PANEL, highlightthickness=1, highlightbackground=theme.BORDER)
        self.head = tk.Label(self, text="Jugando a", bg=theme.PANEL, fg=theme.MUTED,
                             font=f(9, True), anchor="w")
        self.head.pack(fill="x", padx=14, pady=(12, 0))
        self.title = tk.Label(self, text="", bg=theme.PANEL, fg="white", font=f(11, True),
                              anchor="w", justify="left", wraplength=262)
        self.title.pack(fill="x", padx=14)
        self.body = tk.Frame(self, bg=theme.PANEL)
        self.body.pack(fill="x", padx=14, pady=(10, 6))
        self.icon = tk.Label(self.body, bg=theme.PANEL, bd=0)
        self.txt = tk.Frame(self.body, bg=theme.PANEL)
        kw = dict(bg=theme.PANEL, anchor="w", justify="left", wraplength=160)
        self.l1 = tk.Label(self.txt, fg="white", font=f(10, True), **kw)
        self.l2 = tk.Label(self.txt, fg=theme.FG, font=f(10), **kw)
        self.l3 = tk.Label(self.txt, fg=theme.MUTED, font=f(9), **kw)
        self.btns = tk.Frame(self, bg=theme.PANEL)
        self.btns.pack(fill="x", padx=14, pady=(2, 14))
        self._layout = None
        self._btn_key = None
        self._photo = None

    def show(self, app_name, act, icon_image, elapsed):
        self.title.config(text=app_name)
        details, state = act.get("details") or "", act.get("state") or ""
        buttons = tuple(b["label"] for b in act.get("buttons", []))
        layout = (icon_image is not None, bool(details), bool(state), bool(elapsed))
        if layout != self._layout:
            self._layout = layout
            for w in (self.icon, self.txt, self.l1, self.l2, self.l3):
                w.pack_forget()
            if layout[0]:
                self.icon.pack(side="left", padx=(0, 12))
            self.txt.pack(side="left", fill="x", expand=True)
            if layout[1]:
                self.l1.pack(fill="x")
            if layout[2]:
                self.l2.pack(fill="x")
            if layout[3]:
                self.l3.pack(fill="x")
        self.l1.config(text=details)
        self.l2.config(text=state)
        self.l3.config(text=elapsed)
        if icon_image is not None:
            self._photo = ImageTk.PhotoImage(icon_image)
            self.icon.config(image=self._photo)
        if buttons != self._btn_key:
            self._btn_key = buttons
            for w in self.btns.winfo_children():
                w.destroy()
            for label in buttons:
                tk.Label(self.btns, text=label, bg=theme.BTN, fg=theme.FG, pady=6,
                         font=(theme.font_family(), 10)).pack(fill="x", pady=3)


# ---------------------------------------------------------------- aplicación
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Discord Rich Presence")
        self.geometry("1020x700")
        self.minsize(980, 660)
        theme.apply(self)

        cfg = common.load_config()
        self.messages = [dict(m) for m in cfg["messages"]]
        self.rules = [dict(r) for r in cfg["rules"]]
        self.v = {
            "client_id": tk.StringVar(value=cfg["client_id"]),
            "large_image": tk.StringVar(value=cfg["large_image"]),
            "large_text": tk.StringVar(value=cfg["large_text"]),
            "small_image": tk.StringVar(value=cfg["small_image"]),
            "small_text": tk.StringVar(value=cfg["small_text"]),
            "interval": tk.StringVar(value=str(cfg["interval"])),
        }
        self.show_timer = tk.BooleanVar(value=cfg["show_timer"])
        self.enabled = tk.BooleanVar(value=cfg.get("enabled", True) is not False)
        btns = (cfg["buttons"] + [{}, {}])[:2]
        self.b = [{"label": tk.StringVar(value=x.get("label", "")),
                   "url": tk.StringVar(value=x.get("url", ""))} for x in btns]

        self.fetcher = netinfo.Fetcher()
        self.app_info = {"id": None, "name": None, "assets": {}, "error": None, "loading": False}
        self.img_cache, self.img_pending = {}, set()
        self.pinned = None
        self.prev_i = 0
        self.t0 = time.time()
        self._rot_at = self.t0
        self._pv_job = None
        self._info_job = None
        self._icon_key = None
        self._icon_img = None

        outer = ttk.Frame(self, padding=(16, 16, 16, 6))
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(0, weight=1)
        self.nb = ttk.Notebook(outer)
        self.nb.grid(row=0, column=0, sticky="nsew")
        self._tab_general()
        self._tab_messages()
        self._tab_rules()
        self._tab_system()
        self.nb.bind("<<NotebookTabChanged>>", lambda _e: self._unpin())

        right = ttk.Frame(outer, width=300)
        right.grid(row=0, column=1, sticky="n", padx=(16, 0))
        ttk.Label(right, text="Vista previa", style="Title.TLabel").pack(anchor="w", pady=(0, 8))
        self.card = PreviewCard(right)
        self.card.pack(fill="x")
        self.lbl_caption = ttk.Label(right, text="", style="Muted.TLabel", wraplength=290)
        self.lbl_caption.pack(anchor="w", pady=(8, 0))
        ttk.Label(right, text="Así lo ven los demás. Tú no ves tus propios botones en Discord.",
                  style="Muted.TLabel", wraplength=290, justify="left").pack(anchor="w", pady=(10, 0))
        if not HAVE_PIL:
            ttk.Label(right, text="Instala Pillow para ver las imágenes en la vista previa.",
                      foreground=theme.YELLOW, wraplength=290).pack(anchor="w", pady=(10, 0))

        bottom = ttk.Frame(self, padding=(16, 4, 16, 14))
        bottom.pack(fill="x")
        self.status = ttk.Label(bottom, text="", style="Muted.TLabel")
        self.status.pack(side="left")
        self.chk_enabled = ttk.Checkbutton(bottom, text="Presencia activa", variable=self.enabled,
                                           command=self.on_toggle_enabled)
        self.chk_enabled.pack(side="left", padx=(14, 0))
        ttk.Button(bottom, text="Guardar", style="Accent.TButton", command=self.save).pack(side="right")

        for var in self.v.values():
            var.trace_add("write", self.schedule_preview)
        for bv in self.b:
            for var in bv.values():
                var.trace_add("write", self.schedule_preview)
        self.show_timer.trace_add("write", self.schedule_preview)
        self.v["client_id"].trace_add("write", self.schedule_app_info)

        self.after(200, self.poll_fetch)
        self.after(1000, self.tick)
        self.request_app_info()
        self.refresh_status()
        self.refresh_preview()
        theme.dark_titlebar(self)

    # ------------------------------------------------------------ pestañas
    def _tab_general(self):
        f = ttk.Frame(self.nb, padding=18)
        self.nb.add(f, text="General")
        f.columnconfigure(1, weight=1)

        def hint(r, text):
            ttk.Label(f, text=text, style="Muted.TLabel", wraplength=430, justify="left"
                      ).grid(row=r, column=1, columnspan=2, sticky="w", padx=(12, 0))

        ttk.Label(f, text="Application ID").grid(row=0, column=0, sticky="w", pady=5)
        ttk.Entry(f, textvariable=self.v["client_id"]).grid(row=0, column=1, sticky="ew", padx=(12, 0), pady=5)
        ttk.Button(f, text="Developer Portal", command=lambda: webbrowser.open(PORTAL_URL)
                   ).grid(row=0, column=2, padx=(8, 0))
        self.lbl_app = ttk.Label(f, text="", style="Muted.TLabel", wraplength=430, justify="left")
        self.lbl_app.grid(row=1, column=1, columnspan=2, sticky="w", padx=(12, 0))

        ttk.Label(f, text="Imagen grande").grid(row=2, column=0, sticky="w", pady=(12, 5))
        self.cb_large = ttk.Combobox(f, textvariable=self.v["large_image"])
        self.cb_large.grid(row=2, column=1, columnspan=2, sticky="ew", padx=(12, 0), pady=(12, 5))
        hint(3, "Nombre de un asset de tu aplicación o una URL directa (https). "
                "Si el Application ID es válido, aquí aparecen tus assets.")
        ttk.Label(f, text="Texto imagen grande").grid(row=4, column=0, sticky="w", pady=5)
        ttk.Entry(f, textvariable=self.v["large_text"]).grid(row=4, column=1, columnspan=2, sticky="ew", padx=(12, 0), pady=5)
        ttk.Label(f, text="Imagen pequeña").grid(row=5, column=0, sticky="w", pady=5)
        self.cb_small = ttk.Combobox(f, textvariable=self.v["small_image"])
        self.cb_small.grid(row=5, column=1, columnspan=2, sticky="ew", padx=(12, 0), pady=5)
        ttk.Label(f, text="Texto imagen pequeña").grid(row=6, column=0, sticky="w", pady=5)
        ttk.Entry(f, textvariable=self.v["small_text"]).grid(row=6, column=1, columnspan=2, sticky="ew", padx=(12, 0), pady=5)

        ttk.Label(f, text="Cambiar mensaje cada").grid(row=7, column=0, sticky="w", pady=(14, 5))
        fr = ttk.Frame(f)
        fr.grid(row=7, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=(14, 5))
        ttk.Spinbox(fr, from_=15, to=3600, width=6, textvariable=self.v["interval"]).pack(side="left")
        ttk.Label(fr, text="  segundos (mínimo 15)", style="Muted.TLabel").pack(side="left")
        ttk.Checkbutton(f, text="Mostrar tiempo transcurrido", variable=self.show_timer
                        ).grid(row=8, column=1, columnspan=2, sticky="w", padx=(12, 0), pady=4)

        lf = ttk.LabelFrame(f, text="Botones (opcionales, máximo 2)", padding=10)
        lf.grid(row=9, column=0, columnspan=3, sticky="ew", pady=(14, 0))
        lf.columnconfigure(3, weight=1)
        for n, bv in enumerate(self.b):
            ttk.Label(lf, text=f"{n + 1}. Texto").grid(row=n, column=0, sticky="w", pady=4)
            ttk.Entry(lf, textvariable=bv["label"], width=16).grid(row=n, column=1, padx=8, pady=4)
            ttk.Label(lf, text="URL").grid(row=n, column=2, sticky="w")
            ttk.Entry(lf, textvariable=bv["url"]).grid(row=n, column=3, sticky="ew", padx=(8, 0), pady=4)

    def _tab_messages(self):
        f = ttk.Frame(self.nb, padding=18)
        self.nb.add(f, text="Mensajes")
        f.columnconfigure(0, weight=1)
        f.rowconfigure(1, weight=1)
        ttk.Label(f, text="Se muestran en orden, rotando cada intervalo. Selecciona uno para verlo en la vista previa.",
                  style="Muted.TLabel", wraplength=470).grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.tree = ttk.Treeview(f, columns=("d", "s"), show="headings", selectmode="browse")
        self.tree.heading("d", text="Línea 1")
        self.tree.heading("s", text="Línea 2")
        self.tree.column("d", width=200)
        self.tree.column("s", width=240)
        self.tree.grid(row=1, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", lambda _e: self.edit_msg())
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._pin("msg", self.tree))
        side = ttk.Frame(f)
        side.grid(row=1, column=1, sticky="n", padx=(12, 0))
        for text, cmd in (("Agregar", self.add_msg), ("Editar", self.edit_msg), ("Duplicar", self.dup_msg),
                          ("Eliminar", self.del_msg), ("Subir ↑", lambda: self.move_msg(-1)),
                          ("Bajar ↓", lambda: self.move_msg(1))):
            ttk.Button(side, text=text, command=cmd, width=10).pack(pady=3)
        vars_txt = "   ".join("{" + n + "} " + d.lower() for n, d in engine.VARIABLES)
        ttk.Label(f, text="Variables disponibles:  " + vars_txt, style="Muted.TLabel",
                  wraplength=470, justify="left").grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self.refresh_tree()

    def _tab_rules(self):
        f = ttk.Frame(self.nb, padding=18)
        self.nb.add(f, text="Reglas")
        f.columnconfigure(0, weight=1)
        f.rowconfigure(2, weight=1)
        ttk.Label(f, text="Cuando una de estas aplicaciones está abierta, reemplaza la rotación de mensajes. "
                          "Gana la primera de la lista que coincida, y el tiempo transcurrido cuenta desde "
                          "que se abrió la aplicación.",
                  style="Muted.TLabel", wraplength=470, justify="left").grid(row=0, column=0, columnspan=2,
                                                                              sticky="w", pady=(0, 8))
        top = ttk.Frame(f)
        top.grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 8))
        mb = ttk.Menubutton(top, text="Agregar desde plantilla")
        menu = tk.Menu(mb, tearoff=0, bg=theme.FIELD, fg=theme.FG, activebackground=theme.ACCENT,
                       activeforeground="white", bd=0)
        for name, match, d, s in TEMPLATES:
            menu.add_command(label=name, command=lambda n=name, m=match, d=d, s=s: self.add_template(n, m, d, s))
        mb["menu"] = menu
        mb.pack(side="left")
        if engine.psutil is None:
            ttk.Label(top, text="  Requiere psutil", foreground=theme.YELLOW).pack(side="left")

        self.rtree = ttk.Treeview(f, columns=("n", "m", "d", "s"), show="headings", selectmode="browse")
        for c, t, w in (("n", "Nombre", 120), ("m", "Procesos", 110), ("d", "Línea 1", 110), ("s", "Línea 2", 130)):
            self.rtree.heading(c, text=t)
            self.rtree.column(c, width=w)
        self.rtree.grid(row=2, column=0, sticky="nsew")
        self.rtree.bind("<Double-1>", lambda _e: self.edit_rule())
        self.rtree.bind("<<TreeviewSelect>>", lambda _e: self._pin("rule", self.rtree))
        side = ttk.Frame(f)
        side.grid(row=2, column=1, sticky="n", padx=(12, 0))
        for text, cmd in (("Agregar", self.add_rule), ("Editar", self.edit_rule), ("Duplicar", self.dup_rule),
                          ("Eliminar", self.del_rule), ("Subir ↑", lambda: self.move_rule(-1)),
                          ("Bajar ↓", lambda: self.move_rule(1))):
            ttk.Button(side, text=text, command=cmd, width=10).pack(pady=3)
        self.refresh_rules()

    def _tab_system(self):
        f = ttk.Frame(self.nb, padding=18)
        self.nb.add(f, text="Sistema")
        f.columnconfigure(1, weight=1)
        self.sys_labels = {}
        rows = (("deps", "Dependencias"), ("run", "Servicio"), ("conn", "Conexión con Discord"),
                ("now", "Mostrando ahora"), ("auto", "Inicio automático"))
        for r, (key, name) in enumerate(rows):
            ttk.Label(f, text=name + ":").grid(row=r, column=0, sticky="nw", pady=5)
            lbl = ttk.Label(f, text="", wraplength=330, justify="left")
            lbl.grid(row=r, column=1, sticky="w", padx=(12, 0), pady=5)
            self.sys_labels[key] = lbl
        self.btn_dep = ttk.Button(f, text="Instalar dependencias", command=self.install_dep)
        self.btn_dep.grid(row=0, column=2, padx=(8, 0))

        ttk.Separator(f).grid(row=5, column=0, columnspan=3, sticky="ew", pady=14)
        inst = ttk.LabelFrame(f, text="Instalación", padding=12)
        inst.grid(row=6, column=0, columnspan=3, sticky="ew")
        ttk.Label(inst, text="Guarda la configuración, activa el inicio automático e inicia el servicio.",
                  style="Muted.TLabel", wraplength=480).pack(anchor="w")
        row = ttk.Frame(inst)
        row.pack(anchor="w", pady=(10, 0))
        ttk.Button(row, text="Instalar e iniciar", style="Accent.TButton", command=self.install_all).pack(side="left")
        ttk.Button(row, text="Desinstalar", style="Danger.TButton", command=self.uninstall_all
                   ).pack(side="left", padx=8)

        man = ttk.LabelFrame(f, text="Control manual", padding=12)
        man.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(14, 0))
        for text, cmd in (("Iniciar", self.do_start), ("Detener", self.do_stop),
                          ("Activar inicio", self.do_auto_on), ("Quitar inicio", self.do_auto_off)):
            ttk.Button(man, text=text, command=cmd).pack(side="left", padx=(0, 6))
        tools = ttk.Frame(f)
        tools.grid(row=8, column=0, columnspan=3, sticky="w", pady=(14, 0))
        ttk.Button(tools, text="Ver registro", command=self.show_log).pack(side="left", padx=(0, 6))
        ttk.Button(tools, text="Exportar configuración…", command=self.export_config
                   ).pack(side="left", padx=(0, 6))
        ttk.Button(tools, text="Importar configuración…", command=self.import_config
                   ).pack(side="left", padx=(0, 6))
        ttk.Button(tools, text="Abrir carpeta de configuración", command=self.open_config_dir).pack(side="left")

    # ------------------------------------------------------------ mensajes y reglas
    def refresh_tree(self):
        self.tree.delete(*self.tree.get_children())
        for i, m in enumerate(self.messages):
            self.tree.insert("", "end", iid=str(i), values=(m.get("details", ""), m.get("state", "")))

    def refresh_rules(self):
        self.rtree.delete(*self.rtree.get_children())
        for i, r in enumerate(self.rules):
            self.rtree.insert("", "end", iid=str(i),
                              values=(r.get("name", ""), r.get("match", ""), r.get("details", ""), r.get("state", "")))

    @staticmethod
    def _sel(tree):
        s = tree.selection()
        return int(s[0]) if s else None

    def add_msg(self):
        r = MessageDialog(self, "Agregar mensaje").run()
        if r:
            self.messages.append(r)
            self.refresh_tree()
            self.schedule_preview()

    def edit_msg(self):
        i = self._sel(self.tree)
        if i is None:
            return
        m = self.messages[i]
        r = MessageDialog(self, "Editar mensaje", m.get("details", ""), m.get("state", "")).run()
        if r:
            self.messages[i] = r
            self.refresh_tree()
            self.tree.selection_set(str(i))
            self.schedule_preview()

    def dup_msg(self):
        i = self._sel(self.tree)
        if i is None:
            return
        self.messages.insert(i + 1, dict(self.messages[i]))
        self.refresh_tree()
        self.tree.selection_set(str(i + 1))
        self.schedule_preview()

    def del_msg(self):
        i = self._sel(self.tree)
        if i is not None:
            del self.messages[i]
            self.refresh_tree()
            self._unpin()

    def move_msg(self, d):
        i = self._sel(self.tree)
        if i is None or not 0 <= i + d < len(self.messages):
            return
        self.messages[i], self.messages[i + d] = self.messages[i + d], self.messages[i]
        self.refresh_tree()
        self.tree.selection_set(str(i + d))

    def add_rule(self):
        r = RuleDialog(self, "Agregar regla").run()
        if r:
            self.rules.append(r)
            self.refresh_rules()
            self.schedule_preview()

    def add_template(self, name, match, details, state):
        self.rules.append({"name": name, "match": match, "details": details, "state": state,
                           "large_image": "", "large_text": "", "small_image": "", "small_text": ""})
        self.refresh_rules()
        self.rtree.selection_set(str(len(self.rules) - 1))

    def edit_rule(self):
        i = self._sel(self.rtree)
        if i is None:
            return
        r = RuleDialog(self, "Editar regla", self.rules[i]).run()
        if r:
            self.rules[i] = r
            self.refresh_rules()
            self.rtree.selection_set(str(i))
            self.schedule_preview()

    def dup_rule(self):
        i = self._sel(self.rtree)
        if i is None:
            return
        copy = dict(self.rules[i])
        base = (copy.get("name") or "Regla").strip()
        copy["name"] = f"{base} (copia)"
        self.rules.insert(i + 1, copy)
        self.refresh_rules()
        self.rtree.selection_set(str(i + 1))
        self.schedule_preview()

    def del_rule(self):
        i = self._sel(self.rtree)
        if i is not None:
            del self.rules[i]
            self.refresh_rules()
            self._unpin()

    def move_rule(self, d):
        i = self._sel(self.rtree)
        if i is None or not 0 <= i + d < len(self.rules):
            return
        self.rules[i], self.rules[i + d] = self.rules[i + d], self.rules[i]
        self.refresh_rules()
        self.rtree.selection_set(str(i + d))

    # ------------------------------------------------------------ configuración
    def snapshot(self):
        """Configuración actual tal como está en pantalla (sin validar)."""
        try:
            interval = int(self.v["interval"].get())
        except ValueError:
            interval = 20
        cfg = {k: self.v[k].get().strip() for k in
               ("client_id", "large_image", "large_text", "small_image", "small_text")}
        buttons = []
        for bv in self.b:
            label, url = bv["label"].get().strip(), bv["url"].get().strip()
            if label or url:
                buttons.append({"label": label, "url": url})
        cfg.update(interval=interval, show_timer=self.show_timer.get(),
                   enabled=self.enabled.get() is not False,
                   messages=self.messages, rules=self.rules, buttons=buttons)
        return cfg

    def collect(self):
        """Devuelve (config, None) o (None, mensaje_de_error)."""
        cfg = self.snapshot()
        cid = cfg["client_id"]
        if cid and not (cid.isdigit() and 15 <= len(cid) <= 21):
            return None, "El Application ID debe ser un número de 17 a 20 dígitos."
        try:
            interval = int(self.v["interval"].get())
        except ValueError:
            return None, "El intervalo debe ser un número."
        if interval < 15:
            return None, "El intervalo mínimo es 15 segundos (límite de Discord)."
        if not self.messages:
            return None, "Agrega al menos un mensaje."
        for n, b in enumerate(cfg["buttons"], 1):
            if not b["label"] or not b["url"]:
                return None, f"Botón {n}: completa el texto y la URL."
            if len(b["label"]) > 32:
                return None, f"Botón {n}: el texto admite hasta 32 caracteres."
            if not b["url"].startswith(("http://", "https://")):
                return None, f"Botón {n}: la URL debe empezar con http:// o https://"
        return cfg, None

    def save(self, quiet=False):
        cfg, err = self.collect()
        if err:
            messagebox.showwarning("Configuración", err)
            return False
        try:
            common.save_config(cfg)
        except OSError as e:
            messagebox.showerror("Configuración", f"No se pudo guardar: {e}")
            return False
        if not quiet:
            self.set_status("Guardado. El servicio aplica los cambios en unos segundos.")
        return True

    def set_status(self, text):
        self.status.config(text=text)

    def on_toggle_enabled(self):
        want = self.enabled.get()
        if not self.save(quiet=True):
            self.enabled.set(not want)
            return
        if want:
            self.set_status("Presencia activada. El servicio lo aplica en unos segundos.")
        else:
            self.set_status("Presencia pausada. El servicio la reanuda al reactivarla.")

    # ------------------------------------------------------------ respaldo
    def export_config(self):
        path = filedialog.asksaveasfilename(
            parent=self, title="Exportar configuración", defaultextension=".json",
            initialfile="discord-rpc-config.json",
            filetypes=[("Configuración JSON", "*.json"), ("Todos los archivos", "*.*")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.snapshot(), f, indent=2, ensure_ascii=False)
        except OSError as e:
            messagebox.showerror("Exportar", f"No se pudo guardar el archivo:\n{e}", parent=self)
            return
        self.set_status(f"Configuración exportada a {path}")

    def import_config(self):
        path = filedialog.askopenfilename(
            parent=self, title="Importar configuración",
            filetypes=[("Configuración JSON", "*.json"), ("Todos los archivos", "*.*")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            messagebox.showerror("Importar", f"No se pudo leer el archivo:\n{e}", parent=self)
            return
        if not isinstance(data, dict):
            messagebox.showerror("Importar", "El archivo no contiene una configuración válida.",
                                 parent=self)
            return
        if not messagebox.askyesno(
                "Importar", "Se reemplazarán los mensajes, reglas y ajustes actuales.\n¿Continuar?",
                parent=self):
            return
        cfg = json.loads(json.dumps(common.DEFAULT_CONFIG))
        for k in cfg:
            if k in data:
                cfg[k] = data[k]
        self.apply_config(cfg)
        if self.save(quiet=True):
            self.set_status("Configuración importada y guardada.")

    @staticmethod
    def _dict_list(value):
        return [dict(x) for x in value if isinstance(x, dict)] if isinstance(value, list) else []

    def apply_config(self, cfg):
        for k in ("client_id", "large_image", "large_text", "small_image", "small_text"):
            self.v[k].set(str(cfg.get(k) or ""))
        try:
            interval = int(cfg.get("interval") or 20)
        except (TypeError, ValueError):
            interval = 20
        self.v["interval"].set(str(interval))
        self.show_timer.set(bool(cfg.get("show_timer", True)))
        self.enabled.set(bool(cfg.get("enabled", True)))
        self.messages = self._dict_list(cfg.get("messages"))
        self.rules = self._dict_list(cfg.get("rules"))
        btns = (self._dict_list(cfg.get("buttons")) + [{}, {}])[:2]
        for bv, x in zip(self.b, btns):
            bv["label"].set(str(x.get("label") or ""))
            bv["url"].set(str(x.get("url") or ""))
        self.refresh_tree()
        self.refresh_rules()
        self._unpin()

    # ------------------------------------------------------------ vista previa
    def _pin(self, kind, tree):
        i = self._sel(tree)
        self.pinned = (kind, i) if i is not None else None
        self.schedule_preview()

    def _unpin(self):
        self.pinned = None
        self.schedule_preview()

    def schedule_preview(self, *_):
        if self._pv_job:
            self.after_cancel(self._pv_job)
        self._pv_job = self.after(120, self.refresh_preview)

    def resolve_url(self, value):
        v = (value or "").strip()
        if not v:
            return None
        if v.startswith(("http://", "https://")):
            return v
        cid = self.v["client_id"].get().strip()
        aid = self.app_info["assets"].get(v) if self.app_info["id"] == cid else None
        return f"{netinfo.CDN}/app-assets/{cid}/{aid}.png" if aid else None

    def get_image(self, value):
        url = self.resolve_url(value)
        if not url or not HAVE_PIL:
            return None, url
        if url in self.img_cache:
            return (self.img_cache[url] or None), url
        if url not in self.img_pending:
            self.img_pending.add(url)
            self.fetcher.image(url, url)
        return None, url

    def refresh_preview(self):
        self._pv_job = None
        cfg = self.snapshot()
        msgs = cfg["messages"] or [{}]
        rule = None
        if self.pinned and self.pinned[0] == "rule" and self.pinned[1] < len(self.rules):
            rule = self.rules[self.pinned[1]]
            msg = {"details": rule.get("details"), "state": rule.get("state")}
            caption = f"Regla: {rule.get('name', '')}"
        elif self.pinned and self.pinned[0] == "msg" and self.pinned[1] < len(msgs):
            msg = msgs[self.pinned[1]]
            caption = f"Mensaje {self.pinned[1] + 1} de {len(msgs)}"
        else:
            idx = self.prev_i % len(msgs)
            msg = msgs[idx]
            caption = f"Mensaje {idx + 1} de {len(msgs)}" + (" (rotando)" if len(msgs) > 1 else "")
        if not self.enabled.get():
            caption += " · presencia pausada"
        self.lbl_caption.config(text=caption)

        eff = engine.effective_cfg(cfg, rule)
        ctx = engine.build_context(rule.get("name") if rule else "")
        act = engine.build_activity(eff, msg, self.t0, ctx)
        name = self.app_info["name"] if self.app_info["id"] == cfg["client_id"] and self.app_info["name"] \
            else "tu aplicación"
        self.card.head.config(text="Jugando a")

        icon = None
        if HAVE_PIL and (eff.get("large_image") or "").strip():
            large, lurl = self.get_image(eff.get("large_image"))
            want_small = bool((eff.get("small_image") or "").strip())
            small, surl = self.get_image(eff.get("small_image")) if want_small else (None, None)
            key = (lurl, surl, large is not None, small is not None, want_small)
            if key != self._icon_key:
                self._icon_key = key
                self._icon_img = compose_icon(large, small, want_small)
            icon = self._icon_img
        self.card.show(name, act, icon, self._elapsed() if "start" in act else "")

    def _elapsed(self):
        s = int(time.time() - self.t0)
        h, rem = divmod(s, 3600)
        m, sec = divmod(rem, 60)
        return (f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}") + " transcurrido"

    def tick(self):
        if (not self.pinned and len(self.messages) > 1
                and time.time() - self._rot_at >= self._interval_seconds()):
            self._rot_at = time.time()
            self.prev_i = (self.prev_i + 1) % len(self.messages)
        self.refresh_preview()
        self.after(1000, self.tick)

    def _interval_seconds(self):
        try:
            return max(15, int(self.v["interval"].get()))
        except ValueError:
            return 20

    # ------------------------------------------------------------ datos de Discord (opcional)
    def schedule_app_info(self, *_):
        if self._info_job:
            self.after_cancel(self._info_job)
        self._info_job = self.after(800, self.request_app_info)

    def request_app_info(self):
        self._info_job = None
        cid = self.v["client_id"].get().strip()
        if cid.isdigit() and 15 <= len(cid) <= 21:
            if self.app_info["id"] != cid or self.app_info["error"] == "offline":
                self.app_info = {"id": cid, "name": None, "assets": {}, "error": None, "loading": True}
                self.fetcher.app_info(cid)
        else:
            self.app_info = {"id": None, "name": None, "assets": {}, "error": None, "loading": False}
        self.update_app_label()

    def update_app_label(self):
        i = self.app_info
        cid = self.v["client_id"].get().strip()
        if not cid:
            text, color = "", theme.MUTED
        elif i["id"] != cid:
            text, color = "El Application ID debe ser un número de 17 a 20 dígitos.", theme.MUTED
        elif i["loading"]:
            text, color = "Consultando Discord…", theme.MUTED
        elif i["error"] == "notfound":
            text, color = "⚠ No se encontró una aplicación con ese ID.", theme.YELLOW
        elif i["error"]:
            text, color = "No se pudo consultar Discord (¿sin conexión?). La vista previa no mostrará tus imágenes.", theme.MUTED
        else:
            n = len(i["assets"])
            text = f"✓ {i['name'] or 'Aplicación'} · {n} asset{'s' if n != 1 else ''} disponible{'s' if n != 1 else ''}"
            color = theme.GREEN
        self.lbl_app.config(text=text, foreground=color)
        names = sorted(i["assets"]) if i["id"] == cid else []
        self.cb_large.config(values=names)
        self.cb_small.config(values=names)

    def poll_fetch(self):
        try:
            while True:
                kind, key, data = self.fetcher.q.get_nowait()
                if kind == "app":
                    if key == self.v["client_id"].get().strip():
                        data["loading"] = False
                        self.app_info = data
                        self.update_app_label()
                        self._icon_key = None
                elif kind == "img":
                    self.img_pending.discard(key)
                    img = False
                    if data and HAVE_PIL:
                        try:
                            img = Image.open(io.BytesIO(data)).convert("RGBA")
                        except Exception:
                            img = False
                    self.img_cache[key] = img
                    self._icon_key = None
                self.schedule_preview()
        except Exception:
            pass
        self.after(250, self.poll_fetch)

    # ------------------------------------------------------------ sistema
    def refresh_status(self):
        L = self.sys_labels
        deps = dep_versions()
        missing = [k for k, v in deps.items() if not v]
        L["deps"].config(
            text="  ·  ".join(f"{k} {v}" if v else f"{k} (falta)" for k, v in deps.items()),
            foreground=theme.YELLOW if missing else theme.FG)
        if missing:
            self.btn_dep.grid()
        else:
            self.btn_dep.grid_remove()

        pid = common.running_pid()
        L["run"].config(text=f"● Activo (PID {pid})" if pid else "○ Detenido",
                        foreground=theme.GREEN if pid else theme.MUTED)
        st = common.read_status() if pid else None
        conn, color, now = "—", theme.MUTED, "—"
        if pid and st:
            s = st.get("status")
            ago = int(max(0, time.time() - st.get("updated", 0)))
            if s == "connected":
                conn, color = f"● Conectado · última actualización hace {ago} s", theme.GREEN
                parts = [x for x in (st.get("details"), st.get("state")) if x]
                now = " · ".join(parts) or "(solo imágenes)"
                if st.get("rule"):
                    now += f"   [regla: {st['rule']}]"
            elif s == "waiting_discord":
                conn, color = "◐ Esperando a Discord. Ábrelo y se conecta solo.", theme.YELLOW
            elif s == "waiting_config":
                conn, color = "◐ Falta el Application ID. Guárdalo en la pestaña General.", theme.YELLOW
            elif s == "paused":
                conn, color = "⏸ Presencia pausada. Actívala abajo con «Presencia activa».", theme.MUTED
            elif s == "error":
                conn, color = f"● Error: {st.get('error', '')}", theme.RED
        elif pid:
            conn = "Iniciando…"
        L["conn"].config(text=conn, foreground=color)
        L["now"].config(text=now)
        if autostart.supported():
            on = autostart.is_enabled()
            L["auto"].config(text="Activado" if on else "Desactivado",
                             foreground=theme.GREEN if on else theme.MUTED)
        else:
            L["auto"].config(text="No disponible en este sistema")
        self.after(2000, self.refresh_status)

    def install_dep(self):
        self.set_status("Instalando dependencias…")
        self.update_idletasks()
        req = os.path.join(common.PROJECT_DIR, "requirements.txt")
        p = subprocess.run([sys.executable, "-m", "pip", "install", "-r", req], capture_output=True, text=True)
        if p.returncode == 0:
            self.set_status("Dependencias instaladas. Cierra y vuelve a abrir la interfaz.")
        else:
            err = (p.stderr or p.stdout).strip()
            if "externally-managed-environment" in err:
                err = ("Este Python está gestionado por el sistema y no permite instalar paquetes.\n"
                       "Abre la aplicación con run_linux.sh (usa .venv) y vuelve a intentarlo.")
            messagebox.showerror("pip", err[-800:])
            self.set_status("")

    def _result(self, res):
        ok, msg = res
        self.set_status(msg)
        if not ok:
            messagebox.showwarning("Servicio", msg)

    def _need_pypresence(self):
        if not dep_versions()["pypresence"]:
            messagebox.showwarning("Servicio", "Falta instalar pypresence (Sistema > Instalar dependencias).")
            return True
        return False

    def do_start(self):
        if self._need_pypresence():
            return
        self.set_status("Iniciando…")
        self.update_idletasks()
        self._result(common.start_daemon())

    def do_stop(self):
        self._result(common.stop_daemon())

    def do_auto_on(self):
        try:
            autostart.enable()
            self.set_status("Inicio automático activado.")
        except Exception as e:
            messagebox.showerror("Inicio automático", str(e))

    def do_auto_off(self):
        autostart.disable()
        self.set_status("Inicio automático desactivado.")

    def install_all(self):
        if self._need_pypresence() or not self.save(quiet=True):
            return
        try:
            autostart.enable()
        except Exception as e:
            messagebox.showerror("Inicio automático", str(e))
            return
        ok, msg = common.start_daemon()
        self.set_status("Instalado: inicia con el sistema. " + msg)
        if not ok:
            messagebox.showwarning("Servicio", msg)

    def uninstall_all(self):
        if messagebox.askyesno("Desinstalar", "¿Detener el servicio y quitar el inicio automático?"):
            common.stop_daemon()
            autostart.disable()
            self.set_status("Desinstalado. Tu configuración se conserva.")

    def show_log(self):
        win = tk.Toplevel(self)
        win.configure(bg=theme.BG)
        win.title("Registro")
        win.geometry("680x360")
        t = tk.Text(win, wrap="word", bg=theme.PANEL, fg=theme.FG, insertbackground=theme.FG,
                    relief="flat", bd=0, padx=10, pady=8)
        sb = ttk.Scrollbar(win, command=t.yview)
        t.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        try:
            with open(common.LOG_PATH, encoding="utf-8", errors="replace") as f:
                t.insert("end", "".join(f.readlines()[-200:]) or "(vacío)")
        except OSError:
            t.insert("end", "(todavía no hay registro)")
        t.config(state="disabled")
        t.see("end")
        theme.dark_titlebar(win)

    def open_config_dir(self):
        try:
            if common.IS_WIN:
                os.startfile(common.CONFIG_DIR)
            else:
                subprocess.Popen(["xdg-open", common.CONFIG_DIR],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            messagebox.showinfo("Carpeta", f"{common.CONFIG_DIR}\n\n({e})")


if __name__ == "__main__":
    App().mainloop()
