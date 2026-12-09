#!/usr/bin/env python3
"""Installer for local-media (Windows, macOS, Linux). Python 3.8+, stdlib only.

  python install.py [--video] [--no-fast] [--home DIR] [--uninstall]

Installs the stable-diffusion.cpp backend, the models, the MCP server and connects Claude Code,
Claude Desktop and LM Studio automatically (only the ones that are installed).
"""
import argparse, glob, json, os, platform, re, shutil, sys, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SYS = platform.system()
HF = "https://huggingface.co/"
MODELS = {
    "image": [
        (HF + "leejet/Qwen-Image-2.1-GGUF/resolve/main/qwen_image_2.1-Q4_K.gguf", "qwen_image_2.1-Q4_K.gguf"),
        (HF + "Comfy-Org/Qwen-Image-2.1/resolve/main/vae/qwen_image_2.1_vae_bf16.safetensors", "qwen_image_2.1_vae_bf16.safetensors"),
        (HF + "Qwen/Qwen3-VL-8B-Instruct-GGUF/resolve/main/Qwen3VL-8B-Instruct-Q4_K_M.gguf", "Qwen3VL-8B-Instruct-Q4_K_M.gguf"),
        (HF + "Qwen/Qwen3-VL-8B-Instruct-GGUF/resolve/main/mmproj-Qwen3VL-8B-Instruct-F16.gguf", "mmproj-Qwen3VL-8B-Instruct-F16.gguf"),
    ],
    "fast": [
        (HF + "leejet/Z-Image-Turbo-GGUF/resolve/main/z_image_turbo-Q4_K.gguf", "z_image_turbo-Q4_K.gguf"),
        (HF + "Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors", "ae.safetensors"),
        (HF + "unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_K_M.gguf", "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"),
    ],
    "video": [
        (HF + "QuantStack/Wan2.2-TI2V-5B-GGUF/resolve/main/Wan2.2-TI2V-5B-Q4_K_M.gguf", "Wan2.2-TI2V-5B-Q4_K_M.gguf"),
        (HF + "Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors", "wan2.2_vae.safetensors"),
        (HF + "city96/umt5-xxl-encoder-gguf/resolve/main/umt5-xxl-encoder-Q4_K_M.gguf", "umt5-xxl-encoder-Q4_K_M.gguf"),
    ],
}


def default_home():
    base = os.environ.get("LOCALAPPDATA") if SYS == "Windows" else os.path.expanduser("~/.local/share")
    return os.path.join(base or os.path.expanduser("~"), "local-media")


