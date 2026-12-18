"""JSON bridge for the desktop app: one call per process, prints JSON lines.
  cli.py status                -> {"status": {...}, "voices": [...], "langs": {...}, "models": [...], "free_gb": n}
  cli.py run <tool> <args.json> -> {"path": "..."} or {"error": "..."}
  cli.py install <model-id>    -> progress lines {"file", "done", "total"}, then {"ok": true} or {"error": "..."}
  cli.py remove <model-id>     -> {"ok": true} or {"error": "..."}
  cli.py chat <req.json>       -> events {"status"|"say"|"tool"+"args"|"path"|"tool_error"}, then {"messages": [...]}
                                  req = {"messages": [...], "provider": "builtin|lmstudio|ollama", "model": "", "recent": [],
                                         "web": false (true: the assistant may research on the internet)}
  cli.py chat-models <provider> -> {"models": [...]}
  cli.py chat-stop             -> {"ok": true}  (frees the GPU from the built-in chat server)
  cli.py song-info <song> [m]  -> caption, lyrics, bpm, key of an existing song (ace-understand)
  cli.py chat-watch <pid>      -> stops the built-in chat server after MCT_IDLE_MIN idle minutes (started by chat.py)"""
import json, shutil, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import chat  # noqa: E402
import core  # noqa: E402
import models  # noqa: E402
from tools import TOOLS  # noqa: E402


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False), flush=True)


def status() -> dict:
    """Each part on its own: one failing check (a broken voice file, an unreadable drive) must not hide the model list.
    Failures are listed under "problems" for the app to show."""
    res, problems = {"langs": core.LANGS, "out": str(core.OUT)}, []
    for key, fn, fallback in (("models", models.catalog, []), ("status", core.doctor, {}), ("voices", core.voices, []),
                              ("gpu", models.has_gpu, True),
                              ("free_gb", lambda: round(shutil.disk_usage(core.HOME).free / 1e9, 1), 0.0)):
        try:
            res[key] = fn()
        except Exception as e:
            res[key] = fallback
            problems.append(f"{key}: {type(e).__name__}: {e}")
    if problems:
        res["problems"] = problems
    return res


def main(argv):
    try:
        if argv[:1] == ["status"]:
            res = status()
        elif argv[:1] == ["run"] and len(argv) == 3:
            chat.stop_server()  # the assistant's LLM would otherwise hold GPU memory the generator needs
            args = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
            res = {"path": str(TOOLS[argv[1]][0](args))}
        elif argv[:1] in (["install"], ["remove"]) and len(argv) == 2 and argv[1] in models.BY_ID:
            if argv[0] == "install":
                models.install(argv[1], lambda f, d, t: emit({"file": f, "done": d, "total": t}))
            else:
                models.remove(argv[1])
            res = {"ok": True}
        elif argv[:1] == ["chat"] and len(argv) == 2:
            req = json.loads(Path(argv[1]).read_text(encoding="utf-8-sig"))
            res = {"messages": chat.turn(req["messages"], req.get("provider", "builtin"), req.get("model", ""),
                                         req.get("recent", []), emit, web=bool(req.get("web")))}
        elif argv[:1] == ["song-info"] and len(argv) in (2, 3):
            chat.stop_server()
            res = core.song_info(argv[1], argv[2] if len(argv) == 3 else "")
        elif argv[:1] == ["chat-models"] and len(argv) == 2 and argv[1] in chat.BASE:
            res = {"models": chat.list_models(argv[1])}
        elif argv[:1] == ["chat-watch"] and len(argv) == 2:
            chat.watch(argv[1])
            res = {"ok": True}
        elif argv[:1] == ["chat-stop"]:
            chat.stop_server()
            res = {"ok": True}
        else:
            res = {"error": __doc__}
    except Exception as e:
        res = {"error": str(e)}
    emit(res)
    return 0 if "error" not in res else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
