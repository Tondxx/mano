"""Mano: lokaler Server (nur Standardbibliothek). API siehe packages/contracts/score.md."""
import argparse
import json
import re
import secrets
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = ROOT / "apps" / "web"
DEFAULT_STORE = ROOT / ".local" / "mano"
MAX_UPLOAD = 60 * 1024 * 1024
MIME = {
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg", ".webp": "image/webp", ".ico": "image/x-icon",
    ".webmanifest": "application/manifest+json; charset=utf-8", ".txt": "text/plain; charset=utf-8",
}
ID_RE = re.compile(r"^[0-9a-f]{12}$")

_pipeline = None
_pipeline_lock = threading.Lock()


def get_pipeline():
    """Lädt die Pipeline beim ersten Aufruf (Server startet auch ohne sie)."""
    global _pipeline
    with _pipeline_lock:
        if _pipeline is None:
            for p in ("recognition", "fingering-engine", "hand-model"):
                d = str(ROOT / "packages" / p)
                if d not in sys.path:
                    sys.path.insert(0, d)
            import pipeline  # noqa: PLC0415
            _pipeline = pipeline
        return _pipeline


class ApiError(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status, self.msg = status, msg


def detect_type(data):
    if data[:4] == b"%PDF":
        return ".pdf"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[4:12] in (b"ftypheic", b"ftypheix", b"ftypmif1", b"ftypheif", b"ftyphevc"):
        raise ApiError(415, "HEIC-Fotos werden nicht gelesen. Bitte als JPG oder PDF senden.")
    raise ApiError(415, "Dieser Dateityp wird nicht unterstützt. Bitte als JPG oder PDF senden.")


class Store:
    """Ablage .local/mano/<id>/ mit einer Sperre für Schreibzugriffe."""

    def __init__(self, base):
        self.base = Path(base)
        self.lock = threading.RLock()

    def dir(self, sid):
        if not ID_RE.match(sid or ""):
            raise ApiError(404, "Dieses Stück wurde nicht gefunden.")
        d = self.base / sid
        if not d.is_dir():
            raise ApiError(404, "Dieses Stück wurde nicht gefunden.")
        return d

    def read(self, d, name, default=None):
        f = d / name
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else default

    def write(self, d, name, obj):
        tmp = d / (name + ".tmp")
        tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        tmp.replace(d / name)

    def new_id(self):
        while True:
            sid = secrets.token_hex(6)
            if not (self.base / sid).exists():
                return sid


class Handler(BaseHTTPRequestHandler):
    server_version = "Mano"
    store = None  # wird von make_server gesetzt
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        if "/api/" in (args[0] if args else ""):
            sys.stderr.write("[Mano] %s\n" % (fmt % args))

    # --- Antworten ---
    def send_bytes(self, status, body, ctype, head_only=False):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def send_json(self, obj, status=200):
        self.send_bytes(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                        "application/json; charset=utf-8")

    def handle_any(self, method):
        try:
            path = unquote(urlparse(self.path).path)
            if path.startswith("/api/"):
                self.api(method, path)
            elif method == "GET":
                self.static(path)
            else:
                raise ApiError(405, "Diese Anfrage wird nicht unterstützt.")
        except ApiError as e:
            self.send_json({"error": e.msg}, e.status)
        except Exception as e:  # noqa: BLE001
            sys.stderr.write("[Mano] Fehler: %r\n" % (e,))
            try:
                self.send_json({"error": "Unerwarteter Fehler im Server. Bitte nochmal versuchen."}, 500)
            except OSError:
                pass

    def do_GET(self): self.handle_any("GET")
    def do_POST(self): self.handle_any("POST")
    def do_PUT(self): self.handle_any("PUT")
    def do_DELETE(self): self.handle_any("DELETE")
    def do_PATCH(self): self.handle_any("PATCH")

    # --- statisch ---
    def static(self, path):
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        if "\x00" in rel or "\\" in rel or ".." in rel.split("/"):
            raise ApiError(404, "Seite nicht gefunden.")
        base = WEB_DIR.resolve()
        f = (base / rel).resolve()
        if base not in f.parents or not f.is_file():
            raise ApiError(404, "Seite nicht gefunden.")
        self.send_bytes(200, f.read_bytes(), MIME.get(f.suffix.lower(), "application/octet-stream"))

    # --- Hilfen ---
    def body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ApiError(400, "Ungültige Anfrage.")
        if n > MAX_UPLOAD:
            self.close_connection = True
            raise ApiError(413, "Die Datei ist zu groß (höchstens 60 MB).")
        return self.rfile.read(n) if n else b""

    def json_body(self):
        try:
            obj = json.loads(self.body().decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            raise ApiError(400, "Ungültige Daten.")
        if not isinstance(obj, dict):
            raise ApiError(400, "Ungültige Daten.")
        return obj

    def pipeline(self):
        try:
            return get_pipeline()
        except ImportError:
            raise ApiError(503, "Die Notenerkennung ist noch nicht verfügbar.")

    def load_score(self, sid):
        d = self.store.dir(sid)
        score = self.store.read(d, "score.json")
        if score is None:
            raise ApiError(404, "Dieses Stück wurde nicht gefunden.")
        return d, score

    def corrected(self, sid):
        d, score = self.load_score(sid)
        corr = self.store.read(d, "corrections.json", {})
        return d, score, corr, (self.pipeline().apply_corrections(score, corr) if corr else score)

    # --- API ---
    def api(self, method, path):
        parts = path.strip("/").split("/")[1:]  # ohne "api"
        st = self.store
        if method == "GET" and parts == ["health"]:
            return self.send_json({"ok": True})
        if method == "POST" and parts == ["recognize"]:
            return self.recognize()
        if method == "GET" and len(parts) == 3 and parts[0] == "pages":
            m = re.match(r"^(\d{1,4})\.png$", parts[2])
            d = st.dir(parts[1])
            f = d / (m.group(1) + ".png") if m else None
            if not f or not f.is_file():
                raise ApiError(404, "Seitenbild nicht gefunden.")
            return self.send_bytes(200, f.read_bytes(), "image/png")
        if method == "GET" and parts == ["scores"]:
            return self.send_json(self.list_scores())
        if method == "GET" and len(parts) == 2 and parts[0] == "scores":
            return self.send_json(self.corrected(parts[1])[3])
        if method == "PUT" and len(parts) == 4 and parts[0] == "scores" and parts[2] == "notes":
            return self.put_note(parts[1], parts[3])
        if method == "DELETE" and len(parts) == 2 and parts[0] == "scores":
            return self.delete_score(parts[1])
        if method == "PATCH" and len(parts) == 2 and parts[0] == "scores":
            return self.rename_score(parts[1])
        if method == "POST" and parts == ["fingering"]:
            return self.fingering()
        raise ApiError(404, "Diese Adresse gibt es nicht.")

    def list_scores(self):
        out = []
        base = self.store.base
        for d in sorted(base.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True) if base.is_dir() else []:
            try:
                s = json.loads((d / "score.json").read_text(encoding="utf-8"))
                out.append({"id": s["id"], "title": s.get("title", ""), "pages": len(s.get("pages", []))})
            except (OSError, ValueError, KeyError):
                continue
        return out

    def recognize(self):
        data = self.body()
        if not data:
            raise ApiError(400, "Es wurde keine Datei gesendet.")
        ext = detect_type(data)
        raw_name = unquote(self.headers.get("X-Filename") or "Stück")
        title = Path(raw_name.replace("\\", "/")).stem.strip() or "Stück"
        pipe = self.pipeline()
        st = self.store
        with st.lock:
            sid = st.new_id()
            d = st.base / sid
            d.mkdir(parents=True)
        try:
            orig = d / ("original" + ext)
            orig.write_bytes(data)
            try:
                score = pipe.recognize(str(orig), str(d), sid)
            except pipe.RecognitionError as e:
                raise ApiError(422, str(e))
            score["id"] = sid
            score.setdefault("title", title)
            if title:
                score["title"] = title
            st.write(d, "score.json", score)
            st.write(d, "corrections.json", {})
        except BaseException:
            import shutil
            shutil.rmtree(d, ignore_errors=True)
            raise
        self.send_json(score)

    def put_note(self, sid, nid):
        body = self.json_body()
        if "deleted" not in body and "pitch" not in body:
            raise ApiError(400, "Es fehlt eine Änderung (pitch oder deleted).")
        if "pitch" in body and not (isinstance(body["pitch"], int) and not isinstance(body["pitch"], bool)
                                    and 0 <= body["pitch"] <= 127):
            raise ApiError(400, "Ungültige Tonhöhe.")
        st = self.store
        with st.lock:
            d, score = self.load_score(sid)
            ids = {n["id"] for p in score.get("pages", []) for n in p.get("notes", [])}
            if nid not in ids:
                raise ApiError(404, "Diese Note gibt es nicht.")
            corr = st.read(d, "corrections.json", {})
            entry = dict(corr.get(nid, {}))
            if body.get("deleted") is True:
                entry["deleted"] = True
            elif "deleted" in body:
                entry.pop("deleted", None)
            if "pitch" in body:
                entry["pitch"] = body["pitch"]
            corr[nid] = entry
            st.write(d, "corrections.json", corr)
            result = self.pipeline().apply_corrections(score, corr)
        for p in result.get("pages", []):
            for n in p.get("notes", []):
                if n["id"] == nid:
                    return self.send_json(n)
        self.send_json({"id": nid, "deleted": True})

    def delete_score(self, sid):
        import shutil
        st = self.store
        with st.lock:
            d = st.dir(sid)  # prüft id (12 Hex) und Existenz
            if d.resolve().parent != st.base.resolve():
                raise ApiError(404, "Dieses Stück wurde nicht gefunden.")
            shutil.rmtree(d)
        self.send_json({"ok": True})

    def rename_score(self, sid):
        body = self.json_body()
        title = body.get("title")
        if not isinstance(title, str) or not (1 <= len(title.strip()) <= 80):
            raise ApiError(400, "Der Titel muss 1 bis 80 Zeichen lang sein.")
        title = title.strip()
        st = self.store
        with st.lock:
            d, score = self.load_score(sid)
            score["title"] = title
            st.write(d, "score.json", score)
        self.send_json({"id": score["id"], "title": title, "pages": len(score.get("pages", []))})

    def fingering(self):
        body = self.json_body()
        mode = body.get("mode", "all")
        if mode not in ("all", "minimal"):
            raise ApiError(400, "Ungültiger Modus (all oder minimal).")
        profile = body.get("profile")
        if not isinstance(profile, dict):
            raise ApiError(400, "Es fehlt das Handprofil.")
        if not isinstance(body.get("id"), str):
            raise ApiError(400, "Es fehlt die Stück-Nummer.")
        _, _, _, score = self.corrected(body["id"])
        self.send_json(self.pipeline().fingering(score, profile, mode))


def make_server(host="127.0.0.1", port=0, store_dir=None):
    store = Store(store_dir or DEFAULT_STORE)
    store.base.mkdir(parents=True, exist_ok=True)
    handler = type("BoundHandler", (Handler,), {"store": store})
    srv = ThreadingHTTPServer((host, port), handler)
    srv.daemon_threads = True
    return srv


def lan_ip():
    for target in ("192.168.0.1", "10.255.255.255"):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((target, 1))  # UDP: sendet nichts
            ip = s.getsockname()[0]
            if not ip.startswith("127."):
                return ip
        except OSError:
            pass
        finally:
            s.close()
    return None


def main():
    ap = argparse.ArgumentParser(description="Mano-Server")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="0.0.0.0")
    a = ap.parse_args()
    try:
        srv = make_server(a.host, a.port)
    except OSError as e:
        print("Der Server konnte nicht starten (Port %d belegt?): %s" % (a.port, e))
        return 1
    ip = lan_ip()
    print("=" * 56)
    print(" Mano läuft.")
    print(" Auf diesem PC:  http://localhost:%d" % a.port)
    if ip:
        print(" Auf dem iPad in Safari öffnen: http://%s:%d" % (ip, a.port))
    print(" Beenden mit Strg+C oder Fenster schließen.")
    print("=" * 56, flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
