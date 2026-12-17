import os, re, json, time, math, html, random, asyncio, subprocess, tempfile, wave, threading, urllib.request, requests, telebot
from functools import lru_cache
from pathlib import Path
import numpy as np
import streamlit as st
from PIL import Image, ImageDraw, ImageFont

import os, re, json, requests

KB_FILE = "knowledge_base.json"

def _load_kb():
    if os.path.exists(KB_FILE):
        try: return json.load(open(KB_FILE, encoding="utf-8"))
        except Exception: pass
    return {}

def _save_kb(key, data):
    try:
        db = _load_kb()
        db[key] = data
        json.dump(db, open(KB_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception: pass

def _ask_free_ai(sys_p, user_p):
    import urllib.parse
    # Канал 1: POST text.pollinations.ai/openai
    try:
        r = requests.post(
            "https://pollinations.ai",
            json={"model": "openai", "temperature": 0.5, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_p}]},
            timeout=28
        )
        if r.status_code == 200 and "{" in r.text:
            raw = r.json()["choices"][0]["message"]["content"]
            return json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
    except Exception:
        pass
    # Канал 2: GET text.pollinations.ai/<prompt> (работает даже когда POST-шлюз перегружен)
    try:
        full_q = urllib.parse.quote(f"{sys_p}\n\nЗАПРОС: {user_p}")
        r = requests.get(f"https://pollinations.ai{full_q}?model=openai&json=true", timeout=28)
        if r.status_code == 200 and "{" in r.text:
            raw = r.text
            return json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
    except Exception:
        pass
    return None

