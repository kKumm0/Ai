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

def background(place, view, seed):
    BW, BH = 864, 1536
    r = random.Random(seed)
    im = Image.new("RGBA", (BW, BH), (235, 228, 214, 255))
    d = ImageDraw.Draw(im)

    # ВИД СВЕРХУ (top_down): поверхность стола, схема улицы или чертёжный стол
    if view == "top_down":
        if place in ("table_top", "kitchen"):
            d.rectangle((0, 0, BW, BH), fill=(212, 146, 78))
            for tx in range(0, BW, 108):
                d.line((tx, 0, tx, BH), fill=(182, 118, 56), width=5)
            # Клетчатая салфетка в углу и тарелка сверху
            d.rectangle((45, 240, 290, 485), fill=(235, 85, 95))
            for gx in range(45, 290, 28): d.line((gx, 240, gx, 485), fill=(255, 225, 230), width=4)
            d.ellipse((550, 250, 810, 510), fill=(252, 252, 255), outline=(205, 212, 225), width=6)
        elif place == "workshop":
            d.rectangle((0, 0, BW, BH), fill=(28, 68, 118))
            for gx in range(0, BW, 48): d.line((gx, 0, gx, BH), fill=(48, 95, 152), width=2)
            for gy in range(0, BH, 48): d.line((0, gy, BW, gy), fill=(48, 95, 152), width=2)
        else:
            # Карта квартала сверху (дороги, крыши домов, укрытия)
            d.rectangle((0, 0, BW, BH), fill=(68, 82, 74))
            d.rectangle((340, 0, 524, BH), fill=(52, 56, 66))
            d.rectangle((0, 680, BW, 840), fill=(52, 56, 66))
            for y in range(40, BH, 90): d.rectangle((426, y, 438, y + 45), fill=(245, 245, 245))
            d.rounded_rectangle((65, 260, 300, 620), 14, fill=(135, 85, 72), outline=(40, 35, 38), width=6)
            d.rounded_rectangle((560, 890, 805, 1240), 14, fill=(115, 122, 138), outline=(40, 35, 38), width=6)
        return im

    # ОБЫЧНЫЙ ВИД СБОКУ / КРУПНЫЙ ПЛАН
    if place in ("kitchen", "table_top"):
        d.rectangle((0, 0, BW, 1080), fill=(247, 241, 226))
        for wy in range(70, 1080, 70): d.line((0, wy, BW, wy), fill=(230, 220, 200), width=2)
        d.rounded_rectangle((70, 240, 320, 520), 20, fill=(135, 200, 248), outline=(255, 255, 255), width=12)
        d.line((195, 240, 195, 520), fill=(255, 255, 255), width=8)
        d.line((70, 380, 320, 380), fill=(255, 255, 255), width=8)
        d.rectangle((420, 320, 810, 345), fill=(188, 128, 65))
        for i, col in enumerate([(232, 78, 72), (246, 192, 52), (72, 162, 236), (82, 192, 102)]):
            d.rounded_rectangle((440 + i * 90, 240, 502 + i * 90, 320), 14, fill=col, outline=(45, 45, 55), width=3)
        d.rectangle((0, 1080, BW, BH), fill=(202, 134, 66))
        d.rectangle((0, 1080, BW, 1102), fill=(235, 168, 95))
    elif place == "workshop":
        d.rectangle((0, 0, BW, 1080), fill=(42, 52, 72))
        for gx in range(60, BW - 60, 60): d.line((gx, 220, gx, 850), fill=(58, 72, 98), width=2)
        for gy in range(220, 850, 60): d.line((60, gy, BW - 60, gy), fill=(58, 72, 98), width=2)
        d.rectangle((0, 1080, BW, BH), fill=(115, 92, 68))
    elif place == "room_to_corridor":
        d.rectangle((0, 0, 440, 1080), fill=(228, 222, 206))
        d.rounded_rectangle((55, 260, 290, 560), 16, fill=(115, 175, 235), outline=(255, 255, 255), width=10)
        d.line((172, 260, 172, 560), fill=(255, 255, 255), width=8)
        d.rectangle((425, 180, 475, 1080), fill=(72, 78, 92))
        d.rectangle((475, 0, BW, 1080), fill=(195, 202, 214))
        d.rounded_rectangle((545, 360, 775, 1080), 12, fill=(135, 98, 65), outline=(65, 50, 38), width=8)
        d.rectangle((0, 1080, BW, BH), fill=(145, 110, 75))
    elif place == "shelter":
        d.rectangle((0, 0, BW, 1080), fill=(52, 58, 72))
        for by in range(220, 1080, 90): d.line((0, by, BW, by), fill=(38, 42, 54), width=5)
        d.rectangle((0, 1080, BW, BH), fill=(68, 74, 88))
    elif place == "forest":
        d.rectangle((0, 0, BW, 1080), fill=(48, 98, 128))
        for x in range(-30, BW + 60, 95):
            y = r.randint(480, 700); d.rectangle((x - 10, 920, x + 10, 1080), fill=(62, 44, 36))
            for k in range(3): d.polygon([(x, y + k * 90), (x - 85 - k * 16, y + 180 + k * 95), (x + 85 + k * 16, y + 180 + k * 95)], fill=(24, 78 + k * 10, 66))
        d.rectangle((0, 1080, BW, BH), fill=(38, 74, 52))
    else:
        d.rectangle((0, 0, BW, 1080), fill=(20, 28, 62))
        d.ellipse((640, 180, 750, 290), fill=(252, 242, 195))
        for x in range(-20, BW, 115):
            y = r.randint(400, 720); d.rectangle((x, y, x + 104, 1080), fill=(16, 22, 46))
            for wx in range(x + 14, x + 90, 26):
                for wy in range(y + 18, 1040, 38):
                    if r.random() < .38: d.rectangle((wx, wy, wx + 12, wy + 18), fill=(255, 205, 105))
        d.rectangle((0, 1080, BW, BH), fill=(38, 44, 66))
    return im

