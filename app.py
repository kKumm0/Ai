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
    stop_w = {"как", "сделать", "сделай", "анимацию", "анимация", "видео", "мульт", "мультик", "про", "о", "об", "тема", "сюжет", "что", "если", "напиши", "создай", "готовить", "приготовить", "приготовь", "выжить", "при", "атаке", "атака", "устроен", "устроена", "устроено", "объясни", "расскажи", "почему", "зачем", "откуда", "работает", "такое", "напал", "перед", "тобой"}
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

def _simplify_for_kid(raw_txt):
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", raw_txt)
    t = re.sub(r"\b(?:является|представляет собой|характеризуется|обусловлен[ао]?|вследствие|посредством|компонент[а-я]*|узл[а-я]*|элемент[а-я]*|структур[а-я]*)\b", "это", t, flags=re.I)
    t = re.sub(r"\s+", " ", t).strip()
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", t) if 12 < len(s.strip()) < 160]
    return " ".join(sents[:3])

def _fetch_wiki_simple(query):
    try:
        clean_q = re.sub(r"^(?:как\s+устроен[ао]?|что\s+такое|расскажи\s+про|объясни|почему|зачем|как\s+работает)\s+", "", query.strip(), flags=re.I).strip()
        s_url = "https://wikipedia.org" + urllib.parse.quote(clean_q) + "&format=json&utf8=1"
        r = requests.get(s_url, headers={"User-Agent": "Mozilla/5.0 (VideoAIStudio)"}, timeout=6)
        hits = r.json().get("query", {}).get("search", [])
        if not hits: return ""
        title = hits[0]["title"]
        e_url = "https://wikipedia.org" + urllib.parse.quote(title) + "&format=json&utf8=1"
        r2 = requests.get(e_url, headers={"User-Agent": "Mozilla/5.0 (VideoAIStudio)"}, timeout=6)
        pages = r2.json().get("query", {}).get("pages", {})
        for pg in pages.values():
            raw = pg.get("extract", "").strip()
            if raw: return _simplify_for_kid(raw)
    except Exception: pass
    return ""

def _ask_free_ai(sys_p, user_p):
    headers = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
    try:
        r = requests.post("https://pollinations.ai", headers=headers,
                          json={"model": "openai", "temperature": 0.65, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_p}]}, timeout=25)
        if r.status_code == 200 and "{" in r.text:
            raw = r.json()["choices"][0]["message"]["content"]
            return json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
    except Exception: pass
    try:
        q = urllib.parse.quote(f"{sys_p}\n\nЗАПРОС: {user_p}")
        r = requests.get(f"https://pollinations.ai{q}?model=openai", headers={"User-Agent": "Mozilla/5.0"}, timeout=25)
        if r.status_code == 200 and "{" in r.text:
            return json.loads(r.text[r.text.find("{"):r.text.rfind("}") + 1])
    except Exception: pass
    return None

