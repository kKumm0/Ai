import asyncio, json, math, os, random, re, subprocess, tempfile, wave, urllib.request
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, SR = 720, 1280, 44100
FPS = 18
VOICE = "ru-RU-DmitryNeural"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SKETCH_DIR = "sketches"

@lru_cache(None)
def font(s):
    try: return ImageFont.truetype(FONT, s)
    except Exception: return ImageFont.load_default()

def get_sketch(name, w, h, fn):
    os.makedirs(SKETCH_DIR, exist_ok=True)
    p = os.path.join(SKETCH_DIR, f"{name}.png")
    if os.path.exists(p):
        try: return Image.open(p).convert("RGBA")
        except Exception: pass
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fn(ImageDraw.Draw(im), w, h)
    im.save(p)
    return im

def draw_soft_shadow(base_im, box, alpha=85):
    sh = Image.new("RGBA", base_im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    x1, y1, x2, y2 = box
    sd.ellipse((x1, y1, x2, y2), fill=(15, 18, 28, alpha))
    sd.ellipse((x1 + 22, y1 + 6, x2 - 22, y2 - 6), fill=(10, 12, 20, alpha + 35))
    base_im.alpha_composite(sh)

def background(place, seed):
    r = random.Random(seed)
    pal = {
        "city": ((14, 20, 50), (54, 68, 118)),
        "room": ((62, 46, 68), (132, 94, 88)),
        "kitchen": ((246, 238, 220), (232, 218, 192)),
        "forest": ((24, 58, 82), (120, 160, 130)),
        "desert": ((240, 128, 70), (252, 208, 126)),
    }
    top, bot = pal.get(place, pal["city"])
    t = np.linspace(0, 1, H)[:, None, None]
    im = Image.fromarray((np.array(top) * (1 - t) + np.array(bot) * t).repeat(W, 1).astype("uint8")).convert("RGBA")
    d = ImageDraw.Draw(im)

    if place == "kitchen":
        for wy in range(60, 920, 65): d.line((0, wy, W, wy), fill=(225, 212, 188), width=2)
        d.rounded_rectangle((55, 270, 275, 510), 18, fill=(142, 205, 248), outline=(255, 255, 255), width=10)
        d.line((165, 270, 165, 510), fill=(255, 255, 255), width=7)
        d.line((55, 390, 275, 390), fill=(255, 255, 255), width=7)
        d.rectangle((380, 340, 680, 360), fill=(185, 125, 65))
        for i, col in enumerate([(230, 75, 70), (245, 190, 50), (75, 165, 235), (85, 190, 100)]):
            d.rounded_rectangle((395 + i * 70, 275, 445 + i * 70, 340), 10, fill=col)
        d.rectangle((0, 920, W, H), fill=(198, 132, 66))
        d.rectangle((0, 920, W, 936), fill=(228, 162, 92))
    elif place == "city":
        for x in range(-20, W, 104):
            y = r.randint(360, 650); d.rectangle((x, y, x + 94, 940), fill=(17, 22, 46))
            for wx in range(x + 12, x + 80, 24):
                for wy in range(y + 16, 900, 34):
                    if r.random() < .35: d.rectangle((wx, wy, wx + 11, wy + 16), fill=(255, 205, 105))
        d.rectangle((0, 920, W, H), fill=(34, 38, 58))
    elif place == "room":
        d.rectangle((70, 330, 330, 650), fill=(30, 42, 80), outline=(214, 180, 140), width=16)
        d.line((200, 330, 200, 650), fill=(214, 180, 140), width=10)
        for y in (420, 560):
            d.rectangle((430, y, 660, y + 14), fill=(100, 66, 50))
            for x in range(445, 640, 45):
                d.rounded_rectangle((x, y - r.randint(45, 85), x + 32, y), 7, fill=r.choice([(220, 90, 80), (90, 170, 190), (240, 190, 80)]))
        d.rectangle((0, 920, W, H), fill=(92, 60, 48))
    elif place == "forest":
        for x in range(-30, W + 60, 82):
            y = r.randint(470, 640); d.rectangle((x - 8, 800, x + 8, 920), fill=(62, 44, 36))
            for k in range(3):
                d.polygon([(x, y + k * 80), (x - 70 - k * 14, y + 150 + k * 85), (x + 70 + k * 14, y + 150 + k * 85)], fill=(22, 72 + k * 9, 62))
        d.rectangle((0, 920, W, H), fill=(36, 68, 48))
    else:
        d.ellipse((500, 300, 640, 440), fill=(255, 238, 170))
        for y, c in ((720, (214, 140, 80)), (820, (196, 116, 64))):
            d.polygon([(0, y + 60), (190, y - 70), (420, y + 40), (580, y - 40), (W, y + 50), (W, H), (0, H)], fill=c)
        d.rectangle((0, 920, W, H), fill=(176, 100, 56))
    return im

@lru_cache(96)
def hero(mood, mouth, blink, point=False):
    S = 2; im = Image.new("RGBA", (380 * S, 520 * S)); d = ImageDraw.Draw(im)
    K, skin, hair = (30, 22, 28), (248, 196, 154), (132, 76, 40)
    def box(f, xy, fill, **kw):
        kw.setdefault("outline", K); kw.setdefault("width", 6 * S)
        f([v * S for v in xy] if not isinstance(xy[0], tuple) else [(x * S, y * S) for x, y in xy], fill=fill, **kw)
    for x in (128, 192): box(d.rectangle, (x, 400, x + 40, 490), (48, 60, 96))
    for x in (112, 188): box(d.ellipse, (x, 470, x + 62, 505), (40, 40, 48))
    box(d.ellipse, (68, 300, 108, 410), (40, 120, 90))
    if point:
        d.line((258 * S, 315 * S, 355 * S, 275 * S), fill=K, width=38 * S)
        d.line((258 * S, 315 * S, 355 * S, 275 * S), fill=(40, 120, 90), width=26 * S)
        box(d.ellipse, (340, 255, 375, 290), skin)
    else:
        box(d.ellipse, (252, 300, 292, 410), (40, 120, 90))
    box(d.ellipse, (92, 255, 268, 450), (48, 138, 102))
    box(d.ellipse, (62, 50, 298, 290), skin)
    d.polygon([(x * S, y * S) for x, y in [(62, 155), (55, 70), (105, 88), (125, 20), (175, 60), (225, 15), (245, 75), (310, 65), (296, 160), (250, 108), (180, 120), (110, 105)]], fill=hair, outline=K, width=6 * S)
    for x in (132, 228):
        if blink: d.line(((x - 22) * S, 175 * S, (x + 22) * S, 175 * S), fill=K, width=6 * S)
        else:
            box(d.ellipse, (x - 27, 145, x + 27, 203), "white", width=4 * S)
            box(d.ellipse, (x - 9, 167, x + 9, 185), K)
    tilt = {"scared": 14, "happy": -4, "calm": 0}.get(mood, 0)
    for x, s in ((132, 1), (228, -1)):
        d.line(((x - 25) * S, (132 + tilt * s / 2) * S, (x + 25) * S, (132 - tilt * s / 2) * S), fill=K, width=7 * S)
    if mouth: box(d.ellipse, (158, 222, 202, 222 + 14 * mouth), (110, 30, 40), width=4 * S)
    elif mood == "happy": d.arc((145 * S, 200 * S, 215 * S, 250 * S), 20, 160, fill=K, width=6 * S)
    else: d.line((160 * S, 240 * S, 200 * S, 240 * S), fill=K, width=6 * S)
    return im.resize((380, 520), Image.LANCZOS)

def draw_prop_card(d, w, h, kind):
    K = (30, 22, 28)
    d.ellipse((8, 8, w - 8, h - 8), fill=(255, 255, 255, 242), outline=K, width=6)
    if kind == "citrus":
        d.ellipse((55, 65, 175, 165), fill=(254, 218, 38), outline=K, width=5)
        d.ellipse((110, 115, 195, 185), fill=(255, 248, 215), outline=(245, 202, 28), width=6)
        d.ellipse((65, 45, 120, 72), fill=(54, 180, 76), outline=K, width=3)
    elif kind == "pitcher":
        d.rounded_rectangle((75, 50, 165, 185), 18, fill=(254, 232, 88), outline=K, width=5)
        d.rounded_rectangle((165, 80, 192, 145), 12, outline=K, width=5)
        d.line((135, 30, 110, 145), fill=(235, 68, 78), width=7)
    elif kind == "pancake":
        for ly in (155, 138, 121, 104):
            d.ellipse((52, ly - 14, 188, ly + 14), fill=(236, 168, 58), outline=K, width=3)
        d.ellipse((95, 78, 135, 102), fill=(225, 45, 62), outline=K, width=3)
    elif kind == "pan":
        d.rounded_rectangle((45, 105, 165, 145), 12, fill=(55, 62, 75), outline=K, width=5)
        d.line((165, 120, 208, 105), fill=K, width=10)
        d.ellipse((65, 92, 145, 112), fill=(242, 178, 62), outline=K, width=3)
    elif kind == "water":
        d.polygon([(120, 38), (75, 135), (165, 135)], fill=(50, 150, 230))
        d.ellipse((72, 98, 168, 190), fill=(50, 150, 230))
    elif kind == "fire":
        d.polygon([(120, 35), (65, 145), (88, 190), (152, 190), (176, 140)], fill=(240, 100, 30))
        d.polygon([(122, 100), (92, 160), (120, 188), (150, 158)], fill=(255, 205, 60))
    elif kind == "food":
        d.rounded_rectangle((70, 52, 170, 188), 16, fill=(170, 180, 190), outline=K, width=5)
        d.rectangle((70, 95, 170, 145), fill=(220, 80, 60))
    elif kind == "home":
        d.polygon([(120, 42), (42, 115), (198, 115)], fill=(200, 70, 60), outline=K, width=5)
        d.rectangle((65, 115, 175, 188), fill=(240, 190, 110), outline=K, width=5)
    else:
        d.polygon([(120, 38), (38, 182), (202, 182)], fill=(255, 200, 40), outline=K, width=6)
        d.text((120, 136), "!", font=font(80), fill=K, anchor="mm")

def prop(kind):
    return get_sketch(f"prop_v2_{kind}", 240, 240, lambda d, w, h: draw_prop_card(d, w, h, kind))

def center(d, y, text, size, fill="white"):
    while d.textlength(text, font(size)) > W - 60 and size > 20: size -= 2
    d.text((W / 2, y), text, font=font(size), fill=fill, anchor="mm", stroke_width=6, stroke_fill="black")

def chunks(words):
    out = [[]]
    for w in words:
        if out[-1] and (len(out[-1]) == 3 or sum(len(x[0]) for x in out[-1]) + len(w[0]) > 18): out.append([])
        out[-1].append(w)
    return out

_silero = None
def _get_silero():
    global _silero
    if _silero is not None: return _silero
    try:
        import torch
        pt = Path("v4_ru.pt")
        if not pt.exists() or pt.stat().st_size < 10000000:
            urllib.request.urlretrieve("https://" + "models.silero.ai/models/tts/ru/v4_ru.pt", str(pt))
        m = torch.package.PackageImporter(str(pt)).load_pickle("tts_models", "model")
        m.to(torch.device("cpu")); _silero = m; return m
    except Exception: return None

async def speak(text, path):
    import edge_tts
    words = []
    try:
        with open(path, "wb") as f:
            async for c in edge_tts.Communicate(text, VOICE, rate="-3%", boundary="WordBoundary").stream():
                if c["type"] == "audio": f.write(c["data"])
                elif c["type"] == "WordBoundary":
                    words.append((c["text"], c["offset"] / 1e7, (c["offset"] + c["duration"]) / 1e7))
        if words and os.path.exists(path) and os.path.getsize(path) > 300:
            return words
    except Exception:
        pass
    sil = _get_silero()
    if sil is not None:
        wav_t = str(path) + ".wav"
        sil.save_wav(text=text, speaker="eugene", sample_rate=48000, audio_path=wav_t)
        subprocess.run(["ffmpeg", "-y", "-i", wav_t, str(path)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        from gtts import gTTS
        gTTS(text=text, lang="ru").save(str(path))
    raw = pcm(path)
    dur = len(raw) / SR
    ws = [w for w in text.split() if w.strip()]
    vowels = set("аеёиоуыэюяaeiouy")
    wts = [max(1, sum(1 for ch in w.lower() if ch in vowels)) for w in ws]
    tw = max(1, sum(wts)); ct = 0.0
    for w, wt in zip(ws, wts):
        wd = dur * (wt / tw); words.append((w, ct, ct + wd)); ct += wd
    return words

def pcm(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768

def music(n):
    t = np.arange(n) / SR; out = np.zeros(n, np.float32); step = 4 * SR
    chords = [(220, 261.6, 329.6), (174.6, 220, 261.6), (196, 246.9, 293.7), (164.8, 196, 246.9)]
    for i in range(0, n, step):
        seg = t[i:i + step] - t[i]; env = np.sin(np.pi * np.minimum(seg / 4, 1))
        out[i:i + len(seg)] = sum(np.sin(2 * np.pi * f * seg) for f in chords[(i // step) % 4]) * env * .016
    return out

def encode(data, scenes, wav, out, on_step=None, ctrl=None):
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast", "-threads", "1", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", "-shortest", str(out)], stdin=subprocess.PIPE)
    total = sum(s[3] for s in scenes); done = 0; tot_s = len(scenes)
    rnd = random.Random(1); dots = [(rnd.random() * W, rnd.random() * H, rnd.uniform(20, 70)) for _ in range(55)]
    for i, (s, words, _, n) in enumerate(scenes):
        if ctrl and ctrl.get("abort"): break
        if on_step: on_step(i + 1, tot_s, "Арт", f"Сцена {i + 1}/{tot_s}: {s.get('label', '')} — {s.get('text', '')[:38]}...")
        place = s.get("place") if s.get("place") in ("city", "room", "kitchen", "forest", "desert") else "kitchen"
        mood = s.get("mood") if s.get("mood") in ("calm", "scared", "happy") else "calm"
        bg = background(place, i); groups = chunks(words)
        for k in range(n):
            while ctrl and ctrl.get("paused") and not ctrl.get("abort"):
                import time; time.sleep(0.3)
            if ctrl and ctrl.get("abort"): break
            t = k / FPS; im = bg.copy(); d = ImageDraw.Draw(im)
            for x, y, v in dots:
                px, py = (x + 12 * math.sin(t + y)) % W, (y + v * (done + k) / FPS) % H
                d.ellipse((px, py, px + 4, py + 4), fill=(255, 250, 235))
            talk = any(a <= t <= b for _, a, b in words)
            enter = (1 - min(t / .35, 1)) ** 3
            hx = int(65 - 380 * enter)
            hy = int(425 + 5 * math.sin(t * 3))
            draw_soft_shadow(im, (hx + 75, 902, hx + 305, 944), alpha=80)
            h = hero(mood, (1 + (k // 3) % 2 * 2) if talk else 0, k % 80 < 4, point=talk)
            im.paste(h, (hx, hy), h)
            py = int(605 + 10 * math.sin(t * 2.5) + 480 * enter)
            draw_soft_shadow(im, (465, 905, 665, 942), alpha=70)
            p = prop(s.get("prop", "warning")); im.paste(p, (445, py), p)
            center(d, 115, data["title"].upper(), 50, (255, 214, 60))
            label = s.get("label", "").upper()
            if label:
                half = d.textlength(label, font(32)) / 2 + 28
                d.rounded_rectangle((W / 2 - half, 172, W / 2 + half, 232), 18, fill=(225, 45, 60), outline="white", width=4)
                center(d, 202, label, 32)
            # Фиксированная тёмная рамка для субтитров строго на y=1005..1125
            d.rounded_rectangle((34, 1005, W - 34, 1125), 22, fill=(14, 18, 30), outline=(65, 75, 98), width=3)
            g = next((g for g in groups if g and t <= g[-1][2] + .15), groups[-1])
            if g:
                size = 48
                while d.textlength(" ".join(w[0] for w in g), font(size)) > W - 90 and size > 24: size -= 2
                x = (W - d.textlength(" ".join(w[0] for w in g), font(size))) / 2
                for w, a, b in g:
                    d.text((x, 1065), w, font=font(size), anchor="lm", stroke_width=5, stroke_fill="black", fill=(255, 175, 35) if a <= t <= b + .08 else "white")
                    x += d.textlength(w + " ", font(size))
            d.rectangle((0, 0, W * (done + k + 1) / total, 10), fill=(255, 214, 60))
            ff.stdin.write(im.convert("RGB").tobytes())
        done += n
    ff.stdin.close()
    if ff.wait() and not (ctrl and ctrl.get("abort")): raise RuntimeError("ffmpeg error")
