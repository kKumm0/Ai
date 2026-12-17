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

def _ask_free_ai(sys_p, user_p):
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Content-Type": "application/json"}
    for _ in range(2):
        try:
            r = requests.post("https://pollinations.ai", headers=headers,
                              json={"model": "openai", "temperature": 0.65, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_p}]}, timeout=25)
            if r.status_code == 200 and "{" in r.text:
                raw = r.json()["choices"][0]["message"]["content"]
                return json.loads(raw[raw.find("{"):raw.rfind("}") + 1])
        except Exception:
            time.sleep(1.0)
    try:
        q = urllib.parse.quote(f"{sys_p}\n\nЗАПРОС: {user_p}")
        r = requests.get("https://pollinations.ai" + q + "?model=openai", headers={"User-Agent": "Mozilla/5.0"}, timeout=25)
        if r.status_code == 200 and "{" in r.text:
            return json.loads(r.text[r.text.find("{"):r.text.rfind("}") + 1])
    except Exception:
        pass
    return None

def _extract_clean_topic(raw_text):
    t = re.sub(r"^(?:сделай|создай|напиши|сгенерируй)\s+(?:2[дd]\s+)?(?:анимаци[юя]|видео|ролик|мульт(?:ик)?)\s*(?:про|о|об|на\s+тему)?\s*", "", raw_text.strip(), flags=re.I)
    t = re.sub(r"^(?:расскажи\s+про|расскажи|объясни|покажи)\s+", "", t, flags=re.I)
    subj = re.sub(r"^(?:как\s+(?:можно\s+)?(?:приготовить|готовить|сделать|выжить\s+при|выжить\s+в|выжить\s+без|выжить|спастись\s+при|спастись)|что\s+делать[,\s]+если|как\s+устроен[ао]?|как\s+работает|почему|зачем|что\s+такое)\s+", "", t, flags=re.I).strip()
    return t.strip(" .!?"), (subj.strip(" .!?") or t.strip(" .!?"))

