"""media-creation-tool installer. Started by install.bat (Windows) or install.sh (Linux, macOS); Python, engines and
models all live in this folder.

  install.bat / install.sh [--accept-licenses] [--app | --portable] [--uninstall]
On Linux and macOS the interface is the WebUI (start-webui.sh); "app" there means a menu entry (Linux) and the
Claude/LM Studio connection.

Two ways to install (asked on the first run, remembered in install-mode.txt):
  app       like a normal Windows app: copied to %LOCALAPPDATA%\Programs\Media Creation Tool and installed there, so the
            downloaded folder can be deleted afterwards. Start menu + desktop shortcut, entry under Settings > Apps
            (uninstall there), connected to Claude Desktop, Claude Code and LM Studio.
  portable  nothing outside this folder: start with "Media Creation Tool.bat". Delete the folder and everything is gone.
Installs no models: they are installed from the app (Modelle). Idempotent: run it again to update or switch modes.
"""
import argparse, json, os, shutil, subprocess, sys
from pathlib import Path

HOME = Path(__file__).resolve().parent
sys.path.insert(0, str(HOME / "mct"))
import models  # noqa: E402  catalog, downloads and engine installs (shared with the app)

PY = HOME / ".venv" / ("Scripts" if models.WIN else "bin")
EXE = HOME / "gui" / "MediaCreationTool.exe"
DESKTOP = Path.home() / ".local" / "share" / "applications" / "media-creation-tool.desktop"  # Linux menu entry
MODE_FILE = HOME / "install-mode.txt"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\MediaCreationTool"
# app mode on Windows: the per-user program folder, like other apps installed without admin rights
APP_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "Programs" / "Media Creation Tool"
# shipped program files: replaced on every install; everything else in the folder (models, engines, results,
# voices, settings) is user data and moves along when an install from the download folder becomes an app install
PROGRAM = ("mct", "commands", "ace", "tts", "gui", "setup.py", "install.bat", "uninstall.bat", "Media Creation Tool.bat",
           "README.md", "README.de.md", "TERMS.md", "THIRD_PARTY_NOTICES.md", "LICENSE", "lang.txt")
LOCAL_ONLY = (".venv", "python", ".cache", "install-mode.txt", "mcp-snippet.json", "__pycache__")  # rebuilt in place
LICENSES = """Downloaded from their original sources (this tool does not redistribute them):
  - stable-diffusion.cpp, sa3.cpp, acestep.cpp, qwentts.cpp, llama.cpp: MIT | Qwen3-TTS: Apache-2.0 | FFmpeg: GPL
  - piper-tts: GPL-3
  - Models are installed later in the app; each card there shows its license"""
TERMS_DE = """
Nutzungsbedingungen (Kurzfassung, vollständig in TERMS.md):
  - Software ohne Gewährleistung und ohne Haftung (MIT-Lizenz), soweit gesetzlich zulässig.
  - Für alle erstellten Inhalte bist allein du verantwortlich. Die Entwickler distanzieren sich
    ausdrücklich von allen von Nutzern erstellten Inhalten.
  - Keine rechtswidrigen Inhalte, keine sexuellen Darstellungen Minderjähriger, keine Verletzung von
    Rechten Dritter, kein Klonen fremder Stimmen ohne Einwilligung. Halte dich an die Modell-Lizenzen."""
TERMS_EN = """
Terms of use (summary, full text in TERMS.md):
  - Software without warranty and without liability (MIT license), to the extent permitted by law.
  - You alone are responsible for all content you create. The developers expressly disassociate
    themselves from all user-generated content.
  - No unlawful content, no sexual depictions of minors, no infringement of the rights of others,
    no cloning of someone else's voice without consent. Follow the model licenses."""
NAME = "media-creation-tool"
ENTRY = {"command": str(PY / models.exe("python.exe")), "args": [str(HOME / "mct" / "mcp_server.py")]}
OLD_ENTRIES = ("audiogen", "local-media", "local-audio")  # earlier prototypes, replaced by this tool


def progress(name, done, total):
    print(f"\r  {name}: {done >> 20} / {total >> 20} MB", end="" if done < total else "\n", flush=True)

def read_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.exists() else {}


def register(remove=False):
    h = Path.home()
    desktop = (Path(os.environ["APPDATA"]) if models.WIN else h / "Library" / "Application Support" if models.MAC
               else h / ".config") / "Claude" / "claude_desktop_config.json"
    targets = [("Claude Desktop", desktop, {}),
               ("Claude Code", h / ".claude.json", {"type": "stdio"}),
               ("LM Studio", h / ".lmstudio" / "mcp.json", {})]
    for name, path, extra in targets:
        if not path.parent.exists():
            continue
        data = read_json(path)
        servers = data.get("mcpServers", {})
        if remove and NAME not in servers:
            continue  # not ours to touch (portable mode must not write outside this folder)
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
        print(f"  {name}: {models.t('getrennt', 'disconnected') if remove else models.t('verbunden', 'connected')}")
    (HOME / "mcp-snippet.json").write_text(json.dumps({"mcpServers": {NAME: ENTRY}}, indent=2), encoding="utf-8")


