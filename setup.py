"""media-creation-tool installer (Windows). Started by install.bat; everything goes into this folder.

  install.bat [--skip <model-id> ...] [--accept-licenses] [--uninstall]

Installs the default models; more are installed from the app (Modelle). Model ids: see mct/models.py.

Idempotent and resumable: run it again to finish an interrupted download.
"""
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path

HOME = Path(__file__).resolve().parent
sys.path.insert(0, str(HOME / "mct"))
import models  # noqa: E402  catalog, downloads and engine installs (shared with the app)

PY = HOME / ".venv" / "Scripts"
LICENSES = """Downloaded from their original sources (this tool does not redistribute them):
  - stable-diffusion.cpp, sa3.cpp, acestep.cpp, qwentts.cpp: MIT | Qwen3-TTS: Apache-2.0 | FFmpeg: GPL
  - Each model has its own license; the app shows it under Modelle (most are Apache-2.0)
  - Stable Audio 3 Small SFX: Stability AI Community License (free below USD 1M annual revenue)
  - T5Gemma encoder: Gemma Terms of Use | ACE-Step 1.5: MIT (check upstream for commercial use)
  - Piper voices and piper-tts (GPL-3): see their model cards"""
NAME = "media-creation-tool"
ENTRY = {"command": str(PY / "python.exe"), "args": [str(HOME / "mct" / "mcp_server.py")]}
OLD_ENTRIES = ("audiogen", "local-media", "local-audio")  # earlier prototypes, replaced by this tool


def progress(name, done, total):
    print(f"\r  {name}: {done >> 20} / {total >> 20} MB", end="" if done < total else "\n", flush=True)

def read_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else {}


def register(remove=False):
    h = Path.home()
    targets = [("Claude Desktop", Path(os.environ["APPDATA"]) / "Claude" / "claude_desktop_config.json", {}),
               ("Claude Code", h / ".claude.json", {"type": "stdio"}),
               ("LM Studio", h / ".lmstudio" / "mcp.json", {})]
    for name, path, extra in targets:
        if not path.parent.exists():
            continue
        data = read_json(path)
        if path.exists() and not Path(f"{path}.mct.bak").exists():
            shutil.copy(path, f"{path}.mct.bak")
        servers = data.setdefault("mcpServers", {})
        for old in OLD_ENTRIES:
            servers.pop(old, None)
        if remove:
            servers.pop(NAME, None)
        else:
            servers[NAME] = {**extra, **ENTRY}
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"  {name}: {'entfernt' if remove else 'verbunden'}")
    (HOME / "mcp-snippet.json").write_text(json.dumps({"mcpServers": {NAME: ENTRY}}, indent=2), encoding="utf-8")


def install_commands(remove=False):
    cmds = Path.home() / ".claude" / "commands"
    if not cmds.parent.exists():
        return
    cmds.mkdir(exist_ok=True)
    for f in (HOME / "commands").glob("*.md"):
        (cmds / f.name).unlink(missing_ok=True) if remove else shutil.copy(f, cmds / f.name)


def shortcuts(remove=False):
    links = [Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Media Creation Tool.lnk",
             Path.home() / "Desktop" / "Media Creation Tool.lnk"]
    for lnk in links:
        if remove:
            lnk.unlink(missing_ok=True)
            continue
        ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');"
              f"$s.TargetPath='{HOME / 'gui' / 'MediaCreationTool.exe'}';"
              f"$s.WorkingDirectory='{HOME}';$s.Description='Media Creation Tool';$s.Save()")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def main():
    ap = argparse.ArgumentParser()
    defaults = [m["id"] for m in models.CATALOG if m.get("default")]
    ap.add_argument("--skip", nargs="*", default=[], choices=defaults, help="default models to leave out")
    ap.add_argument("--accept-licenses", action="store_true")
    ap.add_argument("--uninstall", action="store_true", help="remove shortcuts, commands and client entries")
    a = ap.parse_args()
    if a.uninstall:
        register(True); install_commands(True); shortcuts(True)
        return print(f"Entfernt. Zum Löschen der Modelle den Ordner {HOME} löschen.")
    ids = [i for i in defaults if i not in a.skip]
    print(LICENSES)
    print(f"\nInstalliert nach {HOME}: {', '.join(ids)} (~{sum(models.BY_ID[i]['size'] for i in ids):.0f} GB)")
    print("Weitere Modelle (FLUX.2, Chroma, SDXL, Wan2.1 1.3B, Stimmen ...) gibt es in der App unter Modelle.")
    if not a.accept_licenses and input("Lizenzen akzeptieren und installieren? [j/N] ").strip().lower() not in ("j", "y"):
        sys.exit("Abgebrochen.")
    if models.SSL_ERROR:
        print(f"Hinweis: Python-HTTPS nicht verfügbar ({models.SSL_ERROR}); lade mit curl.exe.")
    models.install_ffmpeg(progress)
    for i in ids:
        print(f"Modell: {models.BY_ID[i]['name']} (~{models.BY_ID[i]['size']} GB)")
        try:
            models.install(i, progress)
        except RuntimeError as e:  # e.g. engine missing in a source checkout
            print("  übersprungen:", e)
    print("Verbinden:")
    register(); install_commands(); shortcuts()
    import core
    print("Status:", core.doctor())
    print("\nFertig. Start: 'Media Creation Tool' auf dem Desktop. Claude/LM Studio neu starten für /generate-image usw.")


if __name__ == "__main__":
    main()
