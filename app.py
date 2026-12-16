import os, re, json, time, math, html, random, threading, subprocess, urllib.request, requests, telebot
import numpy as np
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
if not hasattr(Image, "ANTIALIAS"): Image.ANTIALIAS = Image.LANCZOS
from moviepy.editor import VideoClip, AudioFileClip, concatenate_videoclips

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
APP_URL = "https://" + "videoaiconsol.streamlit.app"
GEN_LOCK = threading.Lock()
GLOBAL_SESSIONS = {}
SPEED_FILE = "speed_stats.json"

BOY_NAMES = ["Артём", "Дима", "Кирилл", "Егор", "Денис", "Никита", "Лёша", "Илья", "Рома", "Влад", "Тимур", "Костя"]
GIRL_NAMES = ["Катя", "Маша", "Даша", "Соня", "Лиза", "Вика", "Алина", "Полина", "Ксюша", "Настя", "Лера", "Аня"]

STRESS_FIXES = {
    "иллюминатор": "иллюмина́тор", "прилунились": "прилуни́лись", "невесомости": "невесо́мости",
    "ингредиенты": "ингредие́нты", "сковородка": "сковоро́дка", "духовка": "духо́вка",
    "космос": "ко́смос", "ракета": "раке́та", "посадка": "поса́дка", "пиццу": "пи́ццу", "пицца": "пи́цца",
    "блендер": "бле́ндер", "шоколада": "шокола́да", "молоко": "молоко́", "пломбир": "пломби́р", "брауни": "бра́уни"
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
    except Exception: return None

def fix_stress(text):
    for k, v in STRESS_FIXES.items():
        text = re.sub(rf"\b{k}\b", v, text, flags=re.I)
    return text

def detect_emotion(text):
    t = text.lower()
    if "!" in text or any(w in t for w in ("ура", "вкусн", "тянет", "супер", "отличн", "круто", "быстр", "горяч", "посмотри")):
        return "excited"
    if "?" in text or any(w in t for w in ("представь", "тишина", "вдруг", "секрет", "однажды", "вечер")):
        return "intrigue"
    return "calm"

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
    emo = detect_emotion(text)
    silero = load_direct_silero()
    if silero is not None:
        try:
            if is_girl or voice_style == "girl":
                sp = "xenia"
                af = "asetrate=48000*1.02,aresample=48000,atempo=1.02" if emo == "excited" else "atempo=0.98"
            elif voice_style == "deep_boy":
                sp = "aidar"
                af = "asetrate=48000*0.95,aresample=48000,atempo=1.02" if emo == "excited" else "asetrate=48000*0.93,aresample=48000,atempo=0.99"
            elif voice_style == "narrator":
                sp = "eugene"
                af = "asetrate=48000*1.02,aresample=48000,atempo=1.03" if emo == "excited" else "atempo=0.99"
            else:
                sp = "aidar"
                af = "asetrate=48000*1.03,aresample=48000,atempo=1.03" if emo == "excited" else "atempo=1.00"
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

def ask_smart_director(prompt_text, c1, c2, prev_scenes=None, is_edit=False):
    sys_p = (
        f"Ты гениальный режиссёр 2D-мультфильмов (уровень Claude). Герои: '{c1}' и '{c2}'. "
        "Пойми ЛЮБОЙ запрос или свободную правку пользователя на 100%! "
        "Если пользователь просит изменить прошлый сценарий (например: 'добавь людей', 'убери людей', 'сделай смешнее', 'поменяй финал', 'добавь больше деталей', 'пусть готовят суп'), аккуратно переработай JSON сцен под его пожелание! "
        "Выбери для каждой сцены точный 'scene_type' из списка: "
        "'pizza_base' (основа и соус), 'pizza_toppings' (выкладка сыра, колбасы, томатов с тенями), 'cook_cut' (нарезка на доске), "
        "'cook_oven' (запекание в духовке с таймером), 'pizza_done' (готовое горячее блюдо), 'brownie_cup' (кружка с десертом и паром), "
        "'porthole_view' (иллюминатор ракеты с Луной), 'cabin_prep' (кабина ракеты), 'launchpad' (взлёт ракеты), 'moon_landing' (Луна), "
        "'school' (школьный класс), 'room' (уютная комната). "
        "Поставь 'show_people': true если в сцене должны быть люди (или пользователь попросил добавить людей/героев), иначе false. "
        "Верни СТРОГО JSON-массив без markdown: "
        "[{'speaker':'" + c1 + "','voice_style':'narrator|active_boy|deep_boy|girl','scene_type':'pizza_base','zoom':'in|out','show_people':true,'text':'Естественная реплика на русском без слов Тема/Сюжет'}]"
    )
    user_msg = f"Текущий сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\nПожелание пользователя: {prompt_text}" if (is_edit and prev_scenes) else f"Создай сценарий по запросу: {prompt_text}"
    for ep in ["https://" + "api.llm7.io/v1/chat/completions", "https://" + "text.pollinations.ai/openai"]:
        try:
            r = requests.post(ep, json={"model": "gpt-4o-mini", "temperature": 0.75, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]}, timeout=12)
            if r.status_code == 200:
                raw = r.json()["choices"][0]["message"]["content"].strip()
                data = json.loads(raw[raw.find("["):raw.rfind("]")+1])
                if isinstance(data, list) and len(data) > 0: return data
        except Exception: pass
    return None

