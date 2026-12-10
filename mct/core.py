"""media-creation-tool core: local image, video, speech, sound-effect and music generation.

Every job starts its own engine process that exits when done, so nothing stays resident.
Everything (engines, models, outputs) lives in the install folder, one level above this file.
"""
import glob, json, os, shutil, subprocess, time, wave
from pathlib import Path

HOME = Path(os.environ.get("MCT_HOME") or Path(__file__).resolve().parent.parent)
OUT = HOME / "out"
SD_MODELS = HOME / "models" / "sd"
NO_WINDOW = 0x08000000  # no console window on Windows


def _find(folder: Path, name: str) -> Path:
    hit = next(Path(folder).rglob(name), None)
    if hit is None:
        raise RuntimeError(f"{name} not found in {folder}. Run install.bat again.")
    return hit


def _need(*files) -> list:
    missing = [f for f in files if not (SD_MODELS / f).is_file()]
    if missing:
        raise RuntimeError("Missing models (run install.bat again): " + ", ".join(missing))
    return [SD_MODELS / f for f in files]


def _run(cmd, timeout):
    exe = Path(cmd[0])
    env = dict(os.environ)
    if os.environ.get("MCT_GPU"):  # index of the Vulkan GPU to use
        env["GGML_VK_VISIBLE_DEVICES"] = os.environ["MCT_GPU"]
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, errors="replace", timeout=timeout,
                       cwd=exe.parent, env=env, creationflags=NO_WINDOW)
    if p.returncode:
        raise RuntimeError(f"{exe.name} failed:\n{(p.stderr or p.stdout)[-1500:]}")