def install_commands(remove=False):
    cmds = Path.home() / ".claude" / "commands"
    if not cmds.exists() and remove:
        return
    if not cmds.parent.exists():
        return
    cmds.mkdir(exist_ok=True)
    for f in (HOME / "commands").glob("*.md"):
        (cmds / f.name).unlink(missing_ok=True) if remove else shutil.copy(f, cmds / f.name)


def shortcuts(remove=False):
    if not models.WIN:
        if remove:
            DESKTOP.unlink(missing_ok=True)
        elif not models.MAC and DESKTOP.parent.parent.exists():
            DESKTOP.parent.mkdir(exist_ok=True)
            DESKTOP.write_text(f"[Desktop Entry]\nType=Application\nName=Media Creation Tool\nTerminal=true\n"
                               f"Exec=\"{HOME / 'start-webui.sh'}\" --open\nCategories=AudioVideo;Graphics;\n")
        return
    links = [Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Media Creation Tool.lnk",
             Path.home() / "Desktop" / "Media Creation Tool.lnk"]
    for lnk in links:
        if remove:
            lnk.unlink(missing_ok=True)
            continue
        ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}');"
              f"$s.TargetPath='{EXE}';"
              f"$s.WorkingDirectory='{HOME}';$s.Description='Media Creation Tool';$s.Save()")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def apps_entry(remove=False):
    """Entry under Settings > Apps, so the tool uninstalls like any other app."""
    if not models.WIN:
        return
    import winreg
    if remove:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
        except FileNotFoundError:
            pass
        return
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
        for name, value in {"DisplayName": "Media Creation Tool", "Publisher": "Tomatenschaeler",
                            "DisplayIcon": str(EXE), "InstallLocation": str(HOME),
                            "UninstallString": f'"{HOME / "uninstall.bat"}"'}.items():
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)
        for name in ("NoModify", "NoRepair"):
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, 1)


def leave_system():
    """Remove everything outside this folder (portable mode, uninstall)."""
    register(True); install_commands(True); shortcuts(True); apps_entry(True)


def same_dir(a: Path, b: Path) -> bool:
    return os.path.normcase(str(a.resolve())) == os.path.normcase(str(b.resolve()))


def _merge(src: Path, dst: Path):
    """Moves src into dst; what dst already has wins (same name = same file or the newer install's copy)."""
    if not dst.exists():
        shutil.move(str(src), str(dst))
    elif src.is_dir() and dst.is_dir():
        for c in src.iterdir():
            _merge(c, dst / c.name)


def move_to_app_dir() -> int:
    """App mode started from a download folder: copy the program to APP_DIR, bring existing models and results along,
    then finish the install there. Afterwards nothing depends on this folder any more."""
    print(models.t(f"\nKopiere das Programm nach {APP_DIR} …", f"\nCopying the program to {APP_DIR} …"))
    subprocess.run(["taskkill", "/F", "/IM", "MediaCreationTool.exe"], capture_output=True)  # its files are locked while it runs
    old_py = APP_DIR / ".venv" / "Scripts" / "python.exe"
    if old_py.is_file():  # an assistant LLM of the existing install would lock its engine folder
        subprocess.run([str(old_py), str(APP_DIR / "mct" / "cli.py"), "chat-stop"], capture_output=True)
    APP_DIR.mkdir(parents=True, exist_ok=True)
    for name in PROGRAM:
        src, dst = HOME / name, APP_DIR / name
        if not src.exists():
            continue
        if dst.is_dir():
            shutil.rmtree(dst)  # no stale files of an older version
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)
    for src in HOME.iterdir():  # user data of an earlier install in this folder
        if src.name not in PROGRAM and src.name not in LOCAL_ONLY:
            _merge(src, APP_DIR / src.name)
    env = dict(os.environ, MCT_NESTED="1")  # the inner install.bat must not pause; this one does
    # relative name + cwd: a quoted path with spaces after "cmd /c" is mangled by cmd's quote rules
    return subprocess.call(["cmd", "/c", "install.bat", "--accept-licenses", "--app"], cwd=APP_DIR, env=env)


