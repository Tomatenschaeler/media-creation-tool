"""Native Windows desktop client (Tkinter). Runs fully offline; engines start per job and exit afterwards."""
import os, sys, threading, time, tkinter as tk, winsound
from pathlib import Path
from tkinter import filedialog, ttk

sys.path.insert(0, str(Path(__file__).parent))
import core  # noqa: E402
from tools import TOOLS  # noqa: E402

# (tool, label, needs-key, fields); field = (key, label, kind, default, options)
MODES = [
    ("generate_image", "Bild", "image", [
        ("prompt", "Beschreibung (Englisch klappt am besten)", "area", "", None),
        ("quality", "Modell", "choice", "best", {"best": "Beste Qualität (Qwen Image 2.1)", "fast": "Schnell (Z-Image-Turbo)"}),
        ("width", "Breite", "int", 1024, None), ("height", "Höhe", "int", 1024, None),
        ("seed", "Seed (-1 = zufällig)", "int", -1, None)]),
    ("edit_image", "Bild bearbeiten", "image", [
        ("image_path", "Bild", "file", "", None),
        ("instruction", "Was soll sich ändern?", "area", "", None),
        ("seed", "Seed (-1 = zufällig)", "int", -1, None)]),
    ("generate_video", "Video", "video", [
        ("prompt", "Beschreibung mit Bewegung und Kamera", "area", "", None),
        ("seconds", "Sekunden (1-5)", "float", 2, None),
        ("width", "Breite", "int", 832, None), ("height", "Höhe", "int", 480, None),
        ("seed", "Seed (-1 = zufällig)", "int", -1, None)]),
    ("generate_music", "Musik", "music", [
        ("caption", "Stil, Stimmung, Instrumente (Englisch)", "area", "", None),
        ("lyrics", "Songtext mit [Verse]/[Chorus] (leer = instrumental)", "area", "", None),
        ("seconds", "Sekunden (10-180)", "int", 60, None),
        ("language", "Gesangssprache", "text", "de", None)]),
    ("generate_sfx", "Sound-Effekt", "sfx", [
        ("prompt", "Beschreibung (Englisch)", "area", "", None),
        ("seconds", "Sekunden (1-30)", "int", 6, None)]),
    ("generate_speech", "Sprache", "speech", [
        ("text", "Text", "area", "", None),
        ("lang", "Sprache", "choice", "de", {"de": "Deutsch", "en": "Englisch"})]),
]
MEDIA = {".png", ".jpg", ".mp4", ".webm", ".avi", ".wav", ".mp3"}