def build_universal_scenario(topic_text, prev_data=None, is_edit=False, status_cb=None):
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip() or "Разбор темы"
    key = clean.lower()[:55]

    if is_edit and prev_data:
        extra = re.sub(r"^(?:измени|исправь|поменяй|переделай|добавь|убери)[:\s,-]*", "", topic_text, flags=re.I).strip()
        if extra: prev_data["scenes"][-1]["text"] += f" Важно: {extra}."
        _save_kb(key, prev_data)
        return prev_data

    db = _load_kb()
    if key in db and len(db[key].get("scenes", [])) >= 4:
        return db[key]

    if status_cb:
        status_cb("🧠 Думаю над темой: подбираю реальные факты, локации и действия...")

    t = topic_text.lower()
    has_person = any(w in t for w in ("человек", "повар", "герой", "парень", "девушка", "мужчина", "женщина", "люди"))
    is_explain = any(w in t for w in ("устроен", "устроена", "устроено", "объясни", "расскажи", "почему", "зачем", "откуда", "работает", "механизм", "принцип", "что такое"))
    is_food_or_thing = is_explain or any(w in t for w in ("рецепт", "готовить", "приготовить", "сварить", "пожарить", "испечь", "нарезать", "блендер", "еда"))

    is_survival = any(w in t for w in ("выжить", "спастись", "что делать", "напал", "атак", "пожар", "опасн", "чс", "бпла", "медвед", "волк", "зме", "тонет", "лёд", "лед", "землетряс"))
    sys_prompt = (
        "Ты талантливый рассказчик и режиссёр обучающих 2D-анимаций. Говори ПРОСТЫМ, ЖИВЫМ, ПОНЯТНЫМ ЧЕЛОВЕЧЕСКИМ ЯЗЫКОМ!\n"
        "ЗАПРЕЩЕНО использовать канцелярит и фразы вроде 'Смотрим на практике', 'Разбираем на наглядном действии', 'В рамках данного процесса'.\n"
        "ЖЕЛЕЗНЫЕ ПРАВИЛА:\n"
        "1. ЕСЛИ ТЕМА ПРО ВЫЖИВАНИЕ ИЛИ ОПАСНОСТЬ ('что делать если...', 'как выжить...'): ОБЯЗАТЕЛЬНО начни первую сцену со слов 'Представь, что...' (погрузи зрителя прямо в ситуацию), а дальше дай реальные, проверенные правила спасения и запреты.\n"
        "2. ЕСЛИ ПРОСЯТ РАССКАЗАТЬ ИЛИ ОБЪЯСНИТЬ ('расскажи про...', 'объясни...', 'как устроен...'): говори простым понятным языком, как умный друг, ставь 'mood': 'smart' (умный вид в очках), а на фоне ('place' и 'action') показывай именно то, про что идёт рассказ.\n"
        "3. ЛОКАЦИИ ('place'): 'savanna' (Африка/пустыня), 'forest' (лес/природа/звери), 'kitchen' (кухня), 'table_top' (стол/схема), 'city' (город), 'room_to_corridor' (квартира/коридор), 'shelter' (укрытие), 'workshop' (техника/наука).\n"
        "4. РАКУРС ('view'): 'top_down' (вид сверху) | 'side' (сбоку) | 'closeup' (крупно).\n"
        "5. ПЕРСОНАЖИ ('hero_type'): для еды и механизмов 'none' (если не просили человека). Для людей чередуй 'guy', 'girl', 'rescuer'.\n"
        "6. ПОЗА ('pose'): 'stand' | 'run' | 'duck'. ЭМОЦИЯ ('mood'): 'smart' (умный рассказчик) | 'scared' | 'calm' | 'happy'.\n"
        "7. ОБЪЕКТ В СЦЕНЕ ('action'): 'wild_beast' | 'threat_sky' | 'wall_cover' | 'phone_112' | 'take_products' | 'chop_board' | 'blender_mix' | 'pan_cook' | 'burger_build' | 'device_blueprint' | ''.\n"
        "Верни СТРОГО валидный JSON без markdown:\n"
        "{\"title\":\"ДО 3 СЛОВ\",\"scenes\":[{\"label\":\"ШАГ 1\",\"place\":\"forest\",\"view\":\"side\",\"cam\":\"zoom_in\",\"hero_type\":\"guy\",\"pose\":\"stand\",\"action\":\"wild_beast\",\"mood\":\"scared\",\"text\":\"...\"}]}"
    )

    data = _ask_free_ai(sys_prompt, f"Создай 5-7 сцен с реальными фактами и действиями по теме: {topic_text}")
    if data and isinstance(data.get("scenes"), list) and len(data["scenes"]) >= 3:
        if is_food_or_thing and not has_person:
            for sc in data["scenes"]: sc["hero_type"] = "none"
        _save_kb(key, data)
        return data

    # Автономный живой рассказчик (если сеть временно недоступна)
    pl = "savanna" if any(w in t for w in ("африк", "пустын", "саванн", "жар", "солнц")) else ("forest" if any(w in t for w in ("лес", "медвед", "волк", "зме", "тайг", "природ", "гор")) else ("kitchen" if is_cook else ("workshop" if is_explain else "city")))
    act = "wild_beast" if any(w in t for w in ("медвед", "волк", "звер", "зме", "хищн", "акул")) else ("take_products" if is_cook else ("device_blueprint" if is_explain else ""))
    ht = "none" if (is_cook and not has_person) else "guy"

    if is_survival:
        # Очищаем начало от "что делать если" / "как выжить", чтобы фраза "Представь, что..." звучала естественно
        sit = re.sub(r"^(?:что\s+делать[,\s]+если|как\s+(?:мне\s+|нам\s+)?(?:выжить|спастись)(?:\s+если|\s+при)?)\s*", "", clean, flags=re.I).strip() or clean
        res = {"title": clean.upper()[:24], "scenes": [
            {"label": "СИТУАЦИЯ", "place": pl, "view": "side", "cam": "zoom_in", "hero_type": ht, "pose": "stand", "action": act, "mood": "scared",
             "text": f"Представь, что {sit}! Сердце бьётся быстрее, но твоя главная задача сейчас — не поддаться панике."},
            {"label": "ЧЕГО ДЕЛАТЬ НЕЛЬЗЯ", "place": pl, "view": "top_down", "cam": "pan_right", "hero_type": "none", "pose": "stand", "action": "", "mood": "calm",
             "text": "Ни в коем случае не беги сломя голову и не поворачивайся к опасности спиной — резкие движения только провоцируют угрозу."},
            {"label": "ПРАВИЛЬНЫЙ ШАГ", "place": pl, "view": "side", "cam": "follow_hero", "hero_type": "girl" if ht != "none" else "none", "pose": "run" if ht != "none" else "stand", "action": "wall_cover" if ht != "none" else act, "mood": "smart",
             "text": "Медленно и спокойно отступай в безопасное укрытие, контролируя всё вокруг и используя рельеф местности."},
            {"label": "ВЫЗОВ ПОМОЩИ 112", "place": pl, "view": "closeup", "cam": "zoom_out", "hero_type": "rescuer" if ht != "none" else "none", "pose": "stand", "action": "phone_112" if ht != "none" else "", "mood": "happy",
             "text": "Как только окажешься в безопасности, набери сто двенадцать и сообщи спасателям, где ты находишься!"}
        ]}
    else:
        res = {"title": clean.upper()[:24], "scenes": [
            {"label": "ПРОСТЫМИ СЛОВАМИ", "place": pl, "view": "side", "cam": "zoom_in", "hero_type": ht, "pose": "stand", "action": act, "mood": "smart",
             "text": f"Давай просто и понятно разберёмся, что такое «{clean[:55]}» и как всё устроено на самом деле."},
            {"label": "КАК ЭТО УСТРОЕНО", "place": pl, "view": "top_down", "cam": "pan_right", "hero_type": "none", "pose": "stand", "action": act, "mood": "smart",
             "text": "Если заглянуть внутрь, видно, как главные детали связаны между собой и работают как единый слаженный механизм."},
            {"label": "ГЛАВНЫЙ СЕКРЕТ", "place": pl, "view": "closeup", "cam": "zoom_out", "hero_type": ht, "pose": "stand", "action": act, "mood": "happy",
             "text": f"Вот так просто и логично работает «{clean[:40]}» — теперь ты знаешь об этом самое главное!"}
        ]}
    _save_kb(key, res)
    return res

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
    elif place == "savanna":
        # Африканская саванна: палящее солнце, охристые холмы, акации и сухая трава
        d.rectangle((0, 0, BW, 1080), fill=(246, 178, 88))
        d.ellipse((610, 160, 770, 320), fill=(255, 245, 175))
        d.polygon([(0, 860), (240, 730), (540, 840), (864, 710), (864, 1080), (0, 1080)], fill=(218, 146, 68))
        # Зонтичная африканская акация
        d.rectangle((620, 660, 648, 920), fill=(92, 62, 38))
        d.ellipse((490, 590, 780, 685), fill=(72, 118, 54))
        d.rectangle((0, 1080, BW, BH), fill=(198, 128, 56))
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
    if mood == "smart":
        # Умный вид: стильные очки рассказчика
        for gx in (132, 228):
            d.rounded_rectangle(((gx - 34) * S, (140 + dy) * S, (gx + 34) * S, (206 + dy) * S), 10 * S, outline=K, width=5 * S)
        d.line((166 * S, (170 + dy) * S, 194 * S, (170 + dy) * S), fill=K, width=5 * S)
    tilt = {"scared": 16, "happy": -5, "calm": 0, "smart": -3}.get(mood, 0)
    for x, s in ((132, 1), (228, -1)):
        d.line(((x - 25) * S, (132 + dy + tilt * s / 2) * S, (x + 25) * S, (132 + dy - tilt * s / 2) * S), fill=K, width=7 * S)
    if mouth: box(d.ellipse, (158, 222 + dy, 202, 222 + dy + 14 * mouth), (110, 30, 40), width=4 * S)
    elif mood == "happy": d.arc((145 * S, (200 + dy) * S, 215 * S, (250 + dy) * S), 20, 160, fill=K, width=6 * S)
    else: d.line((160 * S, (240 + dy) * S, 200 * S, (240 + dy) * S), fill=K, width=6 * S)
    return im.resize((380, 520), Image.LANCZOS)


