"""Servicio de Rich Presence. Sin interfaz y de bajo consumo.

Lee la configuración de common.CONFIG_PATH y la recarga sola cuando cambia.
Publica su estado en status.json para que la interfaz lo muestre.
"""
import atexit
import os
import signal
import sys
import time

import common
import engine

try:
    from pypresence import Presence
except ImportError:
    common.log("ERROR: falta pypresence (pip install -r requirements.txt)")
    sys.exit(1)

# Subcarpetas donde Discord empaquetado (Snap/Flatpak) crea su socket IPC
SANDBOX_DIRS = ("snap.discord", "app/com.discordapp.Discord")


def link_sandbox_sockets():
    """pypresence busca el socket en $XDG_RUNTIME_DIR; Snap/Flatpak lo ponen en
    una subcarpeta, así que creamos enlaces simbólicos hacia él."""
    rt = os.environ.get("XDG_RUNTIME_DIR")
    if common.IS_WIN or not rt:
        return
    for sub in SANDBOX_DIRS:
        for n in range(10):
            target = os.path.join(rt, sub, f"discord-ipc-{n}")
            link = os.path.join(rt, f"discord-ipc-{n}")
            if not os.path.exists(target):
                continue
            try:
                if os.path.islink(link) and not os.path.exists(link):
                    os.remove(link)  # enlace roto de una sesión anterior
                if not os.path.lexists(link):
                    os.symlink(target, link)
            except OSError:
                pass


def close(rpc):
    """Quita la presencia y cierra la conexión. Nunca propaga errores."""
    if not rpc:
        return
    try:
        rpc.clear()
    except Exception:
        pass
    try:
        rpc.close()
    except Exception:
        pass


def wait(seconds, mtime0, cfg, rule_key, last_update):
    """Duerme hasta `seconds`; despierta antes si cambia la configuración o si
    se abre/cierra una aplicación con regla (respetando 15 s entre actualizaciones)."""
    end = time.time() + seconds
    has_rules = bool(cfg.get("rules"))
    tick = 0
    while time.time() < end:
        time.sleep(1)
        tick += 1
        if common.config_mtime() != mtime0:
            return
        if has_rules and tick % 5 == 0 and time.time() - last_update >= 15:
            rule, _ = engine.match_rule(cfg)
            if (rule.get("name") if rule else None) != rule_key:
                return


def main():
    other = common.read_pid()
    if other and other != os.getpid() and common._is_our_process(other):
        return  # ya hay una instancia corriendo
    common.write_pid()
    atexit.register(common.remove_pid_if_ours)
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, lambda *_: sys.exit(0))
        except (ValueError, OSError):
            pass

    common.log("Servicio iniciado")
    if engine.psutil is None:
        common.log("Aviso: psutil no está instalado; reglas y variables de sistema deshabilitadas")
    engine.prime()

    rpc, rpc_id = None, None

    def cleanup():
        nonlocal rpc
        close(rpc)
        rpc = None

    atexit.register(cleanup)  # quita la presencia al detener el servicio

    start = int(time.time())
    i = 0
    last_err = None
    last_update = 0.0
    last_rule = object()   # centinela para registrar el primer cambio de regla
    last_enabled = None

    while True:
        mtime = common.config_mtime()
        cfg = common.load_config()
        cid = str(cfg.get("client_id", "")).strip()
        enabled = cfg.get("enabled", True) is not False

        if enabled != last_enabled:
            common.log("Presencia activada" if enabled else "Presencia pausada")
            last_enabled = enabled

        if not enabled:
            if rpc is not None:
                close(rpc)
                rpc, rpc_id = None, None
            common.write_status("paused")
            wait(5, mtime, cfg, None, last_update)
            continue

        if not cid.isdigit():
            close(rpc)
            rpc, rpc_id = None, None
            common.write_status("waiting_config")
            wait(5, mtime, cfg, None, last_update)  # esperando el Application ID
            continue

        if rpc is None or rpc_id != cid:
            close(rpc)
            rpc = None
            link_sandbox_sockets()
            try:
                rpc = Presence(cid)
                rpc.connect()
                rpc_id = cid
                last_err = None
                common.log("Conectado a Discord")
            except Exception as e:
                close(rpc)
                rpc = None
                common.write_status("waiting_discord", error=str(e) or repr(e))
                if str(e) != last_err:
                    common.log(f"Esperando a Discord: {e!r}")
                    last_err = str(e)
                wait(10, mtime, cfg, None, last_update)
                continue

        rule, rule_start = engine.match_rule(cfg)
        rule_name = rule.get("name") if rule else None
        if rule_name != last_rule:
            last_rule = rule_name
            common.log(f"Regla activa: {rule_name}" if rule_name else "Rotación de mensajes")

        eff = engine.effective_cfg(cfg, rule)
        if rule:
            msg = {"details": rule.get("details"), "state": rule.get("state")}
            st = int(rule_start or start)
        else:
            messages = cfg.get("messages") or [{}]
            msg = messages[i % len(messages)]
            st = start
        ctx = engine.build_context(rule_name or "")
        act = engine.build_activity(eff, msg, st, ctx)

        try:
            rpc.update(**act)
            last_update = time.time()
            if not rule:
                i += 1
            last_err = None
            common.write_status("connected", rule=rule_name,
                                details=act.get("details"), state=act.get("state"))
        except Exception as e:
            common.write_status("error", error=str(e) or repr(e))
            if str(e) != last_err:
                common.log(f"Error al actualizar: {e!r}")
                last_err = str(e)
            close(rpc)
            rpc = None
            wait(10, mtime, cfg, None, last_update)
            continue

        wait(max(15, int(cfg.get("interval", 20) or 20)), mtime, cfg,
             rule_name, last_update)


if __name__ == "__main__":
    main()