def build_scenario(topic_text, prev_data=None, is_edit=False, status_cb=None):
    t = topic_text.lower()
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip() or "Тема"
    subj = re.sub(r"^(?:как\s+устроен[ао]?|что\s+такое|расскажи\s+про|объясни|почему|зачем|как\s+работает|приготовь|приготовить|готовить|рецепт)\s+", "", clean, flags=re.I).strip() or clean

    if is_edit and prev_data:
        extra = re.sub(r"^(?:измени|исправь|поменяй|переделай|добавь|убери)[:\s,-]*", "", topic_text, flags=re.I).strip()
        if extra: prev_data["scenes"][-1]["text"] += f" Важно: {extra}."
        return prev_data

    has_person = any(w in t for w in ("человек", "повар", "герой", "парень", "девушка", "мужчина", "женщина", "люди"))
    food_kw = ("приготовь", "приготовить", "готовить", "рецепт", "сварить", "пожарить", "испечь", "нарезать", "блендер", "еда", "бургер", "пицц", "суп", "салат", "лимонад", "блин", "омлет", "каш", "торт", "паст")
    surv_kw = ("выжить", "спастись", "что делать", "напал", "атак", "пожар", "опасн", "чс", "бпла", "медвед", "волк", "зме", "тонет", "лёд", "лед", "землетряс")

    if any(w in t for w in food_kw): mode = "COOK"
    elif any(w in t for w in surv_kw): mode = "SURVIVAL"
    else: mode = "EXPLAIN"

    if status_cb: status_cb(f"🧠 Думаю над темой «{subj[:30]}»: подбираю простой и понятный рассказ...")
    wiki_facts = _fetch_wiki_simple(subj) if mode == "EXPLAIN" else ""

    sys_p = (
        f"Ты добрый рассказчик с указкой. Режим: {mode}.\n"
        "ГЛАВНОЕ ПРАВИЛО: ОБЪЯСНЯЙ ТАК ПРОСТО И ПОНЯТНО, ЧТОБЫ ПОНЯЛ ДАЖЕ 7-ЛЕТНИЙ РЕБЁНОК!\n"
        "ЗАПРЕЩЕНЫ сложные термины, формулы, сухие фразы из Википедии и слова 'узлы', 'компоненты', 'структура'. Используй простые жизненные сравнения.\n"
        "1. Режим COOK: только продукты с граммами и пошаговая готовка. 'hero_type' строго 'none' (если не просили человека).\n"
        "2. Режим SURVIVAL: начни первую сцену строго со слов 'Представь, что...', затем понятные шаги спасения и запреты.\n"
        "3. Режим EXPLAIN: рассказчик в очках и с указкой ('mood': 'smart', 'pose': 'walk_front') простым детским языком объясняет, как всё работает внутри ('action': 'smart_board' или 'volcano_cutaway').\n"
        "4. 'place': 'kitchen' | 'table_top' | 'volcano' | 'savanna' | 'forest' | 'city' | 'room_to_corridor' | 'workshop'.\n"
        "5. 'view': 'side' | 'top_down' | 'closeup'. 'cam': 'fly_over' | 'follow_hero' | 'zoom_in' | 'pan_right'.\n"
        "6. 'action': 'smart_board' | 'volcano_cutaway' | 'pancake_cook' | 'burger_build' | 'chop_board' | 'blender_mix' | 'take_products' | 'wild_beast' | 'wall_cover' | 'phone_112'.\n"
        "Верни СТРОГО JSON без markdown:\n"
        "{\"scenes\":[{\"label\":\"ШАГ 1\",\"place\":\"workshop\",\"view\":\"side\",\"cam\":\"zoom_in\",\"hero_type\":\"guy\",\"pose\":\"walk_front\",\"action\":\"smart_board\",\"mood\":\"smart\",\"text\":\"...\"}]}"
    )

    user_q = f"Запрос пользователя: {topic_text}" + (f"\nОпорный смысл (перескажи совсем просто, как ребёнку!): {wiki_facts}" if wiki_facts else "")
    data = _ask_free_ai(sys_p, user_q)
    if data and isinstance(data.get("scenes"), list) and len(data["scenes"]) >= 3:
        if mode == "COOK" and not has_person:
            for sc in data["scenes"]: sc["hero_type"] = "none"
        return data

    if mode == "COOK":
        ht = "guy" if has_person else "none"
        return {"scenes": [
            {"label": "БЕРЁМ ПРОДУКТЫ", "place": "kitchen", "view": "side", "cam": "zoom_in", "hero_type": ht, "pose": "stand", "action": "take_products", "mood": "happy",
             "text": f"Достаём свежие продукты в точных пропорциях, чтобы приготовить вкусное блюдо — {subj}."},
            {"label": "ПОДГОТОВКА", "place": "table_top", "view": "top_down", "cam": "pan_right", "hero_type": "none", "pose": "stand", "action": "chop_board", "mood": "calm",
             "text": "Аккуратно нарезаем и смешиваем ингредиенты в правильном порядке, чтобы всё получилось нежным и сочным."},
            {"label": "ГОТОВКА И ПОДАЧА", "place": "kitchen", "view": "closeup", "cam": "zoom_in", "hero_type": ht, "pose": "stand", "action": "burger_build" if "бургер" in t else "pancake_cook", "mood": "happy",
             "text": f"Доводим «{subj}» до румяной готовности и сразу подаём к столу!"}
        ]}

    if mode == "SURVIVAL":
        pl = "savanna" if any(w in t for w in ("африк", "пустын", "саванн")) else ("forest" if any(w in t for w in ("лес", "медвед", "волк", "природ")) else "city")
        act = "wild_beast" if any(w in t for w in ("медвед", "волк", "звер")) else "wall_cover"
        sit = re.sub(r"^(?:что\s+делать[,\s]+если|как\s+(?:мне\s+|нам\s+)?(?:выжить|спастись)(?:\s+если|\s+при)?)\s*", "", clean, flags=re.I).strip() or clean
        return {"scenes": [
            {"label": "СИТУАЦИЯ", "place": pl, "view": "side", "cam": "fly_over", "hero_type": "guy", "pose": "stand", "action": act, "mood": "scared",
             "text": f"Представь, что {sit}! Главное сейчас — не пугаться и сделать правильный первый шаг."},
            {"label": "ЧЕГО ДЕЛАТЬ НЕЛЬЗЯ", "place": pl, "view": "top_down", "cam": "pan_right", "hero_type": "none", "pose": "stand", "action": act, "mood": "calm",
             "text": "Никогда не убегай в панике и не поворачивайся спиной — резкие движения только привлекают опасность."},
            {"label": "КАК СПАСТИСЬ", "place": "room_to_corridor" if pl == "city" else pl, "view": "side", "cam": "follow_hero", "hero_type": "girl", "pose": "run", "action": "wall_cover", "mood": "calm",
             "text": "Спокойно отойди в безопасное укрытие и сразу позвони спасателям по номеру сто двенадцать!"}
        ]}

    pl = "volcano" if "вулкан" in t else ("forest" if any(w in t for w in ("природ", "дерев", "животн", "дожд", "гроз", "облак", "небо")) else "workshop")
    act = "volcano_cutaway" if "вулкан" in t else "smart_board"
    if wiki_facts:
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", wiki_facts) if len(s.strip()) > 12]
        scenes = []
        views = ["side", "closeup", "top_down"]
        for idx_s, s_txt in enumerate(sents[:3]):
            scenes.append({"label": f"ШАГ {idx_s + 1}", "place": pl, "view": views[idx_s % 3], "cam": "zoom_in", "hero_type": "guy" if idx_s != 2 else "girl", "pose": "walk_front", "action": act, "mood": "smart", "text": s_txt})
        return {"scenes": scenes}

    return {"scenes": [
        {"label": "ПРОСТЫМИ СЛОВАМИ", "place": pl, "view": "side", "cam": "zoom_in", "hero_type": "guy", "pose": "walk_front", "action": act, "mood": "smart",
         "text": f"Смотри на указку! Чтобы понять, как работает {subj}, представь простую цепочку: сначала внутри собирается сила или тепло."},
        {"label": "ЧТО ПРОИСХОДИТ ВНУТРИ", "place": pl, "view": "closeup", "cam": "pan_right", "hero_type": "guy", "pose": "walk_front", "action": act, "mood": "smart",
         "text": f"Потом эта сила толкает внутренние части вперёд, как вода толкает колесо мельницы, и запускает весь процесс."},
        {"label": "ВОТ И ВЕСЬ СЕКРЕТ", "place": pl, "view": "top_down", "cam": "zoom_out", "hero_type": "none", "pose": "stand", "action": act, "mood": "smart",
         "text": f"Когда всё срабатывает по очереди, мы видим результат! Вот так просто устроен {subj}."}
    ]}

