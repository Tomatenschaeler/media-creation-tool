"""JSON bridge for the desktop app: one call per process, prints one JSON line.
  cli.py status                -> {"status": {...}, "voices": [...], "langs": {...}}
  cli.py run <tool> <args.json> -> {"path": "..."} or {"error": "..."}"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import core  # noqa: E402
from tools import TOOLS  # noqa: E402


def main(argv):
    try:
        if argv[:1] == ["status"]:
            res = {"status": core.doctor(), "voices": core.voices(), "langs": core.LANGS, "out": str(core.OUT)}
        elif argv[:1] == ["run"] and len(argv) == 3:
            args = json.loads(Path(argv[2]).read_text(encoding="utf-8"))
            res = {"path": str(TOOLS[argv[1]][0](args))}
        else:
            res = {"error": __doc__}
    except Exception as e:
        res = {"error": str(e)}
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False))
    return 0 if "error" not in res else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
