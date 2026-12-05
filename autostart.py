"""Inicio automático: registro de Windows (HKCU\\Run) o ~/.config/autostart en Linux."""
import os
import sys

from common import IS_WIN, PRESENCE_SCRIPT, PROJECT_DIR, daemon_python

NAME = "DiscordRPC"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def supported():
    return IS_WIN or sys.platform.startswith("linux")


def _desktop_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "autostart", "discord-rpc.desktop")


def _q(s):
    """Entrecomilla un argumento para la clave Exec de un .desktop."""
    s = s.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$")
    return f'"{s}"'


def is_enabled():
    if IS_WIN:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                winreg.QueryValueEx(k, NAME)
            return True
        except OSError:
            return False
    return os.path.exists(_desktop_path())


def enable():
    if IS_WIN:
        import winreg
        cmd = f'"{daemon_python()}" "{PRESENCE_SCRIPT}"'
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, cmd)
        return
    path = _desktop_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Discord Rich Presence\n"
            "Comment=Rich Presence liviano para Discord\n"
            f"Exec={_q(daemon_python())} {_q(PRESENCE_SCRIPT)}\n"
            f"Path={PROJECT_DIR}\n"
            "Terminal=false\n"
            "NoDisplay=true\n"
            "X-GNOME-Autostart-enabled=true\n"
        )


def disable():
    if IS_WIN:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, NAME)
        except OSError:
            pass
        return
    try:
        os.remove(_desktop_path())
    except OSError:
        pass
