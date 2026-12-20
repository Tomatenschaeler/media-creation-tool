"""WebUI: the same tools in the browser, for every device in the network.
  python web.py [--port 7860] [--host 0.0.0.0]
Access needs the code in webui-key.txt (created on first start): open http://<pc>:<port>/?key=<code> once, then a cookie
keeps you signed in. Jobs run one at a time (one GPU). Only files inside the output folder can be read or used as input."""
import argparse, hmac, os, json, mimetypes, secrets, shutil, socket, sys, threading, time, traceback, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

sys.path.insert(0, str(Path(__file__).parent))
import chat  # noqa: E402
import core  # noqa: E402
import models  # noqa: E402
from tools import TOOLS  # noqa: E402

mimetypes.add_type("model/gltf-binary", ".glb")

KEY_FILE = models.HOME / "webui-key.txt"
PAGE = Path(__file__).parent / "web" / "index.html"
PATH_ARGS = ("image_path", "ref_audio", "audio_path", "song_path")  # tool args that name an input file
MAX_UPLOAD = 200 << 20

jobs, jobs_lock, gpu, fail_lock = {}, threading.Lock(), threading.Lock(), threading.Lock()


def key() -> str:
    """8-digit access code; wrong tries are throttled (see bad_try), so guessing takes years."""
    k = KEY_FILE.read_text().strip() if KEY_FILE.is_file() else ""
    if not (len(k) == 8 and k.isdigit()):
        k = f"{secrets.randbelow(10 ** 8):08d}"
        KEY_FILE.write_text(k)
    return k


def bad_try():
    with fail_lock:  # one wrong code per second for all clients together
        time.sleep(1)


def inside_out(p: str) -> Path:
    """Trust boundary: a browser may only name files in the output folder."""
    path = Path(p).resolve()
    if not path.is_relative_to(core.OUT.resolve()) or not path.is_file():
        raise ValueError(models.t("Datei nicht gefunden: ", "File not found: ") + Path(p).name)
    return path


def status() -> dict:
    return {"status": core.doctor(), "voices": core.voices(), "langs": core.LANGS, "models": models.catalog(),
            "gpu": models.has_gpu(), "free_gb": round(shutil.disk_usage(core.HOME).free / 1e9, 1),
            "lang": "en" if models.EN else "de"}


def files() -> list:
    if not core.OUT.is_dir():
        return []
    fs = [f for f in core.OUT.iterdir() if f.is_file() and f.suffix.lower() in
          (".png", ".jpg", ".jpeg", ".webp", ".mp4", ".webm", ".wav", ".mp3", ".flac", ".ogg", ".glb")]
    return [{"name": f.name, "mtime": f.stat().st_mtime} for f in sorted(fs, key=lambda f: f.stat().st_mtime, reverse=True)[:200]]


def web_research() -> bool:
    """The app's switch (Assistant > Web research) also applies to the WebUI; read per request so it takes effect at once."""
    try:
        return json.loads((core.HOME / "settings.json").read_text(encoding="utf-8-sig")).get("web_research") == "1"
    except (OSError, ValueError):
        return False