def ask_mode(a) -> str:
    if a.app or a.portable:
        return "app" if a.app else "portable"
    last = MODE_FILE.read_text().strip() if MODE_FILE.exists() else "app"
    if a.accept_licenses:  # unattended: keep the earlier choice
        return last
    print(models.t("\nWie soll installiert werden?\n"
          "  [1] Als normale App: wird nach %LOCALAPPDATA%\\Programs installiert, dieser Ordner kann danach\n"
          "      gelöscht werden. Verknüpfungen auf dem Desktop und im Startmenü, Eintrag unter\n"
          "      Einstellungen > Apps (dort deinstallieren), verbunden mit Claude und LM Studio.\n"
          "  [2] Nur dieser Ordner: nichts außerhalb des Ordners. Start mit 'Media Creation Tool.bat'.\n"
          "      Ordner löschen = alles weg.",
          "\nHow should it be installed?\n"
          "  [1] As a normal app: installed to %LOCALAPPDATA%\\Programs, this folder can be deleted\n"
          "      afterwards. Shortcuts on the desktop and in the Start menu, an entry under\n"
          "      Settings > Apps (uninstall there), connected to Claude and LM Studio.\n"
          "  [2] This folder only: nothing outside the folder. Start with 'Media Creation Tool.bat'.\n"
          "      Delete the folder = everything is gone."))
    if not models.WIN:
        print(models.t("  (Linux/macOS: [1] = Menüeintrag unter Linux und Verbindung zu Claude/LM Studio, Oberfläche ist die WebUI)",
                       "  (Linux/macOS: [1] = menu entry on Linux and connection to Claude/LM Studio; the interface is the WebUI)"))
    pick = input(models.t("Auswahl", "Choice") + f" [1/2, Enter = {'1' if last == 'app' else '2'}]: ").strip()
    return {"1": "app", "2": "portable"}.get(pick, last)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--accept-licenses", action="store_true")
    ap.add_argument("--app", action="store_true", help="install like a normal app (shortcuts, Apps entry, Claude)")
    ap.add_argument("--portable", action="store_true", help="nothing outside this folder")
    ap.add_argument("--uninstall", action="store_true", help="remove everything outside this folder")
    a = ap.parse_args()
    if a.uninstall:
        leave_system()
        return print(models.t(f"Verknüpfungen und Verbindungen entfernt. Programm, Modelle und Ergebnisse liegen nur noch in {HOME}.",
                             f"Shortcuts and connections removed. Program, models and results are now only in {HOME}."))
    print(LICENSES)
    print(models.t(TERMS_DE, TERMS_EN))
    if not a.accept_licenses and input(models.t("\nNutzungsbedingungen und Lizenzen akzeptieren und installieren? [j/N] ",
                                                "\nAccept the terms of use and licenses and install? [y/N] ")).strip().lower() not in ("j", "y"):
        sys.exit(models.t("Abgebrochen.", "Cancelled."))
    mode = ask_mode(a)
    if mode == "app" and models.WIN and not same_dir(HOME, APP_DIR):
        code = move_to_app_dir()
        if code == 0:
            print(models.t(f"\nDieser Ordner ({HOME}) wird nicht mehr gebraucht und kann gelöscht werden.",
                           f"\nThis folder ({HOME}) is no longer needed and can be deleted."))
        sys.exit(code)
    was_app = MODE_FILE.exists() and MODE_FILE.read_text().strip() == "app"
    MODE_FILE.write_text(mode)
    print(models.t(f"\nInstalliert nach {HOME} ({'als App' if mode == 'app' else 'nur dieser Ordner'}): App, Python-Umgebung, FFmpeg.",
                   f"\nInstalled to {HOME} ({'as an app' if mode == 'app' else 'this folder only'}): app, Python environment, FFmpeg."))
    if models.SSL_ERROR:
        print(models.t("Hinweis: Python-HTTPS nicht verfügbar", "Note: Python HTTPS not available") + f" ({models.SSL_ERROR}); curl.exe.")
    print(models.t("Werkzeug", "Tool") + ": FFmpeg")
    models.install_ffmpeg(progress)
    if mode == "app":
        print(models.t("Verbinden:", "Connecting:"))
        register(); install_commands(); shortcuts(); apps_entry()
        start = models.t("'Media Creation Tool' auf dem Desktop oder im Startmenü", "'Media Creation Tool' on the desktop or in the Start menu")
    else:
        if was_app:
            leave_system()  # undo an earlier app-mode install of this folder (not the one in the program folder)
        start = f"'Media Creation Tool.bat' in {HOME}"
    if not models.WIN:
        start = f"{HOME / 'start-webui.sh'} --open"
    import core
    print("Status:", core.doctor())
    print(models.t(f"\nFertig. Start: {start}. Dort unter Modelle die gewünschten Modelle installieren.",
                   f"\nDone. Start: {start}. Install the models you want there under Models."))
    if mode == "app":
        print(models.t("Claude/LM Studio neu starten für /generate-image usw.", "Restart Claude/LM Studio for /generate-image etc."))
    else:
        print(models.t("Für Claude oder LM Studio: den Inhalt von mcp-snippet.json in deren MCP-Einstellungen eintragen.",
                       "For Claude or LM Studio: add the content of mcp-snippet.json to their MCP settings."))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError) as e:  # plain message instead of a traceback
        sys.exit(models.t("\nInstallation abgebrochen: ", "\nInstallation aborted: ") + str(e))
