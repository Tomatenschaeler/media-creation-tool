"""media-creation-tool core: local image, video, speech, sound-effect and music generation.

Every job starts its own engine process that exits when done, so nothing stays resident.
Everything (engines, models, outputs) lives in the install folder, one level above this file.
"""
import glob, json, os, shutil, subprocess, time, wave
from pathlib import Path

import models

HOME = Path(os.environ.get("MCT_HOME") or Path(__file__).resolve().parent.parent)
OUT = HOME / "out"
SD_MODELS = HOME / "models" / "sd"
NO_WINDOW = 0x08000000 if models.WIN else 0  # no console window on Windows


def _find(folder: Path, name: str) -> Path:
    name = models.exe(name)
    hit = next(Path(folder).rglob(name), None)
    if hit is None:
        raise RuntimeError(f"{name} not found in {folder}. Run install.bat again.")
    return hit



def _run(cmd, timeout, stdin=None):
    exe = Path(cmd[0])
    env = dict(os.environ)
    # one Vulkan GPU (MCT_GPU = index, default the first): a second GPU that fails to init aborts the whole run
    env["GGML_VK_VISIBLE_DEVICES"] = os.environ.get("MCT_GPU") or "0"
    if not models.WIN:  # engines load their ggml libraries from their own folder
        env["LD_LIBRARY_PATH" if not models.MAC else "DYLD_LIBRARY_PATH"] = str(exe.parent)
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, errors="replace", timeout=timeout,
                       cwd=exe.parent, env=env, creationflags=NO_WINDOW, input=stdin, encoding="utf-8")
    if p.returncode:
        raise RuntimeError(f"{exe.name} failed:\n{(p.stderr or p.stdout)[-1500:]}")


def _ffmpeg():
    local = HOME / "tools" / models.exe("ffmpeg.exe")  # installed by setup.py
    return str(local) if local.is_file() else shutil.which("ffmpeg")