def run_job(jid: str, req: dict):
    job = jobs[jid]

    def emit(e):
        job["events"].append(e)

    try:
        with gpu:  # one generator / install at a time
            kind = req.get("type")
            if kind == "run":
                fn = TOOLS[req["tool"]][0]
                args = dict(req.get("args") or {})
                for k in PATH_ARGS:
                    if args.get(k):
                        args[k] = str(inside_out(str(core.OUT / Path(args[k]).name)))  # the browser sends file names
                chat.stop_server()
                job["result"] = {"path": Path(str(fn(args))).name}
            elif kind == "song_info":  # read lyrics and style out of an uploaded song
                song = inside_out(str(core.OUT / Path(req["song"]).name))
                chat.stop_server()
                job["result"] = core.song_info(str(song), req.get("model", ""))
            elif kind == "export3d":  # download a 3D object as STL/3MF/OBJ/PLY; OBJ comes zipped with its .mtl and texture
                src = inside_out(str(core.OUT / Path(req["path"]).name))
                fmt = str(req.get("format", "stl")).lower()
                tmp = core.OUT / ".exports"
                shutil.rmtree(tmp, ignore_errors=True)
                made = core.export3d(str(src), fmt, str(tmp / f"{src.stem}.{fmt}"), float(req.get("size_mm", 100)))
                name = f"{src.stem}_{fmt}.zip" if fmt == "obj" else made.name
                if fmt == "obj":
                    with zipfile.ZipFile(core.OUT / name, "w", zipfile.ZIP_DEFLATED) as z:
                        for f in tmp.iterdir():
                            z.write(f, f.name)
                else:
                    shutil.move(str(made), core.OUT / name)
                shutil.rmtree(tmp, ignore_errors=True)
                job["result"] = {"path": name}
            elif kind == "install":
                models.install(req["id"], lambda f, d, t: emit({"file": f, "done": d, "total": t}))
                job["result"] = {"ok": True}
            elif kind == "remove":
                models.remove(req["id"])
                job["result"] = {"ok": True}
            elif kind == "chat":
                msgs = chat.turn(req["messages"], req.get("provider", "builtin"), req.get("model", ""),
                                 [str(core.OUT / Path(r).name) for r in req.get("recent", []) if (core.OUT / Path(r).name).is_file()],
                                 lambda e: emit({**e, "path": Path(e["path"]).name} if "path" in e else e),
                                 web=web_research())
                job["result"] = {"messages": msgs}
            else:
                raise ValueError("unknown job")
    except Exception as e:
        traceback.print_exc()
        job["result"] = {"error": str(e)}
    job["done"] = True


class Handler(BaseHTTPRequestHandler):
    server_version = "mct"

    def log_message(self, fmt, *a):  # quiet console: only errors
        pass

    def send(self, code, body=b"", ctype="application/json", headers=()):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for h in headers:
            self.send_header(*h)
        self.end_headers()
        self.wfile.write(body)

    def authed(self) -> bool:
        c = self.headers.get("Cookie", "")
        vals = [p.split("=", 1)[1] for p in c.split("; ") if p.startswith("mct_key=")]
        ok = any(hmac.compare_digest(v, key()) for v in vals)
        if vals and not ok:
            bad_try()
        return ok

    def body(self) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_UPLOAD:
            raise ValueError("too large")
        return self.rfile.read(n)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if "key" in q:  # sign in by link, then drop the key from the address bar
            if hmac.compare_digest(q["key"][0], key()):
                return self.send(303, headers=[("Location", "/"), ("Set-Cookie", f"mct_key={quote(key())}; Path=/; HttpOnly; SameSite=Strict; Max-Age=31536000")])
            bad_try()
            return self.send(403, LOGIN.encode(), "text/html; charset=utf-8")
        if not self.authed():
            return self.send(401 if u.path.startswith("/api") else 200, LOGIN.encode(), "text/html; charset=utf-8")
        if u.path == "/":
            return self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        if u.path in ("/viewer3d.html", "/model-viewer.min.js"):  # the 3D viewer, shared with the desktop app
            return self.send(200, (PAGE.parent / u.path[1:]).read_bytes(),
                             "text/html; charset=utf-8" if u.path.endswith(".html") else "text/javascript")
        if u.path.startswith("/thumb3d/"):  # the picture a 3D object was made from
            thumb = next(core.THUMBS.glob(Path(u.path[9:]).stem + ".*"), None) if core.THUMBS.is_dir() else None
            if not thumb:
                return self.send(404, {"error": "not found"})
            return self.send(200, thumb.read_bytes(), mimetypes.guess_type(thumb.name)[0] or "image/png")
        if u.path == "/api/status":
            return self.send(200, status())
        if u.path == "/api/files":
            return self.send(200, files())
        if u.path.startswith("/api/job/"):
            job = jobs.get(u.path[9:])
            if not job:
                return self.send(404, {"error": "no job"})
            since = int(q.get("since", ["0"])[0])
            return self.send(200, {"events": job["events"][since:], "done": job["done"], "result": job.get("result")})
        if u.path.startswith("/files/"):
            try:
                f = inside_out(str(core.OUT / Path(u.path[7:]).name))
            except ValueError:
                return self.send(404, {"error": "not found"})
            return self.send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream")
        self.send(404, {"error": "not found"})

    def do_POST(self):
        if not self.authed():
            return self.send(401, {"error": "sign in"})
        u = urlparse(self.path)
        try:
            if u.path == "/api/job":
                req = json.loads(self.body())
                jid = secrets.token_hex(8)
                with jobs_lock:
                    jobs[jid] = {"events": [], "done": False, "t": time.time()}
                    for old in [k for k, j in jobs.items() if j["done"] and time.time() - j["t"] > 3600]:
                        del jobs[old]
                threading.Thread(target=run_job, args=(jid, req), daemon=True).start()
                return self.send(200, {"id": jid})
            if u.path == "/api/upload":
                name = Path(parse_qs(u.query).get("name", ["upload"])[0]).name
                safe = "".join(c for c in name if c.isalnum() or c in "._-")[-80:] or "upload"
                core.OUT.mkdir(parents=True, exist_ok=True)
                dest = core.OUT / f"import_{time.strftime('%Y%m%d_%H%M%S')}_{safe}"
                dest.write_bytes(self.body())
                return self.send(200, {"path": str(dest), "name": dest.name})
        except Exception as e:
            return self.send(400, {"error": str(e)})
        self.send(404, {"error": "not found"})


