import os, re, json, time, math, html, asyncio, textwrap, random, threading, subprocess, urllib.request, requests, telebot, edge_tts
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
if not hasattr(Image, "ANTIALIAS"): Image.ANTIALIAS = Image.LANCZOS
from moviepy.editor import VideoClip, AudioFileClip, concatenate_videoclips

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
GEN_LOCK = threading.Lock()
GLOBAL_SESSIONS = {}
SPEED_FILE = "speed_stats.json"

BOY_NAMES = ["Артём", "Дима", "Кирилл", "Егор", "Денис", "Никита", "Лёша", "Илья", "Рома", "Влад", "Тимур", "Костя", "Андрей", "Миша"]
GIRL_NAMES = ["Катя", "Маша", "Даша", "Соня", "Лиза", "Вика", "Алина", "Полина", "Ксюша", "Настя", "Лера", "Милана", "Аня", "Юля"]

STRESS_FIXES = {
    "иллюминатор": "иллюмина́тор", "иллюминаторе": "иллюмина́торе", "прилунились": "прилуни́лись",
    "невесомости": "невесо́мости", "отсчет": "отсчёт", "звезды": "звёзды", "звезд": "звёзд",
    "елка": "ёлка", "елку": "ёлку", "елке": "ёлке", "елочка": "ёлочка", "огоньки": "огоньки́",
    "скафандры": "скафа́ндры", "приборы": "прибо́ры", "кратеры": "кра́теры", "космос": "ко́смос",
    "ракета": "раке́та", "посадка": "поса́дка", "двигатели": "дви́гатели", "путешествие": "путеше́ствие",
    "ингредиенты": "ингредие́нты", "сковородка": "сковоро́дка", "духовка": "духо́вка"
}

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7!")

@st.cache_resource
def load_direct_silero():
    try:
        import torch
        model_path = "v4_ru.pt"
        if not os.path.exists(model_path) or os.path.getsize(model_path) < 1000000:
            urllib.request.urlretrieve("https://silero.ai", model_path)
        imp = torch.package.PackageImporter(model_path)
        model = imp.load_pickle("tts_models", "model")
        model.to(torch.device("cpu"))
        return model
    except Exception as e:
        print("Silero direct load:", e)
        return None

def fix_russian_stress(text):
    res = text
    for k, v in STRESS_FIXES.items():
        res = re.sub(rf"\b{k}\b", v, res, flags=re.I)
    return res

def get_avg_step_time():
    if os.path.exists(SPEED_FILE):
        try: return float(json.load(open(SPEED_FILE)).get("sec_per_step", 1.8))
        except Exception: pass
    return 1.8

def save_avg_step_time(val):
    try: json.dump({"sec_per_step": round(val, 2)}, open(SPEED_FILE, "w"))
    except Exception: pass

def is_meaningful_request(text):
    clean = re.sub(r"[^а-яёa-z0-9\s]", " ", text.lower()).strip()
    words = [w for w in clean.split() if len(w) >= 2]
    if len(words) < 2: return False
    vowels = set("аеёиоуыэюяaeiouy")
    valid = [w for w in words if any(c in vowels for c in w) and not re.search(r"(.)\1{3,}", w) and not re.search(r"[бвгджзйклмнпрстфхцчшщ]{5,}", w)]
    return len(valid) >= 2

def extract_characters(text):
    for pat in [r"(?:персонажи|герои|имена)[:\s-]+([^\n\.]+)", r"дети\s+[\"«]?([А-ЯЁа-яё]+\s+и\s+[А-ЯЁа-яё]+)"]:
        m = re.search(pat, text, flags=re.I)
        if m:
            names = [n.strip(" \"'«».,!?:;") for n in re.split(r"[,и&/]+", m.group(1)) if len(n.strip(" \"'«».,!?:;")) >= 2]
            if len(names) >= 2: return names[0].capitalize(), names[1].capitalize()
            if len(names) == 1: return names[0].capitalize(), random.choice(GIRL_NAMES)
    return random.choice(BOY_NAMES), random.choice(GIRL_NAMES)