def build_script(topic_text, prev_scenes=None, is_edit=False):
    c1, c2 = extract_characters(topic_text)
    ai_scenes = ask_smart_director(topic_text, c1, c2, prev_scenes, is_edit)
    if ai_scenes: return ai_scenes, c1, c2

    t = topic_text.lower()
    want_people = any(w in t for w in ("люд", "человек", "персонаж", "геро", "мальчик", "девочк", "повар", "двоих", "вдвоём"))
    if is_edit and prev_scenes:
        if any(w in t for w in ("добавь люд", "покажи люд", "добавь персонаж")):
            for sc in prev_scenes: sc["show_people"] = True
        elif any(w in t for w in ("убери люд", "без люд")):
            for sc in prev_scenes: sc["show_people"] = False
        else:
            for sc in prev_scenes: sc["text"] = f"{sc['text']} ({topic_text})"
        return prev_scenes, c1, c2

    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip()
    if any(w in t for w in ("готов", "рецепт", "пицц", "кухн", "еда", "брауни")):
        return [
            {"speaker": c1, "voice_style": "narrator", "scene_type": "pizza_base", "zoom": "in", "show_people": want_people,
             "text": "Домашняя пицца за 10 минут! Берём мягкую основу и равномерно поливаем томатным соусом."},
            {"speaker": c2 if want_people else c1, "voice_style": "girl" if want_people else "active_boy", "scene_type": "pizza_toppings", "zoom": "in", "show_people": want_people,
             "text": "Выкладываем кружочки спелых помидоров, ломтики колбасы и засыпаем тёртой моцареллой!"},
            {"speaker": c1, "voice_style": "narrator", "scene_type": "cook_oven", "zoom": "out", "show_people": want_people,
             "text": "Отправляем в разогретую духовку на 7 минут — сыр уже расплавился!"},
            {"speaker": c1, "voice_style": "active_boy", "scene_type": "pizza_done", "zoom": "in", "show_people": want_people,
             "text": "Достаём горячую пиццу с хрустящей корочкой и свежим базиликом!"}
        ], c1, c2
    return [
        {"speaker": c1, "voice_style": "narrator", "scene_type": "room", "zoom": "in", "show_people": True,
         "text": f"Представь: прямо сейчас начинается новая история — {clean[:60]}."},
        {"speaker": c2, "voice_style": "girl", "scene_type": "room", "zoom": "out", "show_people": True,
         "text": f"{c1}, посмотри ближе! Всё разворачивается прямо на наших глазах!"},
        {"speaker": c1, "voice_style": "active_boy", "scene_type": "room", "zoom": "in", "show_people": True,
         "text": f"У нас получилось, {c2}! Вот так всё и завершилось!"}
    ], c1, c2

