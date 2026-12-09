"""Build the three per-OS release zips into dist/ (python scripts/build_release.py)."""
import os, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OS = {"windows": "install.bat", "macos": "install.sh", "linux": "install.sh"}
os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
for name, launcher in OS.items():
    path = os.path.join(ROOT, "dist", f"local-media-{name}.zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for d in ("server", "commands", "installer"):
            for base, _, files in os.walk(os.path.join(ROOT, d)):
                if "__pycache__" in base:
                    continue
                for f in files:
                    full = os.path.join(base, f)
                    z.write(full, os.path.relpath(full, ROOT))
        z.write(os.path.join(ROOT, "README.md"), "README.md")
        info = zipfile.ZipInfo(launcher)
        info.external_attr = 0o755 << 16  # keep +x for the shell launcher
        with open(os.path.join(ROOT, launcher), "rb") as f:
            data = f.read()
        if launcher.endswith(".sh"):
            data = data.replace(b"\r\n", b"\n")  # CRLF would break the shebang on Linux/macOS
        z.writestr(info, data, zipfile.ZIP_DEFLATED)
    print(path)
