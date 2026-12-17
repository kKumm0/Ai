import os, re, json, time, math, html, random, asyncio, subprocess, tempfile, wave, threading, urllib.parse, urllib.request, requests, telebot
from functools import lru_cache
from pathlib import Path
import numpy as np
import streamlit as st
from PIL import Image, ImageDraw, ImageFont

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
APP_URL = "https://" + "videoaiconsol.streamlit.app"
GEN_LOCK = threading.Lock()
GLOBAL_SESSIONS = {}
W, H, SR = 720, 1280, 44100
FPS = 18
VOICE = "ru-RU-DmitryNeural"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7!")

@lru_cache(None)
def font(s):
    try: return ImageFont.truetype(FONT, s)
    except Exception: return ImageFont.load_default()

def is_meaningful_request(text):
    clean = re.sub(r"[^а-яёa-z0-9\s]", " ", text.lower()).strip()
    stop_w = {"как", "сделать", "сделай", "анимацию", "анимация", "видео", "мульт", "мультик", "про", "о", "об", "тема", "сюжет", "что", "если", "напиши", "создай", "готовить", "приготовить", "выжить", "при", "атаке", "атака", "устроен", "устроена", "устроено", "объясни", "расскажи", "почему", "зачем", "откуда", "работает", "такое", "напал", "перед", "тобой"}
    words = [w for w in clean.split() if len(w) >= 2 and w not in stop_w]
    if not words: return False
    vowels = set("аеёиоуыэюяaeiouy")
    bad = ("авжо", "уорщ", "кака", "аолы", "олыв", "фыва", "ывап", "вапр", "апро", "прол", "ролдж", "йцук", "цуке", "укен", "кенг", "ячсм", "чсми", "asdf", "qwer", "zxcv")
    known = {"бпла", "мчс", "дтп", "чп", "чс", "пво"}
    for w in words:
        if w in known: continue
        if any(b in w for b in bad): return False
        vc = sum(1 for c in w if c in vowels)
        if vc == 0 or (len(w) >= 4 and (len(w) - vc) / max(1, vc) > 3.5): return False
        if re.search(r"(.)\1{2,}", w) or re.search(r"[бвгджзйклмнпрстфхцчшщ]{4,}", w) or re.search(r"[аеёиоуыэюя]{4,}", w): return False
    return True

def _fetch_wiki_facts(query):
    try:
        clean_q = re.sub(r"^(?:как\s+устроен[ао]?|что\s+такое|расскажи\s+про|объясни|почему|зачем)\s+", "", query.strip(), flags=re.I).strip()
        s_url = "https://wikipedia.org" + urllib.parse.quote(clean_q) + "&format=json&utf8=1"
        r = requests.get(s_url, headers={"User-Agent": "VideoAIStudio/1.0"}, timeout=6)
        hits = r.json().get("query", {}).get("search", [])
        if not hits: return ""
        title = hits[0]["title"]
        e_url = "https://wikipedia.org" + urllib.parse.quote(title) + "&format=json&utf8=1"
        r2 = requests.get(e_url, headers={"User-Agent": "VideoAIStudio/1.0"}, timeout=6)
        pages = r2.json().get("query", {}).get("pages", {})
        for pg in pages.values():
            txt = pg.get("extract", "").strip()
            if txt:
                sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", txt) if len(s.strip()) > 15]
                return " ".join(sents[:4])
    except Exception:
        pass
    return ""

def _ask_free_ai(sys_p, user_p):
    try:
        r = requests.post(
            "https://pollinations.ai",
            json={"model": "openai", "temperature": 0.45, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_p}]},
            timeout=28
        )
        if r.status_code == 200 and "{" in r.text:
            raw = r.json()["choices"][0]["message"]["content"]
            return json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
    except Exception:
        pass
    try:
        q = urllib.parse.quote(f"{sys_p}\n\nЗАПРОС: {user_p}")
        r = requests.get(f"https://pollinations.ai{q}?model=openai&json=true", timeout=28)
        if r.status_code == 200 and "{" in r.text:
            return json.loads(r.text[r.text.find("{"):r.text.rfind("}") + 1])
    except Exception:
        pass
    return None