@lru_cache(128)
def hero(hero_type, mood, mouth, blink, pose="stand", step=0):
    S = 2; im = Image.new("RGBA", (380 * S, 520 * S)); d = ImageDraw.Draw(im)
    K, skin = (30, 22, 28), (248, 196, 154)
    # 3 разных персонажа: парень ('guy'), девушка ('girl'), спасатель ('rescuer')
    styles = {
        "guy":     {"shirt": (48, 138, 102), "pants": (48, 60, 96),  "hair": (132, 76, 40)},
        "girl":    {"shirt": (215, 75, 95),  "pants": (55, 55, 75),  "hair": (65, 42, 32)},
        "rescuer": {"shirt": (235, 115, 35), "pants": (32, 52, 88),  "hair": (90, 60, 40)},
    }
    st = styles.get(hero_type, styles["guy"])
    def box(f, xy, fill, **kw):
        kw.setdefault("outline", K); kw.setdefault("width", 6 * S)
        f([v * S for v in xy] if not isinstance(xy[0], tuple) else [(x * S, y * S) for x, y in xy], fill=fill, **kw)
    dy = 95 if pose == "duck" else 0
    leg_off = int(math.sin(step * 1.4) * 28) if pose == "run" else 0
    box(d.rectangle, (128 - leg_off, 400 + dy // 2, 168 - leg_off, 490), st["pants"])
    box(d.rectangle, (192 + leg_off, 400 + dy // 2, 232 + leg_off, 490), st["pants"])
    box(d.ellipse, (112 - leg_off, 470, 174 - leg_off, 505), (40, 40, 48))
    box(d.ellipse, (188 + leg_off, 470, 250 + leg_off, 505), (40, 40, 48))
    box(d.ellipse, (92, 255 + dy, 268, 450 + dy // 2), st["shirt"])
    if hero_type == "rescuer":
        d.rectangle((96 * S, (335 + dy) * S, 264 * S, (365 + dy) * S), fill=(250, 235, 75))
    if pose == "duck":
        d.line((95 * S, (295 + dy) * S, 75 * S, (120 + dy) * S), fill=K, width=36 * S)
        d.line((95 * S, (295 + dy) * S, 75 * S, (120 + dy) * S), fill=st["shirt"], width=24 * S)
        d.line((265 * S, (295 + dy) * S, 285 * S, (120 + dy) * S), fill=K, width=36 * S)
        d.line((265 * S, (295 + dy) * S, 285 * S, (120 + dy) * S), fill=st["shirt"], width=24 * S)
    else:
        for x in (68, 252): box(d.ellipse, (x, 300, x + 40, 410), st["shirt"])
    box(d.ellipse, (62, 50 + dy, 298, 290 + dy), skin)
    if hero_type == "girl":
        box(d.rounded_rectangle, (48, 70 + dy, 312, 280 + dy), st["hair"])
        box(d.ellipse, (62, 50 + dy, 298, 290 + dy), skin)
    d.polygon([(x * S, (y + dy) * S) for x, y in [(62, 155), (55, 70), (105, 88), (125, 20), (175, 60), (225, 15), (245, 75), (310, 65), (296, 160), (250, 108), (180, 120), (110, 105)]], fill=st["hair"], outline=K, width=6 * S)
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

def draw_world_action(d, im, action, view, t, dur):
    prog = min(1.0, t / max(0.1, dur))
    K = (25, 22, 30)
    if action == "burger_build":
        # Пошаговая сборка сочного бургера с тенью, булочкой с кунжутом, котлетой, сыром, салатом и томатом
        draw_soft_shadow(im, (210, 1045, 654, 1105), alpha=95)
        cx = 432
        # Нижняя булочка
        d.rounded_rectangle((cx - 170, 985, cx + 170, 1045), 24, fill=(232, 165, 68), outline=K, width=5)
        # Лист салата
        if prog > 0.15:
            d.rounded_rectangle((cx - 185, 955, cx + 185, 988), 16, fill=(65, 185, 78), outline=K, width=4)
        # Сочная котлета и плавленый сыр чеддер
        if prog > 0.35:
            d.rounded_rectangle((cx - 175, 895, cx + 175, 958), 24, fill=(118, 62, 42), outline=K, width=5)
            d.polygon([(cx - 165, 895), (cx + 165, 895), (cx + 145, 932), (cx, 912), (cx - 140, 935)], fill=(254, 198, 42), outline=K, width=4)
        # Томаты
        if prog > 0.55:
            d.rounded_rectangle((cx - 155, 868, cx + 155, 896), 12, fill=(235, 58, 52), outline=K, width=4)
        # Верхняя пышная булочка с кунжутом
        if prog > 0.72:
            top_y = int(765 - (1.0 - min(1.0, (prog - 0.72) / 0.25)) * 180)
            d.pieslice((cx - 170, top_y, cx + 170, top_y + 195), 180, 360, fill=(238, 172, 72), outline=K, width=5)
            for sx, sy in [(cx - 75, top_y + 42), (cx - 15, top_y + 28), (cx + 55, top_y + 40), (cx - 40, top_y + 65), (cx + 25, top_y + 62)]:
                d.ellipse((sx - 8, sy - 4, sx + 8, sy + 4), fill=(255, 248, 220))
    elif action == "chop_board":
        by = 650 if view == "top_down" else 930
        d.rounded_rectangle((180, by, 690, by + 240 if view == "top_down" else by + 160), 24, fill=(232, 182, 120), outline=K, width=5)
        for sx in (265, 355, 445, 535):
            d.ellipse((sx - 36, by + 65, sx + 36, by + 135), fill=(235, 65, 58), outline=(255, 210, 200), width=5)
        kx = int(340 + math.sin(t * 7.0) * 95)
        ky = int(by + 15 + abs(math.cos(t * 7.0)) * 45)
        d.polygon([(kx, ky), (kx + 150, ky), (kx + 150, ky + 48), (kx + 22, ky + 48)], fill=(215, 225, 238), outline=K, width=4)
        d.rounded_rectangle((kx + 150, ky + 6, kx + 240, ky + 34), 10, fill=(48, 54, 66), outline=K, width=4)
    elif action == "take_products":
        by = 680 if view == "top_down" else 980
        for vx, vy, vc in [(260, by + 50, (238, 172, 72)), (430, by + 40, (118, 62, 42)), (600, by + 50, (65, 185, 78))]:
            d.ellipse((vx - 68, vy - 58, vx + 68, vy + 58), fill=vc, outline=K, width=5)
    elif action == "blender_mix":
        d.rounded_rectangle((330, 930, 534, 1085), 22, fill=(58, 65, 78), outline=K, width=6)
        d.polygon([(345, 650), (519, 650), (495, 930), (369, 930)], fill=(225, 245, 255, 210), outline=K, width=6)
        d.polygon([(355, 730), (509, 730), (492, 924), (372, 924)], fill=(254, 225, 85))
        bw = int(38 + 22 * math.sin(t * 40))
        d.line((432 - bw, 895, 432 + bw, 895), fill=K, width=8)
    elif action == "pan_cook":
        d.rectangle((260, 1015, 610, 1085), fill=(58, 65, 78), outline=K, width=5)
        d.rounded_rectangle((275, 965, 595, 1015), 14, fill=(42, 46, 56), outline=K, width=5)
        d.rounded_rectangle((595, 975, 765, 1002), 12, fill=(42, 46, 56), outline=K, width=5)
        d.ellipse((300, 950, 570, 985), fill=(118, 62, 42), outline=K, width=4)
        for si in range(6):
            sy = 930 - int((t * 75 + si * 28) % 180)
            sx = 330 + si * 42 + int(math.sin(t * 4 + si) * 14)
            d.ellipse((sx - 10, sy - 10, sx + 10, sy + 10), fill=(255, 255, 255, 185))
    elif action == "device_blueprint":
        # Детальный механизм с вращающимися шестернями и узлами
        d.rounded_rectangle((210, 560, 654, 960), 28, fill=(220, 232, 248), outline=(255, 255, 255), width=6)
        for gx, gy, gr, spd in [(360, 720, 68, 3.0), (495, 810, 52, -3.8)]:
            d.ellipse((gx - gr, gy - gr, gx + gr, gy + gr), fill=(95, 165, 238), outline="white", width=4)
            for a_i in range(8):
                ang = t * spd + a_i * (math.pi / 4)
                px, py = int(gx + math.cos(ang) * (gr + 10)), int(gy + math.sin(ang) * (gr + 10))
                d.ellipse((px - 8, py - 8, px + 8, py + 8), fill="white")
    elif action == "threat_sky":
        ux = int(720 - prog * 460); uy = int(340 + math.sin(t * 6) * 20)
        d.line((ux - 85, uy, ux + 85, uy), fill=(45, 52, 65), width=12)
        d.rounded_rectangle((ux - 42, uy - 16, ux + 42, uy + 20), 12, fill=(65, 75, 92), outline=K, width=4)
        d.ellipse((ux - 9, uy + 4, ux + 9, uy + 22), fill=(255, 45, 45) if int(t * 6) % 2 == 0 else (90, 20, 20))
    elif action == "wall_cover":
        d.rounded_rectangle((55, 860, 485, 1090), 16, fill=(115, 122, 136), outline=K, width=6)
    elif action == "phone_112":
        d.rounded_rectangle((540, 680, 710, 980), 26, fill=(32, 38, 50), outline=K, width=6)
        d.rounded_rectangle((558, 708, 692, 940), 16, fill=(225, 60, 60))
        d.text((625, 825), "112", font=font(52), fill="white", anchor="mm")

def center(d, y, text, size, fill="white"):
    while d.textlength(text, font(size)) > W - 60 and size > 20: size -= 2
    d.text((W / 2, y), text, font=font(size), fill=fill, anchor="mm", stroke_width=6, stroke_fill="black")

def chunks(words):
    out = [[]]
    for w in words:
        if out[-1] and (len(out[-1]) == 3 or sum(len(x[0]) for x in out[-1]) + len(w[0]) > 18): out.append([])
        out[-1].append(w)
    return out

def fix_russian_stress(text):
    rep = {
        r"\bБПЛА\b": "беспилотник", r"\bМЧС\b": "эм-чэ-эс", r"\bДТП\b": "дэ-тэ-пэ", r"\b112\b": "сто двенадцать",
        r"\bэтажи\b": "этаж+и", r"\bверхние\b": "в+ерхние", r"\bкоридор\b": "корид+ор", r"\bванную\b": "в+анную",
        r"\bкапитальных\b": "капит+альных", r"\bукрытие\b": "укр+ытие", r"\bблендера\b": "бл+ендера",
        r"\bнарезаем\b": "нарез+аем", r"\bингредиенты\b": "ингреди+енты", r"\bмолоко\b": "молок+о",
        r"\bсковороду\b": "ск+овороду", r"\bбриошь\b": "бри+ошь", r"\bчеддер\b": "ч+еддер", r"\bкунжутом\b": "кунж+утом"
    }
    res = text
    for pat, val in rep.items(): res = re.sub(pat, val, res, flags=re.I)
    return res

async def speak(text, path, mood="calm"):
    import edge_tts
    words = []
    rate = "+5%" if mood == "scared" else ("+1%" if mood == "happy" else "-3%")
    clean_edge = fix_russian_stress(text).replace("+", "")
    try:
        with open(path, "wb") as f:
            async for c in edge_tts.Communicate(clean_edge, VOICE, rate=rate, boundary="WordBoundary").stream():
                if c["type"] == "audio": f.write(c["data"])
                elif c["type"] == "WordBoundary":
                    words.append((c["text"], c["offset"] / 1e7, (c["offset"] + c["duration"]) / 1e7))
        if words and os.path.exists(path) and os.path.getsize(path) > 300: return words
    except Exception: pass
    from gtts import gTTS
    gTTS(text=clean_edge, lang="ru").save(str(path))
    raw = pcm(path); dur = len(raw) / SR
    ws = [w for w in clean_edge.split() if w.strip()]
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
        place = s.get("place", "city")
        view = s.get("view", "side")
        mood = s.get("mood", "calm")
        pose = s.get("pose", "stand")
        h_type = s.get("hero_type", "guy" if s.get("show_hero", True) else "none")
        cam = s.get("cam", "zoom_in")
        action = s.get("action", "")
        bg_big = background(place, view, i); groups = chunks(words); dur_s = n / FPS
        for k in range(n):
            while ctrl and ctrl.get("paused") and not ctrl.get("abort"): time.sleep(0.05)
            if ctrl and ctrl.get("abort"): break
            t = k / FPS; prog = min(1.0, t / max(0.1, dur_s))
            ease = 0.5 - 0.5 * math.cos(prog * math.pi)
            im_big = bg_big.copy(); d_big = ImageDraw.Draw(im_big)
            if h_type and h_type != "none" and view != "top_down":
                talk = any(a <= t <= b for _, a, b in words)
                hx = int(60 + prog * 420) if pose == "run" else int(85 - 380 * ((1 - min(t / .30, 1)) ** 3))
                hy = int(575 + (4 * math.sin(t * 10) if pose == "run" else 0))
                draw_soft_shadow(im_big, (hx + 75, 1062, hx + 305, 1104), alpha=80)
                h = hero(h_type, mood, (1 + (k // 3) % 2 * 2) if talk else 0, k % 80 < 4, pose=pose, step=k)
                im_big.paste(h, (hx, hy), h)
            draw_world_action(d_big, im_big, action, view, t, dur_s)

            if view == "closeup": zoom, px = 1.16 + 0.08 * ease, 0.5
            elif cam == "zoom_in": zoom, px = 1.0 + 0.15 * ease, 0.5
            elif cam == "zoom_out": zoom, px = 1.15 - 0.15 * ease, 0.5
            else: zoom, px = 1.12, 0.15 + 0.70 * ease
            cw, ch = int(W / zoom), int(H / zoom)
            x0 = int((864 - cw) * px); y0 = (1536 - ch) // 2
            im = im_big.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)
            d = ImageDraw.Draw(im)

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
