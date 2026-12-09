"""audiogen CLI: one process per request, exits when done (nothing resident). Last stdout line is JSON."""
import argparse, json, sys

import core


def main():
    ap = argparse.ArgumentParser(prog="audiogen")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sfx"); s.add_argument("prompt"); s.add_argument("--seconds", type=int, default=6)
    m = sub.add_parser("music"); m.add_argument("caption"); m.add_argument("--lyrics", default="[Instrumental]")
    m.add_argument("--seconds", type=int, default=60); m.add_argument("--lang", default="de")
    t = sub.add_parser("speech"); t.add_argument("text"); t.add_argument("--lang", default="de", choices=["de", "en"])
    sub.add_parser("doctor")
    a = ap.parse_args()
    try:
        if a.cmd == "doctor":
            out = core.doctor()
        else:
            path = {"sfx": lambda: core.sfx(a.prompt, a.seconds),
                    "music": lambda: core.music(a.caption, a.lyrics, a.seconds, a.lang),
                    "speech": lambda: core.speech(a.text, a.lang)}[a.cmd]()
            out = {"path": str(path)}
    except Exception as e:
        print(json.dumps({"error": str(e)}))
        sys.exit(1)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
