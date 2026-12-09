"""audiogen installer (Windows, macOS, Linux). Idempotent. Run via install.ps1 / install.sh.

Does: engines + models, `audiogen` launcher, Claude slash commands, MCP registration in
Claude Desktop, Claude Code and LM Studio. `--uninstall` reverses everything except models."""
import argparse, hashlib, json, os, platform, shutil, stat, sys, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "audiogen"))
import core  # noqa: E402

HOME, SYS, ARCH = core.HOME, platform.system(), platform.machine().lower()
ARCH = "arm64" if ARCH in ("arm64", "aarch64") else "x64"
SA3_TAG = "v0.2.7"
SA3_URL = f"https://github.com/betweentwomidnights/sa3.cpp/releases/download/{SA3_TAG}/"
SA3_ASSETS = {  # (archives, checksum file)
    "Windows": ([f"sa3-{SA3_TAG}-windows-x64-core.zip", f"sa3-{SA3_TAG}-windows-x64-vulkan.zip"], "SHA256SUMS"),
    "Darwin": ([f"sa3-{SA3_TAG}-macos-universal.zip"], "SHA256SUMS-macos"),
    "Linux": ([f"sa3-{SA3_TAG}-linux-{ARCH}-core.zip", f"sa3-{SA3_TAG}-linux-{ARCH}-vulkan.zip"], f"SHA256SUMS-linux-{ARCH}"),
}[SYS]
HF = [  # (repo, file, target dir under HOME, group)
    ("thepatch/stable-audio-3-small-sfx-GGUF", "stable-audio-3-small-sfx-dit-0.5B-v1.0-Q8_0.gguf", "models/sfx", "sfx"),
    ("thepatch/stable-audio-3-small-sfx-GGUF", "stable-audio-3-small-sfx-same-s-v1.0-Q8_0.gguf", "models/sfx", "sfx"),
    ("thepatch/stable-audio-3-small-sfx-GGUF", "stable-audio-3-small-sfx-conditioner-v1.0-F32.gguf", "models/sfx", "sfx"),
    ("thepatch/t5gemma-b-b-ul2-GGUF", "t5gemma-b-b-ul2-encoder-0.3B-v1.0-Q8_0.gguf", "models/sfx/t5gemma", "sfx"),
    ("thepatch/t5gemma-b-b-ul2-GGUF", "t5gemma-b-b-ul2-v1.0-vocab.gguf", "models/sfx/t5gemma", "sfx"),
    ("rhasspy/piper-voices", "de/de_DE/thorsten/high/de_DE-thorsten-high.onnx", "models/tts", "speech"),
    ("rhasspy/piper-voices", "de/de_DE/thorsten/high/de_DE-thorsten-high.onnx.json", "models/tts", "speech"),
    ("rhasspy/piper-voices", "en/en_US/ryan/high/en_US-ryan-high.onnx", "models/tts", "speech"),
    ("rhasspy/piper-voices", "en/en_US/ryan/high/en_US-ryan-high.onnx.json", "models/tts", "speech"),
    ("Serveurperso/ACE-Step-1.5-GGUF", "acestep-5Hz-lm-4B-Q8_0.gguf", "ace/models", "music"),
    ("Serveurperso/ACE-Step-1.5-GGUF", "Qwen3-Embedding-0.6B-Q8_0.gguf", "ace/models", "music"),
    ("Serveurperso/ACE-Step-1.5-GGUF", "acestep-v15-turbo-Q8_0.gguf", "ace/models", "music"),
    ("Serveurperso/ACE-Step-1.5-GGUF", "vae-BF16.gguf", "ace/models", "music"),
]
LICENSES = """Licenses of what gets installed (downloaded from their original sources, not redistributed by this repo):
  - Stable Audio 3 Small SFX: Stability AI Community License (free below USD 1M annual revenue)
  - T5Gemma encoder: Gemma Terms of Use
  - ACE-Step 1.5 weights (ACE Studio / StepFun) and acestep.cpp: MIT; check upstream for commercial use
  - Piper voices (Thorsten, Ryan) and piper-tts (GPL-3): see their model cards
  - sa3.cpp: MIT"""

uv = shutil.which("uv") or "uv"
BIN = Path.home() / ".local" / "bin"
APP = HOME / "app"
CMDS = Path.home() / ".claude" / "commands"
SERVER_ENTRY = {
    "command": uv,
    "args": ["run", "--quiet", "--no-project", "--with", "mcp<2", "--with", "piper-tts", str(APP / "audiogen" / "mcp_server.py")],
    "env": {"AUDIOGEN_HOME": str(HOME)},
}


def download(url: str, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"  download {url.rsplit('/', 1)[-1]}")
    urllib.request.urlretrieve(url, dest)


