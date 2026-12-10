"""Native Windows desktop app (Qt): create, view, play, export and edit media. Fully offline;
engines start per job and exit afterwards."""
import json, os, shutil, subprocess, sys, threading, time
from pathlib import Path

from PySide6.QtCore import QObject, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QApplication, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGraphicsPixmapItem,
                               QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QSlider,
                               QSpinBox, QSplitter, QStackedWidget, QStyle, QToolBar, QVBoxLayout, QWidget)

sys.path.insert(0, str(Path(__file__).parent))
import core  # noqa: E402
from tools import TOOLS  # noqa: E402

SETTINGS = core.HOME / "settings.json"
IMAGES, VIDEOS, AUDIO = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}, {".mp4", ".webm", ".avi"}, {".wav", ".mp3"}

# (tool, label, needs-key, fields); field = (key, label, kind, default, options)
MODES = [
    ("generate_image", "Bild", "image", [
        ("prompt", "Beschreibung", "area", "", None),
        ("quality", "Modell", "choice", "best", {"best": "Beste Qualität (Qwen Image 2.1)", "fast": "Schnell (Z-Image-Turbo)"}),
        ("width", "Breite", "int", 1024, (256, 2048)), ("height", "Höhe", "int", 1024, (256, 2048)),
        ("seed", "Seed (-1 = zufällig)", "int", -1, (-1, 2**31 - 1))]),
    ("edit_image", "Bild bearbeiten", "image", [
        ("image_path", "Bild", "image", "", None),
        ("instruction", "Was soll sich ändern?", "area", "", None),
        ("seed", "Seed (-1 = zufällig)", "int", -1, (-1, 2**31 - 1))]),
    ("generate_video", "Video", "video", [
        ("prompt", "Beschreibung mit Bewegung und Kamera", "area", "", None),
        ("seconds", "Sekunden", "float", 2, (1, 5)),
        ("width", "Breite", "int", 832, (256, 1280)), ("height", "Höhe", "int", 480, (256, 1280)),
        ("seed", "Seed (-1 = zufällig)", "int", -1, (-1, 2**31 - 1))]),
    ("generate_music", "Musik", "music", [
        ("caption", "Stil, Stimmung, Instrumente", "area", "", None),
        ("lyrics", "Songtext mit [Verse]/[Chorus], leer = instrumental", "area", "", None),
        ("seconds", "Sekunden", "int", 60, (10, 180)),
        ("language", "Gesangssprache", "text", "de", None)]),
    ("generate_sfx", "Sound-Effekt", "sfx", [
        ("prompt", "Beschreibung", "area", "", None),
        ("seconds", "Sekunden", "int", 6, (1, 30))]),
    ("generate_speech", "Sprache", "speech", [
        ("text", "Text", "area", "", None),
        ("lang", "Sprache", "choice", "de", {"de": "Deutsch", "en": "Englisch"})]),
]


def load_settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def apply_theme(app, dark):
    app.setStyle("Fusion")
    if not dark:
        return app.setPalette(app.style().standardPalette())
    p = QPalette()
    base, panel, text, accent = QColor(24, 26, 31), QColor(34, 37, 43), QColor(232, 234, 237), QColor(124, 156, 255)
    for role, color in [(QPalette.Window, panel), (QPalette.WindowText, text), (QPalette.Base, base),
                        (QPalette.AlternateBase, panel), (QPalette.Text, text), (QPalette.Button, panel),
                        (QPalette.ButtonText, text), (QPalette.ToolTipBase, panel), (QPalette.ToolTipText, text),
                        (QPalette.Highlight, accent), (QPalette.HighlightedText, QColor(10, 12, 16)),
                        (QPalette.PlaceholderText, QColor(140, 145, 155)), (QPalette.Link, accent)]:
        p.setColor(role, color)
    for role in (QPalette.Text, QPalette.ButtonText, QPalette.WindowText):
        p.setColor(QPalette.Disabled, role, QColor(120, 124, 132))
    app.setPalette(p)


class ImageView(QGraphicsView):
    """Zoom with the mouse wheel, drag to pan, double-click to fit."""

    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.item = QGraphicsPixmapItem()
        self.item.setTransformationMode(Qt.SmoothTransformation)
        self.scene().addItem(self.item)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)

    def show_image(self, path):
        self.item.setPixmap(QPixmap(str(path)))
        self.scene().setSceneRect(self.item.boundingRect())
        self.fit()

    def fit(self):
        self.resetTransform()
        r = self.item.boundingRect()
        if r.width() > self.viewport().width() or r.height() > self.viewport().height():
            self.fitInView(self.item, Qt.KeepAspectRatio)

    def wheelEvent(self, e):
        f = 1.25 if e.angleDelta().y() > 0 else 0.8
        self.scale(f, f)

    def mouseDoubleClickEvent(self, e):
        self.fit()


