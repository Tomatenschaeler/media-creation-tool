"""Chat assistant: a small local LLM turns a wish ("erstelle einen Gangster-Rap-Song") into a tool call with all
settings (lyrics, style, length, prompt, voice ...), then the generator runs.
Every provider speaks the OpenAI chat API: the built-in llama-server, LM Studio or Ollama."""
import copy, json, os, subprocess, sys, time, urllib.request
from pathlib import Path

import core
import models
from tools import TOOLS

PORT = 8765
BASE = {"builtin": f"http://127.0.0.1:{PORT}/v1", "lmstudio": "http://127.0.0.1:1234/v1",
        "ollama": "http://127.0.0.1:11434/v1"}
KIND = {"generate_image": "image", "edit_image": "edit", "generate_video": "video", "generate_speech": "voice",
        "generate_sfx": "sfx", "generate_music": "music"}
PID = models.HOME / "llama" / "server.pid"
LAST = models.HOME / "llama" / "server.last"  # touched on every chat turn; its age is the idle time
IDLE = float(os.environ.get("MCT_IDLE_MIN", "10")) * 60  # stop the built-in LLM after this much idle time (0 = never)

SYSTEM = """Du bist der Assistent im Media Creation Tool. Du erstellst Bilder, Videos, Songs, Sprache und Sound-Effekte \
mit den Werkzeugen, alles lokal auf diesem PC.

So arbeitest du:
- Ist der Wunsch klar genug, rufe sofort das passende Werkzeug auf. Wähle ALLE Einstellungen selbst und gut, frag \
nicht nach Details, die du sinnvoll festlegen kannst.
- Frag nur nach, wenn wirklich unklar ist, was gemeint ist. Antworte kurz und in der Sprache des Nutzers.
- Nach dem Werkzeug-Aufruf nichts weiter erklären.

Werkzeuge richtig füllen:
- generate_music: caption auf Englisch: Genre, Stimmung, Tempo, Instrumente, Gesangsstimme (z. B. "german gangster \
rap, hard trap beat, 808 bass, dark piano, aggressive male rap vocals, 90 bpm"). lyrics: vollständiger Songtext in der \
gewünschten Sprache mit [Intro], [Verse], [Chorus], [Bridge], [Outro]. Ohne Gesang: "[Instrumental]". seconds: Song mit \
Text 90-150, Instrumental 60-120, kurze Jingles 15-30. language: Sprachcode des Gesangs (de, en, ...).
- generate_image: prompt ausführlich auf Englisch (Motiv, Stil, Licht, Perspektive). Hochformat 832x1216, Querformat \
1216x832, sonst 1024x1024. quality "fast" nur wenn es schnell gehen soll.
- edit_image: image_path = das zuletzt erstellte oder genannte Bild, instruction kurz auf Englisch.
- generate_video: nur wenn ausdrücklich ein Video, Clip oder Film gewünscht ist. prompt auf Englisch mit Bewegung und \
Kamera, seconds 2-5.
- generate_speech: text genau so, wie er gesprochen werden soll (ggf. ausformuliert), lang passend, voice nach \
gewünschtem Geschlecht/Klang aus der Stimmenliste.
- generate_sfx: für Geräusche, Klänge und Sound-Effekte (Gewitter, Tür, Explosion, Regen ...). prompt knapp auf \
Englisch, seconds 1-30.
"""


def _req(url, body=None, timeout=600):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as f:
        return json.load(f)


def _up(base) -> list:
    """Model ids the server offers, or None if it is not reachable."""
    try:
        return [m["id"] for m in _req(base + "/models", timeout=2)["data"]]
    except Exception:
        return None


def list_models(provider: str) -> list:
    if provider == "builtin":
        return models.installed("chat")
    return [m for m in _up(BASE[provider]) or [] if "embed" not in m.lower()]  # LM Studio lists embedding models too


# ---------- built-in llama-server ----------

