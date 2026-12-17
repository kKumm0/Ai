import os, re, json, time, math, html, asyncio, tempfile, threading, urllib.request, telebot
import numpy as np
import streamlit as st


# --- SMART BRAIN ---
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

def build_universal_scenario(topic_text, prev_data=None, is_edit=False, status_cb=None):
    t = topic_text.lower()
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
        status_cb("🧠 Рассуждаю над темой: определяю объекты, среду, запреты и действия...")

    has_person_word = any(w in t for w in ("человек", "повар", "герой", "парень", "девушка", "мужчина", "женщина", "мальчик", "девочка", "персонаж"))
    is_recipe_q = any(w in t for w in ("рецепт", "готовить", "приготовить", "сварить", "пожарить", "испечь", "нарезать", "блендер", "кухн", "еда", "напиток", "сок", "суп", "салат"))

    sys_prompt = (
        "Ты главный режиссёр и аналитик обучающих 2D-анимаций. Твоя задача — сначала глубоко продумать суть запроса пользователя, "
        "как это выглядит в реальности, какие там есть объекты и как нужно действовать.\n"
        "ЖЕЛЕЗНЫЕ ПРАВИЛА:\n"
        "1. ПОКАЗЫВАТЬ, А НЕ ПРОСТО РАССКАЗЫВАТЬ: в каждой сцене должно происходить конкретное физическое действие (перебежка из комнаты в безопасную зону, нарезка ножом на доске, закладка продуктов в блендер, укрытие за стеной).\n"
        "2. ЧЕЛОВЕК В КАДРЕ ('show_hero'): если тема про готовку/рецепт и пользователь НЕ просил человека — ставь 'show_hero': false (показываем крупным планом продукты, доску, нож, блендер, плиту). Если тема про выживание/действия людей или упомянут человек — ставь 'show_hero': true.\n"
        "3. РЕАЛЬНЫЕ ПРАВИЛА И ЗАПРЕТЫ: если тема про опасность/ЧС — обязательно укажи, чего ДЕЛАТЬ НЕЛЬЗЯ (нельзя бежать в панике, нельзя сбиваться в толпу/группу, нельзя подниматься на верхние этажи или заходить в лифт) и что делать нужно (правило двух стен, укрытие, 112).\n"
        "4. Для каждой сцены строго выбери параметры анимации:\n"
        "   - 'place': 'city' | 'room_to_corridor' | 'kitchen' | 'forest' | 'shelter'\n"
        "   - 'cam': 'zoom_in' | 'zoom_out' | 'pan_right'\n"
        "   - 'show_hero': true | false\n"
        "   - 'pose': 'stand' | 'run' | 'duck'\n"
        "   - 'action': 'threat_sky' | 'wall_cover' | 'phone_112' | 'take_products' | 'chop_board' | 'blender_mix' | 'pan_cook' | ''\n"
        "   - 'mood': 'scared' | 'calm' | 'happy'\n"
        "Верни СТРОГО JSON без markdown:\n"
        "{\"title\":\"ДО 3 СЛОВ\",\"scenes\":[{\"label\":\"ШАГ 1\",\"place\":\"room_to_corridor\",\"cam\":\"zoom_in\",\"show_hero\":true,\"pose\":\"run\",\"action\":\"wall_cover\",\"mood\":\"scared\",\"text\":\"...\"}]}"
    )

    try:
        r = requests.post(
            "https://pollinations.ai",
            json={"model": "openai", "temperature": 0.55, "messages": [{"role": "system", "content": sys_prompt}, {"role": "user", "content": f"Проанализируй тему и создай пошаговую анимацию (6–8 сцен): {topic_text}"}]},
            timeout=30
        )
        if r.status_code == 200:
            raw = r.json()["choices"][0]["message"]["content"].strip()
            data = json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
            if isinstance(data.get("scenes"), list) and len(data["scenes"]) >= 4:
                if is_recipe_q and not has_person_word:
                    for sc in data["scenes"]:
                        sc["show_hero"] = False
                _save_kb(key, data)
                return data
    except Exception:
        pass

    # Умный автономный синтезатор (если внешний шлюз недоступен) — без зашитых примеров
    is_danger = any(w in t for w in ("выжить", "спастись", "опасн", "атак", "тревог", "пожар", "ток", "лёд", "лед", "укус", "гроз", "землетряс", "авар", "дтп", "чс", "бпла", "взрыв"))
    show_h = has_person_word or (not is_recipe_q)

    if is_danger:
        res = {"title": clean.upper()[:24], "scenes": [
            {"label": "ОБНАРУЖЕНИЕ УГРОЗЫ", "place": "city", "cam": "zoom_in", "show_hero": True, "pose": "stand", "action": "threat_sky", "mood": "scared",
             "text": f"Возникла критическая ситуация: {clean}. В первые секунды главное — не впадать в ступор и оценить направление угрозы."},
            {"label": "ЗАПРЕТЫ · ЧЕГО НЕ ДЕЛАТЬ", "place": "city", "cam": "pan_right", "show_hero": True, "pose": "duck", "action": "wall_cover", "mood": "scared",
             "text": "Категорически нельзя бежать в панике по открытому месту, собираться в большую группу людей или подниматься на верхние этажи зданий!"},
            {"label": "ПЕРЕХОД В УКРЫТИЕ", "place": "room_to_corridor", "cam": "zoom_in", "show_hero": True, "pose": "run", "action": "wall_cover", "mood": "calm",
             "text": "Быстро перебегаем из комнаты с окнами во внутренний коридор или ванную, используя правило двух капитальных стен, и пригибаемся."},
            {"label": "ВЫЗОВ ПОМОЩИ 112", "place": "shelter", "cam": "zoom_out", "show_hero": True, "pose": "stand", "action": "phone_112", "mood": "happy",
             "text": "Не пользуемся лифтом и не трогаем подозрительные предметы. Набираем сто двенадцать и сообщаем точные координаты спасателям!"}
        ]}
    elif is_recipe_q:
        res = {"title": clean.upper()[:24], "scenes": [
            {"label": "ПОДГОТОВКА ПРОДУКТОВ", "place": "kitchen", "cam": "zoom_in", "show_hero": show_h, "pose": "stand", "action": "take_products", "mood": "happy",
             "text": f"Достаём свежие продукты в точных пропорциях, чтобы приготовить {clean} с идеальным балансом вкуса."},
            {"label": "НАРЕЗКА НА ДОСКЕ", "place": "kitchen", "cam": "zoom_in", "show_hero": show_h, "pose": "stand", "action": "chop_board", "mood": "calm",
             "text": "Выкладываем ингредиенты на разделочную доску и аккуратно нарезаем ровными кусочками одинакового размера."},
            {"label": "СМЕШИВАНИЕ В БЛЕНДЕРЕ", "place": "kitchen", "cam": "pan_right", "show_hero": show_h, "pose": "stand", "action": "blender_mix", "mood": "calm",
             "text": "Загружаем подготовленные части в чашу блендера, добавляем жидкость и специи, затем измельчаем до однородной текстуры."},
            {"label": "ГОТОВКА И ПОДАЧА", "place": "kitchen", "cam": "zoom_out", "show_hero": show_h, "pose": "stand", "action": "pan_cook", "mood": "happy",
             "text": f"Доводим блюдо ({clean}) до готовности при нужной температуре и сразу подаём к столу!"}
        ]}
    else:
        res = {"title": clean.upper()[:24], "scenes": [
            {"label": "СУТЬ ПРОЦЕССА", "place": "city", "cam": "zoom_in", "show_hero": show_h, "pose": "stand", "action": "", "mood": "happy",
             "text": f"Разбираем на наглядном действии, как устроено и работает то, о чём вы спросили: {clean[:55]}."},
            {"label": "ПОШАГОВОЕ ДЕЙСТВИЕ", "place": "room_to_corridor", "cam": "pan_right", "show_hero": show_h, "pose": "run", "action": "", "mood": "calm",
             "text": "Каждый этап запускает следующий в чёткой последовательности, где любая мелкая деталь влияет на общий результат."},
            {"label": "ИТОГОВЫЙ РЕЗУЛЬТАТ", "place": "city", "cam": "zoom_out", "show_hero": show_h, "pose": "stand", "action": "", "mood": "happy",
             "text": f"Именно такое последовательное действие приносит точный результат в теме «{clean[:40]}»!"}
        ]}
    _save_kb(key, res)
    return res