def draw_micro_details(d, place, action, t, dur, seed=42):
    rng = random.Random(seed)
    prog = min(1.0, t / max(0.1, dur))
    # 1. Микродетали среды: крошки на кухне, камни в городе, светлячки в лесу
    if place in ("kitchen", "table_top"):
        # Хлебные крошки, крупинки соли и капли масла на столе
        for _ in range(38):
            cx, cy = rng.randint(60, 800), rng.randint(920, 1220)
            sz = rng.randint(2, 5)
            col = rng.choice([(218, 155, 65), (245, 240, 225), (185, 115, 42)])
            d.ellipse((cx, cy, cx + sz, cy + sz), fill=col)
    elif place in ("city", "shelter", "room_to_corridor"):
        # Мелкие камни, щебень и трещины на асфальте/бетоне
        for _ in range(32):
            rx, ry = rng.randint(40, 820), rng.randint(1085, 1260)
            rw, rh = rng.randint(4, 11), rng.randint(3, 7)
            d.ellipse((rx, ry, rx + rw, ry + rh), fill=rng.choice([(82, 88, 102), (55, 60, 72), (110, 116, 130)]))
        d.line((180, 1140, 260, 1165, 310, 1155), fill=(30, 34, 44), width=2)
    elif place == "forest":
        # Светлячки в лесу с мягким мерцанием
        for i in range(22):
            fx = int((rng.randint(50, 810) + math.sin(t * 1.8 + i) * 35) % 840)
            fy = int((rng.randint(260, 1040) + math.cos(t * 1.5 + i * 2) * 28) % 1060)
            glow = 160 + int(95 * math.sin(t * 5.0 + i))
            d.ellipse((fx - 6, fy - 6, fx + 6, fy + 6), fill=(220, 255, 110))
            d.ellipse((fx - 2, fy - 2, fx + 2, fy + 2), fill=(255, 255, 220))

    # 2. Физика осыпающихся частиц (сыр, специи, крошки): падают сверху и остаются там, куда упали
    if action in ("burger_build", "chop_board", "pan_cook", "take_products"):
        for i in range(45):
            start_t = (i % 15) * 0.04
            tx = rng.randint(270, 595)
            ty_land = rng.randint(895, 965) if action == "burger_build" else rng.randint(965, 1055)
            if prog > start_t:
                fall_p = min(1.0, (prog - start_t) / 0.35)
                cur_y = int(680 + fall_p * (ty_land - 680))
                p_col = (254, 212, 58) if action == "burger_build" else (245, 235, 200)
                d.rounded_rectangle((tx - 6, cur_y - 2, tx + 6, cur_y + 3), 2, fill=p_col)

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
    elif action == "wild_beast":
        # Силуэт крупного бурого медведя с анимацией дыхания и движения
        bx = int(520 - prog * 60)
        by = int(760 + math.sin(t * 4) * 6)
        draw_soft_shadow(im, (bx - 110, 1055, bx + 150, 1100), alpha=95)
        d.rounded_rectangle((bx - 95, by + 65, bx + 135, by + 235), 55, fill=(92, 56, 36), outline=K, width=6)
        for lx in (bx - 65, bx - 15, bx + 55, bx + 100):
            d.rounded_rectangle((lx, by + 195, lx + 34, by + 310), 14, fill=(78, 46, 28), outline=K, width=5)
        d.ellipse((bx - 155, by + 35, bx - 45, by + 145), fill=(98, 60, 38), outline=K, width=6)
        d.ellipse((bx - 145, by + 20, bx - 115, by + 50), fill=(98, 60, 38), outline=K, width=5)
        d.ellipse((bx - 85, by + 20, bx - 55, by + 50), fill=(98, 60, 38), outline=K, width=5)
        d.ellipse((bx - 165, by + 85, bx - 125, by + 125), fill=(165, 118, 86))
        d.ellipse((bx - 168, by + 88, bx - 152, by + 104), fill=K)
        d.ellipse((bx - 125, by + 65, bx - 113, by + 77), fill=(255, 220, 80))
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
        mood = s.get("mood") if s.get("mood") in ("calm", "scared", "happy", "smart") else "smart"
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
            draw_micro_details(d_big, place, action, t, dur_s, seed=i)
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

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
APP_URL = "https://" + "videoaiconsol.streamlit.app"
GEN_LOCK = threading.Lock()
GLOBAL_SESSIONS = {}

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7!")