def draw_human_character(d, cx, fy, top_col, pants_col, hair_col, is_girl, t, mouth_open=0.0, walk=False, scale=1.0):
    s = scale
    step = math.sin(t * 7.0) * 14 * s if walk else 0
    bob = abs(math.sin(t * 7.0)) * 5 * s if walk else abs(math.sin(t * 2.2)) * 2 * s
    fy = int(fy - bob)
    d.ellipse([cx - int(38*s), fy - int(4*s), cx + int(38*s), fy + int(10*s)], fill=(16, 20, 30))
    for side in (-1, 1):
        hip_x, hip_y = cx + int(side * 12 * s), fy - int(68 * s)
        foot_x, foot_y = cx + int(side * 14 * s + side * step), fy - int(8 * s)
        knee_x, knee_y = (hip_x + foot_x) // 2 + int(side * 3 * s), (hip_y + foot_y) // 2
        d.line([hip_x, hip_y, knee_x, knee_y], fill=pants_col, width=max(5, int(14 * s)))
        d.line([knee_x, knee_y, foot_x, foot_y], fill=pants_col, width=max(5, int(13 * s)))
        d.rounded_rectangle([foot_x - int(11*s), foot_y - int(8*s), foot_x + int(15*s), foot_y + int(5*s)], radius=int(5*s), fill=(42, 48, 68))
        d.line([foot_x - int(10*s), foot_y + int(4*s), foot_x + int(14*s), foot_y + int(4*s)], fill=(245, 248, 255), width=max(2, int(3*s)))
    d.polygon([(cx - int(27*s), fy - int(132*s)), (cx + int(27*s), fy - int(132*s)), (cx + int(23*s), fy - int(64*s)), (cx - int(23*s), fy - int(64*s))], fill=top_col)
    d.rounded_rectangle([cx - int(29*s), fy - int(136*s), cx + int(29*s), fy - int(110*s)], radius=int(14*s), fill=top_col)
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
    if mouth_open > 0.14:
        mh = max(2, int(8 * s * mouth_open))
        d.ellipse([cx - int(7*s), fy - int(149*s) - mh//2, cx + int(7*s), fy - int(149*s) + mh], fill=(185, 60, 70))
    else:
        d.arc([cx - int(7*s), fy - int(153*s), cx + int(7*s), fy - int(145*s)], start=15, end=165, fill=(120, 65, 65), width=max(1, int(2*s)))

def draw_detailed_kitchen_bg(d, BW, BH, t):
    d.rectangle([0, 0, BW, 860], fill=(248, 243, 230))
    for wy in range(60, 860, 60): d.line([0, wy, BW, wy], fill=(235, 228, 212), width=2)
    for wx in range(0, BW, 120): d.line([wx, 480, wx, 860], fill=(235, 228, 212), width=2)
    d.arc([20, 10, BW - 20, 110], start=0, end=180, fill=(45, 50, 60), width=4)
    bulb_cols = [(245, 75, 75), (250, 200, 50), (75, 195, 105), (75, 155, 245)]
    for b_i, bx in enumerate(range(70, BW - 60, 75)):
        by = int(58 + math.sin((bx / BW) * math.pi) * 48)
        d.ellipse([bx - 10, by - 6, bx + 10, by + 16], fill=bulb_cols[(b_i + int(t * 2)) % 4], outline=(40, 40, 45), width=2)
    d.rounded_rectangle([65, 165, 265, 385], radius=14, fill=(135, 200, 248), outline=(255, 255, 255), width=9)
    d.ellipse([95, 205, 165, 240], fill=(255, 255, 255))
    d.line([165, 165, 165, 385], fill=(255, 255, 255), width=6)
    d.line([65, 275, 265, 275], fill=(255, 255, 255), width=6)
    d.rounded_rectangle([55, 382, 275, 402], radius=6, fill=(235, 230, 220))
    d.polygon([(195, 345), (235, 345), (228, 382), (202, 382)], fill=(210, 105, 65))
    d.ellipse([198, 315, 226, 348], fill=(65, 175, 85))
    d.rectangle([420, 225, 755, 245], fill=(198, 138, 75))
    for j_i, j_col in enumerate([(230, 75, 70), (245, 190, 50), (75, 155, 235), (85, 185, 95)]):
        jx = 440 + j_i * 76
        d.rounded_rectangle([jx, 155, jx + 52, 225], radius=10, fill=j_col, outline=(45, 45, 50), width=3)
        d.rectangle([jx + 8, 178, jx + 44, 202], fill=(252, 250, 242))
    d.line([435, 310, 740, 310], fill=(110, 118, 130), width=5)
    for ux in (480, 585, 690):
        d.line([ux, 310, ux, 385], fill=(130, 138, 150), width=4)
        d.ellipse([ux - 12, 380, ux + 12, 404], fill=(175, 185, 200), outline=(50, 55, 65), width=2)
    d.rectangle([0, 860, BW, BH], fill=(198, 128, 62))
    for ty in range(905, BH, 68): d.line([0, ty, BW, ty], fill=(172, 106, 46), width=4)
    d.polygon([(665, 865), (810, 865), (810, 1010), (695, 1010)], fill=(235, 85, 95))
    for gx in range(685, 805, 24): d.line([gx, 865, gx + 15, 1010], fill=(255, 220, 225), width=4)
    d.rounded_rectangle([85, 815, 115, 868], radius=8, fill=(245, 248, 255), outline=(60, 65, 75), width=2)
    d.rounded_rectangle([125, 822, 152, 868], radius=8, fill=(55, 60, 72), outline=(30, 35, 45), width=2)
    for fx, fy in [(170, 935), (185, 950), (625, 930), (642, 952)]: d.ellipse([fx, fy, fx + 5, fy + 4], fill=(252, 248, 238))

def make_animated_2d_clip(sc, dur, c1, c2, mouth_env):
    W, H = 720, 1280
    sc_type = sc.get("scene_type", "room")
    zoom_dir = sc.get("zoom", "in")
    show_ppl = sc.get("show_people", False)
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
        m1, m2 = (m_val if is_c1 else 0.0), (m_val if not is_c1 else 0.0)
        prog_s = min(1.0, t / max(0.1, dur))

        if sc_type in ("brownie_cup", "pizza_base", "pizza_toppings", "cook_cut", "cook_oven", "pizza_done"):
            draw_detailed_kitchen_bg(d, BW, BH, t)
            if show_ppl:
                draw_human_character(d, 145, 865, (55, 130, 235), (42, 54, 82), (75, 50, 32), False, t, mouth_open=m1, scale=0.92)
                draw_human_character(d, 685, 865, (235, 95, 145), (48, 58, 86), (195, 105, 45), True, t, mouth_open=m2, scale=0.92)
            if sc_type == "brownie_cup":
                d.ellipse([255, 915, 565, 965], fill=(140, 85, 38))
                d.rounded_rectangle([510, 725, 595, 865], radius=32, outline=(215, 48, 55), width=22)
                d.rounded_rectangle([280, 675, 535, 940], radius=36, fill=(215, 48, 55), outline=(45, 30, 30), width=6)
                d.ellipse([295, 645, 520, 715], fill=(95, 52, 32))
            elif sc_type == "pizza_base":
                d.ellipse([170, 765, 650, 985], fill=(135, 80, 35))
                d.ellipse([175, 745, 645, 965], fill=(238, 198, 132), outline=(65, 45, 30), width=6)
                sr_w, sr_h = int(195 * prog_s), int(85 * prog_s)
                if sr_w > 28 and sr_h > 15:
                    d.ellipse([410 - sr_w, 855 - sr_h, 410 + sr_w, 855 + sr_h], fill=(210, 48, 42))
                    d.arc([410 - sr_w + 15, 855 - sr_h + 10, 410 + sr_w - 15, 855 + sr_h - 10], start=190, end=270, fill=(245, 110, 100), width=4)
                lx, ly = int(410 + math.cos(t * 7.0) * 110), int(780 + math.sin(t * 7.0) * 35)
                d.line([lx, ly, lx + 125, ly - 155], fill=(185, 195, 212), width=11)
                d.ellipse([lx - 28, ly - 15, lx + 28, ly + 15], fill=(210, 48, 42), outline=(50, 40, 40), width=3)
            elif sc_type == "pizza_toppings":
                d.ellipse([170, 765, 650, 985], fill=(135, 80, 35))
                d.ellipse([175, 745, 645, 965], fill=(238, 198, 132), outline=(65, 45, 30), width=6)
                d.ellipse([215, 770, 605, 940], fill=(210, 48, 42))
                for idx_t, (tx, ty) in enumerate([(295, 825), (410, 810), (515, 835), (345, 895), (475, 890)]):
                    cur_y = int(min(ty, 420 + prog_s * 700 - idx_t * 45))
                    if cur_y > 430:
                        d.ellipse([tx - 26, cur_y - 12, tx + 26, cur_y + 18], fill=(135, 28, 28))
                        d.ellipse([tx - 28, cur_y - 16, tx + 28, cur_y + 15], fill=(192, 42, 52), outline=(60, 30, 30), width=3)
                        d.ellipse([tx - 10, cur_y - 6, tx - 3, cur_y - 1], fill=(245, 175, 175))
                cheese_spots = [(265, 810), (355, 800), (455, 805), (535, 825), (275, 865), (385, 855), (485, 860), (315, 905), (415, 910), (505, 900)]
                for ch_i, (cx_f, cy_f) in enumerate(cheese_spots):
                    fall_y = int(min(cy_f, 380 + prog_s * 850 - ch_i * 35))
                    if fall_y > 390:
                        d.rounded_rectangle([cx_f - 14, fall_y - 4, cx_f + 16, fall_y + 7], radius=3, fill=(180, 130, 30))
                        d.rounded_rectangle([cx_f - 15, fall_y - 6, cx_f + 15, fall_y + 5], radius=3, fill=(254, 224, 78))
            elif sc_type == "cook_cut":
                d.rounded_rectangle([168, 765, 652, 985], radius=24, fill=(135, 80, 35))
                d.rounded_rectangle([170, 750, 650, 970], radius=24, fill=(228, 178, 118), outline=(70, 50, 35), width=6)
                cut_y = int(680 + abs(math.sin(t * 9.0)) * 130)
                kx = int(320 + ((t * 50) % 220))
                d.polygon([(kx, cut_y), (kx + 110, cut_y), (kx + 110, cut_y + 42), (kx + 15, cut_y + 42)], fill=(215, 225, 238), outline=(40, 45, 55), width=4)
            elif sc_type == "cook_oven":
                d.rounded_rectangle([136, 485, 684, 938], radius=24, fill=(135, 80, 35))
                d.rounded_rectangle([140, 470, 680, 920], radius=24, fill=(245, 242, 235), outline=(45, 50, 60), width=7)
                d.rounded_rectangle([180, 520, 520, 870], radius=14, fill=(255, 215, 110), outline=(45, 50, 60), width=5)
                d.rounded_rectangle([545, 530, 655, 595], radius=10, fill=(25, 32, 42))
                rem_sec = max(0, int(15 - prog_s * 15))
                d.text((600, 562), f"0:{rem_sec:02d}", fill=(95, 240, 130), font=f_ui, anchor="mm")
            else:
                d.ellipse([168, 762, 652, 986], fill=(135, 80, 35))
                d.ellipse([170, 740, 650, 970], fill=(232, 178, 95), outline=(60, 40, 25), width=6)
                d.ellipse([205, 765, 615, 945], fill=(250, 206, 75))
                for tx, ty in [(295, 825), (410, 810), (515, 835), (345, 895), (475, 890)]:
                    d.ellipse([tx - 28, ty - 16, tx + 28, ty + 16], fill=(195, 48, 55), outline=(60, 30, 30), width=3)
                for bx, by in [(365, 845), (445, 865), (390, 905)]:
                    d.ellipse([bx - 16, by - 9, bx + 16, by + 9], fill=(55, 175, 75), outline=(25, 90, 35), width=2)
        else:
            for sx, sy, sr, ph in stars:
                br = int(150 + 105 * math.sin(t * 3.2 + ph))
                d.ellipse([sx + 50, sy, sx + 50 + sr, sy + sr], fill=(br, br, min(255, br + 30)))
            draw_human_character(d, 280, floor_y, (55, 130, 235), (42, 54, 82), (75, 50, 32), False, t, mouth_open=m1, scale=1.15)
            draw_human_character(d, 540, floor_y, (235, 95, 145), (48, 58, 86), (195, 105, 45), True, t, mouth_open=m2, scale=1.15)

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
        if progress_cb: progress_cb(0, 1, 0, 1, "Сценарий", "Анализирую запрос и подбираю детали...")
        scenes, c1, c2 = build_script(topic_text, prev_scenes, is_edit)
        tot = len(scenes)
        for i, sc in enumerate(scenes, 1):
            wait_if_paused(ctrl_dict)
            au = f"a_{uid}_{i}.mp3"
            files.append(au)
            spk = sc.get("speaker", c1)
            v_style = sc.get("voice_style", "active_boy")
            is_girl = (spk.lower() == c2.lower()) or (v_style == "girl")
            if progress_cb: progress_cb(i, tot, i, tot, "Озвучка", f"Озвучиваю с эмоцией ({spk})...")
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
    def _keep_alive():
        while True:
            time.sleep(240)
            try: urllib.request.urlopen(APP_URL, timeout=10)
            except Exception: pass
    threading.Thread(target=_keep_alive, daemon=True).start()

    def _run_poll():
        while True:
            try:
                bot = telebot.TeleBot(TG_TOKEN)
                bot.remove_webhook()

                @bot.message_handler(commands=["start"])
                def start_cmd(m):
                    bot.reply_to(m, "Привет! Напиши любую тему или правку (например: «Сделай анимацию Как готовить пиццу» или «Добавь людей»)!")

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

                    has_new = any(w in low for w in ("тема", "сюжет", "рецепт", "готов", "пицц", "брауни", "космос", "школ", "ситуац", "персонажи", "герои", "сделай", "анимац", "видео", "мульт"))
                    has_edit = any(w in low for w in ("измени", "измини", "исправь", "испарвь", "поменяй", "переделай", "добавь", "убери", "сделай более"))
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
                    st_msg = bot.reply_to(m, f"🤔 Подбираю детали, эмоции и живой голос...\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~{init_sec // 60} мин {init_sec % 60} сек\n\n<i>Анализирую запрос...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id

                    def worker():
                        with GEN_LOCK:
                            video_file = None
                            t_start = time.monotonic()
                            state = {"head": "📝 Пишу сценарий...", "det": "Подбираю детали...", "rem": init_sec, "done": False, "last_text": ""}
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
                                            bot.send_video(cid, v, timeout=120, caption=f"✅ Готово! Сделано за {int(total_el) // 60} мин {int(total_el) % 60} сек.\n\nСоздать ещё (напиши тему) или изменить это (напиши «Добавь людей» / «Измени...»)?")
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