def chmod_x(folder: Path):
    if SYS == "Windows":
        return
    for f in folder.rglob("*"):
        if f.is_file() and f.suffix in ("", ".so", ".dylib") or ".so." in f.name:
            f.chmod(f.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def install_app():
    if ROOT != APP:
        for name in ("audiogen", "commands"):
            shutil.copytree(ROOT / name, APP / name, dirs_exist_ok=True)


def install_sa3():
    if next((HOME / "sa3").rglob("sa3-generate*"), None):
        return print("sa3: already installed")
    archives, sums_name = SA3_ASSETS
    dl = HOME / "dl"
    download(SA3_URL + sums_name, dl / sums_name)
    sums = {l.split()[1].lstrip("*"): l.split()[0] for l in (dl / sums_name).read_text().splitlines() if len(l.split()) == 2}
    for name in archives:
        download(SA3_URL + name, dl / name)
        got = hashlib.sha256((dl / name).read_bytes()).hexdigest()
        if got != sums.get(name):
            sys.exit(f"SHA256 mismatch for {name}; aborting.")
        with zipfile.ZipFile(dl / name) as z:
            z.extractall(HOME / "sa3")
    chmod_x(HOME / "sa3")
    shutil.rmtree(dl, ignore_errors=True)


def install_ace():
    if next((HOME / "ace").rglob("ace-synth*"), None):
        return print("ace: already installed")
    src = ROOT / "ace"
    if not src.exists():
        sys.exit("ace/ binaries missing in this package (use the release zip for your OS, or --skip music).")
    shutil.copytree(src, HOME / "ace", dirs_exist_ok=True)
    chmod_x(HOME / "ace")


def install_models(groups):
    from huggingface_hub import hf_hub_download
    for repo, fname, target, group in HF:
        if group in groups and not next((HOME / target).rglob(Path(fname).name), None):
            print(f"  model {fname}")
            hf_hub_download(repo, fname, local_dir=HOME / target)


def install_launcher():
    BIN.mkdir(parents=True, exist_ok=True)
    cli = APP / "audiogen" / "cli.py"
    base = f'"{uv}" run --quiet --no-project --with "mcp<2" --with piper-tts "{cli}"'
    env_sh = f'export AUDIOGEN_HOME="{HOME}"\n' if os.environ.get("AUDIOGEN_HOME") else ""
    (BIN / "audiogen").write_text(f"#!/bin/sh\n{env_sh}exec {base} \"$@\"\n", newline="\n")
    (BIN / "audiogen").chmod(0o755)
    if SYS == "Windows":  # .cmd for cmd/PowerShell, extensionless sh script above for Git Bash
        env_cmd = f'set "AUDIOGEN_HOME={HOME}"\r\n' if os.environ.get("AUDIOGEN_HOME") else ""
        (BIN / "audiogen.cmd").write_text(f"@echo off\r\n{env_cmd}{base} %*\r\n", newline="")
    if str(BIN) not in os.environ.get("PATH", ""):
        print(f"NOTE: add {BIN} to your PATH so `audiogen` is found.")


def config_paths():
    h = Path.home()
    desk = {"Windows": Path(os.environ.get("APPDATA", h)) / "Claude",
            "Darwin": h / "Library" / "Application Support" / "Claude",
            "Linux": h / ".config" / "Claude"}[SYS] / "claude_desktop_config.json"
    # (path, create-if-missing, entry extras)
    return [("Claude Desktop", desk, False, {}), ("Claude Code", h / ".claude.json", True, {"type": "stdio"}),
            ("LM Studio", h / ".lmstudio" / "mcp.json", False, {})]


def edit_config(path: Path, entry, remove=False):
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if path.exists() and not Path(f"{path}.audiogen.bak").exists():
        shutil.copy(path, f"{path}.audiogen.bak")
    servers = data.setdefault("mcpServers", {})
    servers.pop("audiogen", None) if remove else servers.__setitem__("audiogen", entry)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def register(remove=False):
    for name, path, create, extra in config_paths():
        if path.exists() or (not remove and (create or path.parent.exists())):
            edit_config(path, {**SERVER_ENTRY, **extra}, remove)
            print(f"  {name}: {'removed from' if remove else 'registered in'} {path}")
        else:
            print(f"  {name}: not found, skipped")
    snippet = HOME / "mcp-snippet.json"
    snippet.write_text(json.dumps({"mcpServers": {"audiogen": SERVER_ENTRY}}, indent=2), encoding="utf-8")
    if not remove:
        print(f"  Any other MCP client with stdio support (not ChatGPT: it only takes remote servers): paste {snippet}")


def install_commands(remove=False):
    CMDS.mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "commands").glob("*.md"):
        (CMDS / f.name).unlink(missing_ok=True) if remove else shutil.copy(f, CMDS / f.name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip", nargs="*", default=[], choices=["music", "sfx", "speech"], help="features to leave out")
    ap.add_argument("--accept-licenses", action="store_true")
    ap.add_argument("--uninstall", action="store_true", help="remove launcher, commands, registrations (keeps models)")
    a = ap.parse_args()
    if a.uninstall:
        register(remove=True); install_commands(remove=True)
        for f in ("audiogen", "audiogen.cmd"):
            (BIN / f).unlink(missing_ok=True)
        return print(f"Removed. Delete {HOME} to free the models.")
    print(LICENSES)
    if not a.accept_licenses and input("Accept? [y/N] ").strip().lower() != "y":
        sys.exit("Aborted.")
    groups = {"music", "sfx", "speech"} - set(a.skip)
    install_app()
    if "sfx" in groups:
        install_sa3()
    if "music" in groups:
        install_ace()
    install_models(groups)
    install_launcher(); install_commands(); register()
    print("Health:", core.doctor())
    print("Done. Restart Claude / LM Studio, then try: /generate-sfx door slam")


if __name__ == "__main__":
    main()