def is_meaningful_request(text):
    clean = re.sub(r"[^а-яёa-z0-9\s]", " ", text.lower()).strip()
    stop_w = {"как", "сделать", "сделай", "анимацию", "анимация", "видео", "мульт", "мультик", "про", "о", "об", "тема", "сюжет", "что", "если", "напиши", "создай", "готовить", "приготовить", "выжить", "при", "атаке", "атака", "устроен", "устроена", "устроено", "объясни", "расскажи", "почему", "зачем", "откуда", "работает", "такое"}
    words = [w for w in clean.split() if len(w) >= 2 and w not in stop_w]
    if not words: return False
    vowels = set("аеёиоуыэюяaeiouy")
    bad = ("авжо", "уорщ", "кака", "аолы", "олыв", "фыва", "ывап", "вапр", "апро", "прол", "ролдж", "йцук", "цуке", "укен", "кенг", "ячсм", "чсми", "asdf", "qwer", "zxcv")
    known_abbr = {"бпла", "мчс", "дтп", "чп", "чс", "пво"}
    for w in words:
        if w in known_abbr: continue
        if any(b in w for b in bad): return False
        v_cnt = sum(1 for c in w if c in vowels)
        c_cnt = len(w) - v_cnt
        if v_cnt == 0 or (len(w) >= 4 and c_cnt / max(1, v_cnt) > 3.5): return False
        if re.search(r"(.)\1{2,}", w) or re.search(r"[бвгджзйклмнпрстфхцчшщ]{4,}", w) or re.search(r"[аеёиоуыэюя]{4,}", w): return False
    return True

