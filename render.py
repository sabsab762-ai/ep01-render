import json, os, glob, time, random, asyncio, subprocess, sys, shutil, urllib.parse
import requests
import edge_tts

W, H, FPS = 1080, 1920, 24
os.makedirs("out/work", exist_ok=True)
ep = json.load(open("ep01_v3.json", encoding="utf-8"))
STYLE = "semi-realistic premium Korean webtoon illustration, soft cel shading, delicate clean linework, cinematic winter color grading, vertical 9:16, shallow depth of field, flawless beauty retouch, no watermark, no text"
POLL_KEY = os.environ.get("POLL_KEY", "")
POLL_MODEL = "tongyi-mai/z-image-turbo"
CHAR = {
    "heroine": {"seed": 3303, "face": "stunningly beautiful glamorous Korean woman in her late twenties, small V-line face, flawless glossy porcelain skin, double eyelids, long dramatic lashes, vivid luminous golden-yellow eyes with a distinct concentric ring pattern in the irises, intense hypnotic gaze, small mole under her left eye, full glossy rose lips, voluptuous curvy hourglass figure with full bust and narrow waist, elegant poised expression",
                "hair": "long glossy auburn strawberry-blonde hair in a single low braid over one shoulder, soft side bangs",
                "outfit": "fitted white collared blouse with a loose black necktie and black slacks"},
    "sister": {"seed": 3303, "face": "stunningly beautiful glamorous Korean woman in her late twenties with the same face as her twin, small V-line face, flawless glossy porcelain skin, double eyelids, vivid luminous golden-yellow eyes with a distinct concentric ring pattern in the irises, gentle warm smile, no mole, soft coral lips, voluptuous curvy hourglass figure with full bust and narrow waist",
               "hair": "long glossy auburn strawberry-blonde hair worn loose over the shoulders",
               "outfit": "fitted cream cardigan, small pearl earring on the right ear"},
    "man": {"seed": 2202, "face": "handsome Korean man in his early thirties, tired expression, quiet and guilt-ridden, faint ring mark on left ring finger",
            "hair": "neat black hair",
            "outfit": "black coat"},
}
def who_text(keys):
    return " ".join(CHAR[k]["face"] + ", " + CHAR[k]["hair"] + ", wearing " + CHAR[k]["outfit"] + "." for k in keys if k in CHAR)
VOICE = {"D": ("ko-KR-SunHiNeural", "+0%"), "F": ("ko-KR-SunHiNeural", "-5%"), "M": ("ko-KR-InJoonNeural", "+0%")}
ALT = ["ko-KR-InJoonNeural", "ko-KR-SunHiNeural", "ko-KR-HyunsuMultilingualNeural"]
FONTS = glob.glob("/usr/share/fonts/**/NotoSansCJK*Bold*.ttc", recursive=True) + glob.glob("/usr/share/fonts/**/NotoSansCJK*.ttc", recursive=True)
if not FONTS:
    sys.exit("no Noto CJK font found")
FONT = FONTS[0]
print("font:", FONT, flush=True)
log, bad, clips = [], [], []
prev_img = None

def run(cmd):
    print("$", " ".join(cmd)[:300], flush=True)
    subprocess.run(cmd, check=True)

async def voice(text, spk, path):
    primary, rate = VOICE.get(spk, VOICE["D"])
    cands = [(primary, rate)] + [(v, rate) for v in ALT if v != primary]
    last = ""
    for v, r in cands:
        for i in range(5):
            try:
                await edge_tts.Communicate(text, v, rate=r).save(path)
                if os.path.getsize(path) > 500:
                    return v
                last = v + " empty file"
            except Exception as e:
                last = f"{v} try {i+1}: {type(e).__name__}: {e}"
                print(last, flush=True)
            await asyncio.sleep(3)
    raise RuntimeError(last)

def image(prompt, path, who=(), seed_base=None, w=W, h=H):
    for i in range(9):
        seed = (seed_base + i) if seed_base is not None else random.randint(1, 999999)
        q = urllib.parse.quote(who_text(who) + " " + prompt + " " + STYLE)
        if POLL_KEY:
            if w * h > 1400000: w, h = 864, 1536
            url = "https://gen.pollinations.ai/image/" + q + f"?width={w}&height={h}&nologo=true&model={urllib.parse.quote(POLL_MODEL, safe='')}&seed={seed}"
        else:
            url = "https://image.pollinations.ai/prompt/" + q + f"?width={w}&height={h}&nologo=true&model=flux&seed={seed}"
        try:
            r = requests.get(url, timeout=180, headers=({"Authorization": "Bearer " + POLL_KEY} if POLL_KEY else {}))
            ct = r.headers.get("content-type", "")
            if r.status_code == 200 and ct.startswith("image") and len(r.content) > 5000:
                open(path, "wb").write(r.content)
                return "pollinations"
            last = f"status {r.status_code} {ct} {len(r.content)} bytes"
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
        print("image try", i + 1, last, flush=True)
        time.sleep(16)
    return None