class App:
    def __init__(self, root):
        self.root, self.inputs, self.photo, self.current = root, {}, None, None
        root.title("Media Creation Tool")
        root.geometry("1200x780")
        root.minsize(900, 600)
        ttk.Style().theme_use("vista")
        self.status = core.doctor()

        side = ttk.Frame(root, padding=10)
        side.pack(side="left", fill="y")
        self.mode = tk.StringVar(value=MODES[0][0])
        for tool, label, need, _ in MODES:
            text = label if self.status.get(need, True) else f"{label} (nicht installiert)"
            ttk.Radiobutton(side, text=text, value=tool, variable=self.mode, command=self.build_form).pack(anchor="w", pady=3)

        hist = ttk.Frame(root, padding=10)
        hist.pack(side="right", fill="y")
        ttk.Label(hist, text="Verlauf").pack(anchor="w")
        self.history = tk.Listbox(hist, width=34, activestyle="none")
        self.history.pack(fill="y", expand=True, pady=(4, 6))
        self.history.bind("<<ListboxSelect>>", lambda e: self.pick_history())
        ttk.Button(hist, text="Ordner öffnen", command=lambda: os.startfile(core.OUT)).pack(fill="x")

        main = ttk.Frame(root, padding=10)
        main.pack(side="left", fill="both", expand=True)
        self.form = ttk.Frame(main)
        self.form.pack(fill="x")
        self.go = ttk.Button(main, text="Erstellen", command=self.run)
        self.go.pack(anchor="w", pady=8)
        self.msg = ttk.Label(main, text="", wraplength=640)
        self.msg.pack(anchor="w")
        self.preview = ttk.Label(main)
        self.preview.pack(anchor="w", pady=8)
        self.actions = ttk.Frame(main)
        self.actions.pack(anchor="w")
        self.build_form()
        self.load_history()

    def build_form(self):
        for w in self.form.winfo_children():
            w.destroy()
        self.inputs = {}
        fields = next(m[3] for m in MODES if m[0] == self.mode.get())
        for key, label, kind, default, opts in fields:
            ttk.Label(self.form, text=label).pack(anchor="w", pady=(8, 2))
            if kind == "area":
                w = tk.Text(self.form, height=5, wrap="word", font=("Segoe UI", 10))
                w.pack(fill="x")
                self.inputs[key] = (kind, w)
            elif kind == "choice":
                names = list(opts.values())
                var = tk.StringVar(value=opts[default])
                ttk.Combobox(self.form, textvariable=var, values=names, state="readonly", width=40).pack(anchor="w")
                self.inputs[key] = (kind, (var, {v: k for k, v in opts.items()}))
            elif kind == "file":
                row = ttk.Frame(self.form)
                row.pack(fill="x")
                var = tk.StringVar(value=self.current if self.current and self.current.suffix == ".png" else "")
                ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)
                ttk.Button(row, text="Durchsuchen …", command=lambda v=var: v.set(filedialog.askopenfilename(
                    filetypes=[("Bilder", "*.png *.jpg *.jpeg *.webp")]) or v.get())).pack(side="left", padx=4)
                self.inputs[key] = ("text", var)
            else:
                var = tk.StringVar(value=str(default))
                ttk.Entry(self.form, textvariable=var, width=20 if kind != "text" else 40).pack(anchor="w")
                self.inputs[key] = (kind, var)

    def args(self):
        out = {}
        for key, (kind, w) in self.inputs.items():
            if kind == "area":
                out[key] = w.get("1.0", "end").strip()
            elif kind == "choice":
                out[key] = w[1][w[0].get()]
            elif kind in ("int", "float"):
                out[key] = (int if kind == "int" else float)(w.get())
            else:
                out[key] = w.get().strip()
        return out

    def run(self):
        try:
            args = self.args()
        except ValueError:
            return self.msg.config(text="Bitte bei Zahlenfeldern nur Zahlen eintragen.")
        tool, t0 = self.mode.get(), time.time()
        self.go.state(["disabled"])

        def tick():
            if self.go.instate(["disabled"]):
                self.msg.config(text=f"Wird erstellt … {int(time.time() - t0)} s (Engines laufen nur während dieser Zeit)")
                self.root.after(1000, tick)

        def job():
            try:
                path = TOOLS[tool][0](args)
                self.root.after(0, lambda: self.done(path, t0))
            except Exception as e:
                err = str(e)
                self.root.after(0, lambda: (self.go.state(["!disabled"]), self.msg.config(text="Fehler: " + err)))

        tick()
        threading.Thread(target=job, daemon=True).start()

    def done(self, path, t0):
        self.go.state(["!disabled"])
        self.msg.config(text=f"Fertig nach {int(time.time() - t0)} s: {path}")
        self.show(path)
        self.load_history()

    def show(self, path: Path):
        self.current = path
        for w in self.actions.winfo_children():
            w.destroy()
        self.preview.config(image="", text="")
        img = path if path.suffix == ".png" else core.poster(path) if path.suffix in (".mp4", ".webm", ".avi") else None
        if img and img.exists():
            self.photo = tk.PhotoImage(file=str(img))
            f = max(1, -(-max(self.photo.width(), self.photo.height()) // 560))  # shrink to fit ~560 px
            self.photo = self.photo.subsample(f, f)
            self.preview.config(image=self.photo)
        else:
            self.preview.config(text=path.name)
        if path.suffix == ".wav":
            ttk.Button(self.actions, text="▶ Abspielen", command=lambda: winsound.PlaySound(
                str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)).pack(side="left")
            ttk.Button(self.actions, text="■ Stopp", command=lambda: winsound.PlaySound(None, 0)).pack(side="left", padx=4)
        elif path.suffix != ".png":
            ttk.Button(self.actions, text="▶ Abspielen", command=lambda: os.startfile(path)).pack(side="left")
        else:
            ttk.Button(self.actions, text="Bearbeiten", command=self.edit_current).pack(side="left")
            ttk.Button(self.actions, text="Öffnen", command=lambda: os.startfile(path)).pack(side="left", padx=4)

    def edit_current(self):
        self.mode.set("edit_image")
        self.build_form()

    def load_history(self):
        core.OUT.mkdir(parents=True, exist_ok=True)
        poster = lambda f: f.suffix == ".jpg" and f.with_suffix(".mp4").exists()  # video preview frames
        self.files = sorted((f for f in core.OUT.iterdir() if f.suffix in MEDIA and not poster(f)
                             and not f.name.startswith("upload_")), key=lambda f: f.stat().st_mtime, reverse=True)[:200]
        self.history.delete(0, "end")
        for f in self.files:
            self.history.insert("end", f.name)

    def pick_history(self):
        sel = self.history.curselection()
        if sel:
            self.show(self.files[sel[0]])


def main():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # crisp text on high-DPI screens
    except Exception:
        pass
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