# --- ANIMATOR ---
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
    # Рисуем увеличенный холст (864x1536) для плавного приближения и панорамирования камеры
    BW, BH = 864, 1536
    r = random.Random(seed)
    im = Image.new("RGBA", (BW, BH), (240, 236, 224, 255))
    d = ImageDraw.Draw(im)

    if place == "kitchen":
        d.rectangle((0, 0, BW, 1080), fill=(247, 241, 226))
        for wy in range(70, 1080, 70): d.line((0, wy, BW, wy), fill=(230, 220, 200), width=2)
        for wx in range(70, BW, 140): d.line((wx, 520, wx, 1080), fill=(230, 220, 200), width=2)
        d.rounded_rectangle((70, 240, 320, 520), 20, fill=(135, 200, 248), outline=(255, 255, 255), width=12)
        d.ellipse((105, 290, 195, 335), fill=(255, 255, 255))
        d.line((195, 240, 195, 520), fill=(255, 255, 255), width=8)
        d.line((70, 380, 320, 380), fill=(255, 255, 255), width=8)
        d.rectangle((420, 320, 810, 345), fill=(188, 128, 65))
        for i, col in enumerate([(232, 78, 72), (246, 192, 52), (72, 162, 236), (82, 192, 102)]):
            jx = 440 + i * 90
            d.rounded_rectangle((jx, 240, jx + 62, 320), 14, fill=col, outline=(45, 45, 55), width=3)
            d.rectangle((jx + 12, 268, jx + 50, 294), fill=(255, 252, 245))
        d.line((435, 415, 795, 415), fill=(105, 115, 128), width=6)
        for ux in (490, 610, 730):
            d.line((ux, 415, ux, 495), fill=(130, 140, 155), width=5)
            d.ellipse((ux - 14, 490, ux + 14, 518), fill=(175, 185, 200))
        d.rectangle((0, 1080, BW, BH), fill=(202, 134, 66))
        d.rectangle((0, 1080, BW, 1102), fill=(235, 168, 95))
        for ty in range(1160, BH, 75): d.line((0, ty, BW, ty), fill=(172, 106, 46), width=4)
    elif place == "room_to_corridor":
        # Левая часть — комната с окном, правая часть за стеной — безопасный внутренний коридор
        d.rectangle((0, 0, 440, 1080), fill=(228, 222, 206))
        d.rounded_rectangle((55, 260, 290, 560), 16, fill=(115, 175, 235), outline=(255, 255, 255), width=10)
        d.line((172, 260, 172, 560), fill=(255, 255, 255), width=8)
        d.line((55, 410, 290, 410), fill=(255, 255, 255), width=8)
        # Капитальная несущая стена посередине
        d.rectangle((425, 180, 475, 1080), fill=(72, 78, 92))
        # Правая часть — безопасный коридор без окон (правило двух стен)
        d.rectangle((475, 0, BW, 1080), fill=(195, 202, 214))
        d.rounded_rectangle((545, 360, 775, 1080), 12, fill=(135, 98, 65), outline=(65, 50, 38), width=8)
        d.ellipse((735, 720, 758, 743), fill=(235, 205, 85))
        d.rectangle((0, 1080, BW, BH), fill=(145, 110, 75))
    elif place == "shelter":
        d.rectangle((0, 0, BW, 1080), fill=(52, 58, 72))
        for by in range(220, 1080, 90):
            d.line((0, by, BW, by), fill=(38, 42, 54), width=5)
            for bx in range(0, BW, 180): d.line((bx, by, bx, by + 90), fill=(38, 42, 54), width=5)
        d.rounded_rectangle((540, 440, 790, 1080), 14, fill=(92, 68, 52), outline=(30, 34, 42), width=8)
        d.rectangle((0, 1080, BW, BH), fill=(68, 74, 88))
    elif place == "forest":
        d.rectangle((0, 0, BW, 1080), fill=(48, 98, 128))
        for x in range(-30, BW + 60, 95):
            y = r.randint(480, 700); d.rectangle((x - 10, 920, x + 10, 1080), fill=(62, 44, 36))
            for k in range(3):
                d.polygon([(x, y + k * 90), (x - 85 - k * 16, y + 180 + k * 95), (x + 85 + k * 16, y + 180 + k * 95)], fill=(24, 78 + k * 10, 66))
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