def _out(prefix: str, ext: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    return OUT / f"{prefix}_{time.strftime('%Y%m%d_%H%M%S')}_{time.time_ns() % 10**6}.{ext}"


# ---------- images and video (stable-diffusion.cpp) ----------

QWEN = ("qwen_image_2.1-Q4_K.gguf", "qwen_image_2.1_vae_bf16.safetensors",
        "Qwen3VL-8B-Instruct-Q4_K_M.gguf", "mmproj-Qwen3VL-8B-Instruct-F16.gguf")
FAST = ("z_image_turbo-Q4_K.gguf", "ae.safetensors", "Qwen3-4B-Instruct-2507-Q4_K_M.gguf")
VIDEO = ("Wan2.2-TI2V-5B-Q4_K_M.gguf", "wan2.2_vae.safetensors", "umt5-xxl-encoder-Q4_K_M.gguf")
# Wan's official negative prompt (Chinese, as trained): oversaturated, static, blurry, low quality, deformed ...
WAN_NEGATIVE = ("色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，"
                "丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，"
                "静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走")


def _sd():
    return _find(HOME / "sd", "sd-cli.exe")


def _qwen():
    m = _need(*QWEN)
    return [_sd(), "--diffusion-model", m[0], "--vae", m[1], "--llm", m[2], "--llm_vision", m[3],
            "--sampling-method", "euler", "--offload-to-cpu"]


def image(prompt: str, quality: str = "best", width: int = 1024, height: int = 1024, seed: int = -1) -> Path:
    path = _out("image", "png")
    if quality == "fast":
        m = _need(*FAST)
        w, h = max(256, round(width / 16) * 16), max(256, round(height / 16) * 16)
        _run([_sd(), "--diffusion-model", m[0], "--vae", m[1], "--llm", m[2], "-p", prompt, "--cfg-scale", "1.0",
              "--steps", "8", "-W", w, "-H", h, "-s", seed, "--offload-to-cpu", "-o", path], 1800)
    else:
        w, h = max(256, round(width / 32) * 32), max(256, round(height / 32) * 32)  # Qwen needs multiples of 32
        _run([*_qwen(), "-p", prompt, "--cfg-scale", "6.0", "-W", w, "-H", h, "-s", seed, "-o", path], 3600)
    return path


def edit(image_path: str, instruction: str, seed: int = -1) -> Path:
    if not Path(image_path).is_file():
        raise RuntimeError("image not found: " + image_path)
    path = _out("edit", "png")
    # cfg 1.5: higher values oversharpen edits with the Q4 weights
    _run([*_qwen(), "-r", image_path, "-p", instruction, "--cfg-scale", "1.5", "-s", seed, "-o", path], 3600)
    return path


def video(prompt: str, seconds: float = 2.0, width: int = 832, height: int = 480, seed: int = -1) -> Path:
    m = _need(*VIDEO)
    w, h = max(256, round(width / 16) * 16), max(256, round(height / 16) * 16)
    fps = 16
    frames = max(5, int(seconds * fps) // 4 * 4 + 1)  # Wan needs 4n+1 frames
    stem = _out("video", "mp4").with_suffix("")
    _run([_sd(), "-M", "vid_gen", "--diffusion-model", m[0], "--vae", m[1], "--t5xxl", m[2], "-p", prompt,
          "-n", WAN_NEGATIVE, "--steps", "20", "--cfg-scale", "6.0", "--sampling-method", "euler", "--flow-shift", "3.0",
          "-W", w, "-H", h, "--video-frames", frames, "--fps", fps, "-s", seed,
          "--vae-tiling", "--offload-to-cpu", "-o", f"{stem}.mp4"], 3 * 3600)
    made = glob.glob(f"{stem}.*")
    if not made:
        raise RuntimeError("no video produced")
    return Path(made[0])


def poster(video_path: Path):
    """First frame as JPEG (needs ffmpeg), so chats that cannot play video still show something."""
    ff = shutil.which("ffmpeg")
    if not ff:
        return None
    jpg = video_path.with_suffix(".jpg")
    subprocess.run([ff, "-y", "-i", str(video_path), "-frames:v", "1", str(jpg)], capture_output=True,
                   creationflags=NO_WINDOW)
    return jpg if jpg.exists() else None


# ---------- audio ----------

_voices = {}


def speech(text: str, lang: str = "de") -> Path:
    from piper import PiperVoice
    prefix = {"de": "de_DE-thorsten", "en": "en_US-ryan"}.get(lang)
    if prefix is None:
        raise ValueError("lang must be 'de' or 'en'")
    if lang not in _voices:
        _voices[lang] = PiperVoice.load(str(_find(HOME / "models" / "tts", f"{prefix}*.onnx")))
    path = _out("speech", "wav")
    with wave.open(str(path), "wb") as w:
        _voices[lang].synthesize_wav(text, w)
    return path


def sfx(prompt: str, seconds: int = 6) -> Path:
    m = HOME / "models" / "sfx"
    path = _out("sfx", "wav")
    _run([_find(HOME / "sa3", "sa3-generate.exe"),
          "--tok", _find(m, "t5gemma-b-b-ul2-v1.0-vocab.gguf"),
          "--t5", _find(m, "t5gemma-b-b-ul2-encoder-0.3B-v1.0-Q8_0.gguf"),
          "--cond", _find(m, "stable-audio-3-small-sfx-conditioner-v1.0-F32.gguf"),
          "--dit", _find(m, "stable-audio-3-small-sfx-dit-0.5B-v1.0-Q8_0.gguf"),
          "--same", _find(m, "stable-audio-3-small-sfx-same-s-v1.0-Q8_0.gguf"),
          "--duration", max(1, min(30, int(seconds))), "--prompt", prompt, "--out", path], 600)
    return path


def music(caption: str, lyrics: str = "[Instrumental]", seconds: int = 60, language: str = "de") -> Path:
    ace = HOME / "ace"
    stem = _out("music", "json").with_suffix("")
    req = Path(f"{stem}.json")
    req.write_text(json.dumps({"caption": caption, "lyrics": lyrics or "[Instrumental]",
                               "duration": max(10, min(180, int(seconds))), "vocal_language": language,
                               "inference_steps": 8, "shift": 3.0, "output_format": "mp3"}), encoding="utf-8")
    models = HOME / "models" / "ace"
    _run([_find(ace, "ace-lm.exe"), "--models", models, "--request", req], 1800)  # writes <stem>0.json
    _run([_find(ace, "ace-synth.exe"), "--models", models, "--request", f"{stem}0.json"], 1800)
    for f in (req, Path(f"{stem}0.json")):
        f.unlink(missing_ok=True)
    made = sorted(OUT.glob(f"{stem.name}*.mp3"))
    if not made:
        raise RuntimeError("no audio produced")
    return made[-1]


def doctor() -> dict:
    def has(folder, name):
        return next(Path(folder).rglob(name), None) is not None
    sd = has(HOME / "sd", "sd-cli.exe")
    return {"home": str(HOME),
            "image": sd and all((SD_MODELS / f).is_file() for f in QWEN),
            "image_fast": sd and all((SD_MODELS / f).is_file() for f in FAST),
            "video": sd and all((SD_MODELS / f).is_file() for f in VIDEO),
            "speech": has(HOME / "models" / "tts", "de_DE-thorsten*.onnx"),
            "sfx": has(HOME / "sa3", "sa3-generate.exe") and has(HOME / "models" / "sfx", "*dit*Q8_0.gguf"),
            "music": has(HOME / "ace", "ace-synth.exe") and has(HOME / "models" / "ace", "acestep-v15-turbo-Q8_0.gguf")}
