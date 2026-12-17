import asyncio, json, math, os, random, re, subprocess, tempfile, wave, urllib.request, time
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, SR = 720, 1280, 44100
FPS = 18
VOICE = "ru-RU-DmitryNeural"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

@lru_cache(None)
def font(s):
    try: return ImageFont.truetype(FONT, s)
    except Exception: return ImageFont.load_default()

def draw_soft_shadow(base_im, box, alpha=85):
    sh = Image.new("RGBA", base_im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    x1, y1, x2, y2 = box
    sd.ellipse((x1, y1, x2, y2), fill=(12, 15, 24, alpha))
    base_im.alpha_composite(sh)

def background(place, seed):
    r = random.Random(seed)
    pal = {
        "city": ((16, 22, 52), (56, 70, 120)),
        "shelter": ((38, 42, 54), (68, 74, 90)),
        "kitchen": ((246, 238, 220), (232, 218, 192)),
        "forest": ((24, 58, 82), (120, 160, 130)),
    }
    top, bot = pal.get(place, pal["city"])
    t = np.linspace(0, 1, H)[:, None, None]
    im = Image.fromarray((np.array(top) * (1 - t) + np.array(bot) * t).repeat(W, 1).astype("uint8")).convert("RGBA")
    d = ImageDraw.Draw(im)

    if place == "kitchen":
        for wy in range(60, 920, 65): d.line((0, wy, W, wy), fill=(225, 212, 188), width=2)
        d.rounded_rectangle((55, 260, 275, 500), 18, fill=(142, 205, 248), outline=(255, 255, 255), width=10)
        d.line((165, 260, 165, 500), fill=(255, 255, 255), width=7)
        d.line((55, 380, 275, 380), fill=(255, 255, 255), width=7)
        d.rectangle((0, 920, W, H), fill=(198, 132, 66))
        d.rectangle((0, 920, W, 936), fill=(228, 162, 92))
    elif place == "shelter":
        # Капитальные бетонные стены (правило двух стен, без окон)
        for by in range(240, 920, 85):
            d.line((0, by, W, by), fill=(52, 56, 68), width=4)
            for bx in range(0, W, 170): d.line((bx, by, bx, by + 85), fill=(52, 56, 68), width=4)
        d.rounded_rectangle((460, 420, 690, 920), 12, fill=(85, 62, 48), outline=(35, 38, 46), width=8)
        d.ellipse((645, 670, 668, 693), fill=(220, 195, 95))
        d.rectangle((0, 920, W, H), fill=(58, 62, 74))
    elif place == "forest":
        for x in range(-30, W + 60, 82):
            y = r.randint(470, 640); d.rectangle((x - 8, 800, x + 8, 920), fill=(62, 44, 36))
            for k in range(3):
                d.polygon([(x, y + k * 80), (x - 70 - k * 14, y + 150 + k * 85), (x + 70 + k * 14, y + 150 + k * 85)], fill=(22, 72 + k * 9, 62))
        d.rectangle((0, 920, W, H), fill=(36, 68, 48))
    else:
        for x in range(-20, W, 104):
            y = r.randint(380, 650); d.rectangle((x, y, x + 94, 940), fill=(17, 22, 46))
            for wx in range(x + 12, x + 80, 24):
                for wy in range(y + 16, 900, 34):
                    if r.random() < .35: d.rectangle((wx, wy, wx + 11, wy + 16), fill=(255, 205, 105))
        d.rectangle((0, 920, W, H), fill=(34, 38, 58))
    return im

@lru_cache(96)
def hero(mood, mouth, blink, pose="stand"):
    S = 2; im = Image.new("RGBA", (380 * S, 520 * S)); d = ImageDraw.Draw(im)
    K, skin, hair = (30, 22, 28), (248, 196, 154), (132, 76, 40)
    def box(f, xy, fill, **kw):
        kw.setdefault("outline", K); kw.setdefault("width", 6 * S)
        f([v * S for v in xy] if not isinstance(xy[0], tuple) else [(x * S, y * S) for x, y in xy], fill=fill, **kw)
    dy = 85 if pose == "duck" else 0
    for x in (128, 192): box(d.rectangle, (x, 400 + dy // 2, x + 40, 490), (48, 60, 96))
    for x in (112, 188): box(d.ellipse, (x, 470, x + 62, 505), (40, 40, 48))
    box(d.ellipse, (92, 255 + dy, 268, 450 + dy // 2), (48, 138, 102))
    if pose == "duck":
        # Руки закрывают голову при укрытии
        d.line((95 * S, (295 + dy) * S, 75 * S, (120 + dy) * S), fill=K, width=36 * S)
        d.line((95 * S, (295 + dy) * S, 75 * S, (120 + dy) * S), fill=(40, 120, 90), width=24 * S)
        d.line((265 * S, (295 + dy) * S, 285 * S, (120 + dy) * S), fill=K, width=36 * S)
        d.line((265 * S, (295 + dy) * S, 285 * S, (120 + dy) * S), fill=(40, 120, 90), width=24 * S)
    else:
        for x in (68, 252): box(d.ellipse, (x, 300, x + 40, 410), (40, 120, 90))
    box(d.ellipse, (62, 50 + dy, 298, 290 + dy), skin)
    d.polygon([(x * S, (y + dy) * S) for x, y in [(62, 155), (55, 70), (105, 88), (125, 20), (175, 60), (225, 15), (245, 75), (310, 65), (296, 160), (250, 108), (180, 120), (110, 105)]], fill=hair, outline=K, width=6 * S)
    for x in (132, 228):
        if blink: d.line(((x - 22) * S, (175 + dy) * S, (x + 22) * S, (175 + dy) * S), fill=K, width=6 * S)
        else:
            box(d.ellipse, (x - 27, 145 + dy, x + 27, 203 + dy), "white", width=4 * S)
            box(d.ellipse, (x - 9, 167 + dy, x + 9, 185 + dy), K)
    tilt = {"scared": 16, "happy": -5, "calm": 0}.get(mood, 0)
    for x, s in ((132, 1), (228, -1)):
        d.line(((x - 25) * S, (132 + dy + tilt * s / 2) * S, (x + 25) * S, (132 + dy - tilt * s / 2) * S), fill=K, width=7 * S)
    if mouth: box(d.ellipse, (158, 222 + dy, 202, 222 + dy + 14 * mouth), (110, 30, 40), width=4 * S)
    elif mood == "happy": d.arc((145 * S, (200 + dy) * S, 215 * S, (250 + dy) * S), 20, 160, fill=K, width=6 * S)
    else: d.line((160 * S, (240 + dy) * S, 200 * S, (240 + dy) * S), fill=K, width=6 * S)
    return im.resize((380, 520), Image.LANCZOS)

def draw_world_action(d, im, action, t, dur):
    # Рисуем объекты НАПРЯМУЮ в мире сцены (никаких белых кружков!)
    prog = min(1.0, t / max(0.1, dur))
    K = (25, 22, 30)
    if action == "uav_fly":
        # Летящий БПЛА (квадрокоптер/дрон с мигающими огнями и винтами) в небе над городом
        ux = int(580 - prog * 360)
        uy = int(310 + math.sin(t * 6) * 18)
        d.line((ux - 75, uy, ux + 75, uy), fill=(45, 52, 65), width=10)
        d.rounded_rectangle((ux - 38, uy - 14, ux + 38, uy + 18), 10, fill=(65, 75, 92), outline=K, width=4)
        for rx in (ux - 72, ux + 72):
            rw = int(28 + 18 * math.sin(t * 45))
            d.line((rx - rw, uy - 12, rx + rw, uy - 12), fill=(210, 225, 240), width=5)
        blink_c = (255, 45, 45) if int(t * 6) % 2 == 0 else (90, 20, 20)
        d.ellipse((ux - 8, uy + 4, ux + 8, uy + 20), fill=blink_c)
    elif action == "wall_cover":
        # Капитальный бетонный парапет/бордюр, за которым пригнулся герой
        d.rounded_rectangle((35, 740, 445, 935), 14, fill=(115, 122, 136), outline=K, width=6)
        d.line((55, 785, 425, 785), fill=(90, 96, 110), width=4)
    elif action == "phone_112":
        # Смартфон в руке с набором 112
        d.rounded_rectangle((465, 580, 615, 840), 24, fill=(32, 38, 50), outline=K, width=6)
        d.rounded_rectangle((480, 605, 600, 805), 14, fill=(225, 60, 60))
        d.text((540, 705), "112", font=font(46), fill="white", anchor="mm")
    elif action == "citrus_pitcher":
        # Стол с лимонами и кувшином лимонада прямо на поверхности стола y=920
        draw_soft_shadow(im, (425, 905, 665, 945), alpha=80)
        d.rounded_rectangle((455, 635, 635, 925), 28, fill=(254, 232, 88), outline=K, width=6)
        d.rounded_rectangle((635, 695, 675, 825), 16, outline=K, width=6)
        for lx, ly in [(495, 765), (575, 825), (515, 875)]:
            d.ellipse((lx - 24, ly - 18, lx + 24, ly + 18), fill=(255, 205, 30), outline="white", width=3)
        d.line((565, 595, 525, 835), fill=(235, 65, 75), width=10)
    elif action == "pancake_pan":
        # Сковорода на плите с золотистым блином прямо на столе y=920
        d.rectangle((415, 875, 675, 925), fill=(55, 62, 75), outline=K, width=5)
        d.rounded_rectangle((425, 835, 665, 875), 14, fill=(42, 46, 56), outline=K, width=5)
        by = -int(abs(math.sin(t * 4)) * 95)
        d.ellipse((445, 825 + by, 645, 855 + by), fill=(238, 172, 65), outline=K, width=4)

def center(d, y, text, size, fill="white"):
    while d.textlength(text, font(size)) > W - 60 and size > 20: size -= 2
    d.text((W / 2, y), text, font=font(size), fill=fill, anchor="mm", stroke_width=6, stroke_fill="black")

def chunks(words):
    out = [[]]
    for w in words:
        if out[-1] and (len(out[-1]) == 3 or sum(len(x[0]) for x in out[-1]) + len(w[0]) > 18): out.append([])
        out[-1].append(w)
    return out

def prepare_tts_text(text):
    # Расшифровываем сокращения и ставим интонации
    rep = {
        r"\bБПЛА\b": "беспилотник",
        r"\bМЧС\b": "эм-чэ-эс",
        r"\bДТП\b": "дэ-тэ-пэ",
        r"\b112\b": "сто двенадцать",
    }
    res = text
    for pat, val in rep.items():
        res = re.sub(pat, val, res, flags=re.I)
    return res

async def speak(text, path, mood="calm"):
    import edge_tts
    words = []
    rate = "+6%" if mood == "scared" else ("+2%" if mood == "happy" else "-3%")
    pitch = "+3Hz" if mood == "scared" else ("+2Hz" if mood == "happy" else "-1Hz")
    spoken = prepare_tts_text(text)
    try:
        with open(path, "wb") as f:
            async for c in edge_tts.Communicate(spoken, VOICE, rate=rate, pitch=pitch, boundary="WordBoundary").stream():
                if c["type"] == "audio": f.write(c["data"])
                elif c["type"] == "WordBoundary":
                    words.append((c["text"], c["offset"] / 1e7, (c["offset"] + c["duration"]) / 1e7))
        if words and os.path.exists(path) and os.path.getsize(path) > 300:
            return words
    except Exception:
        pass
    from gtts import gTTS
    gTTS(text=spoken, lang="ru").save(str(path))
    raw = pcm(path)
    dur = len(raw) / SR
    ws = [w for w in spoken.split() if w.strip()]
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
        out[i:i + len(seg)] = sum(np.sin(2 * np.pi * f * seg) for f in chords[(i // step) % 4]) * env * .014
    return out

def encode(data, scenes, wav, out, on_step=None, ctrl=None):
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast", "-threads", "1", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", "-shortest", str(out)], stdin=subprocess.PIPE)
    total = sum(s[3] for s in scenes); done = 0; tot_s = len(scenes)
    for i, (s, words, _, n) in enumerate(scenes):
        if ctrl and ctrl.get("abort"): break
        if on_step: on_step(i + 1, tot_s, "Арт", f"Сцена {i + 1}/{tot_s}: {s.get('label', '')}")
        place = s.get("place") if s.get("place") in ("city", "shelter", "kitchen", "forest") else "city"
        mood = s.get("mood") if s.get("mood") in ("calm", "scared", "happy") else "calm"
        pose = s.get("pose", "stand")
        action = s.get("action", "")
        bg = background(place, i); groups = chunks(words); dur_s = n / FPS
        for k in range(n):
            while ctrl and ctrl.get("paused") and not ctrl.get("abort"):
                time.sleep(0.05)
            if ctrl and ctrl.get("abort"): break
            t = k / FPS; im = bg.copy(); d = ImageDraw.Draw(im)
            talk = any(a <= t <= b for _, a, b in words)
            enter = (1 - min(t / .30, 1)) ** 3
            hx = int(65 - 380 * enter)
            hy = int(425 + (3 * math.sin(t * 4) if pose != "duck" else 0))
            draw_soft_shadow(im, (hx + 75, 902, hx + 305, 944), alpha=80)
            h = hero(mood, (1 + (k // 3) % 2 * 2) if talk else 0, k % 80 < 4, pose=pose)
            im.paste(h, (hx, hy), h)
            draw_world_action(d, im, action, t, dur_s)
            center(d, 115, data["title"].upper(), 48, (255, 214, 60))
            label = s.get("label", "").upper()
            if label:
                half = d.textlength(label, font(32)) / 2 + 28
                d.rounded_rectangle((W / 2 - half, 172, W / 2 + half, 232), 18, fill=(225, 45, 60), outline="white", width=4)
                center(d, 202, label, 32)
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