def draw_soft_shadow(base_im, box, alpha=95):
    sh = Image.new("RGBA", base_im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    x1, y1, x2, y2 = box
    sd.ellipse((x1, y1, x2, y2), fill=(10, 12, 20, alpha))
    sd.ellipse((x1 + 18, y1 + 5, x2 - 18, y2 - 5), fill=(8, 10, 16, alpha + 35))
    base_im.alpha_composite(sh)

def background(place, view, seed):
    BW, BH = 960, 1700
    r = random.Random(seed)
    im = Image.new("RGBA", (BW, BH), (235, 228, 214, 255))
    d = ImageDraw.Draw(im)
    K = (32, 28, 36)
    if view == "top_down":
        if place in ("table_top", "kitchen"):
            d.rectangle((0, 0, BW, BH), fill=(208, 142, 74))
            for tx in range(0, BW, 110): d.line((tx, 0, tx, BH), fill=(176, 112, 50), width=5)
            d.rectangle((55, 250, 310, 505), fill=(235, 85, 95))
            d.ellipse((610, 260, 890, 540), fill=(252, 252, 255), outline=(200, 208, 222), width=6)
        elif place == "volcano": d.rectangle((0, 0, BW, BH), fill=(58, 48, 46))
        elif place == "workshop":
            d.rectangle((0, 0, BW, BH), fill=(28, 68, 118))
            for gx in range(0, BW, 50): d.line((gx, 0, gx, BH), fill=(48, 95, 152), width=2)
        else:
            d.rectangle((0, 0, BW, BH), fill=(68, 82, 74))
            d.rectangle((390, 0, 570, BH), fill=(52, 56, 66))
        return im
    if place in ("kitchen", "table_top"):
        d.rectangle((0, 0, BW, 1180), fill=(246, 240, 224))
        for wy in range(75, 1180, 75): d.line((0, wy, BW, wy), fill=(228, 218, 198), width=2)
        d.rounded_rectangle((35, 360, 255, 1180), 18, fill=(242, 246, 252), outline=K, width=6)
        d.line((35, 660, 255, 660), fill=(185, 195, 210), width=6)
        d.rounded_rectangle((290, 250, 520, 510), 18, fill=(138, 204, 248), outline=(255, 255, 255), width=12)
        d.line((405, 250, 405, 510), fill=(255, 255, 255), width=8)
        d.polygon([(620, 180), (840, 180), (885, 340), (575, 340)], fill=(195, 205, 218), outline=K, width=5)
        d.rounded_rectangle((575, 760, 885, 1180), 14, fill=(235, 240, 248), outline=K, width=6)
        d.rounded_rectangle((610, 845, 850, 1085), 12, fill=(42, 48, 58), outline=K, width=5)
        d.rectangle((0, 1180, BW, BH), fill=(198, 132, 66))
        d.rectangle((0, 1180, BW, 1204), fill=(235, 168, 95))
    elif place == "volcano":
        t_grad = np.linspace(0, 1, 1180)[:, None, None]
        sky = (np.array((28, 24, 42)) * (1 - t_grad) + np.array((115, 52, 46)) * t_grad).repeat(BW, 1).astype("uint8")
        im.paste(Image.fromarray(sky), (0, 0))
        d.rectangle((0, 1180, BW, BH), fill=(48, 40, 44))
    elif place == "savanna":
        d.rectangle((0, 0, BW, 1180), fill=(246, 178, 88))
        d.ellipse((680, 180, 850, 350), fill=(255, 245, 175))
        d.rectangle((690, 720, 720, 1020), fill=(92, 62, 38))
        d.ellipse((550, 650, 860, 745), fill=(72, 118, 54))
        d.rectangle((0, 1180, BW, BH), fill=(198, 128, 56))
    elif place == "workshop":
        d.rectangle((0, 0, BW, 1180), fill=(36, 46, 66))
        for gx in range(70, BW - 70, 65): d.line((gx, 240, gx, 950), fill=(52, 66, 92), width=2)
        d.rectangle((0, 1180, BW, BH), fill=(115, 92, 68))
    elif place == "room_to_corridor":
        d.rectangle((0, 0, 480, 1180), fill=(228, 222, 206))
        d.rectangle((465, 190, 515, 1180), fill=(72, 78, 92))
        d.rectangle((515, 0, BW, 1180), fill=(195, 202, 214))
        d.rectangle((0, 1180, BW, BH), fill=(145, 110, 75))
    elif place == "forest":
        d.rectangle((0, 0, BW, 1180), fill=(48, 98, 128))
        for x in range(-30, BW + 60, 105):
            y = r.randint(520, 760); d.rectangle((x - 10, 1000, x + 10, 1180), fill=(62, 44, 36))
            for k in range(3): d.polygon([(x, y + k * 95), (x - 90 - k * 16, y + 190 + k * 100), (x + 90 + k * 16, y + 190 + k * 100)], fill=(24, 78 + k * 10, 66))
        d.rectangle((0, 1180, BW, BH), fill=(38, 74, 52))
    else:
        d.rectangle((0, 0, BW, 1180), fill=(20, 28, 62))
        for x in range(-20, BW, 125):
            y = r.randint(440, 780); d.rectangle((x, y, x + 112, 1180), fill=(16, 22, 46))
        d.rectangle((0, 1180, BW, BH), fill=(38, 44, 66))
    return im

@lru_cache(128)
def hero(hero_type, mood, mouth, blink, pose="stand", step=0):
    S = 2; im = Image.new("RGBA", (380 * S, 520 * S)); d = ImageDraw.Draw(im)
    K, skin = (30, 22, 28), (248, 196, 154)
    styles = {"guy": {"shirt": (48, 138, 102), "pants": (48, 60, 96), "hair": (132, 76, 40)}, "girl": {"shirt": (215, 75, 95), "pants": (55, 55, 75), "hair": (65, 42, 32)}}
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
    if mood == "smart":
        box(d.ellipse, (68, 300, 108, 410), st["shirt"])
        d.line((258 * S, 315 * S, 325 * S, 225 * S), fill=K, width=36 * S)
        d.line((258 * S, 315 * S, 325 * S, 225 * S), fill=st["shirt"], width=24 * S)
        box(d.ellipse, (310, 205, 342, 238), skin)
        # Учебная указка с красным наконечником в руке рассказчика!
        d.line((326 * S, 220 * S, 378 * S, 55 * S), fill=(185, 125, 62), width=10 * S)
        d.ellipse((370 * S, 44 * S, 386 * S, 62 * S), fill=(235, 55, 55), outline=K, width=2 * S)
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
        for gx in (132, 228): d.rounded_rectangle(((gx - 36) * S, (138 + dy) * S, (gx + 36) * S, (208 + dy) * S), 10 * S, outline=(20, 22, 30), width=7 * S)
        d.line((168 * S, (170 + dy) * S, 192 * S, (170 + dy) * S), fill=(20, 22, 30), width=7 * S)
    tilt = {"scared": 16, "happy": -5, "calm": 0, "smart": -4}.get(mood, 0)
    for x, s in ((132, 1), (228, -1)): d.line(((x - 25) * S, (132 + dy + tilt * s / 2) * S, (x + 25) * S, (132 + dy - tilt * s / 2) * S), fill=K, width=7 * S)
    if mouth: box(d.ellipse, (158, 222 + dy, 202, 222 + dy + 14 * mouth), (110, 30, 40), width=4 * S)
    elif mood in ("happy", "smart"): d.arc((145 * S, (200 + dy) * S, 215 * S, (250 + dy) * S), 20, 160, fill=K, width=6 * S)
    else: d.line((160 * S, (240 + dy) * S, 200 * S, (240 + dy) * S), fill=K, width=6 * S)
    return im.resize((380, 520), Image.LANCZOS)

def draw_particles_and_objects(d, im, place, action, view, t, dur, seed):
    prog = min(1.0, t / max(0.1, dur))
    K = (25, 22, 30)
    if action == "smart_board":
        draw_soft_shadow(im, (180, 1050, 780, 1110), alpha=105)
        d.rounded_rectangle((200, 540, 760, 1065), 34, fill=(38, 86, 62), outline=(165, 110, 55), width=12)
        d.line((280, 760, 680, 760), fill=(255, 225, 95), width=10)
        ix = int(280 + ((t * 1.2) % 1.0) * 400)
        d.ellipse((ix - 18, 742, ix + 18, 778), fill=(255, 110, 65), outline="white", width=4)
        for bx, col, lbl_n in [(280, (75, 165, 245), "1"), (480, (245, 165, 55), "2"), (680, (85, 215, 125), "3")]:
            d.ellipse((bx - 52, 830, bx + 52, 934), fill=col, outline="white", width=5)
            d.text((bx, 882), lbl_n, font=font(44), fill="white", anchor="mm")
    elif action == "volcano_cutaway":
        draw_soft_shadow(im, (80, 1145, 880, 1215), alpha=110)
        d.polygon([(110, 1180), (415, 440), (480, 440), (480, 1180)], fill=(96, 80, 78))
        d.polygon([(480, 440), (545, 440), (850, 1180), (480, 1180)], fill=(66, 54, 54))
        d.polygon([(110, 1180), (415, 440), (545, 440), (850, 1180)], outline=K, width=7)
        d.ellipse((300, 1010, 660, 1250), fill=(235, 62, 22), outline=(255, 195, 65), width=6)
        d.polygon([(442, 1050), (455, 440), (505, 440), (518, 1050)], fill=(255, 135, 32))
    elif action == "pancake_cook":
        d.ellipse((630, 725, 830, 765), fill=(45, 145, 255))
        d.rounded_rectangle((615, 705, 845, 745), 14, fill=(42, 46, 56), outline=K, width=5)
        by = -int(abs(math.sin(t * 4)) * 110)
        d.ellipse((635, 692 + by, 825, 722 + by), fill=(238, 172, 65), outline=K, width=4)
        draw_soft_shadow(im, (270, 1145, 560, 1205), alpha=95)
        d.ellipse((280, 1125, 550, 1195), fill=(252, 252, 255), outline=(200, 208, 222), width=5)
        for ly in range(7): d.ellipse((315, 1137 - ly * 12, 515, 1173 - ly * 12), fill=(236, 168, 58), outline=(185, 115, 30), width=3)
    elif action == "burger_build":
        cx = 520
        draw_soft_shadow(im, (cx - 185, 1135, cx + 185, 1195), alpha=100)
        d.rounded_rectangle((cx - 170, 1085, cx + 170, 1145), 24, fill=(232, 165, 68), outline=K, width=5)
        if prog > 0.2: d.rounded_rectangle((cx - 185, 1055, cx + 185, 1088), 16, fill=(65, 185, 78), outline=K, width=4)
        if prog > 0.4: d.rounded_rectangle((cx - 175, 995, cx + 175, 1058), 24, fill=(118, 62, 42), outline=K, width=5)
        if prog > 0.65: d.pieslice((cx - 170, 875, cx + 170, 1060), 180, 360, fill=(238, 172, 72), outline=K, width=5)
    elif action == "chop_board":
        by = 650 if view == "top_down" else 980
        d.rounded_rectangle((280, by, 760, by + 180), 24, fill=(232, 182, 120), outline=K, width=5)
        for sx in (360, 450, 540): d.ellipse((sx - 34, by + 55, sx + 34, by + 125), fill=(235, 65, 58), outline=(255, 210, 200), width=5)
    elif action == "take_products":
        draw_soft_shadow(im, (260, 1145, 690, 1205), alpha=90)
        d.rounded_rectangle((285, 930, 385, 1175), 22, fill=(225, 245, 255), outline=K, width=5)
        d.rounded_rectangle((535, 965, 665, 1175), 18, fill=(242, 226, 192), outline=K, width=5)
    elif action == "wild_beast":
        bx = int(580 - prog * 70); by = int(850 + math.sin(t * 4) * 6)
        draw_soft_shadow(im, (bx - 110, 1155, bx + 150, 1200), alpha=95)
        d.rounded_rectangle((bx - 95, by + 65, bx + 135, by + 235), 55, fill=(92, 56, 36), outline=K, width=6)
        d.ellipse((bx - 155, by + 35, bx - 45, by + 145), fill=(98, 60, 38), outline=K, width=6)
    elif action == "wall_cover":
        d.rounded_rectangle((75, 960, 520, 1190), 16, fill=(115, 122, 136), outline=K, width=6)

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
    rate = "+4%" if mood == "scared" else ("+0%" if mood == "happy" else "-2%")
    clean_t = re.sub(r"\bБПЛА\b", "беспилотник", re.sub(r"\b112\b", "сто двенадцать", text), flags=re.I)
    min_dur = max(1.2, len(clean_t.split()) * 0.28)
    try:
        with open(path, "wb") as f:
            async for c in edge_tts.Communicate(clean_t, VOICE, rate=rate, boundary="WordBoundary").stream():
                if c["type"] == "audio": f.write(c["data"])
                elif c["type"] == "WordBoundary": words.append((c["text"], c["offset"] / 1e7, (c["offset"] + c["duration"]) / 1e7))
        if words and os.path.exists(path) and os.path.getsize(path) > 500 and len(pcm(path)) / SR >= min_dur: return words
    except Exception: pass
    from gtts import gTTS
    gTTS(text=clean_t, lang="ru").save(str(path))
    dur = len(pcm(path)) / SR; words = []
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
        place, view = s.get("place", "city"), s.get("view", "side")
        mood = s.get("mood") if s.get("mood") in ("calm", "scared", "happy", "smart") else "smart"
        pose, h_type, cam, action = s.get("pose", "stand"), s.get("hero_type", "guy"), s.get("cam", "fly_over"), s.get("action", "")
        bg_big = background(place, view, i); groups = chunks(words); dur_s = n / FPS
        for k in range(n):
            while ctrl and ctrl.get("paused") and not ctrl.get("abort"): time.sleep(0.05)
            if ctrl and ctrl.get("abort"): break
            t = k / FPS; prog = min(1.0, t / max(0.1, dur_s)); ease = 0.5 - 0.5 * math.cos(prog * math.pi)
            im_big = bg_big.copy(); d_big = ImageDraw.Draw(im_big)
            draw_particles_and_objects(d_big, im_big, place, action, view, t, dur_s, seed=i)
            if h_type and h_type != "none" and view != "top_down":
                talk = any(a <= t <= b for _, a, b in words)
                hx = int(75 + prog * 440) if pose in ("run", "walk_front") else int(95 - 380 * ((1 - min(t / .30, 1)) ** 3))
                hy = int(690 + (5 * math.sin(t * 10) if pose in ("run", "walk_front") else 0))
                draw_soft_shadow(im_big, (hx + 75, 1180, hx + 305, 1222), alpha=95)
                h = hero(h_type, mood, (1 + (k // 3) % 2 * 2) if talk else 0, k % 80 < 4, pose="run" if pose in ("run", "walk_front") else pose, step=k)
                im_big.paste(h, (hx, hy), h)
            if cam == "follow_hero" or pose == "run": zoom, px, py = 1.25, ease, 0.52
            elif cam == "fly_over": zoom, px, py = 1.26 - 0.14 * ease, 0.1 + 0.8 * ease, 0.35 + 0.25 * ease
            elif view == "closeup": zoom, px, py = 1.22 + 0.10 * ease, 0.5, 0.55
            else: zoom, px, py = 1.12 + 0.16 * ease, 0.5, 0.5
            cw, ch = int(W / zoom), int(H / zoom)
            im = im_big.crop((int((960 - cw) * px), int((1700 - ch) * py), int((960 - cw) * px) + cw, int((1700 - ch) * py) + ch)).resize((W, H), Image.LANCZOS)
            d = ImageDraw.Draw(im)
            label = s.get("label", "").upper()
            if label:
                half = d.textlength(label, font(30)) / 2 + 26
                d.rounded_rectangle((W / 2 - half, 68, W / 2 + half, 124), 16, fill=(225, 45, 60), outline="white", width=4)
                center(d, 96, label, 30)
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
    on_step(0, 1, "Рассуждение", "Думаю над темой...")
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
                bot = telebot.TeleBot(TG_TOKEN, threaded=True, num_threads=4); bot.remove_webhook()
                @bot.message_handler(commands=["start"])
                def scmd(m): bot.reply_to(m, "Привет! Напиши любую тему: расскажу простым языком с указкой, приготовлю блюдо или покажу, как выжить!")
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
                        if sess["working"]: sess["ctrl"]["abort"] = True; sess["ctrl"]["paused"] = False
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
                                    if not sess["ctrl"]["paused"]: st_d["r"] = st_d["r"] - 1 if st_d["r"] > 1 else 12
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