@lru_cache(96)
def hero(mood, mouth, blink, pose="stand", step=0):
    S = 2; im = Image.new("RGBA", (380 * S, 520 * S)); d = ImageDraw.Draw(im)
    K, skin, hair = (30, 22, 28), (248, 196, 154), (132, 76, 40)
    def box(f, xy, fill, **kw):
        kw.setdefault("outline", K); kw.setdefault("width", 6 * S)
        f([v * S for v in xy] if not isinstance(xy[0], tuple) else [(x * S, y * S) for x, y in xy], fill=fill, **kw)
    dy = 95 if pose == "duck" else 0
    leg_off = int(math.sin(step * 1.4) * 28) if pose == "run" else 0
    box(d.rectangle, (128 - leg_off, 400 + dy // 2, 168 - leg_off, 490), (48, 60, 96))
    box(d.rectangle, (192 + leg_off, 400 + dy // 2, 232 + leg_off, 490), (48, 60, 96))
    box(d.ellipse, (112 - leg_off, 470, 174 - leg_off, 505), (40, 40, 48))
    box(d.ellipse, (188 + leg_off, 470, 250 + leg_off, 505), (40, 40, 48))
    box(d.ellipse, (92, 255 + dy, 268, 450 + dy // 2), (48, 138, 102))
    if pose == "duck":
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
    prog = min(1.0, t / max(0.1, dur))
    K = (25, 22, 30)
    if action == "threat_sky":
        ux = int(720 - prog * 460); uy = int(340 + math.sin(t * 6) * 20)
        d.line((ux - 85, uy, ux + 85, uy), fill=(45, 52, 65), width=12)
        d.rounded_rectangle((ux - 42, uy - 16, ux + 42, uy + 20), 12, fill=(65, 75, 92), outline=K, width=4)
        for rx in (ux - 80, ux + 80):
            rw = int(32 + 20 * math.sin(t * 45))
            d.line((rx - rw, uy - 14, rx + rw, uy - 14), fill=(215, 230, 245), width=5)
        d.ellipse((ux - 9, uy + 4, ux + 9, uy + 22), fill=(255, 45, 45) if int(t * 6) % 2 == 0 else (90, 20, 20))
    elif action == "wall_cover":
        d.rounded_rectangle((55, 860, 485, 1090), 16, fill=(115, 122, 136), outline=K, width=6)
        d.line((75, 915, 465, 915), fill=(90, 96, 110), width=4)
    elif action == "phone_112":
        d.rounded_rectangle((540, 680, 710, 980), 26, fill=(32, 38, 50), outline=K, width=6)
        d.rounded_rectangle((558, 708, 692, 940), 16, fill=(225, 60, 60))
        d.text((625, 825), "112", font=font(52), fill="white", anchor="mm")
    elif action == "take_products":
        # На столе (y=1080) разложены свежие продукты, бутылка, миска и специи
        draw_soft_shadow(im, (140, 1055, 740, 1105), alpha=80)
        d.rounded_rectangle((175, 760, 295, 1080), 24, fill=(225, 245, 255), outline=K, width=5)
        d.rectangle((205, 715, 265, 760), fill=(68, 152, 235), outline=K, width=4)
        for vx, vy, vc in [(380, 1030, (254, 218, 38)), (465, 1025, (238, 68, 62)), (545, 1035, (65, 182, 78))]:
            d.ellipse((vx - 42, vy - 36, vx + 42, vy + 36), fill=vc, outline=K, width=4)
        d.rounded_rectangle((620, 810, 765, 1080), 18, fill=(242, 226, 192), outline=K, width=5)
    elif action == "chop_board":
        # Разделочная доска на столе с анимированным шеф-ножом и нарезанными ломтиками
        d.rounded_rectangle((180, 930, 690, 1090), 24, fill=(232, 182, 120), outline=K, width=5)
        for sx in (265, 355, 445, 535):
            d.ellipse((sx - 36, 975, sx + 36, 1045), fill=(254, 220, 45), outline="white", width=5)
        kx = int(340 + math.sin(t * 7.0) * 95)
        ky = int(870 + abs(math.cos(t * 7.0)) * 55)
        d.polygon([(kx, ky), (kx + 150, ky), (kx + 150, ky + 48), (kx + 22, ky + 48)], fill=(215, 225, 238), outline=K, width=4)
        d.rounded_rectangle((kx + 150, ky + 6, kx + 240, ky + 34), 10, fill=(48, 54, 66), outline=K, width=4)
    elif action == "blender_mix":
        # Блендер на столе: моторный блок, стеклянная чаша с продуктами и вращающимися ножами
        d.rounded_rectangle((330, 930, 534, 1085), 22, fill=(58, 65, 78), outline=K, width=6)
        d.ellipse((410, 985, 454, 1029), fill=(75, 215, 115), outline=K, width=3)
        d.polygon([(345, 650), (519, 650), (495, 930), (369, 930)], fill=(225, 245, 255, 210), outline=K, width=6)
        d.polygon([(355, 730), (509, 730), (492, 924), (372, 924)], fill=(254, 225, 85))
        bw = int(38 + 22 * math.sin(t * 40))
        d.line((432 - bw, 895, 432 + bw, 895), fill=K, width=8)
        d.rounded_rectangle((335, 625, 529, 655), 12, fill=(45, 50, 62), outline=K, width=5)
    elif action == "pan_cook":
        d.rectangle((260, 1015, 610, 1085), fill=(58, 65, 78), outline=K, width=5)
        d.rounded_rectangle((275, 965, 595, 1015), 14, fill=(42, 46, 56), outline=K, width=5)
        d.rounded_rectangle((595, 975, 765, 1002), 12, fill=(42, 46, 56), outline=K, width=5)
        d.ellipse((300, 950, 570, 985), fill=(238, 172, 65), outline=K, width=4)
        for si in range(6):
            sy = 930 - int((t * 75 + si * 28) % 180)
            sx = 330 + si * 42 + int(math.sin(t * 4 + si) * 14)
            d.ellipse((sx - 10, sy - 10, sx + 10, sy + 10), fill=(255, 255, 255, 185))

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
    # Исправляем частые ошибки ударений и расшифровываем аббревиатуры для чистого произношения
    rep = {
        r"\bБПЛА\b": "беспилотник", r"\bМЧС\b": "эм-чэ-эс", r"\bДТП\b": "дэ-тэ-пэ", r"\b112\b": "сто двенадцать",
        r"\bэтажи\b": "этаж+и", r"\bверхние\b": "в+ерхние", r"\bкоридор\b": "корид+ор", r"\bванную\b": "в+анную",
        r"\bкапитальных\b": "капит+альных", r"\bукрытие\b": "укр+ытие", r"\bблендера\b": "бл+ендера",
        r"\bнарезаем\b": "нарез+аем", r"\bингредиенты\b": "ингреди+енты", r"\bмолоко\b": "молок+о",
        r"\bсковороду\b": "ск+овороду", r"\bцедру\b": "ц+едру", r"\bсироп\b": "сир+оп", r"\bкувшин\b": "кувш+ин",
        r"\bперебегаем\b": "перебег+аем", r"\bповерхность\b": "пов+ерхность", r"\bосколков\b": "оск+олков"
    }
    res = text
    for pat, val in rep.items():
        res = re.sub(pat, val, res, flags=re.I)
    return res

async def speak(text, path, mood="calm"):
    import edge_tts
    words = []
    # Один стабильный голос на всё видео, меняется только живая интонация (темп)
    rate = "+5%" if mood == "scared" else ("+1%" if mood == "happy" else "-3%")
    clean_edge = fix_russian_stress(text).replace("+", "")
    try:
        with open(path, "wb") as f:
            async for c in edge_tts.Communicate(clean_edge, VOICE, rate=rate, boundary="WordBoundary").stream():
                if c["type"] == "audio": f.write(c["data"])
                elif c["type"] == "WordBoundary":
                    words.append((c["text"], c["offset"] / 1e7, (c["offset"] + c["duration"]) / 1e7))
        if words and os.path.exists(path) and os.path.getsize(path) > 300:
            return words
    except Exception:
        pass
    from gtts import gTTS
    gTTS(text=clean_edge, lang="ru").save(str(path))
    raw = pcm(path)
    dur = len(raw) / SR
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
        place = s.get("place") if s.get("place") in ("city", "room_to_corridor", "shelter", "kitchen", "forest") else "city"
        mood = s.get("mood") if s.get("mood") in ("calm", "scared", "happy") else "calm"
        pose = s.get("pose", "stand")
        show_hero = s.get("show_hero", True)
        cam = s.get("cam", "zoom_in")
        action = s.get("action", "")
        bg_big = background(place, i); groups = chunks(words); dur_s = n / FPS
        for k in range(n):
            while ctrl and ctrl.get("paused") and not ctrl.get("abort"): time.sleep(0.05)
            if ctrl and ctrl.get("abort"): break
            t = k / FPS; prog = min(1.0, t / max(0.1, dur_s))
            ease = 0.5 - 0.5 * math.cos(prog * math.pi)
            im_big = bg_big.copy(); d_big = ImageDraw.Draw(im_big)
            if show_hero:
                talk = any(a <= t <= b for _, a, b in words)
                # Если pose == 'run', герой реально перебегает слева (из комнаты) вправо (в коридор/укрытие)
                hx = int(60 + prog * 420) if pose == "run" else int(85 - 380 * ((1 - min(t / .30, 1)) ** 3))
                hy = int(575 + (4 * math.sin(t * 10) if pose == "run" else 0))
                draw_soft_shadow(im_big, (hx + 75, 1062, hx + 305, 1104), alpha=80)
                h = hero(mood, (1 + (k // 3) % 2 * 2) if talk else 0, k % 80 < 4, pose=pose, step=k)
                im_big.paste(h, (hx, hy), h)
            draw_world_action(d_big, im_big, action, t, dur_s)

            # Приближение / отдаление / панорамирование камеры (864x1536 -> 720x1280)
            if cam == "zoom_in": zoom, px = 1.0 + 0.15 * ease, 0.5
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

# --- APP ---
TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
APP_URL = "https://" + "videoaiconsol.streamlit.app"
GEN_LOCK = threading.Lock()
GLOBAL_SESSIONS = {}

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7!")

def is_meaningful_request(text):
    clean = re.sub(r"[^а-яёa-z0-9\s]", " ", text.lower()).strip()
    stop_w = {"как", "сделать", "сделай", "анимацию", "анимация", "видео", "мульт", "мультик", "про", "о", "об", "тема", "сюжет", "что", "если", "напиши", "создай", "готовить", "приготовить", "выжить", "при", "атаке", "атака"}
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