class MediaView(QWidget):
    """Video and audio player with play/pause, seek bar, time and volume."""

    def __init__(self):
        super().__init__()
        self.player, self.audio = QMediaPlayer(self), QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.video = QVideoWidget()
        self.player.setVideoOutput(self.video)
        self.cover = QLabel(alignment=Qt.AlignCenter)
        self.cover.setStyleSheet("font-size: 64px;")
        self.play = QPushButton(icon=self.style().standardIcon(QStyle.SP_MediaPlay))
        self.play.setToolTip("Abspielen / Pause (Leertaste)")
        self.play.setShortcut(Qt.Key_Space)
        self.play.clicked.connect(lambda: self.player.pause() if self.player.isPlaying() else self.player.play())
        self.seek = QSlider(Qt.Horizontal)
        self.seek.sliderMoved.connect(self.player.setPosition)
        self.time = QLabel("0:00 / 0:00")
        self.loop = QPushButton("Wiederholen", checkable=True)
        self.vol = QSlider(Qt.Horizontal, maximumWidth=110, value=80, toolTip="Lautstärke")
        self.vol.valueChanged.connect(lambda v: self.audio.setVolume(v / 100))
        self.audio.setVolume(0.8)
        self.player.positionChanged.connect(self.on_pos)
        self.player.durationChanged.connect(lambda d: self.seek.setRange(0, d))
        self.player.playbackStateChanged.connect(lambda s: self.play.setIcon(self.style().standardIcon(
            QStyle.SP_MediaPause if s == QMediaPlayer.PlayingState else QStyle.SP_MediaPlay)))
        self.player.mediaStatusChanged.connect(
            lambda s: self.player.play() if s == QMediaPlayer.EndOfMedia and self.loop.isChecked() else None)
        bar = QHBoxLayout()
        for w in (self.play, self.seek, self.time, self.loop, QLabel("🔊"), self.vol):
            bar.addWidget(w)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.video, 1)
        lay.addWidget(self.cover, 1)
        lay.addLayout(bar)

    def on_pos(self, ms):
        if not self.seek.isSliderDown():
            self.seek.setValue(ms)
        fmt = lambda t: f"{t // 60000}:{t // 1000 % 60:02d}"
        self.time.setText(f"{fmt(ms)} / {fmt(self.player.duration())}")

    def open(self, path, is_video):
        self.video.setVisible(is_video)
        self.cover.setVisible(not is_video)
        self.cover.setText("🎵" if not is_video else "")
        self.player.setSource(QUrl.fromLocalFile(str(path)))
        self.loop.setChecked(is_video)  # short clips loop by default
        self.player.play()

    def stop(self):
        self.player.stop()
        self.player.setSource(QUrl())


class Job(QObject):
    done = Signal(object, float)
    failed = Signal(str)