def build_scenario(topic_text, prev_data=None, is_edit=False, status_cb=None):
    t = topic_text.lower()
    clean_phrase, subj = _extract_clean_topic(topic_text)

    if is_edit and prev_data:
        extra = re.sub(r"^(?:измени|исправь|поменяй|переделай|добавь|убери)[:\s,-]*", "", topic_text, flags=re.I).strip()
        if extra: prev_data["scenes"][-1]["text"] += f" Важно: {extra}."
        return prev_data

    has_person = any(w in t for w in ("человек", "повар", "герой", "парень", "девушка", "мужчина", "женщина", "люди"))
    food_kw = ("приготовь", "приготовить", "готовить", "рецепт", "сварить", "пожарить", "испечь", "нарезать", "блендер", "еда", "напиток", "сок", "чай", "кофе", "смузи", "коктейль", "суп", "салат", "каш", "торт", "десерт", "блюдо")
    surv_kw = ("выжить", "спастись", "что делать", "напал", "атак", "пожар", "опасн", "чс", "угроз", "тонет", "заблуд")

    if any(w in t for w in food_kw): mode = "COOK"
    elif any(w in t for w in surv_kw): mode = "SURVIVAL"
    else: mode = "EXPLAIN"

    if status_cb: status_cb(f"📋 Анализирую «{subj[:30]}» и составляю план из 5–6 сцен...")

    sys_p = (
        f"Ты универсальный AI-режиссёр обучающих 2D-анимаций. Режим: {mode}.\n"
        "ПРАВИЛА:\n"
        "1. Пользователь может придумать ЛЮБУЮ тему. Сам определи её суть, среду, объекты, точные цифры и реальные советы. Сделай 5–6 сцен.\n"
        "2. НИКОГДА не вставляй слова 'сделай', 'анимацию', 'как готовить' внутрь фраз диктора. Говори живым, понятным даже ребёнку языком.\n"
        "3. Для каждой сцены придумай короткий верхний стикер 'badge' (до 20 символов).\n"
        "4. 'place': 'kitchen' | 'table_top' | 'festive_dark' | 'classroom' | 'space_world' | 'nature_world' | 'savanna' | 'forest' | 'city' | 'room_to_corridor' | 'shelter' | 'workshop'.\n"
        "5. 'view': 'side' | 'top_down' | 'closeup'. 'cam': 'fly_over' | 'follow_hero' | 'zoom_in' | 'zoom_out' | 'pan_right'.\n"
        "6. 'hero_type': 'none' (для еды без запроса человека) | 'guy' | 'girl' | 'rescuer'. 'pose': 'point_board' | 'walk_front' | 'stand' | 'run' | 'duck'.\n"
        "7. 'action': 'drink_ingredients' | 'bake_ingredients' | 'chop_board' | 'blender_mix' | 'drink_pitcher' | 'pan_cook' | 'burger_build' | 'board_diagram' | 'black_hole' | 'volcano_real' | 'real_world_phenomenon' | 'threat_sky' | 'wild_beast' | 'wall_cover' | 'phone_112'.\n"
        "Верни СТРОГО JSON без markdown:\n"
        "{\"scenes\":[{\"badge\":\"СТИКЕР\",\"place\":\"classroom\",\"view\":\"side\",\"cam\":\"zoom_in\",\"hero_type\":\"guy\",\"pose\":\"point_board\",\"action\":\"board_diagram\",\"mood\":\"smart\",\"text\":\"...\"}]}"
    )

    data = _ask_free_ai(sys_p, f"Создай 5-6 уникальных сцен с реальными фактами и действиями по запросу: {topic_text}")
    if data and isinstance(data.get("scenes"), list) and len(data["scenes"]) >= 4:
        if mode == "COOK" and not has_person:
            for sc in data["scenes"]: sc["hero_type"] = "none"
        return data

    # Нейтральный универсальный каркас без зашитых примеров на случай полного отключения сети
    if mode == "COOK":
        ht = "guy" if has_person else "none"
        is_liquid = any(w in t for w in ("напиток", "сок", "чай", "кофе", "смузи", "коктейль", "вода", "морс", "лимонад"))
        act_ing = "drink_ingredients" if is_liquid else "bake_ingredients"
        act_fin = "drink_pitcher" if is_liquid else "pan_cook"
        return {"scenes": [
            {"badge": "РЕЦЕПТ ⏱", "place": "kitchen", "view": "side", "cam": "zoom_in", "hero_type": ht, "pose": "stand", "action": act_fin, "mood": "happy",
             "text": f"Сейчас покажу, как шаг за шагом приготовить {subj} из доступных свежих продуктов."},
            {"badge": "ИНГРЕДИЕНТЫ 1/4", "place": "kitchen", "view": "side", "cam": "zoom_in", "hero_type": ht, "pose": "stand", "action": act_ing, "mood": "happy",
             "text": f"Подготавливаем основу и свежие добавки в точных граммах, чтобы вкус «{subj}» получился сбалансированным."},
            {"badge": "ПОДГОТОВКА 2/4", "place": "table_top", "view": "top_down", "cam": "pan_right", "hero_type": "none", "pose": "stand", "action": "chop_board", "mood": "calm",
             "text": "На разделочной доске аккуратно нарезаем и очищаем ингредиенты ровными частями."},
            {"badge": "СМЕШИВАНИЕ 3/4", "place": "kitchen", "view": "closeup", "cam": "zoom_in", "hero_type": ht, "pose": "stand", "action": act_fin, "mood": "happy",
             "text": "Соединяем подготовленные компоненты в правильной последовательности до нужной консистенции."},
            {"badge": "ГОТОВО! 🤤", "place": "festive_dark", "view": "closeup", "cam": "zoom_out", "hero_type": "none", "pose": "stand", "action": act_fin, "mood": "happy",
             "text": f"Подаём готовый «{subj}» к столу — получается свежо, ароматно и вкусно!"}
        ]}

    if mode == "SURVIVAL":
        sit = re.sub(r"^(?:как\s+выжить\s+(?:при|в|без)?|что\s+делать[,\s]+если)\s*", "", clean_phrase, flags=re.I).strip() or clean_phrase
        return {"scenes": [
            {"badge": "СИТУАЦИЯ ⚠️", "place": "city", "view": "side", "cam": "fly_over", "hero_type": "guy", "pose": "stand", "action": "wall_cover", "mood": "scared",
             "text": f"Представь, что ты столкнулся с опасной ситуацией: {sit}! Главное сейчас — не паниковать."},
            {"badge": "СОВЕТ 1 · ОЦЕНКА", "place": "city", "view": "side", "cam": "zoom_in", "hero_type": "guy", "pose": "duck", "action": "wall_cover", "mood": "scared",
             "text": "Сразу остановись, оцени, откуда исходит угроза, и займи безопасную позицию за надёжной преградой."},
            {"badge": "СОВЕТ 2 · ЗАПРЕТЫ", "place": "city", "view": "top_down", "cam": "pan_right", "hero_type": "none", "pose": "stand", "action": "wall_cover", "mood": "calm",
             "text": "Никогда не беги сломя голову в толпе, не подходи к источнику риска и не совершай резких необдуманных действий."},
            {"badge": "СОВЕТ 3 · УКРЫТИЕ", "place": "room_to_corridor", "view": "side", "cam": "follow_hero", "hero_type": "girl", "pose": "run", "action": "wall_cover", "mood": "calm",
             "text": "Перейди в защищённое место, прикрой голову и жизненно важные органы, оставаясь начеку."},
            {"badge": "СОВЕТ 4 · ВЫЗОВ 112", "place": "shelter", "view": "closeup", "cam": "zoom_out", "hero_type": "rescuer", "pose": "stand", "action": "phone_112", "mood": "happy",
             "text": "Как только окажешься в безопасности, набери сто двенадцать, сообщи точное место и дождись помощи!"}
        ]}

    return {"scenes": [
        {"badge": "СХЕМА НА ДОСКЕ", "place": "classroom", "view": "side", "cam": "zoom_in", "hero_type": "guy", "pose": "point_board", "action": "board_diagram", "mood": "smart",
         "text": f"Сейчас простыми словами разберёмся, как устроено явление «{subj}» и с чего всё начинается."},
        {"badge": "В РЕАЛЬНОМ МИРЕ", "place": "nature_world", "view": "side", "cam": "fly_over", "hero_type": "guy", "pose": "walk_front", "action": "real_world_phenomenon", "mood": "smart",
         "text": f"Перенесёмся в реальную среду: здесь видно, как скрытая внутри энергия или сила начинает расти."},
        {"badge": "ЧТО ПРОИСХОДИТ ВНУТРИ", "place": "nature_world", "view": "closeup", "cam": "zoom_in", "hero_type": "none", "pose": "stand", "action": "real_world_phenomenon", "mood": "smart",
         "text": "Когда внутреннее напряжение достигает предела, процесс вырывается наружу и меняет всё вокруг."},
        {"badge": "ВОЗВРАТ К ДОСКЕ", "place": "classroom", "view": "side", "cam": "pan_right", "hero_type": "guy", "pose": "point_board", "action": "board_diagram", "mood": "smart",
         "text": "Вернёмся к нашей доске: теперь на схеме понятно, как внутренняя причина связана с внешним результатом."},
        {"badge": "ГЛАВНЫЙ ВЫВОД 💡", "place": "classroom", "view": "closeup", "cam": "zoom_out", "hero_type": "girl", "pose": "point_board", "action": "board_diagram", "mood": "smart",
         "text": f"Вот так логично и последовательно работает «{subj}» в реальной жизни!"}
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
    elif place == "space_world":
        d.rectangle((0, 0, BW, BH), fill=(10, 12, 28))
        d.ellipse((140, 260, 820, 940), fill=(26, 22, 58))
        for _ in range(85):
            sx, sy = r.randint(20, BW - 20), r.randint(40, BH - 40)
            sz = r.randint(2, 5)
            d.ellipse((sx, sy, sx + sz, sy + sz), fill=(245, 248, 255))
    elif place == "festive_dark":
        d.rectangle((0, 0, BW, 1180), fill=(18, 16, 38))
        for _ in range(35):
            bx, by, br = r.randint(40, BW - 40), r.randint(80, 1100), r.randint(14, 38)
            d.ellipse((bx - br, by - br, bx + br, by + br), fill=(48, 42, 82))
        d.rectangle((0, 1180, BW, BH), fill=(244, 238, 224))
        for tx in range(0, BW, 110): d.line((tx, 1180, tx, BH), fill=(225, 216, 198), width=4)
    elif place == "classroom":
        d.rectangle((0, 0, BW, 1180), fill=(236, 240, 230))
        d.rectangle((0, 1180, BW, BH), fill=(182, 142, 92))
    elif place == "nature_world":
        t_grad = np.linspace(0, 1, 1180)[:, None, None]
        sky = (np.array((42, 78, 138)) * (1 - t_grad) + np.array((158, 198, 238)) * t_grad).repeat(BW, 1).astype("uint8")
        im.paste(Image.fromarray(sky), (0, 0))
        d.polygon([(0, 1180), (220, 820), (520, 1180)], fill=(72, 96, 84))
        d.polygon([(460, 1180), (740, 790), (960, 1180)], fill=(58, 82, 72))
        d.rectangle((0, 1180, BW, BH), fill=(52, 88, 56))
    elif place in ("volcano", "workshop"):
        # Светлая учебная аудитория / лаборатория, где справа висит большая доска
        d.rectangle((0, 0, BW, 1180), fill=(234, 238, 228))
        d.rectangle((0, 1180, BW, BH), fill=(182, 142, 92))
    elif place == "savanna":
        d.rectangle((0, 0, BW, 1180), fill=(246, 178, 88))
        d.ellipse((680, 180, 850, 350), fill=(255, 245, 175))
        d.rectangle((0, 1180, BW, BH), fill=(198, 128, 56))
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
def hero(hero_type, mood, mouth, blink, pose="stand", step=0, ptr_phase=0):
    S = 2; im = Image.new("RGBA", (440 * S, 520 * S)); d = ImageDraw.Draw(im)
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
    if mood == "smart" or pose == "point_board":
        # Герой спокойно стоит у доски и плавно водит длинной указкой по рисунку на доске!
        box(d.ellipse, (68, 300, 108, 410), st["shirt"])
        hand_y = int(245 + math.sin(ptr_phase * 0.4) * 35)
        tip_y = int(120 + math.sin(ptr_phase * 0.4) * 85)
        d.line((258 * S, 315 * S, 320 * S, hand_y * S), fill=K, width=36 * S)
        d.line((258 * S, 315 * S, 320 * S, hand_y * S), fill=st["shirt"], width=24 * S)
        box(d.ellipse, (305, hand_y - 16, 338, hand_y + 16), skin)
        d.line((322 * S, hand_y * S, 430 * S, tip_y * S), fill=(185, 125, 62), width=9 * S)
        d.ellipse((422 * S, (tip_y - 8) * S, 438 * S, (tip_y + 8) * S), fill=(235, 55, 55), outline=K, width=2 * S)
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
    return im.resize((440, 520), Image.LANCZOS)

def draw_particles_and_objects(d, im, place, action, view, t, dur, seed):
    prog = min(1.0, t / max(0.1, dur))
    K = (25, 22, 30)
    if action in ("board_volcano", "volcano_cutaway", "board_diagram", "smart_board", "inside_process"):
        # Учебная доска в классе, по которой рассказчик водит указкой
        draw_soft_shadow(im, (330, 290, 920, 930), alpha=80)
        d.rounded_rectangle((340, 280, 910, 910), 22, fill=(34, 82, 58), outline=(155, 102, 50), width=14)
        # Схема разреза с ядром/источником внизу, каналом подъёма и выходом энергии наверху
        d.polygon([(420, 840), (585, 460), (665, 460), (830, 840)], fill=(96, 78, 76), outline=(240, 245, 240), width=4)
        pulse = int(10 * math.sin(t * 5))
        d.ellipse((525 - pulse, 745 - pulse, 725 + pulse, 860 + pulse), fill=(245, 78, 28), outline=(255, 215, 75), width=4)
        d.polygon([(608, 760), (614, 460), (636, 460), (642, 760)], fill=(255, 155, 40))
        d.line((420, 560, 580, 560), fill=(255, 225, 95), width=6)
        d.line((670, 510, 830, 510), fill=(135, 225, 255), width=6)
        d.text((485, 535), "ДАВЛЕНИЕ", font=font(18), fill=(255, 225, 95), anchor="mm")
        d.text((760, 485), "ВЫХОД", font=font(18), fill=(135, 225, 255), anchor="mm")
    elif action in ("real_world_phenomenon", "volcano_real"):
        # Живой объёмный объект в реальном мире (гора/вулкан/явление с тенью, разрезом недр, потоками и выбросом)
        draw_soft_shadow(im, (140, 1145, 860, 1215), alpha=110)
        d.polygon([(160, 1180), (435, 450), (500, 450), (500, 1180)], fill=(102, 84, 80))
        d.polygon([(500, 450), (565, 450), (840, 1180), (500, 1180)], fill=(70, 56, 56))
        d.polygon([(160, 1180), (435, 450), (565, 450), (840, 1180)], outline=K, width=7)
        d.ellipse((340, 1020, 660, 1240), fill=(238, 68, 24), outline=(255, 200, 65), width=6)
        d.polygon([(462, 1050), (475, 450), (525, 450), (538, 1050)], fill=(255, 140, 35))
        d.polygon([(435, 450), (335, 790), (372, 810), (460, 480)], fill=(255, 95, 25))
        d.polygon([(565, 450), (670, 810), (632, 830), (540, 480)], fill=(255, 95, 25))
        for bi in range(10):
            bt = (t * 1.5 + bi * 0.22) % 1.0
            bx = int(500 + (bi - 4.5) * 60 * bt)
            by = int(440 - math.sin(bt * math.pi) * 230)
            d.ellipse((bx - 11, by - 11, bx + 11, by + 11), fill=(255, 195, 50))
    elif action == "chop_board":
        # Разделочная доска с тенью, нарезанными дольками и анимированным шеф-ножом
        by = 620 if view == "top_down" else 940
        draw_soft_shadow(im, (215, by + 185, 755, by + 235), alpha=95)
        d.rounded_rectangle((225, by, 745, by + 210), 26, fill=(226, 174, 112), outline=K, width=6)
        for sx in (315, 405, 495, 585):
            d.ellipse((sx - 38, by + 68, sx + 38, by + 144), fill=(254, 218, 42), outline="white", width=5)
            d.line((sx - 26, by + 106, sx + 26, by + 106), fill="white", width=3)
            d.line((sx, by + 80, sx, by + 132), fill="white", width=3)
        kx = int(380 + math.sin(t * 6.5) * 110)
        ky = int(by + 10 + abs(math.cos(t * 6.5)) * 55)
        d.polygon([(kx, ky), (kx + 165, ky), (kx + 165, ky + 52), (kx + 25, ky + 52)], fill=(220, 230, 244), outline=K, width=5)
        d.rounded_rectangle((kx + 165, ky + 8, kx + 260, ky + 38), 10, fill=(45, 50, 62), outline=K, width=5)
    elif action == "drink_pitcher":
        # Стеклянный кувшин с напитком, дольками цитруса, мятой, льдом и соломинкой
        draw_soft_shadow(im, (330, 1140, 640, 1205), alpha=100)
        d.rounded_rectangle((365, 680, 595, 1175), 34, fill=(235, 248, 255, 215), outline=K, width=6)
        d.rounded_rectangle((375, 795, 585, 1165), 26, fill=(254, 232, 82))
        d.rounded_rectangle((595, 765, 642, 955), 20, outline=K, width=7)
        for lx, ly in [(430, 910), (525, 980), (445, 1075)]:
            d.ellipse((lx - 32, ly - 26, lx + 32, ly + 26), fill=(255, 205, 30), outline="white", width=4)
        for ix, iy in [(485, 860), (425, 1005), (520, 1095)]:
            d.rounded_rectangle((ix - 18, iy - 18, ix + 18, iy + 18), 6, fill=(225, 248, 255, 220), outline="white", width=3)
        d.ellipse((460, 775, 515, 805), fill=(52, 185, 78), outline=K, width=3)
        d.line((515, 615, 455, 1085), fill=(235, 65, 75), width=12)
    elif action == "pan_cook":
        d.ellipse((630, 725, 830, 765), fill=(45, 145, 255))
        d.rounded_rectangle((615, 705, 845, 745), 14, fill=(42, 46, 56), outline=K, width=5)
        d.ellipse((640, 688, 820, 718), fill=(195, 115, 55), outline=K, width=4)
    elif action == "pancake_cook":
        d.ellipse((630, 725, 830, 765), fill=(45, 145, 255))
        d.rounded_rectangle((615, 705, 845, 745), 14, fill=(42, 46, 56), outline=K, width=5)
        by = -int(abs(math.sin(t * 4)) * 110)
        d.ellipse((635, 692 + by, 825, 722 + by), fill=(238, 172, 65), outline=K, width=4)
        draw_soft_shadow(im, (270, 1145, 560, 1205), alpha=95)
        d.ellipse((280, 1125, 550, 1195), fill=(252, 252, 255), outline=(200, 208, 222), width=5)
        for ly in range(7): d.ellipse((315, 1137 - ly * 12, 515, 1173 - ly * 12), fill=(236, 168, 58), outline=(185, 115, 30), width=3)
    elif action == "blender_mix":
        by = 660 if view == "top_down" else 920
        draw_soft_shadow(im, (360, by + 235, 600, by + 275), alpha=90)
        d.rounded_rectangle((380, by + 130, 580, by + 260), 22, fill=(58, 65, 78), outline=K, width=6)
        d.polygon([(395, by - 120), (565, by - 120), (540, by + 130), (420, by + 130)], fill=(225, 245, 255, 215), outline=K, width=6)
        d.polygon([(405, by - 40), (555, by - 40), (535, by + 124), (425, by + 124)], fill=(254, 225, 85))
    elif action == "burger_build":
        cx = 520
        draw_soft_shadow(im, (cx - 185, 1135, cx + 185, 1195), alpha=100)
        d.rounded_rectangle((cx - 170, 1085, cx + 170, 1145), 24, fill=(232, 165, 68), outline=K, width=5)
        if prog > 0.2: d.rounded_rectangle((cx - 185, 1055, cx + 185, 1088), 16, fill=(65, 185, 78), outline=K, width=4)
        if prog > 0.4: d.rounded_rectangle((cx - 175, 995, cx + 175, 1058), 24, fill=(118, 62, 42), outline=K, width=5)
        if prog > 0.65: d.pieslice((cx - 170, 875, cx + 170, 1060), 180, 360, fill=(238, 172, 72), outline=K, width=5)
    elif action == "black_hole":
        # Чёрная дыра в космосе: яркий аккреционный диск, горизонт событий и затягиваемые частицы света
        cx, cy = 500, 680
        d.ellipse((cx - 310, cy - 110, cx + 310, cy + 110), fill=(255, 145, 35), outline=(255, 225, 95), width=8)
        d.ellipse((cx - 230, cy - 80, cx + 230, cy + 80), fill=(255, 205, 65))
        d.ellipse((cx - 125, cy - 125, cx + 125, cy + 125), fill=(5, 6, 12), outline=(255, 185, 55), width=6)
        for pi in range(14):
            ang = t * 2.5 + pi * (math.pi / 7)
            rad = 155 + (pi % 4) * 35
            px, py = int(cx + math.cos(ang) * rad), int(cy + math.sin(ang) * (rad * 0.45))
            d.ellipse((px - 6, py - 6, px + 6, py + 6), fill=(255, 240, 150))
    elif action == "threat_sky":
        # Летящий БПЛА (квадрокоптер с вращающимися винтами и мигающим красным маячком) в небе
        ux = int(740 - prog * 480)
        uy = int(340 + math.sin(t * 6) * 20)
        d.line((ux - 95, uy, ux + 95, uy), fill=(45, 52, 65), width=12)
        d.rounded_rectangle((ux - 44, uy - 16, ux + 44, uy + 22), 12, fill=(65, 75, 92), outline=K, width=5)
        for rx in (ux - 88, ux + 88):
            rw = int(34 + 20 * math.sin(t * 45))
            d.line((rx - rw, uy - 14, rx + rw, uy - 14), fill=(220, 235, 250), width=6)
        d.ellipse((ux - 10, uy + 4, ux + 10, uy + 24), fill=(255, 40, 40) if int(t * 6) % 2 == 0 else (90, 20, 20))
    elif action == "drink_ingredients":
        # Ингредиенты строго для напитка/лимонада (бутылка воды, лимоны, сахар, мята — никакой муки и молока!)
        draw_soft_shadow(im, (250, 1145, 740, 1205), alpha=95)
        d.rounded_rectangle((270, 885, 385, 1175), 22, fill=(210, 242, 255), outline=K, width=5)
        d.rectangle((302, 845, 353, 885), fill=(48, 148, 238), outline=K, width=4)
        d.rectangle((278, 985, 377, 1045), fill=(48, 148, 238))
        d.text((327, 1015), "ВОДА 1Л", font=font(18), fill="white", anchor="mm")
        for lx, ly in [(445, 1125), (520, 1125), (482, 1070)]:
            d.ellipse((lx - 36, ly - 28, lx + 36, ly + 28), fill=(254, 218, 42), outline=K, width=4)
        d.rounded_rectangle((585, 975, 715, 1175), 16, fill=(255, 255, 255), outline=K, width=5)
        d.text((650, 1075), "САХАР 100г", font=font(17), fill=K, anchor="mm")
        d.ellipse((610, 935, 690, 970), fill=(52, 185, 78), outline=K, width=3)
    elif action in ("bake_ingredients", "take_products"):
        # Продукты на столе с ЧЁТКИМИ ПОДПИСЯМИ на упаковках (МОЛОКО, МУКА 200г, САХАР) + яйца!
        draw_soft_shadow(im, (250, 1145, 740, 1205), alpha=95)
        # Бутылка молока с надписью МОЛОКО
        d.rounded_rectangle((270, 900, 385, 1175), 22, fill=(235, 248, 255), outline=K, width=5)
        d.rectangle((302, 860, 353, 900), fill=(68, 152, 235), outline=K, width=4)
        d.rectangle((278, 995, 377, 1055), fill=(68, 152, 235))
        d.text((327, 1025), "МОЛОКО", font=font(18), fill="white", anchor="mm")
        # Пакет муки с надписью МУКА 200г
        d.rounded_rectangle((560, 930, 715, 1175), 18, fill=(248, 236, 208), outline=K, width=5)
        d.rectangle((572, 1005, 703, 1075), fill=(225, 75, 65))
        d.text((637, 1040), "МУКА 200г", font=font(20), fill="white", anchor="mm")
        # Банка сахара с надписью САХАР
        d.rounded_rectangle((415, 975, 530, 1105), 14, fill=(255, 255, 255), outline=K, width=4)
        d.text((472, 1040), "САХАР", font=font(18), fill=K, anchor="mm")
        # Яйца на столе
        d.ellipse((415, 1118, 468, 1175), fill=(245, 215, 175), outline=K, width=4)
        d.ellipse((475, 1118, 528, 1175), fill=(245, 215, 175), outline=K, width=4)
    elif action == "pancake_cook":
        d.ellipse((630, 725, 830, 765), fill=(45, 145, 255))
        d.rounded_rectangle((615, 705, 845, 745), 14, fill=(42, 46, 56), outline=K, width=5)
        by = -int(abs(math.sin(t * 4)) * 110)
        d.ellipse((635, 692 + by, 825, 722 + by), fill=(238, 172, 65), outline=K, width=4)
        draw_soft_shadow(im, (270, 1145, 560, 1205), alpha=95)
        d.ellipse((280, 1125, 550, 1195), fill=(252, 252, 255), outline=(200, 208, 222), width=5)
        for ly in range(7): d.ellipse((315, 1137 - ly * 12, 515, 1173 - ly * 12), fill=(236, 168, 58), outline=(185, 115, 30), width=3)
    elif action == "blender_mix":
        by = 660 if view == "top_down" else 920
        draw_soft_shadow(im, (360, by + 235, 600, by + 275), alpha=90)
        d.rounded_rectangle((380, by + 130, 580, by + 260), 22, fill=(58, 65, 78), outline=K, width=6)
        d.polygon([(395, by - 120), (565, by - 120), (540, by + 130), (420, by + 130)], fill=(225, 245, 255, 215), outline=K, width=6)
        d.polygon([(405, by - 40), (555, by - 40), (535, by + 124), (425, by + 124)], fill=(254, 225, 85))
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
    rate = "+6%" if mood == "scared" else ("+3%" if mood == "happy" else "-1%")
    pitch = "+3Hz" if mood == "scared" else ("+2Hz" if mood == "happy" else "+0Hz")
    clean_t = re.sub(r"\bБПЛА\b", "беспилотник", re.sub(r"\b112\b", "сто двенадцать", text), flags=re.I)
    for attempt in range(4):
        try:
            words = []
            with open(path, "wb") as f:
                async for c in edge_tts.Communicate(clean_t, VOICE, rate=rate, pitch=pitch, boundary="WordBoundary").stream():
                    if c["type"] == "audio": f.write(c["data"])
                    elif c["type"] == "WordBoundary":
                        words.append((c["text"], c["offset"] / 1e7, (c["offset"] + c["duration"]) / 1e7))
            if words and os.path.exists(path) and os.path.getsize(path) > 500:
                return words
        except Exception:
            await asyncio.sleep(1.2)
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

def render_scene_frame(s, i, k, n, words, bg_big, groups, done, total):
    place, view = s.get("place", "city"), s.get("view", "side")
    mood = s.get("mood") if s.get("mood") in ("calm", "scared", "happy", "smart") else "smart"
    pose, h_type, cam, action = s.get("pose", "stand"), s.get("hero_type", "guy"), s.get("cam", "zoom_in"), s.get("action", "")
    dur_s = n / FPS; t = k / FPS; prog = min(1.0, t / max(0.1, dur_s)); ease = 0.5 - 0.5 * math.cos(prog * math.pi)
    im_big = bg_big.copy(); d_big = ImageDraw.Draw(im_big)
    draw_particles_and_objects(d_big, im_big, place, action, view, t, dur_s, seed=i)
    if h_type and h_type != "none" and view != "top_down":
        talk = any(a <= t <= b for _, a, b in words)
        if pose in ("run", "walk_front"):
            hx = int(70 + prog * 430)
            hy = int(690 + 5 * math.sin(t * 10))
        else:
            hx = 55
            hy = 690
        draw_soft_shadow(im_big, (hx + 75, 1180, hx + 305, 1222), alpha=95)
        h_pose = "run" if pose in ("run", "walk_front") else pose
        h = hero(h_type, mood, (1 + (k // 3) % 2 * 2) if talk else 0, k % 80 < 4, pose=h_pose, step=k, ptr_phase=k if talk else 0)
        im_big.paste(h, (hx, hy), h)
    if cam == "follow_hero" or pose == "run": zoom, px, py = 1.25, ease, 0.52
    elif cam == "fly_over": zoom, px, py = 1.24 - 0.12 * ease, 0.2 + 0.6 * ease, 0.40 + 0.18 * ease
    elif view == "closeup": zoom, px, py = 1.20 + 0.08 * ease, 0.55, 0.52
    else: zoom, px, py = 1.10 + 0.12 * ease, 0.5, 0.5
    cw, ch = int(W / zoom), int(H / zoom)
    im = im_big.crop((int((960 - cw) * px), int((1700 - ch) * py), int((960 - cw) * px) + cw, int((1700 - ch) * py) + ch)).resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    badge = s.get("badge", "").strip().upper()
    if badge:
        bw = d.textlength(badge, font(30)) + 54
        bx1, bx2 = int(W / 2 - bw / 2), int(W / 2 + bw / 2)
        d.rounded_rectangle((bx1 + 5, 78, bx2 + 5, 138), 18, fill=(20, 22, 30))
        d.rounded_rectangle((bx1, 72, bx2, 132), 18, fill=(255, 214, 60), outline=(25, 22, 30), width=5)
        d.text((W / 2, 102), badge, font=font(30), fill=(25, 22, 30), anchor="mm")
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
    return im.convert("RGB").tobytes()

def run_pipeline(topic_text, uid, prev_data, is_edit, on_step, ctrl):
    out = f"video_{uid}.mp4"
    # ЭТАП 1: ПЛАН
    on_step(0, 1, "План", "Составляю пошаговый план ролика...")
    data = build_scenario(topic_text, prev_data, is_edit, lambda msg: on_step(0, 1, "План", msg))
    tot = len(data["scenes"])
    plan_txt = " -> ".join(s.get("label", f"Сцена {k}") for k, s in enumerate(data["scenes"], 1))
    on_step(1, 1, "План", f"План готов: {plan_txt}")
    time.sleep(0.8)

    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        # ЭТАП 2: РИСОВАНИЕ СЦЕН
        bgs = []
        for i, s in enumerate(data["scenes"]):
            while ctrl.get("paused") and not ctrl.get("abort"): time.sleep(0.05)
            if ctrl.get("abort"): raise RuntimeError("ABORTED")
            on_step(i + 1, tot, "Рисование", f"Рисую сцену {i + 1}/{tot}: {s.get('label', '')}")
            bgs.append(background(s.get("place", "city"), s.get("view", "side"), i))
            time.sleep(0.2)

        # ЭТАП 3: ОЗВУЧКА СЦЕН
        scenes = []
        for i, s in enumerate(data["scenes"]):
            while ctrl.get("paused") and not ctrl.get("abort"): time.sleep(0.05)
            if ctrl.get("abort"): raise RuntimeError("ABORTED")
            on_step(i + 1, tot, "Озвучка", f"Озвучиваю сцену {i + 1}/{tot}: {s.get('label', '')}")
            p = tdir / f"{i}.mp3"
            loop = asyncio.new_event_loop(); asyncio.set_event_loop(loop)
            words = loop.run_until_complete(speak(s["text"], p, mood=s.get("mood", "smart"))); loop.close()
            a = np.concatenate([pcm(p), np.zeros(int(.35 * SR), np.float32)])
            n = math.ceil(len(a) / SR * FPS); a = np.pad(a, (0, int(n / FPS * SR) - len(a)))
            scenes.append((s, words, a, n, bgs[i]))

        audio = np.concatenate([x[2] for x in scenes]); audio = np.clip(audio + music(len(audio)), -1, 1)
        with wave.open(str(tdir / "a.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((audio * 32767).astype(np.int16).tobytes())

        # ЭТАП 4: ФИНАЛЬНАЯ СБОРКА
        on_step(tot, tot, "Сборка", "Склеиваю кадры и звук в видео...")
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", str(tdir / "a.wav"), "-c:v", "libx264", "-preset", "veryfast", "-threads", "1", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", "-shortest", str(out)], stdin=subprocess.PIPE)
        total_f = sum(x[3] for x in scenes); done_f = 0
        for i, (s, words, _, n, bg_big) in enumerate(scenes):
            groups = chunks(words)
            for k in range(n):
                while ctrl.get("paused") and not ctrl.get("abort"): time.sleep(0.05)
                if ctrl.get("abort"): break
                ff.stdin.write(render_scene_frame(s, i, k, n, words, bg_big, groups, done_f, total_f))
            done_f += n
        ff.stdin.close()
        if ff.wait() and not (ctrl and ctrl.get("abort")): raise RuntimeError("ffmpeg error")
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
                def scmd(m): bot.reply_to(m, "Привет! Напиши любую тему: объясню у доски с указкой, приготовлю блюдо с точными шагами или покажу, как выжить!")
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
                                st_d["h"] = "📋 Составляю план..." if lbl == "План" else (f"🎨 Рисую сцену {c}/{tot}..." if lbl == "Рисование" else (f"🎙 Озвучиваю сцену {c}/{tot}..." if lbl == "Озвучка" else "🎬 Финальная сборка..."))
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
