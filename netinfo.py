"""Consultas opcionales a Discord para la interfaz (nombre de la app, assets, imágenes).
Se ejecutan en hilos aparte; si no hay internet, la interfaz sigue funcionando."""
import json
import queue
import threading
import urllib.error
import urllib.request

API = "https://discord.com/api/v10"
CDN = "https://cdn.discordapp.com"
UA = "Mozilla/5.0 (compatible; DiscordRPC-Config/1.0)"


def _get(url, limit=6_000_000, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("archivo demasiado grande")
    return data


class Fetcher:
    """Los resultados llegan por `self.q` y la interfaz los recoge en su hilo principal."""

    def __init__(self):
        self.q = queue.Queue()

    def app_info(self, client_id):
        threading.Thread(target=self._app, args=(client_id,), daemon=True).start()

    def image(self, key, url):
        threading.Thread(target=self._img, args=(key, url), daemon=True).start()

    def _app(self, cid):
        info = {"id": cid, "name": None, "assets": {}, "error": None}
        try:
            data = json.loads(_get(f"{API}/applications/{cid}/rpc"))
            info["name"] = data.get("name")
        except urllib.error.HTTPError as e:
            info["error"] = "notfound" if e.code in (400, 404) else f"http {e.code}"
        except Exception:
            info["error"] = "offline"
        if not info["error"]:
            try:
                assets = json.loads(_get(f"{API}/oauth2/applications/{cid}/assets"))
                info["assets"] = {a["name"]: a["id"] for a in assets if "name" in a and "id" in a}
            except Exception:
                pass
        self.q.put(("app", cid, info))

    def _img(self, key, url):
        try:
            data = _get(url)
        except Exception:
            data = None
        self.q.put(("img", key, data))
