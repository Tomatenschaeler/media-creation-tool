"""The six generators with their argument schemas; shared by the MCP server, the desktop app and the CLI."""
import core
import models

S, I, N = {"type": "string"}, {"type": "integer"}, {"type": "number"}


def _models(kind):
    ids = [m["id"] for m in models.CATALOG if kind in m["kinds"]]
    return {"type": "string", "enum": ids, "description": "optional, default = best installed model"}


def _schema(props, req):
    return {"type": "object", "properties": props, "required": req}


TOOLS = {
    "generate_image": (
        lambda a: core.image(a["prompt"], a.get("quality", "best"), int(a.get("width", 1024)),
                             int(a.get("height", 1024)), int(a.get("seed", -1)), a.get("model", "")),
        "Generate an image locally from a text prompt (English works best). quality 'best' = Qwen Image 2.1 "
        "(~2-3 min, great text rendering), 'fast' = Z-Image-Turbo (seconds). model picks another installed model "
        "(e.g. flux2-klein-4b, chroma1-hd, juggernaut-xl for photos, illustrious-xl for anime). Returns the image.",
        _schema({"prompt": S, "quality": {"type": "string", "enum": ["best", "fast"]}, "width": I, "height": I,
                 "seed": I, "model": _models("image")}, ["prompt"])),
    "edit_image": (
        lambda a: core.edit(a["image_path"], a["instruction"], int(a.get("seed", -1)), a.get("model", "")),
        "Edit an existing local image with a text instruction (Qwen Image 2.1). Returns the edited image.",
        _schema({"image_path": {"type": "string", "description": "absolute path of the source image"},
                 "instruction": S, "seed": I, "model": _models("edit")}, ["image_path", "instruction"])),
    "generate_video": (
        lambda a: core.video(a["prompt"], float(a.get("seconds", 2)), int(a.get("width", 832)),
                             int(a.get("height", 480)), int(a.get("seed", -1)), a.get("model", "")),
        "Generate a short video locally from a text prompt (Wan2.2 5B, 1-5 s). Takes several minutes.",
        _schema({"prompt": S, "seconds": N, "width": I, "height": I, "seed": I, "model": _models("video")}, ["prompt"])),
    "generate_speech": (
        lambda a: core.speech(a["text"], a.get("lang", "de"), a.get("voice", "ryan"), a.get("ref_audio", ""),
                              a.get("ref_text", "")),
        "Read text aloud locally (Qwen3-TTS, 10 languages). voice: female serena/vivian/ono_anna/sohee, male "
        "ryan/aiden/uncle_fu/eric/dylan, 'thorsten' (fast, de/en only) or 'my:<name>' for a saved cloned voice. "
        "Voice cloning: pass ref_audio = absolute path of a 5-30 s sample (any format) and optionally ref_text = "
        "its exact transcript for a closer match. Returns a WAV.",
        _schema({"text": S, "lang": {"type": "string", "enum": list(core.LANGS)}, "voice": S,
                 "ref_audio": {"type": "string", "description": "absolute path of a voice sample to clone"},
                 "ref_text": {"type": "string", "description": "transcript of the sample (optional)"}}, ["text"])),
    "save_voice": (
        lambda a: core.save_voice(a["name"], a["audio_path"], a.get("transcript", "")),
        "Save a voice sample (5-30 s, any audio format) under a name, to reuse it later as voice 'my:<name>' "
        "in generate_speech. Returns the voice id.",
        _schema({"name": S, "audio_path": S, "transcript": S}, ["name", "audio_path"])),
    "generate_sfx": (
        lambda a: core.sfx(a["prompt"], int(a.get("seconds", 6)), a.get("model", "")),
        "Generate a sound effect locally (Stable Audio 3). English prompt, 1-30 s (Medium models: up to 120 s). "
        "model picks another installed sfx model. Returns a WAV.",
        _schema({"prompt": S, "seconds": I, "model": S}, ["prompt"])),
    "generate_music": (
        lambda a: core.music(a["caption"], a.get("lyrics", "[Instrumental]"), int(a.get("seconds", 60)),
                             a.get("language", "de"), a.get("model", "")),
        "Generate a song locally (ACE-Step 1.5). caption = style/mood/instruments (English), lyrics with "
        "[Verse]/[Chorus] tags or '[Instrumental]', 10-180 s. Returns an MP3.",
        _schema({"caption": S, "lyrics": S, "seconds": I, "language": S, "model": S}, ["caption"])),
}

# Shown as slash commands in Claude Desktop ("/" or "+" menu) and other MCP clients.
PROMPTS = {
    "generate-image": ("Bild lokal generieren (Qwen Image 2.1)",
                       "Nutze das Tool generate_image für: {r}. Schreibe den Prompt auf Englisch, nah am Wunsch. "
                       "'--fast' im Text bedeutet quality=fast. Zeige das Bild im Chat."),
    "edit-image": ("Bild lokal bearbeiten (Qwen Image 2.1)",
                   "Nutze das Tool edit_image: {r}. Das erste Wort ist der Bildpfad, der Rest die Änderung "
                   "(auf Englisch). Zeige das Ergebnis im Chat."),
    "generate-video": ("Video lokal generieren (Wan2.2 5B)",
                       "Nutze das Tool generate_video für: {r}. Prompt auf Englisch mit Bewegung und Kamera. "
                       "Sag vorher, dass es mehrere Minuten dauert."),
    "generate-speech": ("Text lokal vorlesen (10 Sprachen, 9 Stimmen, Stimme klonen)",
                        "Nutze das Tool generate_speech mit diesem Text, unverändert. Erkenne die Sprache. Wird eine "
                        "Stimme genannt (z. B. weiblich, männlich, Name) oder eine Audiodatei zum Nachmachen, setze "
                        "voice bzw. ref_audio passend: {r}"),
    "generate-sfx": ("Sound-Effekt lokal generieren (Stable Audio 3)",
                     "Nutze das Tool generate_sfx für diesen Sound-Effekt, Beschreibung knapp auf Englisch: {r}"),
    "generate-music": ("Musik lokal generieren (ACE-Step 1.5)",
                       "Nutze das Tool generate_music für: {r}. Caption knapp auf Englisch; ohne Songtext instrumental."),
}
