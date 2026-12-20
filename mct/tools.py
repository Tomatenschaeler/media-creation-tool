"""The generators with their argument schemas; shared by the MCP server, the desktop app and the CLI."""
import core
import models

S, I, N = {"type": "string"}, {"type": "integer"}, {"type": "number"}


def _models(kind):
    ids = [m["id"] for m in models.CATALOG if kind in m["kinds"]]
    return {"type": "string", "enum": ids, "description": "optional, default = best installed model"}


def _share(v) -> float:
    """0..1; the app and the WebUI send a percentage (5..100)."""
    v = float(v)
    return v / 100 if v > 1 else v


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
    "generate_3d": (
        lambda a: core.model3d(a.get("prompt", ""), a.get("image_path", ""), a.get("quality", "best"),
                               int(a.get("seed", -1)), a.get("texture", True) not in (False, "false", "0", 0),
                               a.get("model", "")),
        "Make a 3D object locally (TRELLIS.2) and return a GLB with textures. Either image_path = a picture of the "
        "object (e.g. a photo of a cup becomes a 3D cup), or prompt = a short English description of ONE object "
        "(an image is painted first, then turned into 3D). Takes a few minutes.",
        _schema({"prompt": S, "image_path": S, "quality": S, "seed": I, "texture": {"type": "boolean"}, "model": S}, [])),
    "export_3d": (
        lambda a: core.export3d(a["path"], a.get("format", "stl"), a.get("dest", ""), float(a.get("size_mm", 100))),
        "Convert a 3D object (GLB) to another file format: stl or 3mf for 3D printing (size_mm = largest side in "
        "millimetres, default 100), obj (Blender, Maya, 3ds Max), ply, glb. Returns the new file.",
        _schema({"path": S, "format": {"type": "string", "enum": ["stl", "3mf", "obj", "ply", "glb"]}, "dest": S,
                 "size_mm": N}, ["path", "format"])),
    "edit_song": (
        lambda a: core.song_edit(a["song_path"], a.get("caption", ""), a.get("lyrics", ""), a.get("how", "cover"),
                                 _share(a.get("closeness", 0.5)), float(a.get("start", 0)), float(a.get("end", -1)),
                                 a.get("language", "de"), a.get("model", "")),
        "Change an existing song locally (ACE-Step 1.5). song_path = WAV/MP3/FLAC file. how='cover': the whole song "
        "is sung again with new lyrics (with [Verse]/[Chorus] tags) and/or a new style in caption (English); "
        "closeness 0-1 = how much of the original melody/arrangement is kept (default 0.5). how='repaint': only "
        "start..end seconds (end -1 = to the end) are made new, the rest stays. Empty lyrics/caption keep the "
        "song's own. Returns an MP3.",
        _schema({"song_path": S, "caption": S, "lyrics": S, "how": S, "closeness": N,
                 "start": N, "end": N, "language": S, "model": S},
                ["song_path"])),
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
    "generate-3d": ("3D-Objekt lokal erstellen (TRELLIS.2), aus Text oder Bild",
                    "Nutze das Tool generate_3d: {r}. Ist das erste Wort ein Bildpfad, setze image_path; sonst prompt "
                    "knapp auf Englisch (ein einzelnes Objekt). Sag vorher, dass es einige Minuten dauert. Für 3D-Druck "
                    "danach export_3d mit format stl oder 3mf."),
    "edit-song": ("Song lokal verändern (neuer Text oder Stil, ACE-Step 1.5)",
                  "Nutze das Tool edit_song: {r}. Das erste Wort ist der Pfad zum Song, der Rest die Änderung. "
                  "Neuer Songtext kommt in lyrics (mit [Verse]/[Chorus]), Stil knapp auf Englisch in caption. "
                  "Soll nur ein Teil neu werden, nimm how=repaint mit start/end in Sekunden."),
}