def make_reference_voice(text, voice_style, is_girl, out):
    spoken = fix_russian_stress(text)
    silero = load_direct_silero()
    if silero is not None:
        try:
            if is_girl or voice_style == "girl": sp, af = "baya", "atempo=0.97"
            elif voice_style == "deep_boy": sp, af = "aidar", "asetrate=48000*0.94,aresample=48000,atempo=1.01"
            elif voice_style == "narrator": sp, af = "eugene", "atempo=0.98"
            else: sp, af = "aidar", "asetrate=48000*1.03,aresample=48000,atempo=0.98"
            wav_tmp = out + "_sil.wav"
            silero.save_wav(text=spoken, speaker=sp, sample_rate=48000, audio_path=wav_tmp)
            if os.path.exists(wav_tmp) and os.path.getsize(wav_tmp) > 500:
                subprocess.run(["ffmpeg", "-y", "-i", wav_tmp, "-af", af, "-c:a", "libmp3lame", "-q:a", "2", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                os.remove(wav_tmp)
                if os.path.exists(out) and os.path.getsize(out) > 200: return
        except Exception: pass

    from gtts import gTTS
    raw = out + "_gtts.mp3"
    gTTS(text=text, lang="ru").save(raw)
    af = "atempo=0.95" if (is_girl or voice_style == "girl") else "asetrate=24000*0.88,aresample=24000,atempo=1.08"
    subprocess.run(["ffmpeg", "-y", "-i", raw, "-af", af, "-c:a", "libmp3lame", "-q:a", "2", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if os.path.exists(raw): os.remove(raw)

def detect_scene_location(text):
    t = text.lower()
    if any(w in t for w in ("готов", "рецепт", "кухн", "пицц", "блин", "торт", "еда", "варит", "жарит", "тест", "вкусн", "печь", "суп", "салат")):
        return "kitchen"
    if any(w in t for w in ("школ", "урок", "класс", "учител", "парт", "экзамен", "контрольн", "доск")):
        return "school"
    if any(w in t for w in ("космос", "ракет", "лун", "планет", "звезд", "орбит", "космонавт")):
        return "space"
    if any(w in t for w in ("нов", "год", "ёлк", "елк", "снег", "подарк", "зима")):
        return "new_year"
    if any(w in t for w in ("лес", "поход", "природ", "парк", "улиц", "прогулк", "пикник")):
        return "nature"
    return "room"

def build_script(topic_text, prev_scenes=None, is_edit=False):
    c1, c2 = extract_characters(topic_text)
    if is_edit and prev_scenes:
        for sc in prev_scenes: sc["text"] = f"{sc['text']} {topic_text}"
        return prev_scenes, c1, c2

    loc = detect_scene_location(topic_text)
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+2\s*д\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:|персонажи\s*:)", " ", topic_text, flags=re.I)
    clean = re.sub(r"\s+", " ", clean).strip()

    if loc == "kitchen":
        return [
            {"time": "ШАГ 1 · НА КУХНЕ", "speaker": c1, "voice_style": "narrator", "scene_type": "kitchen", "badge": "ГОТОВИМ ВМЕСТЕ",
             "text": f"{c2}, мы уже на кухне! Все продукты на столе, фартуки надеты — начинаем готовить: {clean[:55]}!"},
            {"time": "ШАГ 2 · ПРОЦЕСС", "speaker": c2, "voice_style": "girl", "scene_type": "kitchen", "badge": "СМЕШИВАЕМ И ЖАРИМ",
             "text": f"Смотри, как аппетитно поднимается пар над плитой! Главное — всё аккуратно перемешать и не торопиться."},
            {"time": "ШАГ 3 · ПОДАЧА", "speaker": c1, "voice_style": "active_boy", "scene_type": "kitchen", "badge": "БЛЮДО ГОТОВО!",
             "text": f"Аромат на всю кухню! Выкладываем на тарелку и зовём всех пробовать!"}
        ], c1, c2

    if loc == "space":
        return [
            {"time": "ЭТАП 1 · В КАБИНЕ", "speaker": c1, "voice_style": "narrator", "scene_type": "cabin_prep", "badge": "ПРОВЕРКА СИСТЕМ",
             "text": f"{c2}, приборы в норме, скафандры проверены. Через секунду начинается наш полёт!"},
            {"time": "ЭТАП 2 · СТАРТ", "speaker": c2, "voice_style": "girl", "scene_type": "launchpad", "badge": "ПОЕХАЛИ!",
             "text": f"Двигатели на полную мощность! Три, два, один — ракета отрывается от Земли!"},
            {"time": "ЭТАП 3 · ИЛЛЮМИНАТОР", "speaker": c1, "voice_style": "active_boy", "scene_type": "porthole_view", "badge": "ВИД НА ЛУНУ",
             "text": f"Посмотри в иллюминатор, {c2}! Там светится огромная Луна, а вдалеке видна наша голубая Земля!"},
            {"time": "ЭТАП 4 · НА ЛУНЕ", "speaker": c2, "voice_style": "girl", "scene_type": "moon_landing", "badge": "ПЕРВЫЙ ШАГ",
             "text": f"Мы прилунились! Каждый шаг здесь ощущается словно лёгкий полёт в невесомости!"}
        ], c1, c2

    if loc == "school":
        return [
            {"time": "УРОК · В КЛАССЕ", "speaker": c1, "voice_style": "active_boy", "scene_type": "school", "badge": "ШКОЛЬНЫЙ ДЕНЬ",
             "text": f"{c2}, звонок уже прозвенел, а на доске новая тема: {clean[:55]}!"},
            {"time": "У ДОСКИ", "speaker": c2, "voice_style": "girl", "scene_type": "school", "badge": "РЕШАЕМ ЗАДАЧУ",
             "text": f"Смотри, всё оказалось намного проще, чем мы думали! Сейчас всё разберём по шагам!"}
        ], c1, c2

    if loc == "new_year":
        return [
            {"time": "ЗИМНИЙ ВЕЧЕР", "speaker": c1, "voice_style": "narrator", "scene_type": "new_year", "badge": "СКОРО НОВЫЙ ГОД",
             "text": f"{c2}, за окном кружится снег, а в комнате пора зажигать огоньки на нашей ёлке!"},
            {"time": "ПОДАРКИ", "speaker": c2, "voice_style": "girl", "scene_type": "new_year", "badge": "С ПРАЗДНИКОМ!",
             "text": f"Гирлянда светится, и под ёлкой уже лежат подарки! Самый волшебный вечер!"}
        ], c1, c2

    parts = [p.strip() for p in re.split(r"[\n\.!?]+", clean) if len(p.strip()) > 3]
    s1 = parts[0] if parts else clean
    return [
        {"time": "СЦЕНА 1 · НАЧАЛО", "speaker": c1, "voice_style": "narrator", "scene_type": loc, "badge": "НАЧАЛО ИСТОРИИ",
         "text": f"Всё началось в обычный день: {s1[:65]}."},
        {"time": "СЦЕНА 2 · ДЕЙСТВИЕ", "speaker": c2, "voice_style": "girl", "scene_type": loc, "badge": "РАЗВИТИЕ",
         "text": f"{c1}, посмотри, как интересно всё складывается! Давай действовать вместе!"},
        {"time": "СЦЕНА 3 · ФИНАЛ", "speaker": c1, "voice_style": "active_boy", "scene_type": loc, "badge": "ОТЛИЧНЫЙ ИТОГ",
         "text": f"У нас всё получилось, {c2}! Отличная получилась история!"}
    ], c1, c2

def draw_human_character(d, cx, fy, top_col, pants_col, hair_col, is_girl, t, talk=False, walk=False, scale=1.0):
    s = scale
    step = math.sin(t * 7.0) * 14 * s if walk else 0
    bob = abs(math.sin(t * 7.0)) * 5 * s if walk else abs(math.sin(t * 2.2)) * 2 * s
    fy = int(fy - bob)

    # Мягкая тень на полу
    d.ellipse([cx - int(34*s), fy - int(6*s), cx + int(34*s), fy + int(8*s)], fill=(12, 16, 28))

    # Джинсы/брюки (бедро + голень с коленом) и кроссовки
    for side in (-1, 1):
        hip_x = cx + int(side * 12 * s)
        hip_y = fy - int(68 * s)
        foot_x = cx + int(side * 14 * s + side * step)
        foot_y = fy - int(8 * s)
        knee_x = (hip_x + foot_x) // 2 + int(side * 3 * s)
        knee_y = (hip_y + foot_y) // 2
        d.line([hip_x, hip_y, knee_x, knee_y], fill=pants_col, width=max(5, int(14 * s)))
        d.line([knee_x, knee_y, foot_x, foot_y], fill=pants_col, width=max(5, int(13 * s)))
        # Кроссовки с белой подошвой
        d.rounded_rectangle([foot_x - int(11*s), foot_y - int(8*s), foot_x + int(15*s), foot_y + int(5*s)], radius=int(5*s), fill=(45, 52, 72))
        d.line([foot_x - int(10*s), foot_y + int(4*s), foot_x + int(14*s), foot_y + int(4*s)], fill=(240, 244, 250), width=max(2, int(3*s)))

    # Торс с плечами и кофтой/рубашкой
    d.polygon([
        (cx - int(27*s), fy - int(132*s)),
        (cx + int(27*s), fy - int(132*s)),
        (cx + int(23*s), fy - int(64*s)),
        (cx - int(23*s), fy - int(64*s))
    ], fill=top_col)
    d.rounded_rectangle([cx - int(29*s), fy - int(136*s), cx + int(29*s), fy - int(110*s)], radius=int(14*s), fill=top_col)

    # Руки с плечом, локтем и ладонью
    gest = math.sin(t * 6.0) * 16 * s if talk else math.sin(t * 2.5) * 4 * s
    for side in (-1, 1):
        sh_x = cx + int(side * 28 * s)
        sh_y = fy - int(124 * s)
        el_x = cx + int(side * 38 * s)
        el_y = fy - int(94 * s)
        ha_x = cx + int(side * 34 * s)
        ha_y = fy - int(68 * s) - (int(gest) if side == 1 else -int(gest * 0.4))
        d.line([sh_x, sh_y, el_x, el_y], fill=top_col, width=max(4, int(11 * s)))
        d.line([el_x, el_y, ha_x, ha_y], fill=top_col, width=max(4, int(10 * s)))
        d.ellipse([ha_x - int(6*s), ha_y - int(6*s), ha_x + int(6*s), ha_y + int(6*s)], fill=(242, 204, 176))

    # Шея
    d.rectangle([cx - int(8*s), fy - int(146*s), cx + int(8*s), fy - int(132*s)], fill=(230, 188, 160))

    # Задняя часть волос для девочки
    if is_girl:
        d.rounded_rectangle([cx - int(28*s), fy - int(185*s), cx + int(28*s), fy - int(130*s)], radius=int(18*s), fill=hair_col)

    # Естественная овальная голова и уши
    d.ellipse([cx - int(27*s), fy - int(172*s), cx - int(20*s), fy - int(158*s)], fill=(235, 194, 166))
    d.ellipse([cx + int(20*s), fy - int(172*s), cx + int(27*s), fy - int(158*s)], fill=(235, 194, 166))
    d.ellipse([cx - int(24*s), fy - int(192*s), cx + int(24*s), fy - int(140*s)], fill=(242, 204, 176))

    # Объёмная причёска сверху с чёлкой
    d.pieslice([cx - int(26*s), fy - int(196*s), cx + int(26*s), fy - int(156*s)], start=175, end=365, fill=hair_col)
    d.polygon([(cx - int(18*s), fy - int(180*s)), (cx - int(4*s), fy - int(172*s)), (cx + int(12*s), fy - int(182*s)), (cx, fy - int(192*s))], fill=hair_col)

    # Глаза, брови, нос и живой рот
    for side in (-1, 1):
        ex = cx + int(side * 9 * s)
        ey = fy - int(166 * s)
        d.arc([ex - int(6*s), ey - int(10*s), ex + int(6*s), ey - int(4*s)], start=190, end=350, fill=hair_col, width=max(1, int(2*s)))
        d.ellipse([ex - int(4*s), ey - int(4*s), ex + int(4*s), ey + int(4*s)], fill=(255, 255, 255))
        d.ellipse([ex - int(2*s), ey - int(2*s), ex + int(2*s), ey + int(2*s)], fill=(30, 40, 60))
    d.line([cx, fy - int(163*s), cx - int(2*s), fy - int(156*s)], fill=(210, 168, 140), width=max(1, int(2*s)))
    if talk and int(t * 7) % 2 == 0:
        d.ellipse([cx - int(6*s), fy - int(151*s), cx + int(6*s), fy - int(143*s)], fill=(190, 70, 80))
    else:
        d.arc([cx - int(7*s), fy - int(153*s), cx + int(7*s), fy - int(145*s)], start=15, end=165, fill=(120, 65, 65), width=max(1, int(2*s)))

def make_animated_2d_clip(sc, dur, c1, c2):
    import numpy as np
    W, H = 720, 1280
    sc_type = sc.get("scene_type", "room")
    t_lbl = sc.get("time", "")
    badge = sc.get("badge", "")
    spk = sc.get("speaker", c1)
    text = sc.get("text", "")
    is_c1 = (spk.lower() == c1.lower())
    words = text.split()

    rng = random.Random(hash(text) & 0xFFFF)
    stars = [(rng.randint(15, W - 15), rng.randint(20, 820), rng.randint(2, 5), rng.uniform(0, 6.28)) for _ in range(60)]

    try:
        f_badge = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
        f_time = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 25)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 46)
        f_ui = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    except:
        f_badge = f_time = f_sub = f_ui = ImageFont.load_default()

    def render_frame(t):
        img = Image.new("RGB", (W, H), (22, 30, 50))
        d = ImageDraw.Draw(img)
        floor_y = 875
        d.rectangle([0, floor_y, W, H], fill=(14, 18, 30))

        if sc_type == "kitchen":
            # Уютная кухня: тёплые стены, навесные шкафчики, вытяжка, плита, сковородка с паром и столешница
            d.rectangle([0, 0, W, floor_y], fill=(242, 232, 212))
            d.rectangle([0, floor_y - 25, W, floor_y], fill=(175, 130, 85))
            # Верхние шкафы и вытяжка
            d.rounded_rectangle([40, 210, 250, 390], radius=12, fill=(195, 145, 95), outline=(140, 98, 58), width=4)
            d.rounded_rectangle([470, 210, 680, 390], radius=12, fill=(195, 145, 95), outline=(140, 98, 58), width=4)
            d.polygon([(310, 210), (410, 210), (445, 360), (275, 360)], fill=(180, 190, 205), outline=(110, 120, 135))
            # Нижняя кухонная тумба и плита
            d.rectangle([50, 630, W - 50, floor_y], fill=(215, 165, 110), outline=(145, 100, 60), width=4)
            d.rectangle([45, 615, W - 45, 635], fill=(245, 245, 250))
            d.rectangle([285, 635, 435, 860], fill=(55, 62, 78))
            d.rounded_rectangle([305, 690, 415, 800], radius=10, fill=(255, 155, 55))
            # Сковородка на плите и поднимающийся пар
            d.rectangle([305, 598, 415, 615], fill=(40, 45, 55))
            d.line([415, 605, 465, 595], fill=(40, 45, 55), width=7)
            for s_i in range(4):
                sy_s = 585 - int((t * 45 + s_i * 22) % 85)
                sx_s = 335 + s_i * 18 + int(math.sin(t * 4 + s_i) * 8)
                d.ellipse([sx_s - 6, sy_s - 6, sx_s + 6, sy_s + 6], fill=(255, 255, 255))
            # Герои на кухне
            draw_human_character(d, 175, floor_y, (55, 130, 235), (42, 54, 82), (75, 50, 32), False, t, talk=is_c1, walk=False, scale=1.08)
            draw_human_character(d, 555, floor_y, (235, 95, 145), (48, 58, 86), (195, 105, 45), True, t, talk=not is_c1, walk=False, scale=1.08)

        elif sc_type == "school":
            d.rectangle([0, 0, W, floor_y], fill=(235, 238, 228))
            d.rounded_rectangle([110, 240, W - 110, 520], radius=14, fill=(38, 92, 62), outline=(145, 98, 55), width=10)
            d.text((360, 375), "2 + 2 = 4   А Б В", fill=(240, 245, 240), font=f_badge, anchor="mm")
            draw_human_character(d, 220, floor_y, (55, 130, 235), (42, 54, 82), (75, 50, 32), False, t, talk=is_c1, walk=False, scale=1.1)
            draw_human_character(d, 500, floor_y, (235, 95, 145), (48, 58, 86), (195, 105, 45), True, t, talk=not is_c1, walk=False, scale=1.1)

        elif sc_type == "porthole_view":
            d.rectangle([0, 0, W, floor_y], fill=(34, 42, 64))
            px, py, pr = 360, 430, 215
            d.ellipse([px - pr - 22, py - pr - 22, px + pr + 22, py + pr + 22], fill=(75, 88, 118), outline=(25, 30, 45), width=6)
            d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(8, 12, 26))
            for sx, sy, sr, ph in stars[:30]:
                if (sx - px)**2 + (sy - py)**2 < (pr - 15)**2:
                    d.ellipse([sx, sy, sx + sr, sy + sr], fill=(240, 245, 255))
            mx = int(px + 55 - (t / max(0.1, dur)) * 45)
            my = int(py - 20 + math.sin(t * 1.5) * 10)
            d.ellipse([mx - 95, my - 95, mx + 95, my + 95], fill=(215, 220, 232))
            for cx_m, cy_m, cr_m in [(mx - 30, my - 25, 22), (mx + 25, my + 15, 28), (mx - 10, my + 40, 16)]:
                d.ellipse([cx_m - cr_m, cy_m - cr_m, cx_m + cr_m, cy_m + cr_m], fill=(175, 182, 198))
            d.ellipse([px - 165, py + 75, px - 65, py + 175], fill=(45, 135, 235))
            draw_human_character(d, 190, floor_y, (235, 240, 250), (190, 200, 220), (75, 50, 32), False, t, talk=is_c1, walk=False, scale=1.1)
            draw_human_character(d, 530, floor_y, (245, 215, 230), (210, 185, 200), (195, 105, 45), True, t, talk=not is_c1, walk=False, scale=1.1)

        elif sc_type in ("cabin_prep", "launchpad", "moon_landing"):
            for sx, sy, sr, ph in stars:
                br = int(150 + 105 * math.sin(t * 3.2 + ph))
                d.ellipse([sx, sy, sx + sr, sy + sr], fill=(br, br, min(255, br + 30)))
            if sc_type == "moon_landing":
                d.ellipse([-140, 680, W + 140, 1320], fill=(202, 208, 224))
                jump1 = abs(math.sin(t * 2.8)) * 65
                jump2 = abs(math.cos(t * 2.8)) * 65
                draw_human_character(d, 260, 755 - jump1, (235, 240, 250), (190, 200, 220), (75, 50, 32), False, t, talk=is_c1, walk=True, scale=1.05)
                draw_human_character(d, 460, 755 - jump2, (245, 215, 230), (210, 185, 200), (195, 105, 45), True, t, talk=not is_c1, walk=True, scale=1.05)
            else:
                ry = int(floor_y - 120 - (t / max(0.1, dur)) * 440) if sc_type == "launchpad" else 560
                rx = 360
                flame_h = 80 + int(25 * abs(math.sin(t * 20.0)))
                d.polygon([(rx - 28, ry + 70), (rx + 28, ry + 70), (rx, ry + 70 + flame_h)], fill=(255, 115, 30))
                d.rounded_rectangle([rx - 38, ry - 92, rx + 38, ry + 75], radius=32, fill=(238, 242, 252))
                d.polygon([(rx - 38, ry - 60), (rx + 38, ry - 60), (rx, ry - 140)], fill=(225, 65, 65))
                d.ellipse([rx - 20, ry - 46, rx + 20, ry - 6], fill=(65, 180, 245), outline=(45, 55, 75), width=5)

        else:
            # Уютная жилая комната с окном, картиной и диваном
            d.rectangle([0, 0, W, floor_y], fill=(232, 226, 214))
            d.rounded_rectangle([80, 230, 290, 460], radius=12, fill=(135, 195, 245), outline=(255, 255, 255), width=8)
            d.rounded_rectangle([410, 250, 620, 410], radius=10, fill=(250, 245, 235), outline=(155, 110, 65), width=6)
            d.rounded_rectangle([140, 670, 580, floor_y], radius=24, fill=(85, 125, 175))
            draw_human_character(d, 245, floor_y, (55, 130, 235), (42, 54, 82), (75, 50, 32), False, t, talk=is_c1, walk=False, scale=1.1)
            draw_human_character(d, 475, floor_y, (235, 95, 145), (48, 58, 86), (195, 105, 45), True, t, talk=not is_c1, walk=False, scale=1.1)

        if badge:
            d.rounded_rectangle([W//2 - 220, 42, W//2 + 220, 102], radius=16, fill=(225, 70, 50), outline=(255, 255, 255), width=3)
            d.text((W//2, 72), badge[:22].upper(), fill=(255, 255, 255), font=f_badge, anchor="mm")
        if t_lbl:
            d.rounded_rectangle([W//2 - 185, 116, W//2 + 185, 160], radius=10, fill=(235, 220, 185))
            d.text((W//2, 138), t_lbl[:26].upper(), fill=(30, 30, 35), font=f_time, anchor="mm")

        if words:
            chunk_size = 3
            total_chunks = max(1, math.ceil(len(words) / chunk_size))
            c_idx = min(total_chunks - 1, int((t / max(0.1, dur)) * total_chunks))
            chunk = words[c_idx * chunk_size : (c_idx + 1) * chunk_size]
            y_sub = 980
            for w_i, w_str in enumerate(chunk):
                col = (245, 130, 45) if (w_i == len(chunk) - 1 and len(chunk) > 1) else (255, 255, 255)
                d.text((W//2, y_sub), w_str, fill=col, font=f_sub, anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
                y_sub += 56

        return np.array(img)

    return VideoClip(render_frame, duration=dur)
def wait_if_paused(ctrl_dict):
    while ctrl_dict.get("paused", False) and not ctrl_dict.get("abort", False): time.sleep(0.5)
    if ctrl_dict.get("abort", False): raise RuntimeError("ABORTED_BY_NEW_TASK")

def render_video_pipeline(topic_text, uid, prev_scenes=None, is_edit=False, progress_cb=None, ctrl_dict=None):
    if ctrl_dict is None: ctrl_dict = {"paused": False, "abort": False}
    files, clips = [], []
    out = f"video_{uid}.mp4"
    try:
        wait_if_paused(ctrl_dict)
        if progress_cb: progress_cb(0, 1, 0, 1, "Сценарий", "Определяю локацию и пишу сценарий...")
        scenes, c1, c2 = build_script(topic_text, prev_scenes, is_edit)
        tot = len(scenes)
        for i, sc in enumerate(scenes, 1):
            wait_if_paused(ctrl_dict)
            t_lbl = sc.get("time", f"Сцена {i}")
            au = f"a_{uid}_{i}.mp3"
            files.append(au)
            spk = sc.get("speaker", c1)
            v_style = sc.get("voice_style", "active_boy")
            is_girl = (spk.lower() == c2.lower()) or (v_style == "girl")
            if progress_cb: progress_cb(i, tot, i, tot, t_lbl, f"Озвучиваю студийным голосом ({spk})...")
            make_reference_voice(sc["text"], v_style, is_girl, au)
            ac = AudioFileClip(au)
            dur = ac.duration + 0.25
            if progress_cb: progress_cb(i, tot, i, tot, t_lbl, f"Отрисовываю 24 FPS сцену: {sc.get('badge', t_lbl)}...")
            clips.append(make_animated_2d_clip(sc, dur, c1, c2).set_audio(ac))
        wait_if_paused(ctrl_dict)
        total_vid_dur = sum(c.duration for c in clips)
        if progress_cb: progress_cb(tot, tot, total_vid_dur, total_vid_dur, "Финал", f"Рендерю {int(total_vid_dur)} сек видео в 24 FPS...")
        concatenate_videoclips(clips, method="compose").write_videofile(out, fps=24, codec="libx264", audio_codec="aac", logger=None)
        return out, scenes, total_vid_dur
    finally:
        for c in clips:
            try: c.close()
            except: pass
        for f in files:
            if os.path.exists(f): os.remove(f)

@st.cache_resource
def start_telegram_bot():
    threading.Thread(target=load_direct_silero, daemon=True).start()
    def _run_poll():
        while True:
            try:
                bot = telebot.TeleBot(TG_TOKEN)
                bot.remove_webhook()

                @bot.message_handler(commands=["start"])
                def start_cmd(m):
                    bot.reply_to(m, "Привет! Напиши любую тему (рецепт, космос, школу, историю) — я сам подберу локацию, нарисую персонажей и озвучу живыми голосами!")

                @bot.message_handler(content_types=["text", "video", "photo", "document"])
                def handle_any(m):
                    cid = m.chat.id
                    sess = GLOBAL_SESSIONS.setdefault(cid, {"scenes": None, "ctrl": {"paused": False, "abort": False}, "working": False, "msg_id": None})
                    prompt_text = (m.caption or m.text or "").strip()
                    if not prompt_text:
                        bot.reply_to(m, "Мне мало материала для того чтобы собрать мульт! Пожалуйста, пришлите мне больше информации: «Сюжет, тема».")
                        return
                    low = prompt_text.lower()
                    if any(w in low for w in ("стоп", "остановись", "останови", "пауза", "подожди")) and len(low.split()) <= 4:
                        if sess["working"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = True
                            try: bot.edit_message_text("⏸ <b>Создание приостановлено.</b>\n<i>Напиши «Продолжи», чтобы возобновить.</i>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        else: bot.reply_to(m, "Сейчас ничего не создаётся.")
                        return
                    if any(w in low for w in ("продолжи", "продолжай", "возобнови", "дальше")) and len(low.split()) <= 4:
                        if sess["working"] and sess["ctrl"]["paused"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = False
                            try: bot.edit_message_text("▶️ <b>Продолжаю создание проекта...</b>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        else: bot.reply_to(m, "Нет приостановленного проекта.")
                        return
                    has_new = any(w in low for w in ("тема:", "тема ", "сюжет:", "сюжет ", "рецепт", "ситуац", "персонажи", "герои", "сделай 2д", "сделай 2 д", "сделай видео", "сделай анимац")) and len(low.split()) >= 3
                    has_edit = any(w in low for w in ("измени", "измини", "исправь", "испарвь", "поменяй", "переделай", "добавь", "убери"))
                    is_edit = bool(sess["scenes"]) and (has_edit or not has_new)
                    if not is_edit and not is_meaningful_request(prompt_text):
                        bot.reply_to(m, "Мне мало материала для того чтобы собрать мульт! Пожалуйста, пришлите мне больше информации: «Сюжет, тема».")
                        return
                    if sess["working"]:
                        sess["ctrl"]["abort"] = True
                        sess["ctrl"]["paused"] = False
                        time.sleep(1.2)
                    sess["ctrl"] = {"paused": False, "abort": False}
                    sess["working"] = True
                    init_sec = int(18 * get_avg_step_time())
                    st_msg = bot.reply_to(m, f"🤔 Определяю локацию и готовлю живые голоса...\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~{init_sec // 60} мин {init_sec % 60} сек\n\n<i>Анализирую запрос...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id

                    def worker():
                        with GEN_LOCK:
                            video_file = None
                            t_start = time.monotonic()
                            state = {"head": "📝 Пишу сценарий...", "det": "Определяю локацию...", "rem": init_sec, "done": False, "last_text": ""}
                            def push_status():
                                if sess["ctrl"]["paused"] or state["done"]: return
                                el_i = int(time.monotonic() - t_start)
                                rem = max(0, state["rem"])
                                txt = f"{state['head']}\n⏱ Прошло: {el_i // 60} мин {el_i % 60} сек | ⏳ Осталось: ~{rem // 60} мин {rem % 60} сек\n\n<i>{html.escape(state['det'])}</i>"
                                if txt == state["last_text"]: return
                                state["last_text"] = txt
                                try: bot.edit_message_text(txt, cid, st_msg.message_id, parse_mode="HTML")
                                except Exception: pass
                            def ticker():
                                while not state["done"] and not sess["ctrl"]["abort"]:
                                    time.sleep(1.0)
                                    if state["rem"] > 0: state["rem"] -= 1
                                    push_status()
                            threading.Thread(target=ticker, daemon=True).start()
                            try:
                                def on_step(*args):
                                    cur, tot, done_m, total_m, t_lbl, detail_txt = args[:6]
                                    spd = get_avg_step_time()
                                    if str(t_lbl) == "Финал":
                                        state["rem"] = max(4, int(done_m * spd))
                                        state["head"] = f"🎬 Сборка всех {tot} сцен в 24 FPS..."
                                    elif cur == 0: state["head"] = "📝 Пишу сценарий..."
                                    else:
                                        state["rem"] = max(5, int(tot * 5.0 * spd) + (tot - cur))
                                        state["head"] = f"🎨 Сцена {cur} из {tot} ({html.escape(str(t_lbl))})..."
                                    state["det"] = str(detail_txt)
                                    push_status()
                                res = render_video_pipeline(prompt_text, cid, sess["scenes"], is_edit, on_step, sess["ctrl"])
                                state["done"] = True
                                video_file, sess["scenes"] = res[0], res[1]
                                total_el = time.monotonic() - t_start
                                if len(res) > 2 and res[2] > 0 and total_el > 5: save_avg_step_time(total_el / res[2])
                                try: bot.edit_message_text("📤 Отправляю готовое видео...", cid, st_msg.message_id)
                                except Exception: pass
                                for _ in range(3):
                                    try:
                                        with open(video_file, "rb") as v:
                                            bot.send_video(cid, v, timeout=120, caption=f"✅ Готово! Сделано за {int(total_el) // 60} мин {int(total_el) % 60} сек.\n\nСоздать ещё (напиши тему) или изменить это (напиши «Измени...»)?")
                                        break
                                    except Exception: time.sleep(4)
                                try: bot.delete_message(cid, st_msg.message_id)
                                except Exception: pass
                            except Exception as e:
                                state["done"] = True
                                if "ABORTED" not in str(e):
                                    try: bot.edit_message_text(f"❌ Ошибка: {e}", cid, st_msg.message_id)
                                    except Exception: pass
                            finally:
                                state["done"] = True
                                sess["working"] = False
                                sess["msg_id"] = None
                                if video_file and os.path.exists(video_file): os.remove(video_file)

                    threading.Thread(target=worker, daemon=True).start()

                bot.polling(none_stop=True, timeout=30)
            except Exception: time.sleep(3)

    threading.Thread(target=_run_poll, daemon=True).start()
    return True

start_telegram_bot()
st.info("Бот @VideoAI_free работает 24/7 в Telegram.")
