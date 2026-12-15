import os, re, json, time, math, html, asyncio, textwrap, random, threading, subprocess, requests, telebot, edge_tts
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
    "ракета": "раке́та", "посадка": "поса́дка", "двигатели": "дви́гатели", "путешествие": "путеше́ствие"
}

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7!")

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
    if is_girl or voice_style == "girl":
        candidates = [("ru-RU-SvetlanaNeural", "-5%", "+2Hz"), ("ru-RU-DariyaNeural", "-4%", "+0Hz")]
    elif voice_style == "deep_boy":
        candidates = [("ru-RU-DmitryNeural", "-8%", "-7Hz"), ("ru-RU-DmitryNeural", "-6%", "-4Hz")]
    elif voice_style == "narrator":
        candidates = [("ru-RU-DmitryNeural", "-5%", "-1Hz"), ("ru-RU-DmitryNeural", "-3%", "+0Hz")]
    else:
        candidates = [("ru-RU-DmitryNeural", "-3%", "+4Hz"), ("ru-RU-DmitryNeural", "-2%", "+2Hz")]

    for v_name, rate, pitch in candidates:
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(edge_tts.Communicate(spoken, v_name, rate=rate, pitch=pitch).save(out))
            loop.close()
            if os.path.exists(out) and os.path.getsize(out) > 250:
                return
        except Exception:
            pass

    from gtts import gTTS
    raw = out + "_gtts.mp3"
    gTTS(text=text, lang="ru", slow=False).save(raw)
    af = "atempo=0.94" if (is_girl or voice_style == "girl") else "asetrate=24000*0.92,aresample=24000,atempo=1.02"
    subprocess.run(["ffmpeg", "-y", "-i", raw, "-af", af, "-c:a", "libmp3lame", "-q:a", "2", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if os.path.exists(raw): os.remove(raw)

def ask_free_ai(prompt_text, c1, c2, prev_scenes=None, is_edit=False):
    uniq = random.randint(1000, 999999)
    sys_p = (
        f"Ты талантливый режиссёр 2D-мультфильмов (вариация #{uniq}). Герои: '{c1}' и '{c2}'. "
        "ВАЖНО: Даже если пользователь написал коротко (например 'сделай анимацию как летят в космос'), САМ добавь живые, реалистичные детали из жизни (сборы, эмоции, взгляд в иллюминатор на Землю и Луну, бытовые мелочи, диалоги)! "
        "Сделай 6 последовательных, увлекательных сцен. Запрещено говорить слова 'Тема:', 'Сюжет:'. "
        "Выбери для каждой сцены подходящий 'scene_type': "
        "'cabin_prep' (внутри кабины ракеты/комнаты перед стартом с приборами), 'launchpad' (взлёт ракеты с космодрома), "
        "'porthole_view' (герои смотрят в круглый иллюминатор ракеты на пролетающую Луну, звёзды и Землю), "
        "'space_flight' (ракета летит мимо Луны и звёзд в космосе), 'moon_landing' (посадка на кратерную Луну и прогулка), "
        "'new_year' (уютная комната, нарядная ёлка, гирлянды, снег за окном), 'phone_alert' (герои дома со смартфоном), 'city_night' (уютный вечерний город). "
        "Верни СТРОГО JSON-массив без markdown: "
        "[{'time':'ЭТАП 1 · СБОРЫ','speaker':'" + c1 + "','gender':'boy|girl','voice_style':'active_boy|deep_boy|girl|narrator','scene_type':'cabin_prep','badge':'ПРОВЕРКА СИСТЕМ','text':'Естественная, спокойная реплика с жизненными деталями на русском'}]"
    )
    user_msg = f"Прошлый сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\nПравка: {prompt_text}" if (is_edit and prev_scenes) else f"{prompt_text} (добавь побольше жизненных деталей и атмосферы #{uniq})"
    for ep in ["https://" + "api.llm7.io/v1/chat/completions", "https://" + "text.pollinations.ai/openai"]:
        try:
            r = requests.post(ep, json={"model": "gpt-4o-mini", "temperature": 0.85, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]}, timeout=12)
            if r.status_code == 200:
                raw = r.json()["choices"][0]["message"]["content"].strip()
                data = json.loads(raw[raw.find("["):raw.rfind("]")+1])
                if isinstance(data, list) and len(data) > 0: return data
        except Exception: pass
    return None

def build_script(topic_text, prev_scenes=None, is_edit=False):
    c1, c2 = extract_characters(topic_text)
    ai_res = ask_free_ai(topic_text, c1, c2, prev_scenes, is_edit)
    if ai_res: return ai_res, c1, c2
    if is_edit and prev_scenes:
        for sc in prev_scenes: sc["text"] = f"{sc['text']} {topic_text}"
        return prev_scenes, c1, c2

    t = topic_text.lower()
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+2\s*д\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:|персонажи\s*:)", " ", topic_text, flags=re.I)
    clean = re.sub(r"\s+", " ", clean).strip()

    if any(w in t for w in ("космос", "ракет", "лун", "планет", "звезд")):
        return [
            {"time": "ЭТАП 1 · В КАБИНЕ", "speaker": c1, "voice_style": "narrator", "scene_type": "cabin_prep", "badge": "ПРОВЕРКА ПРИБОРОВ",
             "text": f"{c2}, ремни пристёгнуты, датчики давления в норме. Немного волнительно перед первым полётом, правда?"},
            {"time": "ЭТАП 2 · СТАРТ", "speaker": c2, "voice_style": "girl", "scene_type": "launchpad", "badge": "ПОЕХАЛИ!",
             "text": f"Ещё бы! Слышишь, как гудят двигатели? Три, два, один — мы отрываемся от Земли!"},
            {"time": "ЭТАП 3 · ИЛЛЮМИНАТОР", "speaker": c1, "voice_style": "active_boy", "scene_type": "porthole_view", "badge": "ВИД НА ЛУНУ",
             "text": f"Посмотри в иллюминатор, {c2}! Там в темноте светится огромная Луна, а вдалеке видна наша голубая Земля!"},
            {"time": "ЭТАП 4 · ОРБИТА", "speaker": c2, "voice_style": "girl", "scene_type": "space_flight", "badge": "ПОЛЁТ В КОСМОСЕ",
             "text": f"Какая тишина вокруг... Мы пролетаем прямо мимо серебристых кратеров и готовимся к посадке!"},
            {"time": "ЭТАП 5 · НА ЛУНЕ", "speaker": c1, "voice_style": "deep_boy", "scene_type": "moon_landing", "badge": "ПЕРВЫЙ ШАГ",
             "text": f"Касание мягкое! Выходим наружу — здесь каждый шаг ощущается словно лёгкий прыжок в невесомости!"}
        ], c1, c2

    if any(w in t for w in ("нов", "год", "ёлк", "елк", "снег", "подарк")):
        return [
            {"time": "ВЕЧЕР · ДОМА", "speaker": c1, "voice_style": "narrator", "scene_type": "new_year", "badge": "ЗИМНИЙ ВЕЧЕР",
             "text": f"{c2}, за окном уже кружится пушистый снег, а в комнате пахнет мандаринами. Пора доставать игрушки!"},
            {"time": "УКРАШАЕМ ЁЛКУ", "speaker": c2, "voice_style": "girl", "scene_type": "new_year", "badge": "ГИРЛЯНДЫ И ШАРЫ",
             "text": f"Я повешу стеклянные шары на верхние ветки, а ты включай гирлянду — пусть вся комната засияет!"},
            {"time": "ПРАЗДНИК", "speaker": c1, "voice_style": "active_boy", "scene_type": "new_year", "badge": "С НОВЫМ ГОДОМ!",
             "text": f"Смотри, под ёлкой уже лежат коробки с подарками! Самый тёплый и волшебный вечер в году!"}
        ], c1, c2

    parts = [p.strip() for p in re.split(r"[\n\.!?]+", clean) if len(p.strip()) > 3]
    s1 = parts[0] if parts else clean
    return [
        {"time": "СЦЕНА 1 · НАЧАЛО", "speaker": c1, "voice_style": "narrator", "scene_type": "city_night", "badge": "НАЧАЛО ИСТОРИИ",
         "text": f"Обычный вечер начинался спокойно, но внезапно всё изменилось: {s1[:60]}."},
        {"time": "СЦЕНА 2 · ДЕТАЛИ", "speaker": c2, "voice_style": "girl", "scene_type": "phone_alert", "badge": "НЕОЖИДАННОСТЬ",
         "text": f"{c1}, посмотри внимательно! Нужно разобраться, что происходит, и придумать план действий!"},
        {"time": "СЦЕНА 3 · РЕШЕНИЕ", "speaker": c1, "voice_style": "active_boy", "scene_type": "cabin_prep", "badge": "ЗА ДЕЛО!",
         "text": f"Всё под контролем! Проверяем каждую мелочь и доводим дело до отличного результата!"},
        {"time": "СЦЕНА 4 · ФИНАЛ", "speaker": c2, "voice_style": "girl", "scene_type": "city_night", "badge": "ОТЛИЧНЫЙ ИТОГ",
         "text": f"У нас получилось, {c1}! Вот так обычная история превратилась в настоящее приключение!"}
    ], c1, c2