def _out(prefix: str, ext: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    return OUT / f"{prefix}_{time.strftime('%Y%m%d_%H%M%S')}_{time.time_ns() % 10**6}.{ext}"


# ---------- images and video (stable-diffusion.cpp) ----------

# sd-cli recipe per model family: flags (ints = index into the model's file list), cfg, steps, size multiple
RECIPES = {
    "qwen": (["--diffusion-model", 0, "--vae", 1, "--llm", 2, "--llm_vision", 3, "--sampling-method", "euler"], 6.0, 20, 32),
    "zimage": (["--diffusion-model", 0, "--vae", 1, "--llm", 2], 1.0, 8, 16),
    "flux2dev": (["--diffusion-model", 0, "--vae", 1, "--llm", 2, "--sampling-method", "euler"], 1.0, 28, 16),
    "flux2klein": (["--diffusion-model", 0, "--vae", 1, "--llm", 2, "--sampling-method", "euler"], 1.0, 4, 16),
    "chroma": (["--diffusion-model", 0, "--t5xxl", 1, "--vae", 2, "--model-args", "chroma_use_dit_mask=false",
                "--sampling-method", "euler"], 4.0, 26, 16),
    "flux1": (["--diffusion-model", 0, "--clip_l", 1, "--t5xxl", 2, "--vae", 3, "--sampling-method", "euler"], 1.0, 4, 16),
    "kontext": (["--diffusion-model", 0, "--clip_l", 1, "--t5xxl", 2, "--vae", 3, "--sampling-method", "euler"], 1.0, 20, 16),
    "sdxl": (["-m", 0, "--vae", 1], 6.0, 30, 8),
    "sdxl-anime": (["-m", 0, "--vae", 1], 5.5, 28, 8),
    "wan22": (["--diffusion-model", 0, "--vae", 1, "--t5xxl", 2], 6.0, 20, 16),
    "wan21": (["--diffusion-model", 0, "--vae", 1, "--t5xxl", 2], 6.0, 20, 16),
}
# Wan's official negative prompt (Chinese, as trained): oversaturated, static, blurry, low quality, deformed ...
WAN_NEGATIVE = ("色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，"
                "丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，"
                "静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走")


def _sd():
    return _find(HOME / "sd", "sd-cli.exe")


KIND_DE = {"image": models.t("Bilder", "images"), "edit": models.t("Bildbearbeitung", "image editing"), "video": "Video",
           "music": models.t("Musik", "music"), "sfx": models.t("Sound-Effekte", "sound effects")}


def _chosen(kind: str) -> str:
    """The model last picked for this area in the app (settings.json "model_<kind>"), so the chat, Claude and the
    WebUI use it too."""
    try:
        return str(json.loads((HOME / "settings.json").read_text(encoding="utf-8-sig")).get("model_" + kind, ""))
    except (OSError, ValueError):
        return ""


def _pick(kind: str, model: str) -> str:
    """Requested model if installed, else the installed default, else any installed model of that kind."""
    have = models.installed(kind)
    if model:
        if kind not in models.BY_ID.get(model, {}).get("kinds", []):
            raise ValueError(f"unknown {kind} model: {model}. Known: " + ", ".join(
                m["id"] for m in models.CATALOG if kind in m["kinds"]))
        if model not in have:
            raise RuntimeError(models.t(f"{models.BY_ID[model]['name']} ist nicht installiert (App → Modelle).", f"{models.BY_ID[model]['name']} is not installed (app → Models)."))
        return model
    pick = ([_chosen(kind)] if _chosen(kind) in have else []) + \
        [m["id"] for m in models.CATALOG if kind in m["kinds"] and m.get("default") and m["id"] in have] + have
    if not pick:
        raise RuntimeError(models.t(f"Kein Modell für {KIND_DE[kind]} installiert (App → Modelle).", f"No model for {KIND_DE[kind]} installed (app → Models)."))
    return pick[0]


def _sd_cmd(model: str):
    """sd-cli base command for a catalog model, plus its cfg, steps and size multiple."""
    flags, cfg, steps, mult = RECIPES[models.BY_ID[model]["family"]]
    args = [models.file(model, f) if isinstance(f, int) else f for f in flags]
    return [_sd(), *args, "--offload-to-cpu"], cfg, steps, mult


def _size(v: int, mult: int) -> int:
    return max(256, round(v / mult) * mult)


def image(prompt: str, quality: str = "best", width: int = 1024, height: int = 1024, seed: int = -1,
          model: str = "") -> Path:
    model = _pick("image", model or ("z-image-turbo" if quality == "fast" and models.is_installed("z-image-turbo") else ""))
    cmd, cfg, steps, mult = _sd_cmd(model)
    path = _out("image", "png")
    _run([*cmd, "-p", prompt, "--cfg-scale", cfg, "--steps", steps, "-W", _size(width, mult), "-H", _size(height, mult),
          "-s", seed, "-o", path], 3600)
    return path


def edit(image_path: str, instruction: str, seed: int = -1, model: str = "") -> Path:
    if not Path(image_path).is_file():
        raise RuntimeError("image not found: " + image_path)
    model = _pick("edit", model)
    cmd, cfg, steps, _ = _sd_cmd(model)
    if models.BY_ID[model]["family"] == "qwen":
        cfg = 1.5  # higher values oversharpen edits with the Q4 weights
    path = _out("edit", "png")
    _run([*cmd, "-r", image_path, "-p", instruction, "--cfg-scale", cfg, "--steps", steps, "-s", seed, "-o", path], 3600)
    return path


def video(prompt: str, seconds: float = 2.0, width: int = 832, height: int = 480, seed: int = -1,
          model: str = "") -> Path:
    cmd, cfg, steps, mult = _sd_cmd(_pick("video", model))
    fps = 16
    frames = max(5, int(seconds * fps) // 4 * 4 + 1)  # Wan needs 4n+1 frames
    stem = _out("video", "mp4").with_suffix("")
    _run([cmd[0], "-M", "vid_gen", *cmd[1:], "-p", prompt, "-n", WAN_NEGATIVE, "--steps", steps, "--cfg-scale", cfg,
          "--sampling-method", "euler", "--flow-shift", "3.0", "-W", _size(width, mult), "-H", _size(height, mult),
          "--video-frames", frames, "--fps", fps, "-s", seed, "--vae-tiling", "-o", f"{stem}.mp4"], 3 * 3600)
    made = glob.glob(f"{stem}.*")
    if not made:
        raise RuntimeError("no video produced")
    return Path(made[0])


def poster(video_path: Path):
    """First frame as JPEG (needs ffmpeg), so chats that cannot play video still show something."""
    ff = _ffmpeg()
    if not ff:
        return None
    jpg = video_path.with_suffix(".jpg")
    subprocess.run([ff, "-y", "-i", str(video_path), "-frames:v", "1", str(jpg)], capture_output=True,
                   creationflags=NO_WINDOW)
    return jpg if jpg.exists() else None


# ---------- audio ----------

TTS_MODELS = HOME / "models" / "tts"
VOICE_DIR = HOME / "voices"  # cloned voices: <name>.wav (24 kHz mono) + optional <name>.txt transcript
LANGS = {"de": "German", "en": "English", "fr": "French", "es": "Spanish", "it": "Italian", "pt": "Portuguese",
         "ru": "Russian", "ja": "Japanese", "ko": "Korean", "zh": "Chinese"}
# Qwen3-TTS CustomVoice speakers; every speaker can speak every language above.
VOICES = {"serena": ("Serena", "f", "warm"), "vivian": ("Vivian", "f", "hell"), "ono_anna": ("Anna", "f", "freundlich"),
          "sohee": ("Sohee", "f", "sanft"), "ryan": ("Ryan", "m", "kräftig"), "aiden": ("Aiden", "m", "locker"),
          "uncle_fu": ("Fu", "m", "tief"), "eric": ("Eric", "m", "lebhaft"), "dylan": ("Dylan", "m", "jugendlich")}
_piper = {}


def _qtts():
    """Installed Qwen3-TTS model id (the big one first), or None."""
    return next((m for m in ("qwen3-tts", "qwen3-tts-0.6b") if models.is_installed(m)), None)


def _piper_file(prefix: str):
    return next(TTS_MODELS.glob(f"{prefix}-*.onnx"), None)


def voices() -> list:
    """Installed voices for UIs: Qwen (all languages), Piper (one language, fast) and the user's cloned voices."""
    out = []
    if _qtts():
        out += [{"id": k, "name": n, "gender": g, "style": s, "langs": list(LANGS)} for k, (n, g, s) in VOICES.items()]
    out += [{"id": "piper:" + p, "name": n, "gender": g, "style": "schnell", "langs": [lang]}
            for p, (n, g, lang) in models.PIPER_VOICES.items() if _piper_file(p)]
    if VOICE_DIR.is_dir() and _qtts():
        out += [{"id": "my:" + f.stem, "name": f.stem, "gender": "", "style": "eigene Stimme", "langs": list(LANGS)}
                for f in sorted(VOICE_DIR.glob("*.wav"))]
    return out


def _to_wav24(src: str, dst: Path):
    """Any audio file -> 24 kHz mono WAV, the reference format qwen-tts expects."""
    ff = _ffmpeg()
    if not ff:
        raise RuntimeError(models.t("ffmpeg fehlt (wird für Stimm-Proben gebraucht).", "ffmpeg is missing (needed for voice samples)."))
    p = subprocess.run([ff, "-y", "-i", src, "-ac", "1", "-ar", "24000", "-t", "30", str(dst)], capture_output=True,
                       creationflags=NO_WINDOW)
    if p.returncode or not dst.exists():
        raise RuntimeError(models.t("Audio konnte nicht gelesen werden: ", "Could not read audio: ") + src)


def save_voice(name: str, audio_path: str, transcript: str = "") -> str:
    """Store a voice sample so it can be reused as voice 'my:<name>'."""
    name = "".join(c for c in name.strip() if c.isalnum() or c in " -_")[:40].strip()
    if not name:
        raise ValueError(models.t("Bitte einen Namen für die Stimme angeben.", "Please give the voice a name."))
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    _to_wav24(audio_path, VOICE_DIR / f"{name}.wav")
    (VOICE_DIR / f"{name}.txt").write_text(transcript.strip(), encoding="utf-8")
    return "my:" + name


def speech(text: str, lang: str = "de", voice: str = "ryan", ref_audio: str = "", ref_text: str = "") -> Path:
    """voice = built-in id, 'my:<name>' (saved clone) or ignored when ref_audio is given (one-off clone)."""
    if lang not in LANGS:
        raise ValueError("lang must be one of " + ", ".join(LANGS))
    if voice == "thorsten" and not ref_audio:  # legacy id: fast German/English voice
        voice = "piper:" + {"de": "de_DE-thorsten", "en": "en_US-ryan"}.get(lang, "?")
    if voice.startswith("piper:") and not ref_audio:
        return _piper_speech(text, voice[6:])
    path = _out("speech", "wav")
    tts = _find(HOME / "tts", "qwen-tts.exe")
    qid = _qtts()
    if not qid:
        raise RuntimeError(models.t("Keine Qwen3-TTS-Stimmen installiert (App → Modelle → Stimmen).", "No Qwen3-TTS voices installed (app → Models → Voices)."))
    talker_cv, talker_base, codec = (models.file(qid, i) for i in range(3))
    cmd = [tts, "--codec", codec, "--lang", LANGS[lang], "-o", path]
    if voice.startswith("my:") and not ref_audio:
        ref_audio, ref_text = str(VOICE_DIR / f"{voice[3:]}.wav"), _read(VOICE_DIR / f"{voice[3:]}.txt")
        if not Path(ref_audio).is_file():
            raise RuntimeError(models.t("Gespeicherte Stimme nicht gefunden: ", "Saved voice not found: ") + voice[3:])
    if ref_audio:
        ref = path.with_name(path.stem + "_ref.wav")
        _to_wav24(ref_audio, ref)
        cmd += ["--model", talker_base, "--ref-wav", ref]
        if ref_text.strip():  # with transcript: in-context cloning, closer to the original voice
            txt = ref.with_suffix(".txt")
            txt.write_text(ref_text.strip(), encoding="utf-8")
            cmd += ["--ref-text", txt]
    else:
        if voice not in VOICES:
            raise ValueError("unknown voice: " + voice)
        cmd += ["--model", talker_cv, "--speaker", voice]
    for f in (cmd[cmd.index("--model") + 1], codec):
        if not Path(f).is_file():
            raise RuntimeError("Missing model (run install.bat again): " + Path(f).name)
    try:
        _run(cmd, 7200, stdin=text)
    finally:
        for f in path.parent.glob(path.stem + "_ref.*"):
            f.unlink(missing_ok=True)
    return path


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def _piper_speech(text: str, prefix: str) -> Path:
    from piper import PiperVoice
    if prefix not in _piper:
        f = _piper_file(prefix)
        if prefix not in models.PIPER_VOICES or f is None:
            raise RuntimeError(models.t(f"Schnelle Stimme {prefix} ist nicht installiert (App → Modelle).", f"Fast voice {prefix} is not installed (app → Models)."))
        _piper[prefix] = PiperVoice.load(str(f))
    path = _out("speech", "wav")
    with wave.open(str(path), "wb") as w:
        _piper[prefix].synthesize_wav(text, w)
    return path


def sfx(prompt: str, seconds: int = 6, model: str = "") -> Path:
    mid = _pick("sfx", model)
    files = [models.file(mid, i) for i in range(len(models.BY_ID[mid]["files"]))]
    part = lambda key: next(f for f in files if key in f.name)  # noqa: E731  each model lists its five files by role
    path = _out("sfx", "wav")
    _run([_find(HOME / "sa3", "sa3-generate.exe"), "--tok", part("vocab"), "--t5", part("encoder"),
          "--cond", part("conditioner"), "--dit", part("-dit-"), "--same", part("-same-"),
          "--duration", max(1, min(models.BY_ID[mid].get("max_seconds", 30), int(seconds))),
          "--prompt", prompt, "--out", path], 3600)
    return path


def music(caption: str, lyrics: str = "[Instrumental]", seconds: int = 60, language: str = "de", model: str = "") -> Path:
    ace = HOME / "ace"
    mid = _pick("music", model)
    stem = _out("music", "json").with_suffix("")
    req = Path(f"{stem}.json")
    req.write_text(json.dumps({"caption": caption, "lyrics": lyrics or "[Instrumental]",
                               "duration": max(10, min(180, int(seconds))), "vocal_language": language,
                               "inference_steps": 8, "shift": 3.0, **models.BY_ID[mid].get("ace", {}), "output_format": "mp3",
                               "lm_model": models.file(mid, 0).name, "synth_model": models.file(mid, 2).name}), encoding="utf-8")
    mdir = HOME / "models" / "ace"
    _run([_find(ace, "ace-lm.exe"), "--models", mdir, "--request", req], 7200)  # writes <stem>0.json; long timeouts for CPU-only PCs
    _run([_find(ace, "ace-synth.exe"), "--models", mdir, "--request", f"{stem}0.json"], 7200)
    for f in (req, Path(f"{stem}0.json")):
        f.unlink(missing_ok=True)
    made = sorted(OUT.glob(f"{stem.name}*.mp3"))
    if not made:
        raise RuntimeError("no audio produced")
    return made[-1]


def doctor() -> dict:
    """What can be made right now (any installed model per kind)."""
    have = {k: bool(models.installed(k)) for k in ("image", "edit", "video", "sfx", "music")}
    speech, voices_ = any(_piper_file(p) for p in models.PIPER_VOICES), bool(_qtts())
    return {"home": str(HOME), **have, "image_fast": models.is_installed("z-image-turbo"),
            "speech": speech, "voices": voices_, "voice": speech or voices_}