def build_own_data(topic_text, prev_data=None, is_edit=False):
    t = topic_text.lower()
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|как\s+готовить|как\s+приготовить|как\s+сделать|рецепт|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip() or "Советы"
    if is_edit and prev_data:
        extra = re.sub(r"^(?:измени|исправь|поменяй|переделай|добавь|убери)[:\s,-]*", "", topic_text, flags=re.I).strip()
        if extra: prev_data["scenes"][-1]["text"] += f" Важно: {extra}."
        return prev_data

    # 1. РЕАЛЬНЫЕ ПОШАГОВЫЕ ИНСТРУКЦИИ: КАК ВЫЖИТЬ ПРИ АТАКЕ БПЛА / ДРОНОВ
    if any(w in t for w in ("бпла", "дрон", "беспилотник", "воздушн", "тревог")):
        return {"title": "ВЫЖИТЬ ПРИ АТАКЕ БПЛА", "scenes": [
            {"label": "ОБНАРУЖЕНИЕ", "place": "city", "action": "uav_fly", "pose": "stand", "mood": "scared",
             "text": "Вы слышите характерное жужжание мотора в небе и видите силуэт БПЛА! Счёт идёт на секунды — действовать нужно мгновенно."},
            {"label": "ШАГ 1 · ПАДАЙ НА ЗЕМЛЮ", "place": "city", "action": "wall_cover", "pose": "duck", "mood": "scared",
             "text": "Если вы на улице: не бегите и не снимайте на телефон! Сразу падайте на землю за бетонный бордюр, в канаву или подземный переход и накройте голову руками."},
            {"label": "ШАГ 2 · ПРАВИЛО ДВУХ СТЕН", "place": "shelter", "action": "", "pose": "duck", "mood": "calm",
             "text": "Если вы дома: немедленно отойдите от окон! Перейдите в коридор или ванную — между вами и улицей должно быть минимум две глухие стены."},
            {"label": "ШАГ 3 · НИКАКОГО ЛИФТА", "place": "shelter", "action": "", "pose": "stand", "mood": "calm",
             "text": "Никогда не пользуйтесь лифтом — при отключении электричества вы окажетесь в ловушке. Спускайтесь в подвал только по лестнице."},
            {"label": "ШАГ 4 · ВЫЗОВ СПАСАТЕЛЕЙ", "place": "shelter", "action": "phone_112", "pose": "stand", "mood": "happy",
             "text": "Не подходите к обломкам упавшего аппарата — внутри может быть взрывчатка. Отойдите на сто метров и позвоните в службу сто двенадцать!"}
        ]}

    # 2. РЕЦЕПТ ЛИМОНАДА (ПОКАЗЫВАЕТСЯ И РАССКАЗЫВАЕТСЯ ПО ШАГАМ)
    if any(w in t for w in ("лимон", "лайм", "мохито", "напиток", "сок", "морс")):
        return {"title": "ДОМАШНИЙ ЛИМОНАД", "scenes": [
            {"label": "ЗАДАЧА", "place": "kitchen", "action": "citrus_pitcher", "pose": "stand", "mood": "happy",
             "text": "Берём три спелых лимона, пучок мяты, сто двадцать граммов сахара и литр холодной воды — сейчас сделаем настоящий лимонад!"},
            {"label": "ШАГ 1 · ЦЕДРА И СОК", "place": "kitchen", "action": "citrus_pitcher", "pose": "stand", "mood": "calm",
             "text": "Срезаем с двух лимонов тонкую жёлтую цедру, а из всех трёх выжимаем сто восемьдесят миллилитров чистого сока без косточек."},
            {"label": "ШАГ 2 · СИРОП И ЛЁД", "place": "kitchen", "action": "citrus_pitcher", "pose": "stand", "mood": "happy",
             "text": "Растворяем сахар с цедрой в горячей воде, остужаем, переливаем в кувшин со льдом и мятой, доливаем газировку и перемешиваем!"}
        ]}

    # 3. РЕЦЕПТ БЛИНОВ
    if "блин" in t:
        return {"title": "ТОНКИЕ БЛИНЫ", "scenes": [
            {"label": "ПРОДУКТЫ", "place": "kitchen", "action": "pancake_pan", "pose": "stand", "mood": "happy",
             "text": "Берём два яйца, пол-литра тёплого молока, двести граммов муки, тридцать граммов сахара и щепотку соли."},
            {"label": "ШАГ 1 · ТЕСТО БЕЗ КОМКОВ", "place": "kitchen", "action": "pancake_pan", "pose": "stand", "mood": "calm",
             "text": "Взбиваем яйца с сахаром, вливаем половину молока, просеиваем муку, затем доливаем остальное молоко и две ложки масла."},
            {"label": "ШАГ 2 · ЖАРКА НА СКОВОРОДЕ", "place": "kitchen", "action": "pancake_pan", "pose": "stand", "mood": "happy",
             "text": "Выливаем половник теста на раскалённую сковороду, жарим сорок секунд до кружевных краёв и переворачиваем лопаткой!"}
        ]}

    # 4. ЛЮБОЕ ДРУГОЕ ВЫЖИВАНИЕ (ЛЕС, ПОЖАР, ЗЕМЛЕТРЯСЕНИЕ)
    if any(w in t for w in ("выжить", "спастись", "пожар", "лес", "землетряс", "опасн", "чс")):
        pl = "forest" if "лес" in t else "shelter"
        return {"title": clean.upper()[:24], "scenes": [
            {"label": "ОПАСНОСТЬ", "place": pl, "action": "wall_cover", "pose": "duck", "mood": "scared",
             "text": f"Вы попали в ситуацию «{clean}»! Первым делом остановитесь, пригнитесь в безопасном месте и оцените источник угрозы."},
            {"label": "ШАГ 1 · УКРЫТИЕ", "place": pl, "action": "wall_cover", "pose": "duck", "mood": "calm",
             "text": "Укройтесь за капитальной преградой или под плотным навесом, защитите дыхательные пути тканью и не поддавайтесь панике."},
            {"label": "ШАГ 2 · СВЯЗЬ 112", "place": pl, "action": "phone_112", "pose": "stand", "mood": "happy",
             "text": "Наберите номер экстренных служб сто двенадцать, назовите точные ориентиры и оставайтесь на безопасной точке до прибытия помощи!"}
        ]}

    # 5. ОСТАЛЬНЫЕ ОСМЫСЛЕННЫЕ ТЕМЫ
    return {"title": clean.upper()[:24], "scenes": [
        {"label": "КАК ЭТО ПРОИСХОДИТ", "place": "city", "action": "", "pose": "stand", "mood": "happy",
         "text": f"Смотрим на практике, как устроен процесс «{clean[:55]}»: сначала формируется основа и запускается главный механизм."},
        {"label": "ШАГ 1 · ДЕЙСТВИЕ", "place": "kitchen", "action": "", "pose": "stand", "mood": "calm",
         "text": "На каждом этапе элементы соединяются в чёткой последовательности, где одно действие сразу запускает следующее."},
        {"label": "РЕЗУЛЬТАТ", "place": "city", "action": "", "pose": "stand", "mood": "happy",
         "text": f"Именно такая пошаговая работа приводит к точному результату в теме «{clean[:40]}»!"}
    ]}

