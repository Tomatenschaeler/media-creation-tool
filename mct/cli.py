"""JSON bridge for the desktop app: one call per process, prints JSON lines.
  cli.py status                -> {"status": {...}, "voices": [...], "langs": {...}, "models": [...], "free_gb": n}
  cli.py run <tool> <args.json> -> {"path": "..."} or {"error": "..."}
  cli.py install <model-id>    -> progress lines {"file", "done", "total"}, then {"ok": true} or {"error": "..."}
  cli.py remove <model-id>     -> {"ok": true} or {"error": "..."}"""
import json, shutil, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import core  # noqa: E402
import models  # noqa: E402
from tools import TOOLS  # noqa: E402


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False), flush=True)


def main(argv):
    try:
        if argv[:1] == ["status"]:
            res = {"status": core.doctor(), "voices": core.voices(), "langs": core.LANGS, "out": str(core.OUT),
                   "models": models.catalog(), "free_gb": round(shutil.disk_usage(core.HOME).free / 1e9, 1)}
        elif argv[:1] == ["run"] and len(argv) == 3:
            args = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
            res = {"path": str(TOOLS[argv[1]][0](args))}
        elif argv[:1] in (["install"], ["remove"]) and len(argv) == 2 and argv[1] in models.BY_ID:
            if argv[0] == "install":
                models.install(argv[1], lambda f, d, t: emit({"file": f, "done": d, "total": t}))
            else:
                models.remove(argv[1])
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