def download(url, dest):
    """Resumable download with simple progress output."""
    have = os.path.getsize(dest) if os.path.exists(dest) else 0
    req = urllib.request.Request(url, headers={"User-Agent": "local-media-installer"})
    if have:
        req.add_header("Range", f"bytes={have}-")
    try:
        r = urllib.request.urlopen(req, timeout=60)
    except urllib.error.HTTPError as e:
        if e.code == 416:  # already complete
            return
        raise
    total = have + int(r.headers.get("Content-Length") or 0)
    if have and r.status != 206:
        have = 0
    done, last = have, 0
    with open(dest, "ab" if have else "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
            done += len(b)
            if done - last > 50 << 20:
                last = done
                print(f"\r  {os.path.basename(dest)}: {done >> 20} / {total >> 20} MB", end="", flush=True)
    print(f"\r  {os.path.basename(dest)}: {done >> 20} MB done" + " " * 20)


def get_backend(home):
    bindir = os.path.join(home, "bin")
    exe = "sd-cli.exe" if SYS == "Windows" else "sd-cli"
    if glob.glob(os.path.join(bindir, "**", exe), recursive=True):
        return
    pats = {"Windows": r"win-vulkan-x64\.zip$", "Linux": r"Linux.*x86_64-vulkan\.zip$", "Darwin": r"Darwin.*arm64\.zip$"}
    if SYS not in pats:
        sys.exit("Unsupported OS: " + SYS)
    rel = json.load(urllib.request.urlopen("https://api.github.com/repos/leejet/stable-diffusion.cpp/releases/latest"))
    asset = next((a for a in rel["assets"] if re.search(pats[SYS], a["name"])), None)
    if not asset:
        sys.exit("No matching stable-diffusion.cpp build found for this OS (Intel Macs are not supported).")
    os.makedirs(bindir, exist_ok=True)
    z = os.path.join(bindir, asset["name"])
    print("Backend:", asset["name"])
    download(asset["browser_download_url"], z)
    with zipfile.ZipFile(z) as zf:
        zf.extractall(bindir)
    os.remove(z)
    for p in glob.glob(os.path.join(bindir, "**", "sd-*"), recursive=True):
        if os.path.isfile(p) and not p.endswith((".txt", ".dll", ".zip", ".bat", ".sh")):
            os.chmod(p, 0o755)


def read_json(p):
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8-sig") as f:
        return json.load(f)


def write_json(p, data):
    if os.path.exists(p) and not os.path.exists(p + ".bak"):
        shutil.copy2(p, p + ".bak")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def connect(home, remove=False):
    server = os.path.join(home, "server", "local_media.py")
    entry = {"command": sys.executable, "args": [server], "env": {"LOCAL_MEDIA_HOME": home}}
    ff = shutil.which("ffmpeg")
    if ff:
        entry["env"]["FFMPEG"] = ff
    h = os.path.expanduser("~")
    desktop = {"Windows": os.path.join(os.environ.get("APPDATA", h), "Claude"),
               "Darwin": os.path.join(h, "Library", "Application Support", "Claude")}.get(SYS, os.path.join(h, ".config", "Claude"))
    targets = [("Claude Code", os.path.join(h, ".claude.json"), {"type": "stdio", **entry}, os.path.isdir(os.path.join(h, ".claude")) or os.path.exists(os.path.join(h, ".claude.json"))),
               ("Claude Desktop", os.path.join(desktop, "claude_desktop_config.json"), entry, os.path.isdir(desktop)),
               ("LM Studio", os.path.join(h, ".lmstudio", "mcp.json"), entry, os.path.isdir(os.path.join(h, ".lmstudio")))]
    for name, path, e, present in targets:
        if not present:
            continue
        cfg = read_json(path)
        servers = cfg.setdefault("mcpServers", {})
        if remove:
            servers.pop("local-media", None)
        else:
            servers["local-media"] = e
        write_json(path, cfg)
        print(("Removed from " if remove else "Connected: ") + name)
    cmds = os.path.join(h, ".claude", "commands")
    for f in glob.glob(os.path.join(home, "commands", "*.md")):
        dst = os.path.join(cmds, os.path.basename(f))
        if remove:
            if os.path.exists(dst):
                os.remove(dst)
        elif os.path.isdir(os.path.join(h, ".claude")):
            os.makedirs(cmds, exist_ok=True)
            shutil.copy2(f, dst)
    if not remove:
        print("\nOther MCP clients (ChatGPT desktop, Cursor, ...): add a stdio server with\n  command: " + entry["command"] + "\n  args:    " + server + "\n  env:     LOCAL_MEDIA_HOME=" + home)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", action="store_true", help="also install the video model (~8 GB)")
    ap.add_argument("--no-fast", action="store_true", help="skip the fast Z-Image model (~6 GB)")
    ap.add_argument("--home", default=default_home())
    ap.add_argument("--uninstall", action="store_true")
    a = ap.parse_args()
    home = os.path.abspath(a.home)
    if a.uninstall:
        connect(home, remove=True)
        print("Disconnected. Delete this folder to free disk space:", home)
        return
    root = os.path.dirname(HERE)  # extracted release: app files live next to installer/
    for sub in ("server", "commands"):
        shutil.copytree(os.path.join(root, sub), os.path.join(home, sub), dirs_exist_ok=True)
    os.makedirs(os.path.join(home, "models"), exist_ok=True)
    get_backend(home)
    groups = ["image"] + ([] if a.no_fast else ["fast"]) + (["video"] if a.video else [])
    for g in groups:
        print(f"Models: {g}")
        for url, name in MODELS[g]:
            download(url, os.path.join(home, "models", name))
    connect(home)
    print("\nDone. Restart Claude / LM Studio, then try:  /generate-image a red fox in snow")


if __name__ == "__main__":
    main()