def clip(n, sec, img, vo, sub, out):
    frames = int(round(sec * FPS))
    vf = (f"crop=iw:ih*0.92:0:0,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
          f"zoompan=z='min(zoom+0.0008,1.12)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS}")
    if sub:
        sf = f"out/work/sub{n:02d}.txt"
        open(sf, "w", encoding="utf-8").write(sub)
        vf += f",drawtext=fontfile={FONT}:textfile={sf}:fontcolor=white:fontsize=64:borderw=4:bordercolor=black:x=(w-text_w)/2:y=h*0.78"
    vf += ",format=yuv420p"
    a_src = ["-i", vo] if vo else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    fc = f"[0:v]{vf}[v];[1:a]apad,atrim=duration={sec}[a]"
    run(["ffmpeg", "-y", "-i", img] + a_src + ["-filter_complex", fc, "-map", "[v]", "-map", "[a]",
         "-t", str(sec), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-c:a", "aac", "-ar", "44100", "-ac", "2", out])

def make_sheets():
    os.makedirs("out/sheets", exist_ok=True)
    gray = "plain neutral mid-gray studio backdrop, soft even studio lighting, photo, no text"
    for k in CHAR:
        views = [("face", "head and shoulders close-up portrait, chest up, collar visible, slight natural expression, lips slightly parted, looking at camera, " + gray),
                 ("front", "full-body front view, standing straight, arms relaxed, the head is cropped out of frame at the neck, " + gray),
                 ("side", "full-body side view, the head is cropped out of frame at the neck, " + gray),
                 ("back", "full-body three-quarter back view, the head is cropped out of frame at the neck, " + gray)]
        files = []
        for name, p in views:
            path = f"out/sheets/{k}_{name}.jpg"
            r = image(p, path, who=[k], seed_base=CHAR[k]["seed"], w=768, h=1152)
            log.append(f"sheet {k}_{name} = {r}")
            if r:
                files.append(path)
            time.sleep(16)
        if len(files) == 4:
            cmd = ["ffmpeg", "-y"]
            for f in files:
                cmd += ["-i", f]
            fc = ("[0:v]scale=768:1152,crop=768:900:0:0[a];[1:v]scale=768:1152,crop=768:900:0:170[b];"
                  "[2:v]scale=768:1152,crop=768:900:0:170[c];[3:v]scale=768:1152,crop=768:900:0:170[d];[a][b][c][d]hstack=inputs=4")
            cmd += ["-filter_complex", fc, f"out/sheets/{k}_SHEET.jpg"]
            try:
                run(cmd)
                log.append(f"sheet {k}_SHEET = composed")
            except Exception as e:
                log.append(f"sheet {k}_SHEET = FAILED {e}")

async def main():
    global prev_img
    make_sheets()
    for c in ep["cuts"]:
        n, sec = c["cut"], float(c["sec"])
        base = f"out/work/cut{n:02d}"
        who = c.get("who", [])
        img_src = image(c["prompt"], base + ".jpg", who=who, seed_base=(CHAR[who[0]]["seed"] if who and who[0] in CHAR else None))
        if img_src:
            prev_img = base + ".jpg"
        elif prev_img:
            shutil.copy(prev_img, base + ".jpg")
            img_src = "reused-previous (zoompan)"
        else:
            run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x202030:s={W}x{H}", "-frames:v", "1", base + ".jpg"])
            img_src = "dark-card"
        vo, vname = None, "NONE"
        if c.get("narration"):
            try:
                vname = await voice(c["narration"], c.get("speaker"), base + ".mp3")
                vo = base + ".mp3"
            except Exception as e:
                bad.append(f"cut{n:02d} voice: {e}")
                vname = "FAILED"
        log.append(f"cut{n:02d} image={img_src} voice={vname} sec={sec} sub={c.get('subtitle','')}")
        out = base + ".mp4"
        clip(n, sec, base + ".jpg", vo, c.get("subtitle", ""), out)
        clips.append(out)
        time.sleep(16)

asyncio.run(main())
with open("out/work/list.txt", "w") as f:
    for p in clips:
        f.write("file '" + os.path.basename(p) + "'\n")
run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "out/work/list.txt", "-c", "copy", "out/work/video_voice.mp4"])
total = sum(float(c["sec"]) for c in ep["cuts"])
run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=110:duration={total}", "-f", "lavfi", "-i", f"sine=frequency=165:duration={total}",
     "-filter_complex", f"[0][1]amix=inputs=2,lowpass=f=600,volume=0.5,afade=t=in:d=2,afade=t=out:st={total-3}:d=3[a]",
     "-map", "[a]", "-ac", "2", "-ar", "44100", "out/work/bgm.wav"])
run(["ffmpeg", "-y", "-i", "out/work/video_voice.mp4", "-i", "out/work/bgm.wav",
     "-filter_complex", "[0:a]volume=1[v];[1:a]volume=0.1[m];[v][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
     "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "out/ep01.mp4"])
log.append("voice failures: " + str(len(bad)))
log += bad
open("out/render_log.txt", "w", encoding="utf-8").write("\n".join(log) + "\n")
print("\n".join(log), flush=True)
print("ep01.mp4 bytes:", os.path.getsize("out/ep01.mp4"), flush=True)
if bad:
    sys.exit("voice failed: " + "; ".join(bad))