def build_scenario(topic_text, prev_data=None, is_edit=False, status_cb=None):
    t = topic_text.lower()
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip() or "Тема"
    subj = re.sub(r"^(?:как\s+устроен[ао]?|что\s+такое|расскажи\s+про|объясни|почему|зачем|как\s+работает)\s+", "", clean, flags=re.I).strip() or clean

    if is_edit and prev_data:
        extra = re.sub(r"^(?:измени|исправь|поменяй|переделай|добавь|убери)[:\s,-]*", "", topic_text, flags=re.I).strip()
        if extra: prev_data["scenes"][-1]["text"] += f" Важно: {extra}."
        return prev_data

    if status_cb:
        status_cb(f"🧠 Изучаю тему «{subj[:30]}»: ищу научные факты и устройство...")
    wiki_facts = _fetch_wiki_facts(subj)
    if status_cb:
        status_cb("🧠 Выстраиваю научное объяснение, ракурсы камеры и движение героя...")

    has_person = any(w in t for w in ("человек", "повар", "герой", "парень", "девушка", "мужчина", "женщина", "люди"))
    is_cook = any(w in t for w in ("рецепт", "готовить", "приготовить", "сварить", "пожарить", "испечь", "нарезать", "блендер", "еда", "бургер", "пицц", "суп", "салат", "лимонад", "блин"))
    is_survival = any(w in t for w in ("выжить", "спастись", "что делать", "напал", "атак", "пожар", "опасн", "чс", "бпла", "медвед", "волк", "зме", "тонет", "лёд", "лед", "землетряс"))

    sys_p = (
        "Ты научный популяризатор и режиссёр обучающих 2D-анимаций. Объясняй НАУЧНО, ТОЧНО И ПОНЯТНО, без выдумок и без фраз-паразитов вроде 'взгляд сверху' или 'то, что называют'.\n"
        "ПРАВИЛА:\n"
        "1. ИСПОЛЬЗУЙ РЕАЛЬНЫЕ НАУЧНЫЕ ФАКТЫ (опирайся на справку из энциклопедии, если она дана). Объясняй, из каких частей состоит объект и как он работает физически.\n"
        "2. ЕСЛИ ТЕМА ПРО ВЫЖИВАНИЕ ('что делать если...', 'как выжить...'): начни первую сцену со слов 'Представь, что...'.\n"
        "3. ЕСЛИ ОБЪЯСНЯЕШЬ НАУКУ/УСТРОЙСТВО: ставь 'mood': 'smart' (умный рассказчик в очках), он проходит на переднем плане перед объектом и объясняет его устройство.\n"
        "4. ЛОКАЦИИ ('place'): 'volcano' (вулкан/горы/недра) | 'savanna' | 'forest' | 'kitchen' | 'table_top' | 'city' | 'room_to_corridor' | 'shelter' | 'workshop'.\n"
        "5. РАКУРС ('view'): 'side' (сбоку/в разрезе) | 'top_down' (камера сверху, но в тексте диктора НЕ говори 'взгляд сверху'!) | 'closeup' (крупно).\n"
        "6. КАМЕРА ('cam'): 'fly_over' | 'follow_hero' | 'zoom_in' | 'pan_right'.\n"
        "7. ГЕРОЙ ('hero_type'): 'guy' | 'girl' | 'rescuer' | 'none' (для еды без человека). ПОЗА ('pose'): 'walk_front' (идёт перед предметом) | 'stand' | 'run' | 'duck'.\n"
        "8. ОБЪЕКТ ('action'): 'volcano_cutaway' (вулкан в разрезе с магмой, жерлом и лавой) | 'wild_beast' | 'threat_sky' | 'wall_cover' | 'phone_112' | 'take_products' | 'chop_board' | 'blender_mix' | 'pan_cook' | 'burger_build' | 'device_blueprint' | ''.\n"
        "Верни СТРОГО JSON без markdown:\n"
        "{\"title\":\"\",\"scenes\":[{\"label\":\"ШАГ 1\",\"place\":\"volcano\",\"view\":\"side\",\"cam\":\"zoom_in\",\"hero_type\":\"guy\",\"pose\":\"walk_front\",\"action\":\"volcano_cutaway\",\"mood\":\"smart\",\"text\":\"...\"}]}"
    )

    user_q = f"Тема: {topic_text}\nНаучная справка: {wiki_facts}" if wiki_facts else f"Тема: {topic_text}"
    data = _ask_free_ai(sys_p, user_q)
    if data and isinstance(data.get("scenes"), list) and len(data["scenes"]) >= 3:
        if is_cook and not has_person:
            for sc in data["scenes"]: sc["hero_type"] = "none"
        return data

    # Резерв с реальными фактами из Википедии (без выдумок и без штампов)
    is_volc = "вулкан" in t
    pl = "volcano" if is_volc else ("savanna" if any(w in t for w in ("африк", "пустын", "саванн")) else ("forest" if any(w in t for w in ("лес", "медвед", "волк", "природ")) else ("kitchen" if is_cook else "workshop")))
    act = "volcano_cutaway" if is_volc else ("wild_beast" if any(w in t for w in ("медвед", "волк", "звер")) else ("burger_build" if "бургер" in t else ("chop_board" if is_cook else "device_blueprint")))
    ht = "none" if (is_cook and not has_person) else "guy"

    if wiki_facts:
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", wiki_facts) if len(s.strip()) > 12]
        scenes = []
        views = ["side", "top_down", "closeup", "side"]
        cams = ["fly_over", "zoom_in", "pan_right", "zoom_out"]
        for idx_s, s_txt in enumerate(sents[:4]):
            scenes.append({
                "label": f"ФАКТ {idx_s + 1}",
                "place": pl,
                "view": views[idx_s % 4],
                "cam": cams[idx_s % 4],
                "hero_type": ht,
                "pose": "walk_front",
                "action": act,
                "mood": "smart",
                "text": s_txt
            })
        return {"title": "", "scenes": scenes}

    if is_survival:
        sit = re.sub(r"^(?:что\s+делать[,\s]+если|как\s+(?:мне\s+|нам\s+)?(?:выжить|спастись)(?:\s+если|\s+при)?)\s*", "", clean, flags=re.I).strip() or clean
        return {"title": "", "scenes": [
            {"label": "СИТУАЦИЯ", "place": pl, "view": "side", "cam": "fly_over", "hero_type": ht, "pose": "stand", "action": act, "mood": "scared",
             "text": f"Представь, что {sit}! Главное сейчас — сохранить холодную голову и не совершать резких движений."},
            {"label": "ЗАПРЕТЫ", "place": pl, "view": "top_down", "cam": "pan_right", "hero_type": ht, "pose": "walk_front", "action": act, "mood": "smart",
             "text": "Нельзя поворачиваться спиной к угрозе и бежать в панике — это провоцирует преследование."},
            {"label": "ДЕЙСТВИЕ", "place": pl, "view": "side", "cam": "follow_hero", "hero_type": "girl" if ht != "none" else "none", "pose": "run" if ht != "none" else "stand", "action": "wall_cover" if ht != "none" else act, "mood": "calm",
             "text": "Плавно отступай в безопасную зону, используя укрытия и рельеф местности, а затем набери сто двенадцать!"}
        ]}

    return {"title": "", "scenes": [
        {"label": "УСТРОЙСТВО", "place": pl, "view": "side", "cam": "fly_over", "hero_type": ht, "pose": "walk_front", "action": act, "mood": "smart",
         "text": f"{subj.capitalize()} состоит из взаимосвязанных элементов, каждый из которых выполняет строгую физическую функцию."},
        {"label": "ПРИНЦИП РАБОТЫ", "place": pl, "view": "top_down", "cam": "zoom_in", "hero_type": ht, "pose": "walk_front", "action": act, "mood": "smart",
         "text": f"Когда система запускается, энергия и вещество проходят через основные узлы, создавая наблюдаемый результат."},
        {"label": "ЗНАЧЕНИЕ", "place": pl, "view": "closeup", "cam": "pan_right", "hero_type": "girl" if ht != "none" else "none", "pose": "walk_front", "action": act, "mood": "smart",
         "text": f"Именно точное взаимодействие внутренних частей определяет, как ведёт себя {subj.lower()} в реальных условиях."}
    ]}

