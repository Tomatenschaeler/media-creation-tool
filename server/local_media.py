#!/usr/bin/env python3
"""local-media: on-demand local image/video generation as an MCP server (stdio, stdlib only).

Nothing heavy runs until a client calls a tool: every job starts its own stable-diffusion.cpp
process, which exits (freeing GPU/CPU/RAM) as soon as the job is done. This wrapper only blocks on stdin.
Set LOCAL_MEDIA_EXIT_AFTER_IDLE=1 to make the wrapper itself quit after 10 minutes without a request
(clients then show it as disconnected until restarted).
"""
import base64, glob, json, os, platform, shutil, subprocess, sys, threading, time

HOME = os.environ.get("LOCAL_MEDIA_HOME") or os.path.join(
    os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.local/share"), "local-media")
EXE = "sd-cli.exe" if platform.system() == "Windows" else "sd-cli"
SD = os.environ.get("LOCAL_MEDIA_SD") or next(iter(glob.glob(os.path.join(HOME, "bin", "**", EXE), recursive=True)), "")
OUT = os.path.join(HOME, "out")
IDLE_S = 600
os.makedirs(OUT, exist_ok=True)


def M(f):
    return os.path.join(HOME, "models", f)


def need(*files):
    missing = [f for f in files if not os.path.isfile(M(f))]
    if missing:
        raise RuntimeError("Missing model files (run the installer with the matching option): " + ", ".join(missing))


QWEN_FILES = ("qwen_image_2.1-Q4_K.gguf", "qwen_image_2.1_vae_bf16.safetensors",
              "Qwen3VL-8B-Instruct-Q4_K_M.gguf", "mmproj-Qwen3VL-8B-Instruct-F16.gguf")
FAST_FILES = ("z_image_turbo-Q4_K.gguf", "ae.safetensors", "Qwen3-4B-Instruct-2507-Q4_K_M.gguf")
VIDEO_FILES = ("Wan2.2-TI2V-5B-Q4_K_M.gguf", "wan2.2_vae.safetensors", "umt5-xxl-encoder-Q4_K_M.gguf")


def qwen_args():
    need(*QWEN_FILES)
    return ["--diffusion-model", M(QWEN_FILES[0]), "--vae", M(QWEN_FILES[1]), "--llm", M(QWEN_FILES[2]),
            "--llm_vision", M(QWEN_FILES[3]), "--sampling-method", "euler", "--offload-to-cpu"]


def run(args, timeout, on_tick=None):
    if not SD or not os.path.isfile(SD):
        raise RuntimeError("sd-cli not found in " + os.path.join(HOME, "bin"))
    env = dict(os.environ)
    if os.environ.get("LOCAL_MEDIA_GPU"):  # index of the Vulkan GPU to use
        env["GGML_VK_VISIBLE_DEVICES"] = os.environ["LOCAL_MEDIA_GPU"]
    p = subprocess.Popen([SD, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         errors="replace", cwd=os.path.dirname(SD), env=env)
    tail, t0 = [], time.time()
    threading.Thread(target=lambda: [tail.append(l) or tail.__delitem__(slice(0, -40)) for l in p.stdout],
                     daemon=True).start()
    while p.poll() is None:
        if time.time() - t0 > timeout:
            p.kill()
            raise RuntimeError("generation timed out")
        if on_tick:
            on_tick()
        time.sleep(2)
    if p.returncode != 0:
        raise RuntimeError("sd-cli failed:\n" + "".join(tail)[-1500:])


def img(path):
    with open(path, "rb") as f:
        return {"type": "image", "data": base64.b64encode(f.read()).decode(),
                "mimeType": "image/png" if path.endswith(".png") else "image/jpeg"}


def txt(s):
    return {"type": "text", "text": s}


def t_generate_image(a, tick):
    prompt = a["prompt"]
    quality = a.get("quality", "best")
    width, height = int(a.get("width", 1024)), int(a.get("height", 1024))
    seed = str(a.get("seed", -1))
    path = os.path.join(OUT, f"img_{int(time.time())}.png")
    if quality == "fast":
        need(*FAST_FILES)
        w, h = max(256, round(width / 16) * 16), max(256, round(height / 16) * 16)
        run(["--diffusion-model", M(FAST_FILES[0]), "--vae", M(FAST_FILES[1]), "--llm", M(FAST_FILES[2]),
             "-p", prompt, "--cfg-scale", "1.0", "--steps", "8", "-W", str(w), "-H", str(h), "-s", seed,
             "--offload-to-cpu", "-o", path], 1800, tick)
    else:
        w, h = max(256, round(width / 32) * 32), max(256, round(height / 32) * 32)
        run([*qwen_args(), "-p", prompt, "--cfg-scale", "6.0", "-W", str(w), "-H", str(h), "-s", seed,
             "-o", path], 3600, tick)
    return [img(path), txt("Saved: " + path)]


def t_edit_image(a, tick):
    src = a["image_path"]
    if not os.path.isfile(src):
        raise RuntimeError("image not found: " + src)
    path = os.path.join(OUT, f"edit_{int(time.time())}.png")
    run([*qwen_args(), "-r", src, "-p", a["instruction"], "--cfg-scale", "1.5", "-s", str(a.get("seed", -1)),
         "-o", path], 3600, tick)
    return [img(path), txt("Saved: " + path)]


def t_generate_video(a, tick):
    need(*VIDEO_FILES)
    w = max(256, round(int(a.get("width", 832)) / 16) * 16)
    h = max(256, round(int(a.get("height", 480)) / 16) * 16)
    fps = 16
    frames = max(5, int(float(a.get("seconds", 2)) * fps) // 4 * 4 + 1)  # Wan needs 4n+1 frames
    stem = os.path.join(OUT, f"vid_{int(time.time())}")
    run(["--diffusion-model", M(VIDEO_FILES[0]), "--vae", M(VIDEO_FILES[1]), "--t5xxl", M(VIDEO_FILES[2]),
         "-p", a["prompt"], "--steps", "20", "--cfg-scale", "5", "-W", str(w), "-H", str(h),
         "--video-frames", str(frames), "--fps", str(fps), "-s", str(a.get("seed", -1)),
         "--vae-tiling", "--offload-to-cpu", "-o", stem + ".mp4"], 3 * 3600, tick)
    made = glob.glob(stem + ".*")
    if not made:
        raise RuntimeError("no video output produced")
    out, ff = [txt("Saved: " + made[0])], os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if ff:  # optional: preview frame so the chat can show something
        poster = stem + ".jpg"
        subprocess.run([ff, "-y", "-i", made[0], "-frames:v", "1", poster], capture_output=True)
        if os.path.exists(poster):
            out.insert(0, img(poster))
    return out


def schema(props, req):
    return {"type": "object", "properties": props, "required": req}


S, I = {"type": "string"}, {"type": "integer"}
TOOLS = {
    "generate_image": (t_generate_image, "Generate an image locally from a text prompt and show it. quality 'best' = Qwen Image 2.1 "
                       "(slower, great text rendering), 'fast' = Z-Image-Turbo (seconds).",
                       schema({"prompt": S, "quality": {"type": "string", "enum": ["best", "fast"]},
                               "width": I, "height": I, "seed": I}, ["prompt"])),
    "edit_image": (t_edit_image, "Edit an existing local image with a text instruction (Qwen Image 2.1) and show the result.",
                   schema({"image_path": {"type": "string", "description": "absolute path of the source image"},
                           "instruction": S, "seed": I}, ["image_path", "instruction"])),
    "generate_video": (t_generate_video, "Generate a short video locally from a text prompt (Wan2.2 5B). Takes minutes.",
                       schema({"prompt": S, "seconds": {"type": "number"}, "width": I, "height": I, "seed": I},
                              ["prompt"])),
}

PROMPTS = {
    "generate-image": ("Generate an image locally", "prompt",
                       "Use the generate_image tool of the local-media server for: {a}. Write the prompt in English, "
                       "keep the user's intent, then show the image."),
    "edit-image": ("Edit an image locally", "image path + change",
                   "Use the edit_image tool of the local-media server: {a}. First word is the image path, the rest is "
                   "the change (write it in English), then show the result."),
    "generate-video": ("Generate a video locally", "prompt",
                       "Use the generate_video tool of the local-media server for: {a}. Write the prompt in English, "
                       "then show the preview and the file path."),
}

last_activity, busy = time.time(), 0
out_lock, gpu_lock = threading.Lock(), threading.Lock()


def send(obj):
    with out_lock:
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()


def call_tool(rid, params):
    global busy, last_activity
    name, args = params.get("name"), params.get("arguments") or {}
    token = (params.get("_meta") or {}).get("progressToken")
    n = [0]

    def tick():
        n[0] += 1
        if token is not None and n[0] % 5 == 0:
            send({"jsonrpc": "2.0", "method": "notifications/progress",
                  "params": {"progressToken": token, "progress": n[0], "message": "generating..."}})

    try:
        with gpu_lock:  # one job at a time
            content, err = TOOLS[name][0](args, tick), False
    except Exception as e:
        content, err = [txt(f"Error: {e}")], True
    finally:
        busy -= 1
        last_activity = time.time()
    send({"jsonrpc": "2.0", "id": rid, "result": {"content": content, "isError": err}})


def handle(msg):
    global busy, last_activity
    last_activity = time.time()
    m, rid, p = msg.get("method"), msg.get("id"), msg.get("params") or {}
    if rid is None:
        return  # notification
    res = None
    if m == "initialize":
        res = {"protocolVersion": p.get("protocolVersion", "2025-06-18"),
               "capabilities": {"tools": {}, "prompts": {}}, "serverInfo": {"name": "local-media", "version": "0.1.0"}}
    elif m == "ping":
        res = {}
    elif m == "tools/list":
        res = {"tools": [{"name": k, "description": v[1], "inputSchema": v[2]} for k, v in TOOLS.items()]}
    elif m == "tools/call" and p.get("name") in TOOLS:
        busy += 1
        threading.Thread(target=call_tool, args=(rid, p), daemon=True).start()
        return
    elif m == "prompts/list":
        res = {"prompts": [{"name": k, "description": v[0], "arguments": [{"name": "request", "description": v[1],
                                                                             "required": True}]} for k, v in PROMPTS.items()]}
    elif m == "prompts/get" and p.get("name") in PROMPTS:
        a = (p.get("arguments") or {}).get("request", "")
        res = {"messages": [{"role": "user", "content": txt(PROMPTS[p["name"]][2].format(a=a))}]}
    elif m in ("resources/list", "resources/templates/list"):
        res = {"resources": []} if m == "resources/list" else {"resourceTemplates": []}
    if res is None:
        send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "method not found: " + str(m)}})
    else:
        send({"jsonrpc": "2.0", "id": rid, "result": res})


def watchdog():
    while True:
        time.sleep(15)
        if not busy and time.time() - last_activity > IDLE_S:
            os._exit(0)


def main():
    if os.environ.get("LOCAL_MEDIA_EXIT_AFTER_IDLE") == "1":
        threading.Thread(target=watchdog, daemon=True).start()
    for line in sys.stdin:  # blocks at 0% CPU while idle
        line = line.strip().lstrip("﻿")
        if line:
            try:
                handle(json.loads(line))
            except Exception as e:
                sys.stderr.write(f"bad message: {e}\n")
    while busy:  # stdin closed: let running jobs finish
        time.sleep(1)


if __name__ == "__main__":
    main()
