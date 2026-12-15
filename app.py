import os, re, json, time, math, html, random, threading, subprocess, urllib.request, telebot
import numpy as np
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
if not hasattr(Image, "ANTIALIAS"): Image.ANTIALIAS = Image.LANCZOS
from moviepy.editor import VideoClip, AudioFileClip, concatenate_videoclips

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
GEN_LOCK = threading.Lock()
GLOBAL_SESSIONS = {}
SPEED_FILE = "speed_stats.json"

BOY_NAMES = ["Артём", "Дима", "Кирилл", "Егор", "Денис", "Никита", "Лёша", "Илья", "Рома", "Влад", "Тимур", "Костя"]
GIRL_NAMES = ["Катя", "Маша", "Даша", "Соня", "Лиза", "Вика", "Алина", "Полина", "Ксюша", "Настя", "Лера", "Аня"]

STRESS_FIXES = {
    "иллюминатор": "иллюмина́тор", "прилунились": "прилуни́лись", "невесомости": "невесо́мости",
    "ингредиенты": "ингредие́нты", "сковородка": "сковоро́дка", "духовка": "духо́вка",
    "космос": "ко́смос", "ракета": "раке́та", "посадка": "поса́дка", "пиццу": "пи́ццу", "пицца": "пи́цца",
    "блендер": "бле́ндер", "шоколада": "шокола́да", "молоко": "молоко́", "пломбир": "пломби́р"
}

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7!")

@st.cache_resource
def load_direct_silero():
    try:
        import torch
        p = "v4_ru.pt"
        url = "https://" + "models.silero.ai/models/tts/ru/v4_ru.pt"
        if not os.path.exists(p) or os.path.getsize(p) < 10000000:
            urllib.request.urlretrieve(url, p)
        m = torch.package.PackageImporter(p).load_pickle("tts_models", "model")
        m.to(torch.device("cpu"))
        return m
    except Exception as e:
        print("Silero load:", e)
        return None

def fix_stress(text):
    for k, v in STRESS_FIXES.items():
        text = re.sub(rf"\b{k}\b", v, text, flags=re.I)
    return text

def get_avg_step_time():
    if os.path.exists(SPEED_FILE):
        try: return float(json.load(open(SPEED_FILE)).get("sec_per_step", 2.0))
        except Exception: pass
    return 2.0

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
    m = re.search(r"(?:персонажи|герои|имена)[:\s-]+([^\n\.]+)", text, flags=re.I)
    if m:
        names = [n.strip(" \"'«».,!?:;") for n in re.split(r"[,и&/]+", m.group(1)) if len(n.strip(" \"'«».,!?:;")) >= 2]
        if len(names) >= 2: return names[0].capitalize(), names[1].capitalize()
        if len(names) == 1: return names[0].capitalize(), random.choice(GIRL_NAMES)
    return random.choice(BOY_NAMES), random.choice(GIRL_NAMES)

