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


# Prompts show up as slash commands in Claude Desktop / claude.ai chat ("/" or "+" menu).
@mcp.prompt(name="generate-sfx", description="Sound-Effekt lokal generieren (Stable Audio 3 SFX)")
def p_sfx(beschreibung: str, sekunden: str = "6") -> str:
    return (f"Nutze das Tool generate_sfx für diesen Sound-Effekt: {beschreibung}. Dauer {sekunden} Sekunden. "
            "Übersetze die Beschreibung knapp ins Englische und gib die Datei im Chat aus.")


@mcp.prompt(name="generate-music", description="Musik lokal generieren (ACE-Step 1.5)")
def p_music(stil: str, songtext: str = "", sekunden: str = "60") -> str:
    lyr = f"Songtext (mit [Verse]/[Chorus]-Tags): {songtext}" if songtext else "Instrumental, ohne Gesang."
    return (f"Nutze das Tool generate_music für einen Song im Stil: {stil}. {lyr} Dauer {sekunden} Sekunden. "
            "Schreibe die Caption knapp auf Englisch und gib die Datei im Chat aus.")


@mcp.prompt(name="generate-speech", description="Text lokal vorlesen lassen (Piper, Deutsch/Englisch)")
def p_speech(text: str, sprache: str = "de") -> str:
    return f"Nutze das Tool generate_speech mit lang={sprache} und diesem Text, unverändert: {text}. Gib die Datei im Chat aus."


if __name__ == "__main__":
    mcp.run()