def run_pipeline(topic_text, uid, prev_data, is_edit, on_step, ctrl):
    out = f"video_{uid}.mp4"
    on_step(0, 1, "Сценарий", "Строю пошаговое действие...")
    data = build_own_data(topic_text, prev_data, is_edit)
    tot = len(data["scenes"])
    with tempfile.TemporaryDirectory() as tmp:
        from pathlib import Path
        tdir = Path(tmp); scenes = []
        for i, s in enumerate(data["scenes"]):
            while ctrl.get("paused") and not ctrl.get("abort"): time.sleep(0.05)
            if ctrl.get("abort"): raise RuntimeError("ABORTED")
            on_step(i + 1, tot, "Озвучка", f"Озвучка {i + 1}/{tot}: {s['label']}")
            p = tdir / f"{i}.mp3"
            loop = asyncio.new_event_loop(); asyncio.set_event_loop(loop)
            words = loop.run_until_complete(speak(s["text"], p, mood=s.get("mood", "calm"))); loop.close()
            a = np.concatenate([pcm(p), np.zeros(int(.35 * 44100), np.float32)])
            n = math.ceil(len(a) / 44100 * 18); a = np.pad(a, (0, int(n / 18 * 44100) - len(a)))
            scenes.append((s, words, a, n))
        audio = np.concatenate([x[2] for x in scenes]); audio = np.clip(audio + music(len(audio)), -1, 1)
        import wave
        with wave.open(str(tdir / "a.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes((audio * 32767).astype(np.int16).tobytes())
        encode(data, scenes, tdir / "a.wav", out, on_step, ctrl)
    return out, data, len(audio) / 44100

@st.cache_resource
def start_telegram_bot():
    def _ka():
        while True:
            time.sleep(240)
            try: urllib.request.urlopen(APP_URL, timeout=10)
            except Exception: pass
    threading.Thread(target=_ka, daemon=True).start()
    def _poll():
        while True:
            try:
                bot = telebot.TeleBot(TG_TOKEN, threaded=True, num_threads=4)
                bot.remove_webhook()
                @bot.message_handler(commands=["start"])
                def scmd(m): bot.reply_to(m, "Привет! Напиши понятную тему (например: «Как выжить при атаке БПЛА», «Как сделать лимонад»)!")
                @bot.message_handler(content_types=["text", "video", "photo", "document"])
                def hany(m):
                    cid = m.chat.id
                    sess = GLOBAL_SESSIONS.setdefault(cid, {"data": None, "ctrl": {"paused": False, "abort": False}, "working": False, "msg_id": None})
                    pt = (m.caption or m.text or "").strip()
                    if not pt: return
                    low = re.sub(r"[^а-яёa-z0-9\s]", "", pt.lower()).strip()
                    if low in ("стоп", "пауза", "остановись", "останови", "подожди"):
                        if sess["working"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = True
                            try: bot.edit_message_text("⏸ <b>Создание приостановлено.</b>\n<i>Напиши «Продолжи» или «Отмена».</i>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        else: bot.reply_to(m, "Сейчас ничего не создаётся.")
                        return
                    if low in ("продолжи", "продолжай", "дальше", "возобнови"):
                        if sess["working"] and sess["ctrl"]["paused"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = False
                            try: bot.edit_message_text("▶️ <b>Продолжаю...</b>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return
                    if low in ("отмена", "отмени", "сброс"):
                        if sess["working"]:
                            sess["ctrl"]["abort"] = True; sess["ctrl"]["paused"] = False
                            if sess["msg_id"]:
                                try: bot.edit_message_text("🛑 <b>Создание остановлено.</b>", cid, sess["msg_id"], parse_mode="HTML")
                                except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return
                    is_edit = bool(sess["data"]) and any(w in low for w in ("измени", "исправь", "добавь", "переделай"))
                    if not is_edit and not is_meaningful_request(pt):
                        bot.reply_to(m, "Мне мало материала или запрос непонятен! Пришлите осмысленную тему (например: «Как выжить при атаке БПЛА» или «Рецепт лимонада»).")
                        return
                    if sess["working"]: sess["ctrl"]["abort"] = True; time.sleep(0.5)
                    sess["ctrl"] = {"paused": False, "abort": False}; sess["working"] = True
                    st_msg = bot.reply_to(m, "🎬 Запускаю студию...\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~0 мин 25 сек\n\n<i>Анализирую тему...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id
                    def worker():
                        with GEN_LOCK:
                            vf = None; ts = time.monotonic()
                            st_d = {"h": "📝 Пишу сценарий...", "d": "Продумываю действия...", "r": 25, "done": False, "last": ""}
                            def push():
                                if st_d["done"] or sess["ctrl"]["paused"]: return
                                el = int(time.monotonic() - ts); rem = max(0, st_d["r"])
                                txt = f"{st_d['h']}\n⏱ Прошло: {el // 60} мин {el % 60} сек | ⏳ Осталось: ~{rem // 60} мин {rem % 60} сек\n\n<i>{html.escape(st_d['d'])}</i>"
                                if txt != st_d["last"]:
                                    st_d["last"] = txt
                                    try: bot.edit_message_text(txt, cid, st_msg.message_id, parse_mode="HTML")
                                    except Exception: pass
                            def tick():
                                while not st_d["done"] and not sess["ctrl"]["abort"]:
                                    time.sleep(1.0)
                                    if not sess["ctrl"]["paused"]:
                                        if st_d["r"] > 1:
                                            st_d["r"] -= 1
                                        else:
                                            # Если таймер дошёл до нуля, динамически корректируем оценку, не замирая на 0
                                            st_d["r"] = 12
                                    push()
                            threading.Thread(target=tick, daemon=True).start()
                            def on_s(c, tot, lbl, det):
                                st_d["h"] = "🧠 Рассуждаю над темой..." if lbl == "Рассуждение" else (f"🎙 Озвучка {c}/{tot}..." if lbl == "Озвучка" else f"🎨 Отрисовка {c}/{tot}...")
                                st_d["r"] = max(4, (tot - c + 1) * 2); st_d["d"] = det; push()
                            try:
                                vf, sess["data"], dur = run_pipeline(pt, cid, sess["data"], is_edit, on_s, sess["ctrl"])
                                st_d["done"] = True; el = int(time.monotonic() - ts)
                                with open(vf, "rb") as v:
                                    bot.send_video(cid, v, timeout=120, caption=f"✅ Готово! Длительность: {int(dur)} сек (сделано за {el // 60} мин {el % 60} сек).")
                                try: bot.delete_message(cid, st_msg.message_id)
                                except Exception: pass
                            except Exception as e:
                                st_d["done"] = True
                                if "ABORTED" not in str(e):
                                    try: bot.edit_message_text(f"❌ Ошибка: {e}", cid, st_msg.message_id)
                                    except Exception: pass
                            finally:
                                st_d["done"] = True; sess["working"] = False; sess["msg_id"] = None
                                if vf and os.path.exists(vf): os.remove(vf)
                    threading.Thread(target=worker, daemon=True).start()
                bot.polling(none_stop=True, timeout=30)
            except Exception: time.sleep(3)
    threading.Thread(target=_poll, daemon=True).start()
    return True

start_telegram_bot()
st.info("Бот @VideoAI_free работает 24/7 в Telegram.")