def make_reference_voice(text, voice_style, is_girl, out):
    spoken = fix_stress(text)
    silero = load_direct_silero()
    if silero is not None:
        try:
            if is_girl or voice_style == "girl": sp, af = "xenia", "atempo=1.01"
            elif voice_style == "deep_boy": sp, af = "aidar", "asetrate=48000*0.94,aresample=48000,atempo=1.02"
            elif voice_style == "narrator": sp, af = "eugene", "atempo=1.01"
            else: sp, af = "aidar", "asetrate=48000*1.02,aresample=48000,atempo=1.01"
            wav_tmp = out + "_sil.wav"
            silero.save_wav(text=spoken, speaker=sp, sample_rate=48000, audio_path=wav_tmp)
            if os.path.exists(wav_tmp) and os.path.getsize(wav_tmp) > 500:
                subprocess.run(["ffmpeg", "-y", "-i", wav_tmp, "-af", af, "-c:a", "libmp3lame", "-q:a", "2", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                os.remove(wav_tmp)
                if os.path.exists(out) and os.path.getsize(out) > 200: return
        except Exception: pass
    from gtts import gTTS
    gTTS(text=text, lang="ru").save(out)

def get_mouth_envelope(ac, fps=24):
    try:
        arr = ac.to_soundarray(fps=8000)
        mono = np.abs(arr).mean(axis=1) if arr.ndim > 1 else np.abs(arr)
        step = max(1, int(8000 / fps))
        env = [float(mono[i:i+step].mean()) for i in range(0, len(mono), step)]
        mx = max(env) if env else 1.0
        return [min(1.0, (v / max(0.001, mx)) * 1.8) for v in env]
    except Exception:
        return [0.5] * int(ac.duration * fps + 5)

def detect_scene_location(text):
    t = text.lower()
    if any(w in t for w in ("готов", "рецепт", "кухн", "пицц", "блин", "торт", "еда", "варит", "жарит", "тест", "вкусн", "печь", "суп", "салат", "коктейл", "брауни")):
        return "kitchen"
    if any(w in t for w in ("школ", "урок", "класс", "учител", "парт", "экзамен", "контрольн", "доск")):
        return "school"
    if any(w in t for w in ("космос", "ракет", "лун", "планет", "звезд", "орбит", "космонавт")):
        return "space"
    return "room"

def build_script(topic_text, prev_scenes=None, is_edit=False):
    c1, c2 = extract_characters(topic_text)
    if is_edit and prev_scenes:
        for sc in prev_scenes: sc["text"] = f"{sc['text']} {topic_text}"
        return prev_scenes, c1, c2

    t = topic_text.lower()
    loc = detect_scene_location(topic_text)
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+2\s*д\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:|персонажи\s*:)", " ", topic_text, flags=re.I)
    clean = re.sub(r"\s+", " ", clean).strip()

    if loc == "kitchen":
        if "пицц" in t:
            return [
                {"speaker": c1, "voice_style": "narrator", "scene_type": "pizza_base", "zoom": "in",
                 "text": "Домашняя пицца за 10 минут! Берём мягкую основу и равномерно поливаем двумя ложками томатного соуса."},
                {"speaker": c1, "voice_style": "active_boy", "scene_type": "pizza_toppings", "zoom": "in",
                 "text": "Выкладываем кружочки спелых помидоров, ломтики колбасы и засыпаем ста граммами тёртой моцареллы!"},
                {"speaker": c1, "voice_style": "narrator", "scene_type": "cook_oven", "zoom": "out",
                 "text": "Отправляем в разогретую до двухсот градусов духовку на 7 минут — сыр уже расплавился!"},
                {"speaker": c1, "voice_style": "active_boy", "scene_type": "pizza_done", "zoom": "in",
                 "text": "Достаём горячую пиццу с хрустящей корочкой, свежим базиликом и тягучим сыром!"}
            ], c1, c2
        if any(w in t for w in ("коктейл", "смузи", "милкшейк")):
            return [
                {"speaker": c1, "voice_style": "narrator", "scene_type": "shake_milk", "zoom": "in",
                 "text": "Молочный коктейль как в детстве! Наливаем в блендер 300 миллилитров холодного молока."},
                {"speaker": c1, "voice_style": "active_boy", "scene_type": "shake_icecream", "zoom": "in",
                 "text": "Добавляем 200 граммов сливочного пломбира и кусочки спелого банана для густоты!"},
                {"speaker": c1, "voice_style": "narrator", "scene_type": "shake_blend", "zoom": "out",
                 "text": "Взбиваем всё ровно одну минуту до воздушной пенки и переливаем в высокий стакан!"}
            ], c1, c2
        return [
            {"speaker": c1, "voice_style": "narrator", "scene_type": "pizza_base", "zoom": "in",
             "text": f"Готовим {clean[:45]} по реальному рецепту! Берём основу, добавляем соус и главные ингредиенты."},
            {"speaker": c1, "voice_style": "active_boy", "scene_type": "cook_cut", "zoom": "out",
             "text": "Аккуратно нарезаем свежие овощи и зелень на деревянной доске, добавляем специи!"},
            {"speaker": c1, "voice_style": "narrator", "scene_type": "cook_oven", "zoom": "in",
             "text": "Запекаем до румяной корочки — посмотри, как поднимается ароматный пар!"},
            {"speaker": c1, "voice_style": "active_boy", "scene_type": "pizza_done", "zoom": "in",
             "text": "Блюдо полностью готово! Выглядит и пахнет потрясающе!"}
        ], c1, c2

    if loc == "space":
        return [
            {"speaker": c1, "voice_style": "narrator", "scene_type": "cabin_prep", "zoom": "in",
             "text": f"{c2}, приборы в норме, скафандры проверены. Через секунду начинается наш полёт!"},
            {"speaker": c2, "voice_style": "girl", "scene_type": "launchpad", "zoom": "out",
             "text": f"Двигатели на полную мощность! Три, два, один — ракета отрывается от Земли!"},
            {"speaker": c1, "voice_style": "active_boy", "scene_type": "porthole_view", "zoom": "in",
             "text": f"Посмотри в иллюминатор, {c2}! Там светится огромная Луна и голубая Земля!"},
            {"speaker": c2, "voice_style": "girl", "scene_type": "moon_landing", "zoom": "out",
             "text": f"Мы прилунились! Каждый шаг здесь ощущается словно полёт в невесомости!"}
        ], c1, c2

    parts = [p.strip() for p in re.split(r"[\n\.!?]+", clean) if len(p.strip()) > 3]
    s1 = parts[0] if parts else clean
    return [
        {"speaker": c1, "voice_style": "narrator", "scene_type": loc, "zoom": "in",
         "text": f"Представь: прямо сейчас начинается новая история — {s1[:60]}."},
        {"speaker": c2, "voice_style": "girl", "scene_type": loc, "zoom": "out",
         "text": f"{c1}, посмотри ближе! Всё разворачивается прямо на наших глазах!"},
        {"speaker": c1, "voice_style": "active_boy", "scene_type": loc, "zoom": "in",
         "text": f"У нас получилось, {c2}! Вот так всё и завершилось!"}
    ], c1, c2

def draw_human_character(d, cx, fy, top_col, pants_col, hair_col, is_girl, t, mouth_open=0.0, walk=False, scale=1.0):
    s = scale
    step = math.sin(t * 7.0) * 14 * s if walk else 0
    bob = abs(math.sin(t * 7.0)) * 5 * s if walk else abs(math.sin(t * 2.2)) * 2 * s
    fy = int(fy - bob)
    # Двойная мягкая тень под ногами
    d.ellipse([cx - int(40*s), fy - int(4*s), cx + int(40*s), fy + int(11*s)], fill=(18, 22, 32))
    d.ellipse([cx - int(28*s), fy - int(2*s), cx + int(28*s), fy + int(8*s)], fill=(10, 14, 22))
    for side in (-1, 1):
        hip_x, hip_y = cx + int(side * 12 * s), fy - int(68 * s)
        foot_x, foot_y = cx + int(side * 14 * s + side * step), fy - int(8 * s)
        knee_x, knee_y = (hip_x + foot_x) // 2 + int(side * 3 * s), (hip_y + foot_y) // 2
        d.line([hip_x, hip_y, knee_x, knee_y], fill=pants_col, width=max(5, int(14 * s)))
        d.line([knee_x, knee_y, foot_x, foot_y], fill=pants_col, width=max(5, int(13 * s)))
        # Кроссовки с подошвой и шнурками
        d.rounded_rectangle([foot_x - int(11*s), foot_y - int(8*s), foot_x + int(15*s), foot_y + int(5*s)], radius=int(5*s), fill=(42, 48, 68))
        d.line([foot_x - int(10*s), foot_y + int(4*s), foot_x + int(14*s), foot_y + int(4*s)], fill=(245, 248, 255), width=max(2, int(3*s)))
        d.line([foot_x - int(2*s), foot_y - int(6*s), foot_x + int(4*s), foot_y - int(6*s)], fill=(230, 235, 245), width=max(1, int(2*s)))
    # Торс, воротник, карман и тень по краю
    d.polygon([(cx - int(27*s), fy - int(132*s)), (cx + int(27*s), fy - int(132*s)), (cx + int(23*s), fy - int(64*s)), (cx - int(23*s), fy - int(64*s))], fill=top_col)
    d.rounded_rectangle([cx - int(29*s), fy - int(136*s), cx + int(29*s), fy - int(110*s)], radius=int(14*s), fill=top_col)
    d.rounded_rectangle([cx + int(6*s), fy - int(106*s), cx + int(19*s), fy - int(92*s)], radius=int(3*s), outline=(255, 255, 255), width=max(1, int(2*s)))
    gest = math.sin(t * 6.0) * 16 * s if mouth_open > 0.15 else math.sin(t * 2.5) * 4 * s
    for side in (-1, 1):
        sh_x, sh_y = cx + int(side * 28 * s), fy - int(124 * s)
        el_x, el_y = cx + int(side * 38 * s), fy - int(94 * s)
        ha_x, ha_y = cx + int(side * 34 * s), fy - int(68 * s) - (int(gest) if side == 1 else -int(gest * 0.4))
        d.line([sh_x, sh_y, el_x, el_y], fill=top_col, width=max(4, int(11 * s)))
        d.line([el_x, el_y, ha_x, ha_y], fill=top_col, width=max(4, int(10 * s)))
        d.ellipse([ha_x - int(6*s), ha_y - int(6*s), ha_x + int(6*s), ha_y + int(6*s)], fill=(242, 204, 176))
    d.rectangle([cx - int(8*s), fy - int(146*s), cx + int(8*s), fy - int(132*s)], fill=(224, 182, 154))
    if is_girl:
        d.rounded_rectangle([cx - int(28*s), fy - int(185*s), cx + int(28*s), fy - int(130*s)], radius=int(18*s), fill=hair_col)
    d.ellipse([cx - int(24*s), fy - int(192*s), cx + int(24*s), fy - int(140*s)], fill=(242, 204, 176))
    d.pieslice([cx - int(26*s), fy - int(196*s), cx + int(26*s), fy - int(156*s)], start=175, end=365, fill=hair_col)
    for side in (-1, 1):
        ex, ey = cx + int(side * 9 * s), fy - int(166 * s)
        d.arc([ex - int(6*s), ey - int(10*s), ex + int(6*s), ey - int(4*s)], start=190, end=350, fill=hair_col, width=max(1, int(2*s)))
        d.ellipse([ex - int(4*s), ey - int(4*s), ex + int(4*s), ey + int(4*s)], fill=(255, 255, 255))
        d.ellipse([ex - int(2*s), ey - int(2*s), ex + int(2*s), ey + int(2*s)], fill=(30, 40, 60))
        d.ellipse([ex - int(1*s), ey - int(2*s), ex + int(1*s), ey], fill=(255, 255, 255))
    if mouth_open > 0.14:
        mh = max(2, int(8 * s * mouth_open))
        d.ellipse([cx - int(7*s), fy - int(149*s) - mh//2, cx + int(7*s), fy - int(149*s) + mh], fill=(185, 60, 70))
    else:
        d.arc([cx - int(7*s), fy - int(153*s), cx + int(7*s), fy - int(145*s)], start=15, end=165, fill=(120, 65, 65), width=max(1, int(2*s)))
def draw_detailed_kitchen_bg(d, BW, BH):
    d.rectangle([0, 0, BW, 860], fill=(248, 243, 230))
    for wy in range(60, 860, 60):
        d.line([0, wy, BW, wy], fill=(235, 228, 212), width=2)
    for wx in range(0, BW, 120):
        d.line([wx, 480, wx, 860], fill=(235, 228, 212), width=2)

    d.rounded_rectangle([65, 165, 265, 385], radius=14, fill=(135, 200, 248), outline=(255, 255, 255), width=9)
    d.ellipse([95, 205, 165, 240], fill=(255, 255, 255))
    d.ellipse([135, 212, 195, 242], fill=(255, 255, 255))
    d.line([165, 165, 165, 385], fill=(255, 255, 255), width=6)
    d.line([65, 275, 265, 275], fill=(255, 255, 255), width=6)
    d.rounded_rectangle([55, 382, 275, 402], radius=6, fill=(235, 230, 220), outline=(180, 170, 155), width=2)
    d.polygon([(195, 345), (235, 345), (228, 382), (202, 382)], fill=(210, 105, 65))
    d.ellipse([198, 315, 218, 348], fill=(65, 175, 85))
    d.ellipse([212, 310, 234, 346], fill=(80, 195, 95))

    d.rectangle([420, 235, 755, 258], fill=(160, 105, 50))
    d.rectangle([420, 225, 755, 242], fill=(198, 138, 75))
    for j_i, j_col in enumerate([(230, 75, 70), (245, 190, 50), (75, 155, 235), (85, 185, 95)]):
        jx = 440 + j_i * 76
        d.rounded_rectangle([jx, 155, jx + 52, 225], radius=10, fill=j_col, outline=(45, 45, 50), width=3)
        d.rectangle([jx + 6, 145, jx + 46, 156], fill=(90, 95, 105))
        d.rectangle([jx + 8, 178, jx + 44, 202], fill=(252, 250, 242))
        d.line([jx + 10, 162, jx + 10, 215], fill=(255, 255, 255), width=2)

    d.line([435, 310, 740, 310], fill=(110, 118, 130), width=5)
    for u_i, ux in enumerate([480, 585, 690]):
        d.line([ux, 310, ux, 385], fill=(130, 138, 150), width=4)
        if u_i == 0: d.ellipse([ux - 14, 380, ux + 14, 405], fill=(165, 175, 190), outline=(60, 65, 75), width=2)
        elif u_i == 1: d.rounded_rectangle([ux - 12, 380, ux + 12, 412], radius=5, fill=(225, 120, 65))
        else: d.ellipse([ux - 10, 380, ux + 10, 412], outline=(130, 138, 150), width=3)

    d.rectangle([0, 860, BW, BH], fill=(198, 128, 62))
    d.rectangle([0, 860, BW, 874], fill=(222, 152, 82))
    for ty in range(905, BH, 68):
        d.line([0, ty, BW, ty], fill=(172, 106, 46), width=4)
    d.polygon([(665, 865), (810, 865), (810, 1010), (695, 1010)], fill=(235, 85, 95))
    for gx in range(685, 805, 24):
        d.line([gx, 865, gx + 15, 1010], fill=(255, 220, 225), width=4)
    d.rounded_rectangle([85, 815, 115, 868], radius=8, fill=(245, 248, 255), outline=(60, 65, 75), width=2)
    d.rounded_rectangle([125, 822, 152, 868], radius=8, fill=(55, 60, 72), outline=(30, 35, 45), width=2)
    for fx, fy in [(175, 935), (190, 948), (620, 930), (638, 950), (225, 965)]:
        d.ellipse([fx, fy, fx + 5, fy + 4], fill=(252, 248, 238))
def make_animated_2d_clip(sc, dur, c1, c2, mouth_env):
    W, H = 720, 1280
    sc_type = sc.get("scene_type", "room")
    zoom_dir = sc.get("zoom", "in")
    spk = sc.get("speaker", c1)
    text = sc.get("text", "")
    is_c1 = (spk.lower() == c1.lower())
    words = text.split()
    rng = random.Random(hash(text) & 0xFFFF)
    stars = [(rng.randint(15, W - 15), rng.randint(20, 820), rng.randint(2, 5), rng.uniform(0, 6.28)) for _ in range(65)]

    try:
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 52)
        f_ui = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
    except:
        f_sub = f_ui = ImageFont.load_default()

    def render_frame(t):
        BW, BH = 820, 1456
        img = Image.new("RGB", (BW, BH), (20, 26, 44))
        d = ImageDraw.Draw(img)
        floor_y = 980

        f_idx = min(len(mouth_env) - 1, int(t * 24))
        m_val = mouth_env[f_idx] if mouth_env else 0.0
        m1 = m_val if is_c1 else 0.0
        m2 = m_val if not is_c1 else 0.0
        prog_s = min(1.0, t / max(0.1, dur))

        if sc_type in ("pizza_base", "pizza_toppings", "cook_cut", "cook_oven", "pizza_done", "shake_milk", "shake_icecream", "shake_blend"):
            draw_detailed_kitchen_bg(d, BW, BH)

            if sc_type == "pizza_base":
                d.ellipse([172, 762, 648, 982], fill=(140, 85, 38))
                d.ellipse([175, 745, 645, 965], fill=(238, 198, 132), outline=(65, 45, 30), width=6)
                d.ellipse([195, 760, 625, 950], fill=(246, 214, 156))
                sr_w, sr_h = int(195 * prog_s), int(85 * prog_s)
                if sr_w > 28 and sr_h > 15:
                    d.ellipse([410 - sr_w, 855 - sr_h, 410 + sr_w, 855 + sr_h], fill=(210, 48, 42))
                    d.arc([410 - sr_w + 15, 855 - sr_h + 10, 410 + sr_w - 15, 855 + sr_h - 10], start=190, end=270, fill=(245, 110, 100), width=4)
                lx = int(410 + math.cos(t * 7.0) * 110)
                ly = int(780 + math.sin(t * 7.0) * 35)
                d.line([lx, ly, lx + 125, ly - 155], fill=(185, 195, 212), width=11)
                d.ellipse([lx - 28, ly - 15, lx + 28, ly + 15], fill=(210, 48, 42), outline=(50, 40, 40), width=3)

            elif sc_type == "pizza_toppings":
                d.ellipse([172, 762, 648, 982], fill=(140, 85, 38))
                d.ellipse([175, 745, 645, 965], fill=(238, 198, 132), outline=(65, 45, 30), width=6)
                d.ellipse([215, 770, 605, 940], fill=(210, 48, 42))
                for idx_t, (tx, ty) in enumerate([(295, 825), (410, 810), (515, 835), (345, 895), (475, 890)]):
                    drop_y = int(min(ty, 360 + prog_s * 750 - idx_t * 45))
                    if drop_y > 380:
                        d.ellipse([tx - 28, drop_y - 16, tx + 28, drop_y + 16], fill=(188, 42, 52), outline=(60, 30, 30), width=3)
                        d.ellipse([tx - 10, drop_y - 6, tx - 3, drop_y - 1], fill=(245, 175, 175))
                for ch_i in range(18):
                    cx_c = 240 + (ch_i * 23) % 340
                    cy_c = int(420 + ((t * 320 + ch_i * 65) % 480))
                    d.rounded_rectangle([cx_c, cy_c, cx_c + 24, cy_c + 10], radius=4, fill=(252, 222, 80))

            elif sc_type == "cook_cut":
                d.rounded_rectangle([168, 765, 652, 985], radius=24, fill=(140, 85, 38))
                d.rounded_rectangle([170, 750, 650, 970], radius=24, fill=(228, 178, 118), outline=(70, 50, 35), width=6)
                for sl_i in range(4):
                    sx = 250 + sl_i * 65
                    d.ellipse([sx, 820, sx + 55, 900], fill=(225, 65, 55), outline=(50, 35, 35), width=4)
                cut_y = int(680 + abs(math.sin(t * 9.0)) * 130)
                kx = int(320 + ((t * 50) % 220))
                d.polygon([(kx, cut_y), (kx + 110, cut_y), (kx + 110, cut_y + 42), (kx + 15, cut_y + 42)], fill=(215, 225, 238), outline=(40, 45, 55), width=4)
                d.rounded_rectangle([kx + 110, cut_y + 5, kx + 185, cut_y + 32], radius=8, fill=(55, 45, 45))

            elif sc_type == "cook_oven":
                d.rounded_rectangle([136, 485, 684, 938], radius=24, fill=(140, 85, 38))
                d.rounded_rectangle([140, 470, 680, 920], radius=24, fill=(245, 242, 235), outline=(45, 50, 60), width=7)
                d.rounded_rectangle([180, 520, 520, 870], radius=14, fill=(255, 215, 110), outline=(45, 50, 60), width=5)
                d.ellipse([230, 760, 470, 850], fill=(235, 175, 85), outline=(50, 40, 30), width=4)
                d.rounded_rectangle([545, 530, 655, 595], radius=10, fill=(25, 32, 42))
                rem_sec = max(0, int(15 - prog_s * 15))
                d.text((600, 562), f"0:{rem_sec:02d}", fill=(95, 240, 130), font=f_ui, anchor="mm")

            elif sc_type == "pizza_done":
                d.ellipse([168, 760, 652, 986], fill=(140, 85, 38))
                d.ellipse([170, 740, 650, 970], fill=(232, 178, 95), outline=(60, 40, 25), width=6)
                d.ellipse([205, 765, 615, 945], fill=(250, 206, 75))
                for tx, ty in [(295, 825), (410, 810), (515, 835), (345, 895), (475, 890)]:
                    d.ellipse([tx - 28, ty - 16, tx + 28, ty + 16], fill=(195, 48, 55), outline=(60, 30, 30), width=3)
                for bx, by in [(365, 845), (445, 865), (390, 905)]:
                    d.ellipse([bx - 16, by - 9, bx + 16, by + 9], fill=(55, 175, 75), outline=(25, 90, 35), width=2)
                for s_i in range(4):
                    sy_s = 710 - int((t * 55 + s_i * 30) % 140)
                    sx_s = 300 + s_i * 65 + int(math.sin(t * 4 + s_i) * 14)
                    d.ellipse([sx_s - 8, sy_s - 8, sx_s + 8, sy_s + 8], fill=(255, 255, 255))

            else:
                d.ellipse([285, 945, 535, 982], fill=(140, 85, 38))
                d.polygon([(295, 540), (525, 540), (495, 870), (325, 870)], fill=(235, 245, 255), outline=(45, 50, 60), width=6)
                d.rounded_rectangle([290, 870, 530, 965], radius=18, fill=(55, 60, 72), outline=(30, 35, 45), width=5)
                if sc_type == "shake_milk":
                    lvl = int(860 - prog_s * 140)
                    d.polygon([(315, lvl), (505, lvl), (492, 865), (328, 865)], fill=(250, 250, 252))
                    d.line([430, 430, 415, lvl], fill=(250, 250, 252), width=18)
                elif sc_type == "shake_icecream":
                    d.polygon([(312, 720), (508, 720), (492, 865), (328, 865)], fill=(250, 250, 252))
                    for b_i, bx in enumerate([365, 415, 455]):
                        by = int(min(705, 420 + prog_s * 520 - b_i * 40))
                        d.ellipse([bx - 28, by - 24, bx + 28, by + 24], fill=(252, 238, 195), outline=(80, 70, 55), width=3)
                else:
                    d.polygon([(305, 620), (515, 620), (492, 865), (328, 865)], fill=(252, 235, 175))
                    d.ellipse([395, 902, 425, 932], fill=(75, 225, 115))

        elif sc_type == "porthole_view":
            d.rectangle([0, 0, BW, floor_y], fill=(34, 42, 64))
            px, py, pr = 410, 460, 235
            d.ellipse([px - pr - 26, py - pr - 26, px + pr + 26, py + pr + 26], fill=(75, 88, 118), outline=(25, 30, 45), width=6)
            d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(8, 12, 26))
            mx = int(px + 55 - prog_s * 45)
            d.ellipse([mx - 105, py - 115, mx + 105, py + 95], fill=(215, 220, 232))
            for cx_m, cy_m, cr_m in [(mx - 35, py - 30, 24), (mx + 25, py + 15, 30), (mx - 10, py + 45, 18)]:
                d.ellipse([cx_m - cr_m, cy_m - cr_m, cx_m + cr_m, cy_m + cr_m], fill=(175, 182, 198))
            draw_human_character(d, 220, floor_y, (235, 240, 250), (190, 200, 220), (75, 50, 32), False, t, mouth_open=m1, walk=False, scale=1.15)
            draw_human_character(d, 600, floor_y, (245, 215, 230), (210, 185, 200), (195, 105, 45), True, t, mouth_open=m2, walk=False, scale=1.15)

        elif sc_type in ("cabin_prep", "launchpad", "moon_landing"):
            for sx, sy, sr, ph in stars:
                br = int(150 + 105 * math.sin(t * 3.2 + ph))
                d.ellipse([sx + 50, sy, sx + 50 + sr, sy + sr], fill=(br, br, min(255, br + 30)))
            if sc_type == "moon_landing":
                d.ellipse([-140, 760, BW + 140, 1450], fill=(202, 208, 224))
                jump1 = abs(math.sin(t * 2.8)) * 70
                jump2 = abs(math.cos(t * 2.8)) * 70
                draw_human_character(d, 300, 840 - jump1, (235, 240, 250), (190, 200, 220), (75, 50, 32), False, t, mouth_open=m1, walk=True, scale=1.1)
                draw_human_character(d, 520, 840 - jump2, (245, 215, 230), (210, 185, 200), (195, 105, 45), True, t, mouth_open=m2, walk=True, scale=1.1)
            else:
                ry = int(floor_y - 140 - prog_s * 460) if sc_type == "launchpad" else 620
                rx = 410
                flame_h = 85 + int(25 * abs(math.sin(t * 20.0)))
                d.polygon([(rx - 30, ry + 75), (rx + 30, ry + 75), (rx, ry + 75 + flame_h)], fill=(255, 115, 30))
                d.rounded_rectangle([rx - 40, ry - 95, rx + 40, ry + 80], radius=34, fill=(238, 242, 252))
                d.polygon([(rx - 40, ry - 60), (rx + 40, ry - 60), (rx, ry - 145)], fill=(225, 65, 65))

        else:
            d.rectangle([0, 0, BW, floor_y], fill=(232, 226, 214))
            d.rounded_rectangle([100, 200, 320, 450], radius=12, fill=(135, 195, 245), outline=(255, 255, 255), width=8)
            d.rounded_rectangle([160, 740, 660, floor_y], radius=24, fill=(85, 125, 175))
            draw_human_character(d, 280, floor_y, (55, 130, 235), (42, 54, 82), (75, 50, 32), False, t, mouth_open=m1, walk=False, scale=1.15)
            draw_human_character(d, 540, floor_y, (235, 95, 145), (48, 58, 86), (195, 105, 45), True, t, mouth_open=m2, walk=False, scale=1.15)

        zoom = (1.0 + 0.13 * prog_s) if zoom_dir == "in" else (1.13 - 0.13 * prog_s)
        cw, ch = int(W / zoom), int(H / zoom)
        x0, y0 = (BW - cw) // 2, (BH - ch) // 2
        final_img = img.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)
        fd = ImageDraw.Draw(final_img)

        if words:
            chunk_size = 2
            total_chunks = max(1, math.ceil(len(words) / chunk_size))
            c_idx = min(total_chunks - 1, int(prog_s * total_chunks))
            chunk = words[c_idx * chunk_size : (c_idx + 1) * chunk_size]
            y_sub = 1040
            for w_i, w_str in enumerate(chunk):
                col = (255, 195, 45) if w_i == 0 else (255, 255, 255)
                fd.text((W//2, y_sub), w_str.upper(), fill=col, font=f_sub, anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0))
                y_sub += 62

        return np.array(final_img)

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
        if progress_cb: progress_cb(0, 1, 0, 1, "Сценарий", "Подбираю крупные планы и детали...")
        scenes, c1, c2 = build_script(topic_text, prev_scenes, is_edit)
        tot = len(scenes)
        for i, sc in enumerate(scenes, 1):
            wait_if_paused(ctrl_dict)
            au = f"a_{uid}_{i}.mp3"
            files.append(au)
            spk = sc.get("speaker", c1)
            v_style = sc.get("voice_style", "active_boy")
            is_girl = (spk.lower() == c2.lower()) or (v_style == "girl")
            if progress_cb: progress_cb(i, tot, i, tot, "Озвучка", f"Озвучиваю студийным голосом ({spk})...")
            make_reference_voice(sc["text"], v_style, is_girl, au)
            ac = AudioFileClip(au)
            mouth_env = get_mouth_envelope(ac, 24)
            dur = ac.duration + 0.2
            if progress_cb: progress_cb(i, tot, i, tot, "Анимация", f"Отрисовываю детали сцены {i} из {tot}...")
            clips.append(make_animated_2d_clip(sc, dur, c1, c2, mouth_env).set_audio(ac))
        wait_if_paused(ctrl_dict)
        total_vid_dur = sum(c.duration for c in clips)
        if progress_cb: progress_cb(tot, tot, total_vid_dur, total_vid_dur, "Финал", f"Рендерю {int(total_vid_dur)} сек видео...")
        concatenate_videoclips(clips, method="compose").write_videofile(out, fps=24, codec="libx264", audio_codec="aac", preset="ultrafast", logger=None)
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
                    bot.reply_to(m, "Привет! Напиши любую тему (например: «Сделай анимацию Как готовить пиццу») — сделаю детализированную 2D-анимацию с крупными планами и живым голосом!")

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

                    has_new = any(w in low for w in ("тема", "сюжет", "рецепт", "готов", "пицц", "космос", "школ", "ситуац", "персонажи", "герои", "сделай", "анимац", "видео", "мульт"))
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
                    init_sec = int(14 * get_avg_step_time())
                    st_msg = bot.reply_to(m, f"🤔 Подбираю крупные планы, детали и живой голос...\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~{init_sec // 60} мин {init_sec % 60} сек\n\n<i>Анализирую запрос...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id

                    def worker():
                        with GEN_LOCK:
                            video_file = None
                            t_start = time.monotonic()
                            state = {"head": "📝 Пишу сценарий...", "det": "Подбираю крупные планы...", "rem": init_sec, "done": False, "last_text": ""}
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
                                        state["head"] = f"🎬 Сборка всех {tot} сцен..."
                                    elif cur == 0: state["head"] = "📝 Пишу сценарий..."
                                    else:
                                        state["rem"] = max(5, int(tot * 4.2 * spd) + (tot - cur))
                                        state["head"] = f"🎨 Обработка части {cur} из {tot}..."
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
            except Exception:
                time.sleep(3)

    threading.Thread(target=_run_poll, daemon=True).start()
    return True

start_telegram_bot()
st.info("Бот @VideoAI_free работает 24/7 в Telegram.")