LOGIN = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Media Creation Tool</title><style>body{font:16px system-ui;background:#1c1c1c;color:#eee;display:grid;place-items:center;
height:100vh;margin:0}form{display:grid;gap:12px;width:min(320px,90vw)}input,button{font:inherit;padding:10px;border-radius:6px;
border:1px solid #555;background:#2b2b2b;color:inherit}button{background:#f0a050;color:#111;border:0;font-weight:600}</style>
<form action="/"><b>Media Creation Tool</b><label>Zugangscode / Access code<br><input name=key inputmode=numeric pattern="[0-9]{8}" maxlength=8 autocomplete=off autofocus required></label>
<button>OK</button></form>"""


def lan_ips() -> list:
    ips = set()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # no packet is sent; picks the interface of the default route
            ips.add(s.getsockname()[0])
    except OSError:
        pass
    return sorted(ips) or ["127.0.0.1"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=7860)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--exit-on-stdin-eof", action="store_true", help="quit when the starting app closes our stdin")
    ap.add_argument("--open", action="store_true", help="open the WebUI in the browser of this computer")
    a = ap.parse_args()
    if a.exit_on_stdin_eof:
        threading.Thread(target=lambda: (sys.stdin.read(), os._exit(0)), daemon=True).start()
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    k = key()
    urls = [f"http://{ip}:{a.port}/?key={k}" for ip in lan_ips()]
    if sys.stdout.isatty():  # started by hand (start-webui.sh): plain words instead of the JSON line the app reads
        print(models.t("WebUI läuft. Im Netzwerk öffnen:", "WebUI running. Open in the network:"), *[u.split("?")[0] for u in urls],
              models.t("Zugangscode:", "Access code:"), k, models.t("Beenden mit Strg+C.", "Stop with Ctrl+C."), sep="\n  ", flush=True)
    else:
        print(json.dumps({"urls": urls, "port": a.port, "key": k}), flush=True)
    if a.open:
        import webbrowser
        webbrowser.open(f"http://127.0.0.1:{a.port}/?key={k}")
    srv.serve_forever()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
