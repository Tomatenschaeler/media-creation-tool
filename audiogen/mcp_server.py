"""audiogen MCP server (stdio). Engines run one-shot per request; this glue process exits itself
after AUDIOGEN_IDLE_MIN idle minutes (default 10, 0 = never) so nothing is left running."""
import os, threading, time

from mcp.server.fastmcp import Audio, FastMCP

import core

IDLE = float(os.environ.get("AUDIOGEN_IDLE_MIN", "10")) * 60
mcp = FastMCP("audiogen")
_last, _busy = time.time(), 0
_lock = threading.Lock()


def _watchdog():
    while True:
        time.sleep(15)
        with _lock:
            if not _busy and time.time() - _last > IDLE:
                os._exit(0)


if IDLE > 0:
    threading.Thread(target=_watchdog, daemon=True).start()


def _job(fn, note):
    global _last, _busy
    with _lock:
        _busy += 1
    try:
        path = fn()
        out = [f"{note}\nSaved: {path}"]
        if path.stat().st_size < 8_000_000:
            out.insert(0, Audio(path=str(path)))
        return out
    finally:
        with _lock:
            _busy -= 1
            _last = time.time()


@mcp.tool()
def generate_speech(text: str, lang: str = "de"):
    """Read text aloud locally (Piper). lang: 'de' or 'en'. Returns a WAV."""
    return _job(lambda: core.speech(text, lang), f"Speech ({lang})")


@mcp.tool()
def generate_sfx(prompt: str, seconds: int = 6):
    """Generate a sound effect locally (Stable Audio 3 Small SFX). English prompt, 1-30 s. Returns a WAV."""
    return _job(lambda: core.sfx(prompt, seconds), f"Sound effect: {prompt}")


@mcp.tool()
def generate_music(caption: str, lyrics: str = "[Instrumental]", seconds: int = 60, language: str = "de"):
    """Generate a song locally (ACE-Step 1.5). caption = style/mood/instruments (English), lyrics with
    [Verse]/[Chorus] tags or '[Instrumental]', 10-180 s. Takes about as long as the song. Returns an MP3."""
    return _job(lambda: core.music(caption, lyrics, seconds, language), f"Music: {caption}")


if __name__ == "__main__":
    mcp.run()
