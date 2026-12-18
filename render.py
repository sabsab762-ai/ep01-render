import json, os, subprocess, asyncio, urllib.parse, requests

W, H = 1080, 1920
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
os.makedirs("out/work", exist_ok=True)
ep = json.load(open("script/ep01.json", encoding="utf-8"))

def run(cmd):
    print("$", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)

def escape_text(s):
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'").replace(",", "\\,")

async def tts(text, path):
    import edge_tts
    await edge_tts.Communicate(text, "ko-KR-SunHiNeural").save(path)

def image(prompt, path):
    url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt) + f"?width={W}&height={H}&nologo=true"
    try:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        if not r.headers.get("content-type", "").startswith("image"):
            raise RuntimeError("not image: " + r.headers.get("content-type", ""))
        open(path, "wb").write(r.content)
        return "pollinations"
    except Exception as e:
        print("image fallback:", e, flush=True)
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x202030:s={W}x{H}", "-frames:v", "1", path])
        return "fallback"

clips = []
log = []
for c in ep["cuts"]:
    n = c["cut"]
    base = f"out/work/cut{n}"
    sec = float(c["sec"])
    text = c.get("narration") or ""
    if text:
        asyncio.run(tts(text, base + ".mp3"))
        audio = base + ".mp3"
    else:
        audio = None
    src = image(c["prompt"], base + ".jpg")
    log.append(f"cut{n}: image={src}, voice={'yes' if audio else 'no'}")
    sub = c.get("subtitle") or ""
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    if sub:
        vf += f",drawtext=fontfile={FONT}:text='{escape_text(sub)}':fontcolor=white:fontsize=64:borderw=4:bordercolor=black:x=(w-text_w)/2:y=h*0.8"
    out = base + ".mp4"
    cmd = ["ffmpeg", "-y", "-loop", "1", "-t", str(sec), "-i", base + ".jpg"]
    if audio:
        cmd += ["-i", audio, "-shortest", "-c:a", "aac", "-af", "apad"]
    else:
        cmd += ["-f", "lavfi", "-t", str(sec), "-i", "anullsrc=r=24000:cl=mono", "-c:a", "aac"]
    cmd += ["-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24", "-t", str(sec), "-shortest", out]
    run(cmd)
    clips.append(out)

with open("out/work/list.txt", "w") as f:
    for p in clips:
        f.write(f"file '{os.path.basename(p)}'\n".replace("file 'out/work/", "file '"))
run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "out/work/list.txt", "-c", "copy", "out/ep01.mp4"])
open("out/render_log.txt", "w").write("\n".join(log) + "\n")
print("\n".join(log))
print("done: out/ep01.mp4", os.path.getsize("out/ep01.mp4"), "bytes")
