"""Utilidades compartidas entre la interfaz (gui.py) y el servicio (presence.py)."""
import json
import os
import signal
import subprocess
import sys
import time

IS_WIN = os.name == "nt"
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
PRESENCE_SCRIPT = os.path.join(PROJECT_DIR, "presence.py")


def _config_dir():
    if IS_WIN:
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        d = os.path.join(base, "DiscordRPC")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        d = os.path.join(base, "discord-rpc")
    os.makedirs(d, exist_ok=True)
    return d


CONFIG_DIR = _config_dir()
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
PID_PATH = os.path.join(CONFIG_DIR, "presence.pid")
LOG_PATH = os.path.join(CONFIG_DIR, "presence.log")
STATUS_PATH = os.path.join(CONFIG_DIR, "status.json")

DEFAULT_CONFIG = {
    "enabled": True,
    "client_id": "",
    "large_image": "logo",
    "large_text": "",
    "small_image": "",
    "small_text": "",
    "interval": 20,
    "show_timer": True,
    "messages": [
        { "details": "En línea", "state": "gracias por pasarte" },
        { "details": "Programando", "state": "{hora} · {dia}" },
        { "details": "Escuchando música", "state": "bajando el ritmo" },
        { "details": "Tomando un café", "state": "vuelvo en un rato" },
        { "details": "Modo concentración", "state": "sin interrupciones" },
        { "details": "Organizando proyectos", "state": "{fecha}" },
        { "details": "Aprendiendo algo nuevo", "state": "un paso a la vez" },
        { "details": "Revisando código", "state": "CPU {cpu} · RAM {ram}" },
        { "details": "Construyendo ideas", "state": "con Python y Tkinter" },
        { "details": "Descansando", "state": "vuelvo pronto" },
        { "details": "Modo noche", "state": "sin prisa" },
        { "details": "Hackeando la productividad", "state": "un commit a la vez" }
  ],
    "buttons": [],
    "rules": [],
}


# ---------------------------------------------------------------- configuración
def load_config():
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            data = json.load(f)
        for k in cfg:
            if k in data:
                cfg[k] = data[k]
    except (OSError, ValueError):
        pass
    return cfg


def save_config(cfg):
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, CONFIG_PATH)


def write_status(status, **extra):
    """Estado real del servicio (lo lee la interfaz): conectado, esperando a Discord, etc."""
    data = {"status": status, "updated": time.time(), "pid": os.getpid()}
    data.update(extra)
    tmp = STATUS_PATH + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, STATUS_PATH)
    except OSError:
        pass


def read_status():
    try:
        with open(STATUS_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def config_mtime():
    try:
        return os.path.getmtime(CONFIG_PATH)
    except OSError:
        return None


def log(msg):
    try:
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 100_000:
            with open(LOG_PATH, "rb") as f:
                f.seek(-50_000, os.SEEK_END)
                tail = f.read()
            with open(LOG_PATH, "wb") as f:
                f.write(tail)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


# ---------------------------------------------------------------- procesos
def daemon_python():
    """En Windows usa pythonw.exe (sin ventana de consola)."""
    exe = sys.executable
    if IS_WIN:
        pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(pyw):
            return pyw
    return exe


def read_pid():
    try:
        with open(PID_PATH) as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def _is_our_process(pid):
    if not pid:
        return False
    if IS_WIN:
        try:
            out = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                capture_output=True, text=True, timeout=10,
                creationflags=0x08000000,
            ).stdout.lower()
            return "python" in out
        except Exception:
            return False
    if os.path.isdir("/proc"):
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                return b"presence.py" in f.read()
        except OSError:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def running_pid():
    pid = read_pid()
    return pid if _is_our_process(pid) else None


def write_pid():
    with open(PID_PATH, "w") as f:
        f.write(str(os.getpid()))


def remove_pid_if_ours():
    if read_pid() == os.getpid():
        try:
            os.remove(PID_PATH)
        except OSError:
            pass


def start_daemon():
    if running_pid():
        return True, "El servicio ya estaba en ejecución."
    kwargs = dict(
        cwd=PROJECT_DIR,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if IS_WIN:
        kwargs["creationflags"] = 0x00000008 | 0x00000200  # DETACHED | NEW_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen([daemon_python(), PRESENCE_SCRIPT], **kwargs)
    except OSError as e:
        return False, f"No se pudo iniciar: {e}"
    for _ in range(20):
        time.sleep(0.2)
        if running_pid():
            return True, "Servicio iniciado."
    return False, "El servicio no arrancó. Revisa el registro."


def stop_daemon():
    pid = running_pid()
    if not pid:
        try:
            os.remove(PID_PATH)
        except OSError:
            pass
        return True, "El servicio no estaba en ejecución."
    try:
        if IS_WIN:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                           capture_output=True, creationflags=0x08000000)
        else:
            os.kill(pid, signal.SIGTERM)
    except OSError as e:
        return False, f"No se pudo detener: {e}"
    for _ in range(25):
        time.sleep(0.2)
        if not _is_our_process(pid):
            break
    else:
        if not IS_WIN:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
    try:
        os.remove(PID_PATH)
    except OSError:
        pass
    return True, "Servicio detenido."
