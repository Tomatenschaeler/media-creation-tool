"""Headless smoke test of the desktop app: viewer for each media type, import, export, theme switch.
Run: .venv\\Scripts\\python.exe tests\\test_app.py"""
import os, sys, tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mct"))
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog  # noqa: E402

import app as A  # noqa: E402

qapp = QApplication([])
A.SETTINGS = Path(tempfile.mkdtemp()) / "settings.json"  # don't touch the user's settings
win = A.Main(qapp)
out = A.core.OUT

# viewer picks the right page per type
for ext, page in ((".png", win.image_view), (".mp4", win.media_view), (".wav", win.media_view), (".mp3", win.media_view)):
    f = next((p for p in out.glob(f"*{ext}")), None)
    if f:
        win.show_item(f)
        assert win.viewer.currentWidget() is page, ext

# import: any image becomes a PNG in out/ and is set as the edit source
src = Path(tempfile.mkdtemp()) / "mine.jpg"
img = QImage(64, 48, QImage.Format_RGB32)
img.fill(QColor("red"))
img.save(str(src))
win.import_image(str(src))
dst = Path(win.inputs["image_path"][1].text())
assert win.modes.currentRow() == 1 and dst.exists() and dst.suffix == ".png", dst

# export copies the current item
target = Path(tempfile.mkdtemp()) / "export.png"
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(target), ""))
win.export()
assert target.read_bytes() == dst.read_bytes()
dst.unlink()

# theme switch persists
win.dark.setChecked(False)
assert A.load_settings()["dark"] is False
win.dark.setChecked(True)
assert A.load_settings()["dark"] is True
win.media_view.stop()
print("ok")