def draw_detailed_character(d, cx, fy, shirt_col, hair_col, is_girl, t, talk=False, walk=False, scale=1.0):
    swing = (math.sin(t * 7.5) * 14 if walk else math.sin(t * 2.5) * 2) * scale
    bounce = (abs(math.sin(t * 7.5)) * 6 if walk else abs(math.sin(t * 2.2)) * 2) * scale
    fy = int(fy - bounce)
    s = scale
    # Тень под ногами
    d.ellipse([cx - int(32*s), fy - int(6*s), cx + int(32*s), fy + int(8*s)], fill=(8, 12, 22))
    # Ноги и обувь
    for side in (-1, 1):
        fx = cx + int(side * 12 * s + side * swing)
        d.line([cx + int(side * 11 * s), fy - int(52 * s), fx, fy - int(6 * s)], fill=(34, 42, 62), width=max(4, int(11 * s)))
        d.rounded_rectangle([fx - int(10*s), fy - int(10*s), fx + int(12*s), fy + int(2*s)], radius=int(5*s), fill=(50, 60, 85))
    # Туловище с воротником и тенью
    d.rounded_rectangle([cx - int(28*s), fy - int(130*s), cx + int(28*s), fy - int(46*s)], radius=int(24*s), fill=shirt_col)
    d.line([cx, fy - int(125*s), cx, fy - int(50*s)], fill=(255, 255, 255), width=max(1, int(2*s)))
    # Руки с живой жестикуляцией
    arm_ang = (math.sin(t * 6.5) * 18 if talk else math.sin(t * 2.5) * 5) * s
    d.line([cx - int(25*s), fy - int(112*s), cx - int(44*s), fy - int(72*s) - int(arm_ang)], fill=shirt_col, width=max(3, int(9*s)))
    d.line([cx + int(25*s), fy - int(112*s), cx + int(44*s), fy - int(72*s) + int(arm_ang)], fill=shirt_col, width=max(3, int(9*s)))
    d.ellipse([cx - int(49*s), fy - int(77*s) - int(arm_ang), cx - int(39*s), fy - int(67*s) - int(arm_ang)], fill=(238, 198, 168))
    d.ellipse([cx + int(39*s), fy - int(77*s) + int(arm_ang), cx + int(49*s), fy - int(67*s) + int(arm_ang)], fill=(238, 198, 168))
    # Голова, шея и объёмная причёска
    d.rectangle([cx - int(7*s), fy - int(138*s), cx + int(7*s), fy - int(126*s)], fill=(220, 178, 148))
    d.ellipse([cx - int(26*s), fy - int(184*s), cx + int(26*s), fy - int(132*s)], fill=(238, 198, 168))
    d.arc([cx - int(28*s), fy - int(188*s), cx + int(28*s), fy - int(142*s)], start=175, end=365, fill=hair_col, width=max(4, int(12*s)))
    if is_girl:
        d.ellipse([cx + int(18*s), fy - int(176*s), cx + int(36*s), fy - int(146*s)], fill=hair_col)
    # Детали лица: брови, глаза с белками, зрачками и бликами, румянец и рот
    for side in (-1, 1):
        ex = cx + int(side * 10 * s)
        ey = fy - int(160 * s)
        d.line([ex - int(6*s), ey - int(9*s), ex + int(6*s), ey - int(10*s)], fill=hair_col, width=max(1, int(2*s)))
        d.ellipse([ex - int(5*s), ey - int(5*s), ex + int(5*s), ey + int(5*s)], fill=(255, 255, 255))
        d.ellipse([ex - int(3*s), ey - int(3*s), ex + int(3*s), ey + int(3*s)], fill=(25, 35, 55))
        d.ellipse([ex - int(1*s), ey - int(2*s), ex + int(1*s), ey], fill=(255, 255, 255))
    if talk and int(t * 7) % 2 == 0:
        d.ellipse([cx - int(7*s), fy - int(148*s), cx + int(7*s), fy - int(138*s)], fill=(185, 65, 75))
    else:
        d.arc([cx - int(8*s), fy - int(150*s), cx + int(8*s), fy - int(140*s)], start=10, end=170, fill=(65, 40, 40), width=max(1, int(2*s)))
