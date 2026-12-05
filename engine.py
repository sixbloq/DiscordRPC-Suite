"""Lógica compartida por el servicio y la vista previa: variables, reglas por
aplicación y construcción de la actividad. No importa pypresence."""
import datetime
import fnmatch
import re
import time

try:
    import psutil
except ImportError:  # las reglas y algunas variables quedan deshabilitadas
    psutil = None

DAYS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

VARIABLES = [
    ("hora", "Hora actual (HH:MM)"),
    ("fecha", "Fecha (DD/MM/AAAA)"),
    ("dia", "Día de la semana"),
    ("app", "Nombre de la regla activa"),
    ("uptime", "Tiempo que lleva encendido el equipo"),
    ("cpu", "Uso de CPU"),
    ("ram", "Uso de RAM"),
]

IMAGE_KEYS = ("large_image", "large_text", "small_image", "small_text")


def prime():
    """La primera lectura de CPU siempre da 0: se hace una vez al iniciar."""
    if psutil:
        try:
            psutil.cpu_percent(None)
        except Exception:
            pass


def fmt_duration(seconds):
    seconds = int(max(0, seconds))
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    if d:
        return f"{d}d {h}h"
    if h:
        return f"{h}h {m}m"
    return f"{m}m"


def build_context(app=""):
    now = datetime.datetime.now()
    ctx = {
        "hora": now.strftime("%H:%M"),
        "fecha": now.strftime("%d/%m/%Y"),
        "dia": DAYS[now.weekday()],
        "app": app or "",
        "uptime": "",
        "cpu": "",
        "ram": "",
    }
    if psutil:
        try:
            ctx["uptime"] = fmt_duration(time.time() - psutil.boot_time())
            ctx["cpu"] = f"{psutil.cpu_percent(None):.0f}%"
            ctx["ram"] = f"{psutil.virtual_memory().percent:.0f}%"
        except Exception:
            pass
    return ctx


_VAR = re.compile(r"\{(\w+)\}")


def render(text, ctx):
    """Reemplaza {variables} conocidas; deja intacto lo que no reconoce."""
    return _VAR.sub(lambda m: ctx.get(m.group(1), m.group(0)), text or "")


def txt(value):
    """Discord exige entre 2 y 128 caracteres en details/state."""
    value = (value or "").strip()
    return value[:128] if len(value) >= 2 else None


def build_activity(cfg, msg, start, ctx):
    kw = {
        "details": txt(render(msg.get("details"), ctx)),
        "state": txt(render(msg.get("state"), ctx)),
    }
    for key in IMAGE_KEYS:
        v = (cfg.get(key) or "").strip()
        if v:
            kw[key] = render(v, ctx) if key.endswith("_text") else v
    for key in ("large_text", "small_text"):
        if key in kw:
            kw[key] = kw[key][:128] if len(kw[key]) >= 2 else None
            if kw[key] is None:
                del kw[key]
    if cfg.get("show_timer") and start:
        kw["start"] = int(start)
    buttons = []
    for b in (cfg.get("buttons") or [])[:2]:
        label = (b.get("label") or "").strip()[:32]
        url = (b.get("url") or "").strip()
        if label and url.startswith(("http://", "https://")):
            buttons.append({"label": label, "url": url})
    if buttons:
        kw["buttons"] = buttons
    return kw


# ---------------------------------------------------------------- reglas por aplicación
def _norm(name):
    n = (name or "").strip().lower()
    return n[:-4] if n.endswith(".exe") else n


def running_names():
    """{nombre_normalizado: create_time más antiguo} de los procesos activos."""
    out = {}
    if not psutil:
        return out
    for p in psutil.process_iter(["name", "create_time", "status"]):
        try:
            if p.info.get("status") == psutil.STATUS_ZOMBIE:
                continue  # proceso ya terminado pendiente de limpieza
            n = _norm(p.info.get("name"))
            if not n:
                continue
            ct = p.info.get("create_time") or 0
            if n not in out or (ct and ct < out[n]):
                out[n] = ct
        except Exception:
            continue
    return out


def process_display_names():
    """Nombres tal como los ve el usuario, para el selector de la interfaz."""
    names = set()
    if psutil:
        for p in psutil.process_iter(["name"]):
            n = p.info.get("name")
            if n:
                names.add(n)
    return sorted(names, key=str.lower)


def patterns(rule):
    raw = re.split(r"[,;]", rule.get("match") or "")
    return [_norm(t) for t in raw if t.strip()]


def match_rule(cfg):
    """Primera regla (en orden) cuyo proceso está abierto -> (regla, create_time)."""
    rules = cfg.get("rules") or []
    if not rules or not psutil:
        return None, None
    running = running_names()
    for rule in rules:
        for pat in patterns(rule):
            for name, ct in running.items():
                if fnmatch.fnmatchcase(name, pat):
                    return rule, ct
    return None, None


def effective_cfg(cfg, rule):
    """Configuración con las imágenes de la regla encima de las generales."""
    if not rule:
        return cfg
    eff = dict(cfg)
    for k in IMAGE_KEYS:
        if (rule.get(k) or "").strip():
            eff[k] = rule[k]
    return eff