class Main(QMainWindow):
    def __init__(self, app):
        super().__init__()
        self.app, self.settings, self.current, self.inputs = app, load_settings(), None, {}
        self.status = core.doctor()
        self.setWindowTitle("Media Creation Tool")
        self.resize(1400, 860)
        self.setAcceptDrops(True)

        tb = QToolBar(movable=False)
        self.addToolBar(tb)
        for text, tip, fn in [("Bild importieren …", "Eigenes Bild laden und bearbeiten (oder Bild ins Fenster ziehen)", self.import_image),
                              ("Exportieren …", "Aktuelles Element an einen Ort deiner Wahl speichern", self.export),
                              ("Im Ordner zeigen", "Ausgabeordner im Explorer öffnen", self.reveal)]:
            a = QAction(text, self, toolTip=tip)
            a.triggered.connect(fn)
            tb.addAction(a)
        tb.addSeparator()
        self.dark = QAction("Darkmode", self, checkable=True, checked=self.settings.get("dark", True))
        self.dark.toggled.connect(self.set_dark)
        tb.addAction(self.dark)

        self.modes = QListWidget(maximumWidth=210)
        for tool, label, need, _ in MODES:
            QListWidgetItem(label if self.status.get(need, True) else f"{label} (nicht installiert)", self.modes)
        self.modes.currentRowChanged.connect(self.build_form)

        self.form_box = QWidget()
        self.form = QFormLayout(self.form_box)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.form.setLabelAlignment(Qt.AlignRight)
        self.go = QPushButton("Erstellen", default=True)
        self.go.setShortcut("Ctrl+Return")
        self.go.setToolTip("Erstellen (Strg+Enter)")
        self.go.clicked.connect(self.run)
        self.msg = QLabel(wordWrap=True)
        left = QWidget(minimumWidth=380)
        ll = QVBoxLayout(left)
        ll.addWidget(self.form_box)
        ll.addWidget(self.go, alignment=Qt.AlignLeft)
        ll.addWidget(self.msg)
        ll.addStretch()

        self.image_view, self.media_view = ImageView(), MediaView()
        self.empty = QLabel("Noch nichts ausgewählt. Erstelle etwas oder wähle ein Element im Verlauf.",
                            alignment=Qt.AlignCenter, wordWrap=True)
        self.viewer = QStackedWidget()
        for w in (self.empty, self.image_view, self.media_view):
            self.viewer.addWidget(w)
        self.caption = QLabel(textInteractionFlags=Qt.TextSelectableByMouse)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.addWidget(self.viewer, 1)
        rl.addWidget(self.caption)

        self.history = QListWidget(viewMode=QListWidget.ListMode, iconSize=QSize(64, 64), maximumWidth=320,
                                   textElideMode=Qt.ElideMiddle, uniformItemSizes=True)
        self.history.currentItemChanged.connect(lambda it, _: it and self.show_item(Path(it.data(Qt.UserRole))))

        split = QSplitter()
        for w in (self.modes, left, right, self.history):
            split.addWidget(w)
        split.setSizes([180, 380, 640, 260])
        self.setCentralWidget(split)

        self.job, self.t0 = Job(), 0.0
        self.job.done.connect(self.done)
        self.job.failed.connect(self.fail)
        self.timer = QTimer(self, interval=1000, timeout=lambda: self.msg.setText(
            f"Wird erstellt … {int(time.time() - self.t0)} s. Die Engine läuft nur während dieser Zeit."))
        self.modes.setCurrentRow(0)
        self.load_history()

    # ----- settings -----
    def set_dark(self, on):
        apply_theme(self.app, on)
        self.settings["dark"] = on
        SETTINGS.write_text(json.dumps(self.settings), encoding="utf-8")

    # ----- form -----
    def build_form(self, row):
        while self.form.rowCount():
            self.form.removeRow(0)
        self.inputs = {}
        for key, label, kind, default, opts in MODES[row][3]:
            if kind == "area":
                w = QPlainTextEdit()
                w.setFixedHeight(110)
            elif kind == "choice":
                w = QComboBox()
                for k, v in opts.items():
                    w.addItem(v, k)
            elif kind == "int":
                w = QSpinBox(minimum=opts[0], maximum=opts[1], value=default)
            elif kind == "float":
                w = QDoubleSpinBox(minimum=opts[0], maximum=opts[1], value=default, singleStep=0.5)
            elif kind == "image":
                w = QWidget()
                h = QHBoxLayout(w)
                h.setContentsMargins(0, 0, 0, 0)
                edit = QLineEdit(placeholderText="Bild importieren, im Verlauf wählen oder ins Fenster ziehen")
                if self.current and self.current.suffix.lower() in IMAGES:
                    edit.setText(str(self.current))
                pick = QPushButton("Importieren …")
                pick.clicked.connect(self.import_image)
                h.addWidget(edit, 1)
                h.addWidget(pick)
                self.inputs[key] = (kind, edit)
                self.form.addRow(label, w)
                continue
            else:
                w = QLineEdit(str(default))
            self.inputs[key] = (kind, w)
            self.form.addRow(label, w)

    def args(self):
        out = {}
        for key, (kind, w) in self.inputs.items():
            if kind == "area":
                out[key] = w.toPlainText().strip()
            elif kind == "choice":
                out[key] = w.currentData()
            elif kind in ("int", "float"):
                out[key] = w.value()
            else:
                out[key] = w.text().strip()
        return out

    # ----- run -----
    def run(self):
        tool, args = MODES[self.modes.currentRow()][0], self.args()
        missing = [k for k, v in args.items() if v == "" and k not in ("lyrics", "language")]
        if missing:
            return self.msg.setText("Bitte ausfüllen: " + ", ".join(missing))
        self.go.setEnabled(False)
        self.t0 = time.time()
        self.timer.start()
        self.timer.timeout.emit()

        def work():
            try:
                self.job.done.emit(TOOLS[tool][0](args), time.time() - self.t0)
            except Exception as e:
                self.job.failed.emit(str(e))

        threading.Thread(target=work, daemon=True).start()

    def done(self, path, secs):
        self.timer.stop()
        self.go.setEnabled(True)
        self.msg.setText(f"Fertig nach {int(secs)} s.")
        self.load_history(select=path)

    def fail(self, err):
        self.timer.stop()
        self.go.setEnabled(True)
        self.msg.setText("Fehler: " + err[-600:])

    # ----- viewer -----
    def show_item(self, path: Path):
        self.current = path
        self.media_view.stop()
        ext = path.suffix.lower()
        if ext in IMAGES:
            self.image_view.show_image(path)
            self.viewer.setCurrentWidget(self.image_view)
            if self.modes.currentRow() == 1 and "image_path" in self.inputs:
                self.inputs["image_path"][1].setText(str(path))
        elif ext in VIDEOS | AUDIO:
            self.viewer.setCurrentWidget(self.media_view)
            self.media_view.open(path, ext in VIDEOS)
        self.caption.setText(f"{path.name}  ·  {path.stat().st_size / 1e6:.1f} MB"
                             + ("  ·  Mausrad = Zoom, Doppelklick = einpassen" if ext in IMAGES else ""))

    def load_history(self, select=None):
        core.OUT.mkdir(parents=True, exist_ok=True)
        poster = lambda f: f.suffix == ".jpg" and any(f.with_suffix(e).exists() for e in VIDEOS)  # video preview frames
        files = sorted((f for f in core.OUT.iterdir() if f.suffix.lower() in IMAGES | VIDEOS | AUDIO and not poster(f)),
                       key=lambda f: f.stat().st_mtime, reverse=True)[:300]
        self.history.blockSignals(True)
        self.history.clear()
        icons = {"v": self.style().standardIcon(QStyle.SP_MediaPlay), "a": self.style().standardIcon(QStyle.SP_MediaVolume)}
        for f in files:
            ext = f.suffix.lower()
            if ext in IMAGES:
                icon = QIcon(QPixmap(str(f)).scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            elif ext in VIDEOS and f.with_suffix(".jpg").exists():
                icon = QIcon(QPixmap(str(f.with_suffix(".jpg"))).scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                icon = icons["v" if ext in VIDEOS else "a"]
            it = QListWidgetItem(icon, f.name, self.history)
            it.setData(Qt.UserRole, str(f))
        self.history.blockSignals(False)
        if select:
            for i in range(self.history.count()):
                if self.history.item(i).data(Qt.UserRole) == str(select):
                    self.history.setCurrentRow(i)

    # ----- import / export -----
    def import_image(self, path=None):
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, "Bild importieren", str(Path.home() / "Pictures"),
                                                  "Bilder (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            return
        src = Path(path)
        dst = core.OUT / f"import_{time.strftime('%Y%m%d_%H%M%S')}_{src.stem}.png"
        core.OUT.mkdir(parents=True, exist_ok=True)
        if not QPixmap(str(src)).save(str(dst), "PNG"):  # PNG copy: the engine reads PNG reliably
            return QMessageBox.warning(self, "Import", f"Das Bild konnte nicht gelesen werden:\n{src}")
        self.modes.setCurrentRow(1)
        self.load_history(select=dst)
        self.inputs["image_path"][1].setText(str(dst))
        self.msg.setText("Bild importiert. Beschreibe jetzt die Änderung und klicke auf Erstellen.")

    def export(self):
        if not self.current:
            return self.msg.setText("Erst ein Element im Verlauf auswählen.")
        ext = self.current.suffix
        dst, _ = QFileDialog.getSaveFileName(self, "Exportieren", str(Path.home() / "Desktop" / self.current.name),
                                             f"{ext[1:].upper()} (*{ext})")
        if dst:
            shutil.copy2(self.current, dst)
            self.msg.setText(f"Exportiert nach {dst}")

    def reveal(self):
        if self.current:
            subprocess.Popen(["explorer", "/select,", str(self.current)])
        else:
            os.startfile(core.OUT)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for url in e.mimeData().urls():
            if Path(url.toLocalFile()).suffix.lower() in IMAGES:
                return self.import_image(url.toLocalFile())

    def closeEvent(self, e):
        self.media_view.stop()
        super().closeEvent(e)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Media Creation Tool")
    app.setStyleSheet("QListWidget::item { padding: 6px; } QPushButton { padding: 6px 14px; }")
    win = Main(app)
    apply_theme(app, win.dark.isChecked())
    win.show()
    if len(sys.argv) > 1 and Path(sys.argv[1]).is_file():  # "Open with": show a file right away
        win.show_item(Path(sys.argv[1]))
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