def make_animated_2d_clip(sc, dur, c1, c2):
    import numpy as np
    W, H = 720, 1280
    sc_type = sc.get("scene_type", "city_night")
    t_lbl = sc.get("time", "")
    badge = sc.get("badge", "")
    spk = sc.get("speaker", c1)
    text = sc.get("text", "")
    is_c1 = (spk.lower() == c1.lower())
    words = text.split()

    rng = random.Random(hash(text) & 0xFFFF)
    stars = [(rng.randint(15, W - 15), rng.randint(20, 820), rng.randint(2, 5), rng.uniform(0, 6.28)) for _ in range(65)]
    buildings = [(x, rng.randint(260, 520)) for x in range(10, W, 115)]

    try:
        f_badge = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
        f_time = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 25)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 46)
        f_ui = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    except:
        f_badge = f_time = f_sub = f_ui = ImageFont.load_default()

    def render_frame(t):
        img = Image.new("RGB", (W, H), (14, 20, 38))
        d = ImageDraw.Draw(img)
        floor_y = 870
        d.rectangle([0, floor_y, W, H], fill=(10, 14, 26))

        for sx, sy, sr, ph in stars:
            br = int(150 + 105 * math.sin(t * 3.2 + ph))
            d.ellipse([sx, sy, sx + sr, sy + sr], fill=(br, br, min(255, br + 30)))

        if sc_type == "porthole_view":
            d.rectangle([0, 0, W, floor_y], fill=(34, 42, 64))
            d.rectangle([0, 680, W, floor_y], fill=(24, 30, 48))
            px, py, pr = 360, 430, 215
            d.ellipse([px - pr - 22, py - pr - 22, px + pr + 22, py + pr + 22], fill=(75, 88, 118), outline=(25, 30, 45), width=6)
            d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(8, 12, 26))
            for sx, sy, sr, ph in stars[:30]:
                if (sx - px)**2 + (sy - py)**2 < (pr - 15)**2:
                    d.ellipse([sx, sy, sx + sr, sy + sr], fill=(240, 245, 255))
            mx = int(px + 55 - (t / max(0.1, dur)) * 45)
            my = int(py - 20 + math.sin(t * 1.5) * 10)
            d.ellipse([mx - 95, my - 95, mx + 95, my + 95], fill=(215, 220, 232))
            for cx_m, cy_m, cr_m in [(mx - 30, my - 25, 22), (mx + 25, my + 15, 28), (mx - 10, my + 40, 16), (mx + 35, my - 35, 14)]:
                d.ellipse([cx_m - cr_m, cy_m - cr_m, cx_m + cr_m, cy_m + cr_m], fill=(175, 182, 198))
            d.ellipse([px - 165, py + 75, px - 65, py + 175], fill=(45, 135, 235))
            draw_detailed_character(d, 190, floor_y, (235, 240, 250), (80, 55, 35), False, t, talk=is_c1, walk=False, scale=1.15)
            draw_detailed_character(d, 530, floor_y, (245, 215, 230), (210, 110, 50), True, t, talk=not is_c1, walk=False, scale=1.15)

        elif sc_type == "cabin_prep":
            d.rectangle([0, 0, W, floor_y], fill=(32, 40, 62))
            d.rounded_rectangle([80, 520, W - 80, floor_y], radius=24, fill=(44, 54, 80), outline=(22, 28, 44), width=5)
            for idx_l, lx in enumerate(range(130, W - 130, 65)):
                col = (70, 225, 130) if (idx_l + int(t * 4)) % 3 != 0 else (245, 185, 50)
                d.ellipse([lx - 12, 555, lx + 12, 579], fill=col)
            d.rounded_rectangle([260, 280, 460, 430], radius=18, fill=(18, 26, 46), outline=(85, 100, 135), width=5)
            d.text((360, 355), "СИСТЕМЫ: ОК", fill=(80, 235, 145), font=f_ui, anchor="mm")
            draw_detailed_character(d, 230, floor_y, (235, 240, 250), (80, 55, 35), False, t, talk=is_c1, walk=False, scale=1.1)
            draw_detailed_character(d, 490, floor_y, (245, 215, 230), (210, 110, 50), True, t, talk=not is_c1, walk=False, scale=1.1)

        elif sc_type in ("launchpad", "space_flight"):
            if sc_type == "launchpad":
                d.rectangle([0, 0, W, floor_y], fill=(24, 42, 82))
                for sx, sy, sr, ph in stars[:25]:
                    d.ellipse([sx, sy, sx + sr, sy + sr], fill=(220, 230, 255))
                d.rectangle([225, 410, 265, floor_y], fill=(75, 88, 115))
                ry = int(floor_y - 120 - (t / max(0.1, dur)) * 460)
            else:
                d.ellipse([-120, 740, W + 120, 1380], fill=(35, 120, 220))
                d.ellipse([140, 780, 380, 920], fill=(65, 180, 100))
                ry = int(550 - math.sin(t * 2.0) * 30 - (t / max(0.1, dur)) * 110)

            rx = 360 + int(math.sin(t * 7.0) * 3)
            flame_h = 80 + int(26 * abs(math.sin(t * 20.0)))
            d.polygon([(rx - 28, ry + 70), (rx + 28, ry + 70), (rx, ry + 70 + flame_h)], fill=(255, 115, 30))
            d.polygon([(rx - 15, ry + 70), (rx + 15, ry + 70), (rx, ry + 70 + int(flame_h * 0.65))], fill=(255, 230, 80))
            d.polygon([(rx - 38, ry + 70), (rx - 62, ry + 98), (rx - 38, ry + 28)], fill=(225, 65, 65))
            d.polygon([(rx + 38, ry + 70), (rx + 62, ry + 98), (rx + 38, ry + 28)], fill=(225, 65, 65))
            d.rounded_rectangle([rx - 38, ry - 92, rx + 38, ry + 75], radius=32, fill=(238, 242, 252))
            d.polygon([(rx - 38, ry - 60), (rx + 38, ry - 60), (rx, ry - 140)], fill=(225, 65, 65))
            d.ellipse([rx - 20, ry - 46, rx + 20, ry - 6], fill=(65, 180, 245), outline=(45, 55, 75), width=5)

        elif sc_type == "moon_landing":
            d.ellipse([-140, 680, W + 140, 1320], fill=(202, 208, 224))
            for cx_m, cy_m, cr_m in [(180, 760, 48), (510, 740, 62), (350, 815, 38), (110, 835, 32)]:
                d.ellipse([cx_m - cr_m, cy_m - cr_m//2, cx_m + cr_m, cy_m + cr_m//2], fill=(160, 166, 184))
            d.rounded_rectangle([90, 565, 195, 675], radius=22, fill=(240, 190, 55))
            jump1 = abs(math.sin(t * 2.8)) * 70
            jump2 = abs(math.cos(t * 2.8)) * 70
            draw_detailed_character(d, 340, 745 - jump1, (240, 245, 255), (80, 55, 35), False, t, talk=is_c1, walk=True, scale=1.05)
            draw_detailed_character(d, 510, 745 - jump2, (255, 220, 235), (210, 110, 50), True, t, talk=not is_c1, walk=True, scale=1.05)

        elif sc_type == "new_year":
            d.rectangle([0, 0, W, floor_y], fill=(20, 28, 52))
            tx = 360
            for tier in range(3):
                yt = 350 + tier * 115
                wh = 75 + tier * 58
                d.polygon([(tx, yt), (tx - wh, yt + 155), (tx + wh, yt + 155)], fill=(28, 145, 65))
            d.polygon([(tx, 305), (tx - 20, 352), (tx + 20, 352)], fill=(255, 215, 40))
            for idx_b, (bx, by) in enumerate([(330, 465), (390, 485), (300, 585), (420, 595), (270, 705), (440, 715)]):
                col = (255, 80, 90) if (idx_b + int(t * 3)) % 2 == 0 else (255, 225, 70)
                d.ellipse([bx - 11, by - 11, bx + 11, by + 11], fill=col)
            draw_detailed_character(d, 170, floor_y, (55, 130, 235), (80, 55, 35), False, t, talk=is_c1, walk=True, scale=1.08)
            draw_detailed_character(d, 550, floor_y, (235, 95, 145), (210, 115, 50), True, t, talk=not is_c1, walk=True, scale=1.08)

        else:
            for bx, bh in buildings:
                d.rectangle([bx, floor_y - bh, bx + 98, floor_y], fill=(24, 32, 56))
                for wy in range(floor_y - bh + 25, floor_y - 30, 42):
                    for wx in (bx + 18, bx + 58):
                        lit = ((wx + wy + int(t * 1.5)) % 3 != 0)
                        d.rectangle([wx, wy, wx + 22, wy + 24], fill=(245, 195, 65) if lit else (16, 22, 38))
            draw_detailed_character(d, 250, floor_y, (55, 130, 235), (80, 55, 35), False, t, talk=is_c1, walk=True, scale=1.1)
            draw_detailed_character(d, 470, floor_y, (235, 95, 145), (210, 115, 50), True, t, talk=not is_c1, walk=True, scale=1.1)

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
    while ctrl_dict.get("paused", False) and not ctrl_dict.get("abort", False):
        time.sleep(0.5)
    if ctrl_dict.get("abort", False):
        raise RuntimeError("ABORTED_BY_NEW_TASK")

def render_video_pipeline(topic_text, uid, prev_scenes=None, is_edit=False, progress_cb=None, ctrl_dict=None):
    if ctrl_dict is None: ctrl_dict = {"paused": False, "abort": False}
    files, clips = [], []
    out = f"video_{uid}.mp4"
    try:
        wait_if_paused(ctrl_dict)
        if progress_cb: progress_cb(0, 1, 0, 1, "Сценарий", "Придумываю жизненные детали...")
        scenes, c1, c2 = build_script(topic_text, prev_scenes, is_edit)
        tot = len(scenes)
        total_micro = tot * 2 + 1
        done_micro = 0

        for i, sc in enumerate(scenes, 1):
            wait_if_paused(ctrl_dict)
            t_lbl = sc.get("time", f"Сцена {i}")
            au = f"a_{uid}_{i}.mp3"
            files.append(au)
            spk = sc.get("speaker", c1)
            v_style = sc.get("voice_style", "active_boy")
            is_girl = (spk.lower() == c2.lower()) or (v_style == "girl")

            if progress_cb: progress_cb(i, tot, done_micro, total_micro, t_lbl, f"Озвучиваю ({spk}): «{sc['text'][:35]}...»")
            make_reference_voice(sc["text"], v_style, is_girl, au)
            done_micro += 1
            ac = AudioFileClip(au)
            dur = ac.duration + 0.25

            if progress_cb: progress_cb(i, tot, done_micro, total_micro, t_lbl, f"Отрисовываю 24 FPS сцену: {sc.get('badge', t_lbl)}...")
            clips.append(make_animated_2d_clip(sc, dur, c1, c2).set_audio(ac))
            done_micro += 1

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
    def _run_poll():
        while True:
            try:
                bot = telebot.TeleBot(TG_TOKEN)
                bot.remove_webhook()

                @bot.message_handler(commands=["start"])
                def start_cmd(m):
                    bot.reply_to(m, "Привет! Напиши идею — добавлю жизненные детали, нарисую 2D-анимацию и озвучу естественными голосами!")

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
                    init_sec = int(28 * get_avg_step_time())
                    mode_txt = "✏️ Переделываю сценарий и анимацию..." if is_edit else "🤔 Добавляю жизненные детали и готовлю сцены..."
                    st_msg = bot.reply_to(m, f"{mode_txt}\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~{init_sec // 60} мин {init_sec % 60} сек\n\n<i>Анализирую запрос...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id

                    def worker():
                        with GEN_LOCK:
                            video_file = None
                            t_start = time.monotonic()
                            state = {"head": "📝 Пишу сценарий...", "det": "Придумываю детали...", "rem": init_sec, "done": False, "last_text": ""}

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
                                    elif cur == 0:
                                        state["head"] = "📝 Пишу сценарий с деталями..."
                                    else:
                                        state["rem"] = max(5, int(tot * 5.2 * spd) + (tot - cur))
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
            except Exception:
                time.sleep(3)

    threading.Thread(target=_run_poll, daemon=True).start()
    return True

start_telegram_bot()
st.info("Бот @VideoAI_free работает 24/7 в Telegram.")