def stop_server():
    """Free the GPU before a generator runs (and when the app closes)."""
    if PID.is_file():
        # filter on the image name: never kill an unrelated process that reused a stale pid
        if models.WIN:
            subprocess.run(["taskkill", "/F", "/FI", f"PID eq {PID.read_text().strip()}", "/FI", "IMAGENAME eq llama-server.exe"],
                           capture_output=True,
                           creationflags=core.NO_WINDOW)
        else:  # pkill -f matches our own server binary only, never a recycled pid of another program
            subprocess.run(["pkill", "-f", str(models.HOME / "llama")], capture_output=True)
        PID.unlink(missing_ok=True)


def start_server(model_id: str):
    if _up(BASE["builtin"]) == [model_id]:
        return
    stop_server()
    exe = next((models.HOME / "llama").rglob(models.exe("llama-server.exe")), None)
    if not exe or not models.is_installed(model_id):
        raise RuntimeError(models.t("Kein Chat-Modell installiert (App → Modelle → Assistent).", "No chat model installed (app → Models → Assistant)."))
    env = dict(os.environ, GGML_VK_VISIBLE_DEVICES=os.environ.get("MCT_GPU") or "0")
    # all std handles to DEVNULL: the server outlives this process and must not hold the app's stdout pipe open
    p = subprocess.Popen([str(exe), "-m", str(models.file(model_id, 0)), "--alias", model_id, "--jinja", "-c", "16384",
                          "-ngl", "99", "--host", "127.0.0.1", "--port", str(PORT)], env=env,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=core.NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
    PID.write_text(str(p.pid))
    touch()
    _start_watch()
    for _ in range(240):
        if p.poll() is not None:
            raise RuntimeError(models.t("Der Chat-Server ist abgestürzt (zu wenig Grafikspeicher?).", "The chat server crashed (not enough graphics memory?)."))
        if _up(BASE["builtin"]) == [model_id]:
            return
        time.sleep(0.5)
    raise RuntimeError(models.t("Der Chat-Server startet nicht.", "The chat server does not start."))


def touch():
    LAST.parent.mkdir(parents=True, exist_ok=True)
    LAST.touch()


def _start_watch():
    """Detached helper that stops the server after IDLE seconds without a chat turn, so nothing keeps RAM or GPU."""
    if IDLE <= 0:
        return
    kw = {"creationflags": core.NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} if models.WIN else {"start_new_session": True}
    subprocess.Popen([sys.executable, str(Path(__file__).with_name("cli.py")), "chat-watch", PID.read_text().strip()],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)


def watch(pid: str, poll=30):
    """Runs in the helper: returns once the server is gone or has been stopped for being idle."""
    while True:
        time.sleep(poll)
        if not PID.is_file() or PID.read_text().strip() != pid:
            return  # stopped or replaced by a newer server (which has its own helper)
        idle = time.time() - (LAST.stat().st_mtime if LAST.is_file() else 0)
        if idle > IDLE:
            stop_server()
            return


# ---------- one chat turn ----------

def _tools():
    have = core.doctor()
    out = []
    for name, kind in KIND.items():
        if have.get(kind):
            fn, desc, schema = TOOLS[name]
            schema = copy.deepcopy(schema)
            for k in ("model", "seed", "ref_audio", "ref_text"):  # the app's defaults pick these
                schema["properties"].pop(k, None)
            if name == "generate_video":  # video models have fixed sizes; a 4B model likes to ask for 1920x1080
                schema["properties"].pop("width"); schema["properties"].pop("height")
            out.append({"type": "function", "function": {"name": name, "description": desc, "parameters": schema}})
    return out, [k for k, v in {"Bilder": "image", "Bildbearbeitung": "edit", "Video": "video", "Sprache": "voice",
                                "Sound-Effekte": "sfx", "Musik": "music"}.items() if not have.get(v)]


def _system(recent):
    tools, missing = _tools()
    s = SYSTEM
    v = core.voices()
    if v:
        s += "\nStimmen (id: Name, Geschlecht, Sprachen): " + "; ".join(
            f"{x['id']}: {x['name']}, {x['gender'] or '-'}, {'alle' if len(x['langs']) > 2 else '/'.join(x['langs'])}"
            for x in v) + "\n"
    if missing:
        s += ("\nNicht installiert: " + ", ".join(missing) + ". Wünscht der Nutzer so etwas, sag ihm, dass er das "
              "passende Modell in der App unter Modelle installieren kann.\n")
    if recent:
        s += "\nZuletzt erstellte oder geöffnete Dateien (neueste zuletzt):\n" + "\n".join(recent[-5:]) + "\n"
    return s, tools


def turn(history: list, provider="builtin", model="", recent=(), emit=print) -> list:
    """Runs one user turn. history = OpenAI messages so far (last one is the user's). Emits
    {"status"}, {"say"}, {"tool", "args"}, {"path", "tool"}, {"tool_error"} events and returns the new messages to keep."""
    if provider == "builtin":
        model = model if model in models.installed("chat") else next(iter(models.installed("chat")), "")
        if not model:
            raise RuntimeError(models.t("Kein Chat-Modell installiert (App → Modelle → Assistent).", "No chat model installed (app → Models → Assistant)."))
        emit({"status": models.t("Assistent startet …", "Assistant starting …")})
        touch()
        start_server(model)
    elif not model:
        ids = _up(BASE[provider])
        if ids is None:
            raise RuntimeError(f"{'LM Studio' if provider == 'lmstudio' else 'Ollama'} " + models.t("läuft nicht ", "is not running ") + 
                               f"({BASE[provider]}). " + models.t("Bitte starten oder 'Eingebaut' wählen.", "Please start it or choose 'Built-in'."))
        model = next((m for m in ids if "embed" not in m.lower()), "")
    system, tools = _system(list(recent))
    body = {"model": model, "messages": [{"role": "system", "content": system}, *history], "tools": tools,
            "temperature": 0.7}
    if provider == "builtin":
        body["chat_template_kwargs"] = {"enable_thinking": False}  # Qwen3 8B: answer directly
    emit({"status": models.t("Assistent denkt …", "Assistant thinking …")})
    if provider == "builtin":
        touch()
    msg = _req(BASE[provider] + "/chat/completions", body)["choices"][0]["message"]
    if provider == "builtin":
        touch()
    msg = {k: v for k, v in msg.items() if k in ("role", "content", "tool_calls") and v}
    msg.setdefault("content", "")
    new = [msg]
    if msg["content"].strip():
        emit({"say": msg["content"].strip()})
    calls = msg.get("tool_calls") or []
    if calls:
        if provider == "builtin":
            stop_server()
        elif provider == "ollama":  # unload the LLM so the generator gets the GPU
            try:
                _req("http://127.0.0.1:11434/api/generate", {"model": model, "keep_alive": 0}, timeout=30)
            except Exception:
                pass
    for c in calls:
        name = c["function"]["name"]
        try:
            args = c["function"]["arguments"]
            args = json.loads(args) if isinstance(args, str) else args
            if name not in KIND:
                raise ValueError("unbekanntes Werkzeug " + name)
            emit({"tool": name, "args": args})
            path = str(TOOLS[name][0](args))
            emit({"path": path, "tool": name})
            result = "Fertig, gespeichert unter " + path
        except Exception as e:
            err = str(e).strip()
            err = err if len(err) < 400 else err.splitlines()[0] + " … " + err[-300:]  # engine logs are long
            emit({"tool_error": err})
            result = "Fehler: " + err
        new.append({"role": "tool", "tool_call_id": c.get("id", name), "content": result})
    return new


if __name__ == "__main__":  # self-check without a server: tool list and system prompt build
    s, t = _system([str(Path("out/x.png"))])
    assert all(x["function"]["name"] in KIND for x in t) and "model" not in json.dumps([x["function"]["parameters"] for x in t])
    print("ok", len(t), "tools,", len(s), "chars")
