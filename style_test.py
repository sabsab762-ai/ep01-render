import os, time, urllib.parse, requests
from PIL import Image
os.makedirs("out/style", exist_ok=True)
BASE = ("elegant gorgeous mature Korean-style beauty, small V-line face, large eyes with double eyelids, calm cool enigmatic half-smile, "
        "ringed golden-yellow eyes with concentric circle pattern in the irises, long auburn strawberry-blonde hair in a single low braid over one shoulder with side bangs, "
        "voluptuous glamorous hourglass figure, white collared blouse with loose black necktie, neutral mid-gray studio background, no text, no watermark")
STYLES = {
 "A_manhwa": "high quality dark-fantasy seinen manga illustration, sharp detailed eyes, delicate linework, glossy lips, cinematic lighting, ",
 "B_semi": "premium Korean webtoon semi-realistic digital painting, soft cel shading, flawless beauty retouch, detailed face, ",
 "C_real": "photorealistic gorgeous Korean actress, flawless makeup, K-beauty retouched skin, 85mm lens, soft studio light, ",
}
SHOTS = {"face": "close-up face and shoulders portrait, ", "body": "three-quarter body shot from head to thigh, "}
def get(prompt, seed, path):
    for i in range(8):
        url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt) + f"?width=768&height=1152&nologo=true&model=flux&seed={seed+i}"
        try:
            r = requests.get(url, timeout=180)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image") and len(r.content) > 5000:
                open(path, "wb").write(r.content); return True
            print("try", i, r.status_code, flush=True)
        except Exception as e:
            print("try", i, e, flush=True)
        time.sleep(15)
    return False
for sk, st in STYLES.items():
    ims = []
    for shot, sp in SHOTS.items():
        for seed in (11, 12):
            p = f"out/style/{sk}_{shot}_{seed}.jpg"
            if get(st + sp + BASE, seed * 100, p):
                ims.append(Image.open(p).convert("RGB").resize((384, 576)))
    if ims:
        sheet = Image.new("RGB", (384 * len(ims), 576), (128, 128, 128))
        for k, im in enumerate(ims): sheet.paste(im, (384 * k, 0))
        sheet.save(f"out/style/{sk}_SHEET.jpg", quality=88)
print("done")