def draw_soft_shadow(base_im, box, alpha=85):
    sh = Image.new("RGBA", base_im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse(box, fill=(12, 15, 24, alpha))
    base_im.alpha_composite(sh)

def background(place, view, seed):
    BW, BH = 960, 1700
    r = random.Random(seed)
    im = Image.new("RGBA", (BW, BH), (235, 228, 214, 255))
    d = ImageDraw.Draw(im)
    if view == "top_down":
        if place in ("table_top", "kitchen"):
            d.rectangle((0, 0, BW, BH), fill=(212, 146, 78))
            for tx in range(0, BW, 110): d.line((tx, 0, tx, BH), fill=(182, 118, 56), width=5)
            d.rectangle((55, 260, 310, 515), fill=(235, 85, 95))
            d.ellipse((610, 270, 890, 550), fill=(252, 252, 255), outline=(205, 212, 225), width=6)
        elif place == "workshop":
            d.rectangle((0, 0, BW, BH), fill=(28, 68, 118))
            for gx in range(0, BW, 50): d.line((gx, 0, gx, BH), fill=(48, 95, 152), width=2)
            for gy in range(0, BH, 50): d.line((0, gy, BW, gy), fill=(48, 95, 152), width=2)
        else:
            d.rectangle((0, 0, BW, BH), fill=(68, 82, 74))
            d.rectangle((390, 0, 570, BH), fill=(52, 56, 66))
            d.rounded_rectangle((75, 280, 330, 680), 14, fill=(135, 85, 72), outline=(40, 35, 38), width=6)
        return im

    if place in ("kitchen", "table_top"):
        d.rectangle((0, 0, BW, 1180), fill=(247, 241, 226))
        for wy in range(75, 1180, 75): d.line((0, wy, BW, wy), fill=(230, 220, 200), width=2)
        d.rounded_rectangle((80, 260, 350, 560), 20, fill=(135, 200, 248), outline=(255, 255, 255), width=12)
        d.line((215, 260, 215, 560), fill=(255, 255, 255), width=8)
        d.rectangle((460, 340, 880, 368), fill=(188, 128, 65))
        for i, col in enumerate([(232, 78, 72), (246, 192, 52), (72, 162, 236), (82, 192, 102)]):
            d.rounded_rectangle((480 + i * 95, 255, 545 + i * 95, 340), 14, fill=col, outline=(45, 45, 55), width=3)
        d.rectangle((0, 1180, BW, BH), fill=(202, 134, 66))
    elif place == "volcano":
        d.rectangle((0, 0, BW, 1180), fill=(48, 36, 46))
        # Вулканические облака пепла и отблески лавы на небе
        d.ellipse((140, 120, 520, 290), fill=(72, 62, 74))
        d.ellipse((420, 150, 820, 320), fill=(62, 52, 64))
        d.rectangle((0, 1180, BW, BH), fill=(52, 44, 48))
    elif place == "savanna":
        d.rectangle((0, 0, BW, 1180), fill=(246, 178, 88))
        d.ellipse((680, 180, 850, 350), fill=(255, 245, 175))
        d.polygon([(0, 940), (280, 800), (620, 920), (BW, 780), (BW, 1180), (0, 1180)], fill=(218, 146, 68))
        d.rectangle((690, 720, 720, 1020), fill=(92, 62, 38))
        d.ellipse((550, 650, 860, 745), fill=(72, 118, 54))
        d.rectangle((0, 1180, BW, BH), fill=(198, 128, 56))
    elif place == "workshop":
        d.rectangle((0, 0, BW, 1180), fill=(42, 52, 72))
        for gx in range(70, BW - 70, 65): d.line((gx, 240, gx, 950), fill=(58, 72, 98), width=2)
        d.rectangle((0, 1180, BW, BH), fill=(115, 92, 68))
    elif place == "room_to_corridor":
        d.rectangle((0, 0, 480, 1180), fill=(228, 222, 206))
        d.rounded_rectangle((65, 280, 310, 600), 16, fill=(115, 175, 235), outline=(255, 255, 255), width=10)
        d.rectangle((465, 190, 515, 1180), fill=(72, 78, 92))
        d.rectangle((515, 0, BW, 1180), fill=(195, 202, 214))
        d.rounded_rectangle((600, 380, 860, 1180), 12, fill=(135, 98, 65), outline=(65, 50, 38), width=8)
        d.rectangle((0, 1180, BW, BH), fill=(145, 110, 75))
    elif place == "shelter":
        d.rectangle((0, 0, BW, 1180), fill=(52, 58, 72))
        for by in range(240, 1180, 95): d.line((0, by, BW, by), fill=(38, 42, 54), width=5)
        d.rectangle((0, 1180, BW, BH), fill=(68, 74, 88))
    elif place == "forest":
        d.rectangle((0, 0, BW, 1180), fill=(48, 98, 128))
        for x in range(-30, BW + 60, 105):
            y = r.randint(520, 760); d.rectangle((x - 10, 1000, x + 10, 1180), fill=(62, 44, 36))
            for k in range(3): d.polygon([(x, y + k * 95), (x - 90 - k * 16, y + 190 + k * 100), (x + 90 + k * 16, y + 190 + k * 100)], fill=(24, 78 + k * 10, 66))
        d.rectangle((0, 1180, BW, BH), fill=(38, 74, 52))
    else:
        d.rectangle((0, 0, BW, 1180), fill=(20, 28, 62))
        d.ellipse((700, 190, 820, 310), fill=(252, 242, 195))
        for x in range(-20, BW, 125):
            y = r.randint(440, 780); d.rectangle((x, y, x + 112, 1180), fill=(16, 22, 46))
            for wx in range(x + 16, x + 96, 28):
                for wy in range(y + 20, 1120, 40):
                    if r.random() < .38: d.rectangle((wx, wy, wx + 13, wy + 19), fill=(255, 205, 105))
        d.rectangle((0, 1180, BW, BH), fill=(38, 44, 66))
    return im

@lru_cache(128)
def hero(hero_type, mood, mouth, blink, pose="stand", step=0):
    S = 2; im = Image.new("RGBA", (380 * S, 520 * S)); d = ImageDraw.Draw(im)
    K, skin = (30, 22, 28), (248, 196, 154)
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
    elif mood == "smart":
        # Умный жест: рука поднята с указательным пальцем вверх
        box(d.ellipse, (68, 300, 108, 410), st["shirt"])
        d.line((258 * S, 315 * S, 325 * S, 215 * S), fill=K, width=36 * S)
        d.line((258 * S, 315 * S, 325 * S, 215 * S), fill=st["shirt"], width=24 * S)
        box(d.ellipse, (310, 195, 342, 228), skin)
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
        # Умный вид: стильные тёмные очки рассказчика с бликом
        for gx in (132, 228):
            d.rounded_rectangle(((gx - 36) * S, (138 + dy) * S, (gx + 36) * S, (208 + dy) * S), 10 * S, outline=(20, 22, 30), width=7 * S)
        d.line((168 * S, (170 + dy) * S, 192 * S, (170 + dy) * S), fill=(20, 22, 30), width=7 * S)
    tilt = {"scared": 16, "happy": -5, "calm": 0, "smart": -4}.get(mood, 0)
    for x, s in ((132, 1), (228, -1)):
        d.line(((x - 25) * S, (132 + dy + tilt * s / 2) * S, (x + 25) * S, (132 + dy - tilt * s / 2) * S), fill=K, width=7 * S)
    if mouth: box(d.ellipse, (158, 222 + dy, 202, 222 + dy + 14 * mouth), (110, 30, 40), width=4 * S)
    elif mood in ("happy", "smart"): d.arc((145 * S, (200 + dy) * S, 215 * S, (250 + dy) * S), 20, 160, fill=K, width=6 * S)
    else: d.line((160 * S, (240 + dy) * S, 200 * S, (240 + dy) * S), fill=K, width=6 * S)
    return im.resize((380, 520), Image.LANCZOS)

def draw_particles_and_objects(d, im, place, action, view, t, dur, seed):
    rng = random.Random(seed)
    prog = min(1.0, t / max(0.1, dur))
    K = (25, 22, 30)
    # 1. Ярко выраженные частицы среды (светлячки, крошки, камни, пылинки)
    if place == "forest":
        for i in range(28):
            fx = int((rng.randint(60, 900) + math.sin(t * 2.2 + i) * 45) % 930)
            fy = int((rng.randint(280, 1140) + math.cos(t * 1.8 + i * 2) * 35) % 1160)
            d.ellipse((fx - 8, fy - 8, fx + 8, fy + 8), fill=(220, 255, 100))
            d.ellipse((fx - 3, fy - 3, fx + 3, fy + 3), fill=(255, 255, 230))
    elif place in ("kitchen", "table_top"):
        for _ in range(42):
            cx, cy = rng.randint(60, 900), rng.randint(1020, 1360)
            d.ellipse((cx, cy, cx + rng.randint(3, 6), cy + rng.randint(3, 6)), fill=rng.choice([(218, 155, 65), (245, 240, 225), (185, 115, 42)]))
    else:
        for _ in range(36):
            rx, ry = rng.randint(50, 910), rng.randint(1185, 1380)
            d.ellipse((rx, ry, rx + rng.randint(6, 14), ry + rng.randint(4, 9)), fill=(82, 88, 102))

    # 2. Объекты и осыпающиеся частицы в кадре
    if action == "volcano_cutaway":
        if view == "top_down":
            # Камера строго сверху: жерло и кипящий кратер вулкана
            d.ellipse((160, 480, 800, 1120), fill=(78, 64, 62), outline=K, width=8)
            d.ellipse((250, 570, 710, 1030), fill=(115, 48, 32), outline=K, width=6)
            pulse = int(18 * math.sin(t * 5))
            d.ellipse((320 - pulse, 640 - pulse, 640 + pulse, 960 + pulse), fill=(255, 115, 25))
            d.ellipse((380, 700, 580, 900), fill=(255, 215, 65))
        else:
            # Вулкан в разрезе сбоку: конус горы, магматический очаг в недрах, центральное жерло и потоки лавы
            d.polygon([(120, 1180), (410, 460), (550, 460), (840, 1180)], fill=(86, 72, 70), outline=K, width=7)
            # Подземный магматический очаг и жерло в разрезе
            d.ellipse((310, 1020, 650, 1260), fill=(235, 65, 25), outline=(255, 185, 55), width=5)
            d.polygon([(445, 1060), (455, 460), (505, 460), (515, 1060)], fill=(255, 130, 30))
            # Потоки лавы по склонам и вылетающие раскалённые камни
            d.polygon([(410, 460), (320, 760), (355, 780), (435, 490)], fill=(255, 95, 25))
            d.polygon([(550, 460), (645, 790), (610, 810), (525, 490)], fill=(255, 95, 25))
            for bi in range(8):
                bt = (t * 1.4 + bi * 0.25) % 1.0
                bx = int(480 + (bi - 3.5) * 55 * bt)
                by = int(450 - math.sin(bt * math.pi) * 210)
                d.ellipse((bx - 10, by - 10, bx + 10, by + 10), fill=(255, 195, 50))
    elif action == "wild_beast":
        bx = int(580 - prog * 70); by = int(850 + math.sin(t * 4) * 6)
        draw_soft_shadow(im, (bx - 110, 1155, bx + 150, 1200), alpha=95)
        d.rounded_rectangle((bx - 95, by + 65, bx + 135, by + 235), 55, fill=(92, 56, 36), outline=K, width=6)
        for lx in (bx - 65, bx - 15, bx + 55, bx + 100): d.rounded_rectangle((lx, by + 195, lx + 34, by + 310), 14, fill=(78, 46, 28), outline=K, width=5)
        d.ellipse((bx - 155, by + 35, bx - 45, by + 145), fill=(98, 60, 38), outline=K, width=6)
        d.ellipse((bx - 165, by + 85, bx - 125, by + 125), fill=(165, 118, 86))
        d.ellipse((bx - 125, by + 65, bx - 113, by + 77), fill=(255, 220, 80))
    elif action == "burger_build":
        cx = 480
        d.rounded_rectangle((cx - 170, 1085, cx + 170, 1145), 24, fill=(232, 165, 68), outline=K, width=5)
        if prog > 0.2: d.rounded_rectangle((cx - 185, 1055, cx + 185, 1088), 16, fill=(65, 185, 78), outline=K, width=4)
        if prog > 0.4: d.rounded_rectangle((cx - 175, 995, cx + 175, 1058), 24, fill=(118, 62, 42), outline=K, width=5)
        if prog > 0.65: d.pieslice((cx - 170, 875, cx + 170, 1060), 180, 360, fill=(238, 172, 72), outline=K, width=5)
        for i in range(45):
            st_t = (i % 15) * 0.04; tx = rng.randint(320, 640); ty_l = rng.randint(995, 1065)
            if prog > st_t:
                cy = int(760 + min(1.0, (prog - st_t) / 0.35) * (ty_l - 760))
                d.rounded_rectangle((tx - 6, cy - 2, tx + 6, cy + 3), 2, fill=(254, 212, 58))
    elif action == "device_blueprint":
        d.rounded_rectangle((250, 620, 710, 1040), 28, fill=(220, 232, 248), outline="white", width=6)
        for gx, gy, gr, spd in [(410, 790, 72, 3.2), (555, 885, 56, -4.0)]:
            d.ellipse((gx - gr, gy - gr, gx + gr, gy + gr), fill=(95, 165, 238), outline="white", width=4)
            for a_i in range(8):
                ang = t * spd + a_i * (math.pi / 4)
                d.ellipse((int(gx + math.cos(ang)*(gr+10)) - 8, int(gy + math.sin(ang)*(gr+10)) - 8, int(gx + math.cos(ang)*(gr+10)) + 8, int(gy + math.sin(ang)*(gr+10)) + 8), fill="white")
    elif action == "wall_cover":
        d.rounded_rectangle((75, 960, 520, 1190), 16, fill=(115, 122, 136), outline=K, width=6)
    elif action == "phone_112":
        d.rounded_rectangle((600, 760, 770, 1060), 26, fill=(32, 38, 50), outline=K, width=6)
        d.rounded_rectangle((618, 788, 752, 1020), 16, fill=(225, 60, 60))
        d.text((685, 905), "112", font=font(52), fill="white", anchor="mm")

def center(d, y, text, size, fill="white"):
    while d.textlength(text, font(size)) > W - 60 and size > 20: size -= 2
    d.text((W / 2, y), text, font=font(size), fill=fill, anchor="mm", stroke_width=6, stroke_fill="black")

def chunks(words):
    out = [[]]
    for w in words:
        if out[-1] and (len(out[-1]) == 3 or sum(len(x[0]) for x in out[-1]) + len(w[0]) > 18): out.append([])
        out[-1].append(w)
    return out

async def speak(text, path, mood="calm"):
    import edge_tts
    words = []
    rate = "+5%" if mood == "scared" else ("+1%" if mood == "happy" else "-2%")
    clean_t = re.sub(r"\bБПЛА\b", "беспилотник", text, flags=re.I)
    clean_t = re.sub(r"\b112\b", "сто двенадцать", clean_t)
    try:
        with open(path, "wb") as f:
            async for c in edge_tts.Communicate(clean_t, VOICE, rate=rate, boundary="WordBoundary").stream():
                if c["type"] == "audio": f.write(c["data"])
                elif c["type"] == "WordBoundary":
                    words.append((c["text"], c["offset"] / 1e7, (c["offset"] + c["duration"]) / 1e7))
        if words and os.path.exists(path) and os.path.getsize(path) > 300: return words
    except Exception: pass
    from gtts import gTTS
    gTTS(text=clean_t, lang="ru").save(str(path))
    raw = pcm(path); dur = len(raw) / SR
    ws = [w for w in clean_t.split() if w.strip()]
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
        h_type = s.get("hero_type", "guy")
        cam = s.get("cam", "fly_over")
        action = s.get("action", "")
        bg_big = background(place, view, i); groups = chunks(words); dur_s = n / FPS
        for k in range(n):
            while ctrl and ctrl.get("paused") and not ctrl.get("abort"): time.sleep(0.05)
            if ctrl and ctrl.get("abort"): break
            t = k / FPS; prog = min(1.0, t / max(0.1, dur_s))
            ease = 0.5 - 0.5 * math.cos(prog * math.pi)
            im_big = bg_big.copy(); d_big = ImageDraw.Draw(im_big)
            # Сначала рисуем предметы и фон (вулкан, механизмы, столы)
            draw_particles_and_objects(d_big, im_big, place, action, view, t, dur_s, seed=i)
            # Затем НА ПЕРЕДНЕМ ПЛАНЕ (поверх предметов!) проходит рассказчик
            if h_type and h_type != "none" and view != "top_down":
                talk = any(a <= t <= b for _, a, b in words)
                if pose == "run":
                    hx = int(70 + prog * 480)
                elif pose == "walk_front":
                    hx = int(80 + prog * 360)
                else:
                    hx = int(95 - 380 * ((1 - min(t / .30, 1)) ** 3))
                hy = int(690 + (5 * math.sin(t * 10) if pose in ("run", "walk_front") else 0))
                draw_soft_shadow(im_big, (hx + 75, 1180, hx + 305, 1222), alpha=90)
                h_pose = "run" if pose in ("run", "walk_front") else pose
                h = hero(h_type, mood, (1 + (k // 3) % 2 * 2) if talk else 0, k % 80 < 4, pose=h_pose, step=k)
                im_big.paste(h, (hx, hy), h)

            # Явно заметные пролёты камеры (960x1700 -> 720x1280)
            if cam == "follow_hero" or pose == "run":
                zoom, px, py = 1.25, ease, 0.52
            elif cam == "fly_over":
                zoom, px, py = 1.26 - 0.14 * ease, 0.1 + 0.8 * ease, 0.35 + 0.25 * ease
            elif view == "closeup":
                zoom, px, py = 1.22 + 0.10 * ease, 0.5, 0.55
            else:
                zoom, px, py = 1.12 + 0.16 * ease, 0.5, 0.5
            cw, ch = int(W / zoom), int(H / zoom)
            x0 = int((960 - cw) * px); y0 = int((1700 - ch) * py)
            im = im_big.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)
            d = ImageDraw.Draw(im)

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

def run_pipeline(topic_text, uid, prev_data, is_edit, on_step, ctrl):
    out = f"video_{uid}.mp4"
    on_step(0, 1, "Рассуждение", "Анализирую тему, подбираю среду и реальные факты...")
    data = build_scenario(topic_text, prev_data, is_edit, lambda msg: on_step(0, 1, "Рассуждение", msg))
    tot = len(data["scenes"])
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp); scenes = []
        for i, s in enumerate(data["scenes"]):
            while ctrl.get("paused") and not ctrl.get("abort"): time.sleep(0.05)
            if ctrl.get("abort"): raise RuntimeError("ABORTED")
            on_step(i + 1, tot, "Озвучка", f"Озвучка {i + 1}/{tot}: {s['label']}")
            p = tdir / f"{i}.mp3"
            loop = asyncio.new_event_loop(); asyncio.set_event_loop(loop)
            words = loop.run_until_complete(speak(s["text"], p, mood=s.get("mood", "smart"))); loop.close()
            a = np.concatenate([pcm(p), np.zeros(int(.35 * SR), np.float32)])
            n = math.ceil(len(a) / SR * FPS); a = np.pad(a, (0, int(n / FPS * SR) - len(a)))
            scenes.append((s, words, a, n))
        audio = np.concatenate([x[2] for x in scenes]); audio = np.clip(audio + music(len(audio)), -1, 1)
        with wave.open(str(tdir / "a.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((audio * 32767).astype(np.int16).tobytes())
        encode(data, scenes, tdir / "a.wav", out, on_step, ctrl)
    return out, data, len(audio) / SR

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
                def scmd(m): bot.reply_to(m, "Привет! Напиши любую тему (например: «Что делать если на тебя напал медведь» или «Объясни как устроен двигатель»)!")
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
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return
                    is_edit = bool(sess["data"]) and any(w in low for w in ("измени", "исправь", "добавь", "переделай"))
                    if not is_edit and not is_meaningful_request(pt):
                        bot.reply_to(m, "Мне мало материала или запрос непонятен! Пришлите осмысленную тему.")
                        return
                    if sess["working"]: sess["ctrl"]["abort"] = True; time.sleep(0.5)
                    sess["ctrl"] = {"paused": False, "abort": False}; sess["working"] = True
                    st_msg = bot.reply_to(m, "🧠 Рассуждаю над темой...\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~0 мин 30 сек\n\n<i>Анализирую запрос...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id
                    def worker():
                        with GEN_LOCK:
                            vf = None; ts = time.monotonic()
                            st_d = {"h": "🧠 Рассуждаю над темой...", "d": "Анализирую запрос...", "r": 30, "done": False, "last": ""}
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
                                        st_d["r"] = st_d["r"] - 1 if st_d["r"] > 1 else 12
                                    push()
                            threading.Thread(target=tick, daemon=True).start()
                            def on_s(c, tot, lbl, det):
                                st_d["h"] = "🧠 Рассуждаю над темой..." if lbl == "Рассуждение" else (f"🎙 Озвучка {c}/{tot}..." if lbl == "Озвучка" else f"🎨 Отрисовка {c}/{tot}...")
                                st_d["r"] = max(5, (tot - c + 1) * 3); st_d["d"] = det; push()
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
