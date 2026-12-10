"""media-creation-tool installer (Windows). Started by install.bat; everything goes into this folder.

  install.bat [--skip image fast video music sfx speech voices] [--accept-licenses] [--uninstall]

Idempotent and resumable: run it again to finish an interrupted download.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, urllib.error, urllib.request, zipfile
from pathlib import Path

HOME = Path(__file__).resolve().parent
PY = HOME / ".venv" / "Scripts"
HF = "https://huggingface.co/"
SA3_TAG = "v0.2.7"
SA3_URL = f"https://github.com/betweentwomidnights/sa3.cpp/releases/download/{SA3_TAG}/"
SA3_ARCHIVES = [f"sa3-{SA3_TAG}-windows-x64-core.zip", f"sa3-{SA3_TAG}-windows-x64-vulkan.zip"]
MODELS = {  # group -> [(repo/path, target dir)]
    "image": [("leejet/Qwen-Image-2.1-GGUF/resolve/main/qwen_image_2.1-Q4_K.gguf", "models/sd"),
              ("Comfy-Org/Qwen-Image-2.1/resolve/main/vae/qwen_image_2.1_vae_bf16.safetensors", "models/sd"),
              ("Qwen/Qwen3-VL-8B-Instruct-GGUF/resolve/main/Qwen3VL-8B-Instruct-Q4_K_M.gguf", "models/sd"),
              ("Qwen/Qwen3-VL-8B-Instruct-GGUF/resolve/main/mmproj-Qwen3VL-8B-Instruct-F16.gguf", "models/sd")],
    "fast": [("leejet/Z-Image-Turbo-GGUF/resolve/main/z_image_turbo-Q4_K.gguf", "models/sd"),
             ("Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors", "models/sd"),
             ("unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf", "models/sd")],
    "video": [("QuantStack/Wan2.2-TI2V-5B-GGUF/resolve/main/Wan2.2-TI2V-5B-Q4_K_M.gguf", "models/sd"),
              ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors", "models/sd"),
              ("city96/umt5-xxl-encoder-gguf/resolve/main/umt5-xxl-encoder-Q4_K_M.gguf", "models/sd")],
    "sfx": [("thepatch/stable-audio-3-small-sfx-GGUF/resolve/main/stable-audio-3-small-sfx-dit-0.5B-v1.0-Q8_0.gguf", "models/sfx"),
            ("thepatch/stable-audio-3-small-sfx-GGUF/resolve/main/stable-audio-3-small-sfx-same-s-v1.0-Q8_0.gguf", "models/sfx"),
            ("thepatch/stable-audio-3-small-sfx-GGUF/resolve/main/stable-audio-3-small-sfx-conditioner-v1.0-F32.gguf", "models/sfx"),
            ("thepatch/t5gemma-b-b-ul2-GGUF/resolve/main/t5gemma-b-b-ul2-encoder-0.3B-v1.0-Q8_0.gguf", "models/sfx"),
            ("thepatch/t5gemma-b-b-ul2-GGUF/resolve/main/t5gemma-b-b-ul2-v1.0-vocab.gguf", "models/sfx")],
    "speech": [("rhasspy/piper-voices/resolve/main/de/de_DE/thorsten/high/de_DE-thorsten-high.onnx", "models/tts"),
               ("rhasspy/piper-voices/resolve/main/de/de_DE/thorsten/high/de_DE-thorsten-high.onnx.json", "models/tts"),
               ("rhasspy/piper-voices/resolve/main/en/en_US/ryan/high/en_US-ryan-high.onnx", "models/tts"),
               ("rhasspy/piper-voices/resolve/main/en/en_US/ryan/high/en_US-ryan-high.onnx.json", "models/tts")],
    "voices": [("Serveurperso/Qwen3-TTS-GGUF/resolve/main/qwen-talker-1.7b-customvoice-Q8_0.gguf", "models/tts"),
               ("Serveurperso/Qwen3-TTS-GGUF/resolve/main/qwen-talker-1.7b-base-Q8_0.gguf", "models/tts"),
               ("Serveurperso/Qwen3-TTS-GGUF/resolve/main/qwen-tokenizer-12hz-Q8_0.gguf", "models/tts")],
    "music": [("Serveurperso/ACE-Step-1.5-GGUF/resolve/main/acestep-5Hz-lm-4B-Q8_0.gguf", "models/ace"),
              ("Serveurperso/ACE-Step-1.5-GGUF/resolve/main/Qwen3-Embedding-0.6B-Q8_0.gguf", "models/ace"),
              ("Serveurperso/ACE-Step-1.5-GGUF/resolve/main/acestep-v15-turbo-Q8_0.gguf", "models/ace"),
              ("Serveurperso/ACE-Step-1.5-GGUF/resolve/main/vae-BF16.gguf", "models/ace")],
}
SIZES = {"image": 10.5, "fast": 6.4, "video": 8.2, "sfx": 1.0, "speech": 0.25, "voices": 4.4, "music": 7.7}  # GB
LICENSES = """Downloaded from their original sources (this tool does not redistribute them):
  - stable-diffusion.cpp, sa3.cpp, acestep.cpp, qwentts.cpp: MIT | Qwen3-TTS: Apache-2.0 | FFmpeg: GPL
  - Qwen Image 2.1, Qwen3-VL, Qwen3: Apache-2.0 | Z-Image-Turbo: Apache-2.0 | Wan2.2: Apache-2.0
  - Stable Audio 3 Small SFX: Stability AI Community License (free below USD 1M annual revenue)
  - T5Gemma encoder: Gemma Terms of Use | ACE-Step 1.5: MIT (check upstream for commercial use)
  - Piper voices and piper-tts (GPL-3): see their model cards"""
NAME = "media-creation-tool"
ENTRY = {"command": str(PY / "python.exe"), "args": [str(HOME / "mct" / "mcp_server.py")]}
OLD_ENTRIES = ("audiogen", "local-media", "local-audio")  # earlier prototypes, replaced by this tool


def download(url: str, dest: Path):
    """Resumable: an interrupted file continues where it stopped, a complete one is skipped."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    have = dest.stat().st_size if dest.exists() else 0
    req = urllib.request.Request(url, headers={"User-Agent": NAME, **({"Range": f"bytes={have}-"} if have else {})})
    try:
        r = urllib.request.urlopen(req, timeout=60)
    except urllib.error.HTTPError as e:
        if e.code == 416:
            return
        raise
    if have and r.status != 206:  # server ignored the range: start over
        have = 0
    total, done, step = have + int(r.headers.get("Content-Length") or 0), have, 0
    with open(dest, "ab" if have else "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
            if done - step > 100 << 20:
                step = done
                print(f"\r  {dest.name}: {done >> 20} / {total >> 20} MB", end="", flush=True)
    print(f"\r  {dest.name}: fertig ({done >> 20} MB)" + " " * 20)


def install_sd():
    if next((HOME / "sd").rglob("sd-cli.exe"), None):
        return
    rel = json.load(urllib.request.urlopen("https://api.github.com/repos/leejet/stable-diffusion.cpp/releases/latest"))
    asset = next(a for a in rel["assets"] if a["name"].endswith("win-vulkan-x64.zip"))
    z = HOME / "sd" / asset["name"]
    print("Engine: stable-diffusion.cpp", rel["tag_name"])
    download(asset["browser_download_url"], z)
    with zipfile.ZipFile(z) as f:
        f.extractall(HOME / "sd")
    z.unlink()


def install_sa3():
    if next((HOME / "sa3").rglob("sa3-generate.exe"), None):
        return
    print("Engine: sa3.cpp", SA3_TAG)
    dl = HOME / "sa3" / "dl"
    download(SA3_URL + "SHA256SUMS", dl / "SHA256SUMS")
    sums = {l.split()[1].lstrip("*"): l.split()[0] for l in (dl / "SHA256SUMS").read_text().splitlines() if len(l.split()) == 2}
    for name in SA3_ARCHIVES:
        download(SA3_URL + name, dl / name)
        if hashlib.sha256((dl / name).read_bytes()).hexdigest() != sums.get(name):
            sys.exit(f"SHA256 mismatch for {name}; aborting.")
        with zipfile.ZipFile(dl / name) as f:
            f.extractall(HOME / "sa3")
    shutil.rmtree(dl, ignore_errors=True)


def install_ffmpeg():
    """ffmpeg.exe into tools\\ (video posters, voice samples in any format)."""
    exe = HOME / "tools" / "ffmpeg.exe"
    if exe.exists():
        return
    print("Werkzeug: FFmpeg")
    z = HOME / "tools" / "ffmpeg.zip"
    download("https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip", z)
    with zipfile.ZipFile(z) as f:
        exe.write_bytes(f.read(next(n for n in f.namelist() if n.endswith("bin/ffmpeg.exe"))))
    z.unlink()


def install_models(groups):
    for g in groups:
        print(f"Modelle: {g} (~{SIZES[g]} GB)")
        for src, target in MODELS[g]:
            download(HF + src, HOME / target / src.rsplit("/", 1)[-1])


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
    ap.add_argument("--skip", nargs="*", default=[], choices=list(MODELS), help="parts to leave out")
    ap.add_argument("--accept-licenses", action="store_true")
    ap.add_argument("--uninstall", action="store_true", help="remove shortcuts, commands and client entries")
    a = ap.parse_args()
    if a.uninstall:
        register(True); install_commands(True); shortcuts(True)
        return print(f"Entfernt. Zum Löschen der Modelle den Ordner {HOME} löschen.")
    groups = [g for g in MODELS if g not in a.skip]
    print(LICENSES)
    print(f"\nInstalliert nach {HOME}: {', '.join(groups)} (~{sum(SIZES[g] for g in groups):.0f} GB)")
    if not a.accept_licenses and input("Lizenzen akzeptieren und installieren? [j/N] ").strip().lower() not in ("j", "y"):
        sys.exit("Abgebrochen.")
    if {"image", "fast", "video"} & set(groups):
        install_sd()
    if "sfx" in groups:
        install_sa3()
    for g, exe in (("music", "ace/ace-synth.exe"), ("voices", "tts/qwen-tts.exe")):
        if g in groups and not (HOME / exe).exists():
            sys.exit(f"{exe} fehlt in diesem Paket (Release-Zip verwenden oder --skip {g}).")
    install_ffmpeg()
    install_models(groups)
    print("Verbinden:")
    register(); install_commands(); shortcuts()
    sys.path.insert(0, str(HOME / "mct"))
    import core
    print("Status:", core.doctor())
    print("\nFertig. Start: 'Media Creation Tool' auf dem Desktop. Claude/LM Studio neu starten für /generate-image usw.")


if __name__ == "__main__":
    main()
