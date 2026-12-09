"""audiogen core: one-shot local engines. Nothing stays resident between calls."""
import json, os, platform, subprocess, time, wave
from pathlib import Path


def _home() -> Path:
    if os.environ.get("AUDIOGEN_HOME"):
        return Path(os.environ["AUDIOGEN_HOME"])
    s = platform.system()
    if s == "Windows":
        return Path(os.environ["LOCALAPPDATA"]) / "audiogen"
    if s == "Darwin":
        return Path.home() / "Library" / "Application Support" / "audiogen"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "audiogen"


HOME = _home()
OUT = HOME / "out"
EXE = ".exe" if platform.system() == "Windows" else ""


def _find(folder: Path, name: str) -> Path:
    hit = next(Path(folder).rglob(name), None)
    if hit is None:
        raise RuntimeError(f"{name} not found in {folder}. Run the installer again.")
    return hit


def _run(cmd, timeout):
    exe = Path(cmd[0])
    env = dict(os.environ, LD_LIBRARY_PATH=str(exe.parent), DYLD_LIBRARY_PATH=str(exe.parent))
    flags = 0x08000000 if platform.system() == "Windows" else 0  # no console window
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout,
                       cwd=exe.parent, env=env, creationflags=flags)
    if p.returncode:
        raise RuntimeError(f"{exe.name} failed:\n{(p.stderr or p.stdout)[-1500:]}")


def _out(prefix: str, ext: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    return OUT / f"{prefix}_{time.strftime('%Y%m%d_%H%M%S')}_{time.time_ns() % 10**6}.{ext}"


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
    sa3, m = HOME / "sa3", HOME / "models" / "sfx"
    path = _out("sfx", "wav")
    _run([_find(sa3, "sa3-generate" + EXE),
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
    req.write_text(json.dumps({"caption": caption, "lyrics": lyrics, "duration": max(10, min(180, int(seconds))),
                               "vocal_language": language, "inference_steps": 8, "shift": 3.0,
                               "output_format": "mp3"}), encoding="utf-8")
    models = ace / "models"
    _run([_find(ace, "ace-lm" + EXE), "--models", models, "--request", req], 1800)      # writes <stem>0.json
    _run([_find(ace, "ace-synth" + EXE), "--models", models, "--request", f"{stem}0.json"], 1800)
    made = sorted(OUT.glob(f"{stem.name}*.mp3"))
    if not made:
        raise RuntimeError("no audio produced")
    return made[-1]


def doctor() -> dict:
    def has(folder, name):
        return next(Path(folder).rglob(name), None) is not None
    return {"home": str(HOME),
            "speech": has(HOME / "models" / "tts", "de_DE-thorsten*.onnx") and has(HOME / "models" / "tts", "en_US-ryan*.onnx"),
            "sfx": has(HOME / "sa3", "sa3-generate" + EXE) and has(HOME / "models" / "sfx", "*dit*Q8_0.gguf"),
            "music": has(HOME / "ace", "ace-synth" + EXE) and has(HOME / "ace" / "models", "acestep-v15-turbo-Q8_0.gguf")}
