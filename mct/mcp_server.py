"""MCP server over stdio (stdlib only). Engines run one process per request; this glue process
exits after MCT_IDLE_MIN idle minutes (default 10, 0 = never), so nothing is left running."""
import base64, json, os, sys, threading, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import core  # noqa: E402
from tools import PROMPTS, TOOLS  # noqa: E402

IDLE = float(os.environ.get("MCT_IDLE_MIN", "10")) * 60
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".wav": "audio/wav", ".mp3": "audio/mpeg"}
last, busy = time.time(), 0
out_lock, gpu_lock = threading.Lock(), threading.Lock()


def send(obj):
    with out_lock:
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()


def txt(s):
    return {"type": "text", "text": s}


def media(path: Path):
    mime = MIME.get(path.suffix.lower())
    if not mime or path.stat().st_size > 8_000_000:
        return None
    kind = "image" if mime.startswith("image") else "audio"
    return {"type": kind, "data": base64.b64encode(path.read_bytes()).decode(), "mimeType": mime}


def call_tool(rid, p):
    global busy, last
    try:
        with gpu_lock:  # one job at a time
            path = TOOLS[p["name"]][0](p.get("arguments") or {})
        content = [txt(f"Saved: {path}")]
        if not isinstance(path, Path):  # save_voice returns a voice id
            content, shown = [txt(f"Gespeichert als Stimme: {path}")], None
        elif path.suffix in (".mp4", ".webm", ".avi"):
            frame = core.poster(path)
            shown = media(frame) if frame else None
        elif path.suffix == ".glb":  # chats cannot show 3D: show the picture it was made from
            thumb = next(core.THUMBS.glob(path.stem + ".*"), None)
            shown = media(thumb) if thumb else None
        else:
            shown = media(path)
        if shown:
            content.insert(0, shown)
        res = {"content": content, "isError": False}
    except Exception as e:
        res = {"content": [txt(f"Error: {e}")], "isError": True}
    finally:
        busy -= 1
        last = time.time()
    send({"jsonrpc": "2.0", "id": rid, "result": res})


def handle(msg):
    global busy, last
    last = time.time()
    m, rid, p = msg.get("method"), msg.get("id"), msg.get("params") or {}
    if rid is None:
        return  # notification
    res = None
    if m == "initialize":
        res = {"protocolVersion": p.get("protocolVersion", "2025-06-18"),
               "capabilities": {"tools": {}, "prompts": {}},
               "serverInfo": {"name": "media-creation-tool", "version": "1.0.0"}}
    elif m == "ping":
        res = {}
    elif m == "tools/list":
        res = {"tools": [{"name": k, "description": v[1], "inputSchema": v[2]} for k, v in TOOLS.items()]}
    elif m == "tools/call" and p.get("name") in TOOLS:
        busy += 1
        threading.Thread(target=call_tool, args=(rid, p), daemon=True).start()
        return
    elif m == "prompts/list":
        res = {"prompts": [{"name": k, "description": v[0],
                            "arguments": [{"name": "request", "description": "Was soll entstehen?", "required": True}]}
                           for k, v in PROMPTS.items()]}
    elif m == "prompts/get" and p.get("name") in PROMPTS:
        r = (p.get("arguments") or {}).get("request", "")
        res = {"messages": [{"role": "user", "content": txt(PROMPTS[p["name"]][1].format(r=r))}]}
    elif m in ("resources/list", "resources/templates/list"):
        res = {"resources": []} if m == "resources/list" else {"resourceTemplates": []}
    if res is None:
        send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"method not found: {m}"}})
    else:
        send({"jsonrpc": "2.0", "id": rid, "result": res})


def watchdog():
    while True:
        time.sleep(15)
        if not busy and time.time() - last > IDLE:
            os._exit(0)


def main():
    if IDLE > 0:
        threading.Thread(target=watchdog, daemon=True).start()
    for line in sys.stdin:  # blocks at 0 % CPU while idle
        line = line.strip().lstrip("﻿")
        if line:
            try:
                handle(json.loads(line))
            except Exception as e:
                sys.stderr.write(f"bad message: {e}\n")
    while busy:  # stdin closed: let running jobs finish
        time.sleep(1)


if __name__ == "__main__":
    main()
