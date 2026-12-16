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
    "учебники": "уче́бники", "портфель": "портфе́ль", "перемена": "переме́на", "одноклассники": "однокла́ссники"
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
    if "!" in text or any(w in t for w in ("ура", "вкусн", "тянет", "супер", "отличн", "круто", "быстр", "горяч", "посмотри", "вау", "наконец")):
        return "excited"
    if "?" in text or any(w in t for w in ("представь", "тишина", "вдруг", "секрет", "однажды", "вечер", "почему", "зачем")):
        return "intrigue"
    return "calm"

def get_avg_step_time():
    if os.path.exists(SPEED_FILE):
        try: return float(json.load(open(SPEED_FILE)).get("sec_per_step", 2.5))
        except Exception: pass
    return 2.5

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
            # Студийная эквализация и форманты под твои 4 MP3-эталона
            if is_girl or voice_style == "girl":
                sp = "xenia"
                af = "asetrate=48000*1.01,aresample=48000,equalizer=f=220:t=q:w=1:g=2,atempo=1.01" if emo == "excited" else "equalizer=f=220:t=q:w=1:g=2,atempo=0.98"
            elif voice_style == "deep_boy":
                sp = "aidar"
                af = "asetrate=48000*0.93,aresample=48000,equalizer=f=130:t=q:w=1:g=4,atempo=1.01" if emo == "excited" else "asetrate=48000*0.91,aresample=48000,equalizer=f=130:t=q:w=1:g=4,atempo=0.98"
            elif voice_style == "narrator":
                sp = "eugene"
                af = "equalizer=f=150:t=q:w=1:g=3,atempo=1.02" if emo == "excited" else "equalizer=f=150:t=q:w=1:g=3,atempo=0.98"
            else:
                sp = "aidar"
                af = "asetrate=48000*1.02,aresample=48000,equalizer=f=180:t=q:w=1:g=2,atempo=1.02" if emo == "excited" else "equalizer=f=180:t=q:w=1:g=2,atempo=0.99"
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
        f"Ты профессиональный режиссёр и сценарист 2D-анимации. Персонажи: '{c1}' (парень) и '{c2}' (девушка). "
        "ГЛАВНОЕ ПРАВИЛО: Строго следуй теме пользователя! Если пишут про ШКОЛУ — действие происходит в школе (парты, доска, тетради, учитель, звонок). Никогда не подменяй тему! "
        "ЗАПРЕЩЕНО писать банальные фразы вроде 'Смотри, как круто', 'Всё получилось', 'Ура, мы справились'. "
        "Пиши ПОДРОБНЫЕ, ЖИВЫЕ, ОСМЫСЛЕННЫЕ реплики (по 15–25 слов на сцену): герои должны объяснять детали, описывать то, на что они смотрят и что делают руками! "
        "Для каждой сцены задай: "
        "- 'scene_type': выбери строго из: 'school_class' (класс с доской и партами), 'school_hall' (школьный коридор со шкафчиками), "
        "'pizza_base', 'pizza_toppings', 'cook_cut', 'cook_oven', 'pizza_done', 'brownie_cup', "
        "'porthole_view', 'cabin_prep', 'launchpad', 'moon_landing', 'street_walk' (городская улица с домами и деревьями), 'room' (комната с окном и столом). "
        "- 'cam_move': 'zoom_in' (плавный наезд камеры на объект), 'zoom_out' (отъезд), 'pan_right' (облет/панорама вправо), 'pan_left' (панорама влево). "
        "- 'action': 'point_board' (указывает на доску/объект), 'walk_to_center' (идёт к цели), 'talk_gesture' (активно объясняет жестами). "
        "- 'show_people': true (показывать людей в кадре) или false (только крупный план предмета). "
        "Верни ТОЛЬКО чистый JSON-массив без markdown: "
        "[{'speaker':'" + c1 + "','voice_style':'narrator|active_boy|deep_boy|girl','scene_type':'school_class','cam_move':'zoom_in','action':'point_board','show_people':true,'text':'Подробная, умная реплика с описанием деталей'}]"
    )
    user_msg = f"Текущий сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\nПравка пользователя: {prompt_text}" if (is_edit and prev_scenes) else f"Создай подробный, умный сценарий строго по теме: {prompt_text}"
    endpoints = [
        ("https://" + "text.pollinations.ai/openai", "openai"),
        ("https://" + "api.llm7.io/v1/chat/completions", "gpt-4o-mini"),
        ("https://" + "text.pollinations.ai/openai", "mistral")
    ]
    for url, mdl in endpoints:
        try:
            r = requests.post(url, json={"model": mdl, "temperature": 0.7, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]}, timeout=18)
            if r.status_code == 200:
                raw = r.json()["choices"][0]["message"]["content"].strip()
                data = json.loads(raw[raw.find("["):raw.rfind("]")+1])
                if isinstance(data, list) and len(data) >= 2: return data
        except Exception: pass
    return None

def build_script(topic_text, prev_scenes=None, is_edit=False):
    c1, c2 = extract_characters(topic_text)
    ai_scenes = ask_smart_director(topic_text, c1, c2, prev_scenes, is_edit)
    if ai_scenes: return ai_scenes, c1, c2

    t = topic_text.lower()
    want_people = not any(w in t for w in ("без люд", "убери люд"))
    if is_edit and prev_scenes:
        if any(w in t for w in ("добавь люд", "покажи люд")):
            for sc in prev_scenes: sc["show_people"] = True
        elif any(w in t for w in ("убери люд", "без люд")):
            for sc in prev_scenes: sc["show_people"] = False
        else:
            for sc in prev_scenes: sc["text"] = f"{sc['text']} {topic_text}"
        return prev_scenes, c1, c2

    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip()

    if any(w in t for w in ("школ", "урок", "класс", "учител", "парт", "экзамен", "контрольн", "доск", "учеб", "перемен")):
        return [
            {"speaker": c1, "voice_style": "narrator", "scene_type": "school_hall", "cam_move": "pan_right", "action": "walk_to_center", "show_people": True,
             "text": f"Утренний звонок разносится по школьному коридору: {c1} и {c2} спешат к кабинету, на ходу проверяя тетради с домашним заданием."},
            {"speaker": c2, "voice_style": "girl", "scene_type": "school_class", "cam_move": "zoom_in", "action": "point_board", "show_people": True,
             "text": f"Посмотри на зелёную доску, {c1}! Учитель уже расписал сложную формулу, а в учебнике на парте открыта нужная страница."},
            {"speaker": c1, "voice_style": "active_boy", "scene_type": "school_class", "cam_move": "pan_left", "action": "point_board", "show_people": True,
             "text": f"Я разобрался в каждом шаге решения! Если подставить значения из задачи, ответ сходится с точностью до единицы."},
            {"speaker": c2, "voice_style": "girl", "scene_type": "school_hall", "cam_move": "zoom_out", "action": "talk_gesture", "show_people": True,
             "text": f"Звонок на перемену! Мы успели записать весь конспект и первыми сдали тетради на проверку."}
        ], c1, c2

    if any(w in t for w in ("готов", "рецепт", "пицц", "кухн", "еда", "брауни")):
        ppl = any(w in t for w in ("люд", "человек", "повар", "персонаж"))
        return [
            {"speaker": c1, "voice_style": "narrator", "scene_type": "pizza_base", "zoom": "in", "cam_move": "zoom_in", "action": "talk_gesture", "show_people": ppl,
             "text": "Берём мягкую пшеничную основу для пиццы и половником равномерно распределяем густой томатный соус с базиликом по всей поверхности."},
            {"speaker": c1, "voice_style": "active_boy", "scene_type": "pizza_toppings", "zoom": "in", "cam_move": "pan_right", "action": "talk_gesture", "show_people": ppl,
             "text": "Сверху аккуратно выкладываем тонкие ломтики колбасы, кружочки спелых томатов и засыпаем тёртой моцареллой, чтобы образовалась тягучая корочка."},
            {"speaker": c1, "voice_style": "narrator", "scene_type": "cook_oven", "zoom": "out", "cam_move": "zoom_out", "action": "talk_gesture", "show_people": ppl,
             "text": "Отправляем противень в разогретую до двухсот градусов духовку: сыр начинает плавиться и подрумяниваться буквально на глазах."},
            {"speaker": c1, "voice_style": "active_boy", "scene_type": "pizza_done", "zoom": "in", "cam_move": "zoom_in", "action": "talk_gesture", "show_people": ppl,
             "text": "Достаём горячую пиццу с хрустящими бортиками, украшаем свежими листьями зелёного базилика и подаём к столу."}
        ], c1, c2

    return [
        {"speaker": c1, "voice_style": "narrator", "scene_type": "street_walk", "cam_move": "pan_right", "action": "walk_to_center", "show_people": True,
         "text": f"История начинается прямо сейчас: {c1} и {c2} внимательно изучают ситуацию вокруг и обсуждают, как реализовать задуманное — {clean[:55]}."},
        {"speaker": c2, "voice_style": "girl", "scene_type": "room", "cam_move": "zoom_in", "action": "point_board", "show_people": True,
         "text": f"Обрати внимание на каждую деталь, {c1}: если разложить задачу на последовательные шаги, всё становится предельно понятным."},
        {"speaker": c1, "voice_style": "active_boy", "scene_type": "room", "cam_move": "zoom_out", "action": "talk_gesture", "show_people": True,
         "text": f"Именно так и работает продуманный подход — каждая деталь встала на своё место, а результат превзошёл все ожидания."}
    ], c1, c2

def draw_human_character(d, cx, fy, top_col, pants_col, hair_col, is_girl, t, mouth_open=0.0, action="talk_gesture", look_dir=0, scale=1.0):
    s = scale
    walk = (action == "walk_to_center")
    point = (action == "point_board")
    step = math.sin(t * 7.5) * 16 * s if walk else 0
    bob = abs(math.sin(t * 7.5)) * 6 * s if walk else abs(math.sin(t * 2.2)) * 2 * s
    fy = int(fy - bob)

    # Двойная мягкая тень под ногами
    d.ellipse([cx - int(40*s), fy - int(4*s), cx + int(40*s), fy + int(11*s)], fill=(18, 22, 32))
    d.ellipse([cx - int(26*s), fy - int(2*s), cx + int(26*s), fy + int(8*s)], fill=(10, 14, 22))

    # Ноги с коленями и кроссовки
    for side in (-1, 1):
        hip_x, hip_y = cx + int(side * 12 * s), fy - int(68 * s)
        foot_x, foot_y = cx + int(side * 14 * s + side * step), fy - int(8 * s)
        knee_x, knee_y = (hip_x + foot_x) // 2 + int(side * 3 * s), (hip_y + foot_y) // 2
        d.line([hip_x, hip_y, knee_x, knee_y], fill=pants_col, width=max(5, int(14 * s)))
        d.line([knee_x, knee_y, foot_x, foot_y], fill=pants_col, width=max(5, int(13 * s)))
        d.rounded_rectangle([foot_x - int(11*s), foot_y - int(8*s), foot_x + int(15*s), foot_y + int(5*s)], radius=int(5*s), fill=(42, 48, 68))
        d.line([foot_x - int(10*s), foot_y + int(4*s), foot_x + int(14*s), foot_y + int(4*s)], fill=(245, 248, 255), width=max(2, int(3*s)))

    # Торс с воротником
    d.polygon([(cx - int(27*s), fy - int(132*s)), (cx + int(27*s), fy - int(132*s)), (cx + int(23*s), fy - int(64*s)), (cx - int(23*s), fy - int(64*s))], fill=top_col)
    d.rounded_rectangle([cx - int(29*s), fy - int(136*s), cx + int(29*s), fy - int(110*s)], radius=int(14*s), fill=top_col)

    # Руки: либо указывает рукой на объект (доску/пиццу), либо активно жестикулирует
    gest = math.sin(t * 6.5) * 18 * s if mouth_open > 0.12 else math.sin(t * 2.5) * 4 * s
    for side in (-1, 1):
        sh_x, sh_y = cx + int(side * 28 * s), fy - int(124 * s)
        if point and ((side == 1 and look_dir >= 0) or (side == -1 and look_dir < 0)):
            el_x = cx + int(side * 46 * s)
            el_y = fy - int(138 * s)
            ha_x = cx + int(side * 66 * s)
            ha_y = fy - int(154 * s) + int(math.sin(t * 4.0) * 5 * s)
        else:
            el_x = cx + int(side * 38 * s)
            el_y = fy - int(94 * s)
            ha_x = cx + int(side * 34 * s)
            ha_y = fy - int(68 * s) - (int(gest) if side == 1 else -int(gest * 0.4))
        d.line([sh_x, sh_y, el_x, el_y], fill=top_col, width=max(4, int(11 * s)))
        d.line([el_x, el_y, ha_x, ha_y], fill=top_col, width=max(4, int(10 * s)))
        d.ellipse([ha_x - int(6*s), ha_y - int(6*s), ha_x + int(6*s), ha_y + int(6*s)], fill=(242, 204, 176))

    # Шея и голова со смещением взгляда (look_dir: -1 влево, 0 прямо, +1 вправо)
    d.rectangle([cx - int(8*s), fy - int(146*s), cx + int(8*s), fy - int(132*s)], fill=(224, 182, 154))
    if is_girl:
        d.rounded_rectangle([cx - int(28*s), fy - int(185*s), cx + int(28*s), fy - int(130*s)], radius=int(18*s), fill=hair_col)
    d.ellipse([cx - int(24*s), fy - int(192*s), cx + int(24*s), fy - int(140*s)], fill=(242, 204, 176))
    d.pieslice([cx - int(26*s), fy - int(196*s), cx + int(26*s), fy - int(156*s)], start=175, end=365, fill=hair_col)

    gaze_x = int(look_dir * 4 * s)
    for side in (-1, 1):
        ex = cx + int(side * 9 * s) + gaze_x
        ey = fy - int(166 * s)
        d.arc([ex - int(6*s), ey - int(10*s), ex + int(6*s), ey - int(4*s)], start=190, end=350, fill=hair_col, width=max(1, int(2*s)))
        d.ellipse([ex - int(4*s), ey - int(4*s), ex + int(4*s), ey + int(4*s)], fill=(255, 255, 255))
        d.ellipse([ex - int(2*s) + int(look_dir*1.5*s), ey - int(2*s), ex + int(2*s) + int(look_dir*1.5*s), ey + int(2*s)], fill=(30, 40, 60))

    mx = cx + gaze_x
    if mouth_open > 0.14:
        mh = max(2, int(8 * s * mouth_open))
        d.ellipse([mx - int(7*s), fy - int(149*s) - mh//2, mx + int(7*s), fy - int(149*s) + mh], fill=(185, 60, 70))
    else:
        d.arc([mx - int(7*s), fy - int(153*s), mx + int(7*s), fy - int(145*s)], start=15, end=165, fill=(120, 65, 65), width=max(1, int(2*s)))

def draw_detailed_school_bg(d, BW, BH, is_hall=False):
    d.rectangle([0, 0, BW, 980], fill=(238, 242, 232))
    d.rectangle([0, 620, BW, 980], fill=(195, 215, 195))
    d.rectangle([0, 980, BW, BH], fill=(185, 145, 95))
    if is_hall:
        # Школьный коридор со шкафчиками и большим окном
        for lx in range(60, 460, 95):
            d.rounded_rectangle([lx, 360, lx + 82, 975], radius=8, fill=(95, 145, 205), outline=(45, 75, 115), width=4)
            d.line([lx + 15, 400, lx + 67, 400], fill=(45, 75, 115), width=3)
            d.line([lx + 15, 415, lx + 67, 415], fill=(45, 75, 115), width=3)
            d.ellipse([lx + 65, 660, lx + 73, 668], fill=(240, 210, 75))
        d.rounded_rectangle([520, 220, 760, 560], radius=14, fill=(145, 205, 248), outline=(255, 255, 255), width=10)
    else:
        # Школьный класс: большая зелёная доска с формулами, мелом и парта с учебниками
        d.rounded_rectangle([130, 190, 690, 520], radius=14, fill=(36, 92, 62), outline=(145, 95, 50), width=12)
        d.rectangle([130, 515, 690, 535], fill=(165, 112, 62))
        d.rectangle([220, 505, 255, 515], fill=(250, 250, 250))
        d.line([185, 265, 385, 265], fill=(235, 245, 235), width=4)
        d.line([185, 315, 465, 315], fill=(235, 245, 235), width=4)
        d.ellipse([510, 255, 625, 370], outline=(250, 215, 95), width=4)
        # Школьная парта на переднем плане с тетрадью и ручкой
        d.rectangle([190, 810, 630, 835], fill=(215, 155, 85), outline=(120, 80, 40), width=4)
        d.rectangle([220, 835, 242, 980], fill=(80, 90, 105))
        d.rectangle([578, 835, 600, 980], fill=(80, 90, 105))
        d.polygon([(270, 785), (370, 785), (385, 810), (255, 810)], fill=(115, 175, 240), outline=(45, 75, 120), width=3)
        d.line([415, 802, 475, 795], fill=(235, 75, 75), width=5)

def draw_detailed_kitchen_bg(d, BW, BH, t):
    d.rectangle([0, 0, BW, 860], fill=(248, 243, 230))
    for wy in range(60, 860, 60): d.line([0, wy, BW, wy], fill=(235, 228, 212), width=2)
    d.arc([20, 10, BW - 20, 110], start=0, end=180, fill=(45, 50, 60), width=4)
    bulb_cols = [(245, 75, 75), (250, 200, 50), (75, 195, 105), (75, 155, 245)]
    for b_i, bx in enumerate(range(70, BW - 60, 75)):
        by = int(58 + math.sin((bx / BW) * math.pi) * 48)
        d.ellipse([bx - 10, by - 6, bx + 10, by + 16], fill=bulb_cols[(b_i + int(t * 2)) % 4], outline=(40, 40, 45), width=2)
    d.rounded_rectangle([65, 165, 265, 385], radius=14, fill=(135, 200, 248), outline=(255, 255, 255), width=9)
    d.line([165, 165, 165, 385], fill=(255, 255, 255), width=6)
    d.line([65, 275, 265, 275], fill=(255, 255, 255), width=6)
    d.rectangle([420, 225, 755, 245], fill=(198, 138, 75))
    for j_i, j_col in enumerate([(230, 75, 70), (245, 190, 50), (75, 155, 235), (85, 185, 95)]):
        jx = 440 + j_i * 76
        d.rounded_rectangle([jx, 155, jx + 52, 225], radius=10, fill=j_col, outline=(45, 45, 50), width=3)
    d.rectangle([0, 860, BW, BH], fill=(198, 128, 62))
    for ty in range(905, BH, 68): d.line([0, ty, BW, ty], fill=(172, 106, 46), width=4)

def make_animated_2d_clip(sc, dur, c1, c2, mouth_env):
    W, H = 720, 1280
    sc_type = sc.get("scene_type", "room")
    cam_move = sc.get("cam_move", sc.get("zoom", "zoom_in"))
    action = sc.get("action", "talk_gesture")
    show_ppl = sc.get("show_people", True)
    spk = sc.get("speaker", c1)
    text = sc.get("text", "")
    is_c1 = (spk.lower() == c1.lower())
    words = text.split()
    rng = random.Random(hash(text) & 0xFFFF)
    stars = [(rng.randint(15, W - 15), rng.randint(20, 820), rng.randint(2, 5), rng.uniform(0, 6.28)) for _ in range(65)]
    try:
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 50)
        f_ui = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
    except:
        f_sub = f_ui = ImageFont.load_default()

    def render_frame(t):
        BW, BH = 860, 1528
        img = Image.new("RGB", (BW, BH), (20, 26, 44))
        d = ImageDraw.Draw(img)
        floor_y = 980
        f_idx = min(len(mouth_env) - 1, int(t * 24))
        m_val = mouth_env[f_idx] if mouth_env else 0.0
        m1, m2 = (m_val if is_c1 else 0.0), (m_val if not is_c1 else 0.0)
        prog_s = min(1.0, t / max(0.1, dur))

        # Реальное перемещение персонажей (подходят к цели, а не стоят на месте!)
        walk_shift = int((1.0 - prog_s) * 95) if action == "walk_to_center" else 0

        if sc_type in ("school_class", "school_hall"):
            draw_detailed_school_bg(d, BW, BH, is_hall=(sc_type == "school_hall"))
            draw_human_character(d, 250 - walk_shift, floor_y, (55, 130, 235), (42, 54, 82), (75, 50, 32), False, t, mouth_open=m1, action=action if is_c1 else "talk_gesture", look_dir=1, scale=1.15)
            draw_human_character(d, 610 + walk_shift, floor_y, (235, 95, 145), (48, 58, 86), (195, 105, 45), True, t, mouth_open=m2, action=action if not is_c1 else "talk_gesture", look_dir=-1, scale=1.15)

        elif sc_type in ("brownie_cup", "pizza_base", "pizza_toppings", "cook_cut", "cook_oven", "pizza_done"):
            draw_detailed_kitchen_bg(d, BW, BH, t)
            if show_ppl:
                draw_human_character(d, 155, 865, (55, 130, 235), (42, 54, 82), (75, 50, 32), False, t, mouth_open=m1, action=action, look_dir=1, scale=0.95)
                draw_human_character(d, 705, 865, (235, 95, 145), (48, 58, 86), (195, 105, 45), True, t, mouth_open=m2, action=action, look_dir=-1, scale=0.95)
            if sc_type == "pizza_base":
                d.ellipse([190, 765, 670, 985], fill=(135, 80, 35))
                d.ellipse([195, 745, 665, 965], fill=(238, 198, 132), outline=(65, 45, 30), width=6)
                sr_w, sr_h = int(195 * prog_s), int(85 * prog_s)
                if sr_w > 28 and sr_h > 15:
                    d.ellipse([430 - sr_w, 855 - sr_h, 430 + sr_w, 855 + sr_h], fill=(210, 48, 42))
                lx, ly = int(430 + math.cos(t * 7.0) * 110), int(780 + math.sin(t * 7.0) * 35)
                d.line([lx, ly, lx + 125, ly - 155], fill=(185, 195, 212), width=11)
                d.ellipse([lx - 28, ly - 15, lx + 28, ly + 15], fill=(210, 48, 42), outline=(50, 40, 40), width=3)
            elif sc_type == "pizza_toppings":
                d.ellipse([190, 765, 670, 985], fill=(135, 80, 35))
                d.ellipse([195, 745, 665, 965], fill=(238, 198, 132), outline=(65, 45, 30), width=6)
                d.ellipse([235, 770, 625, 940], fill=(210, 48, 42))
                for idx_t, (tx, ty) in enumerate([(315, 825), (430, 810), (535, 835), (365, 895), (495, 890)]):
                    cur_y = int(min(ty, 420 + prog_s * 700 - idx_t * 45))
                    if cur_y > 430:
                        d.ellipse([tx - 26, cur_y - 12, tx + 26, cur_y + 18], fill=(135, 28, 28))
                        d.ellipse([tx - 28, cur_y - 16, tx + 28, cur_y + 15], fill=(192, 42, 52), outline=(60, 30, 30), width=3)
                for ch_i, (cx_f, cy_f) in enumerate([(285, 810), (375, 800), (475, 805), (555, 825), (295, 865), (405, 855), (505, 860), (335, 905), (435, 910)]):
                    fall_y = int(min(cy_f, 380 + prog_s * 850 - ch_i * 35))
                    if fall_y > 390:
                        d.rounded_rectangle([cx_f - 14, fall_y - 4, cx_f + 16, fall_y + 7], radius=3, fill=(180, 130, 30))
                        d.rounded_rectangle([cx_f - 15, fall_y - 6, cx_f + 15, fall_y + 5], radius=3, fill=(254, 224, 78))
            elif sc_type == "cook_oven":
                d.rounded_rectangle([160, 470, 700, 920], radius=24, fill=(245, 242, 235), outline=(45, 50, 60), width=7)
                d.rounded_rectangle([200, 520, 540, 870], radius=14, fill=(255, 215, 110), outline=(45, 50, 60), width=5)
                d.rounded_rectangle([565, 530, 675, 595], radius=10, fill=(25, 32, 42))
                rem_sec = max(0, int(15 - prog_s * 15))
                d.text((620, 562), f"0:{rem_sec:02d}", fill=(95, 240, 130), font=f_ui, anchor="mm")
            else:
                d.ellipse([190, 740, 670, 970], fill=(232, 178, 95), outline=(60, 40, 25), width=6)
                d.ellipse([225, 765, 635, 945], fill=(250, 206, 75))
                for bx, by in [(385, 845), (465, 865), (410, 905)]:
                    d.ellipse([bx - 16, by - 9, bx + 16, by + 9], fill=(55, 175, 75), outline=(25, 90, 35), width=2)

        elif sc_type in ("porthole_view", "cabin_prep", "launchpad", "moon_landing"):
            for sx, sy, sr, ph in stars:
                br = int(150 + 105 * math.sin(t * 3.2 + ph))
                d.ellipse([sx + 70, sy, sx + 70 + sr, sy + sr], fill=(br, br, min(255, br + 30)))
            draw_human_character(d, 260, floor_y, (235, 240, 250), (190, 200, 220), (75, 50, 32), False, t, mouth_open=m1, action=action, look_dir=1, scale=1.15)
            draw_human_character(d, 600, floor_y, (245, 215, 230), (210, 185, 200), (195, 105, 45), True, t, mouth_open=m2, action=action, look_dir=-1, scale=1.15)

        else:
            # Улица или комната с движением персонажей
            d.rectangle([0, 0, BW, floor_y], fill=(145, 205, 248) if sc_type == "street_walk" else (235, 230, 218))
            d.rectangle([0, floor_y, BW, BH], fill=(95, 105, 120) if sc_type == "street_walk" else (185, 145, 95))
            if sc_type == "street_walk":
                for hx, hh, hcol in [(80, 420, (225, 175, 125)), (330, 510, (195, 155, 135)), (610, 390, (215, 185, 145))]:
                    d.rectangle([hx, floor_y - hh, hx + 210, floor_y], fill=hcol, outline=(80, 70, 60), width=4)
            draw_human_character(d, 270 - walk_shift, floor_y, (55, 130, 235), (42, 54, 82), (75, 50, 32), False, t, mouth_open=m1, action=action, look_dir=1, scale=1.15)
            draw_human_character(d, 590 + walk_shift, floor_y, (235, 95, 145), (48, 58, 86), (195, 105, 45), True, t, mouth_open=m2, action=action, look_dir=-1, scale=1.15)

        # Облет камеры: плавный наезд, отъезд или панорамирование слева направо / справа налево
        if cam_move in ("zoom_in", "in"):
            zoom, pan_x = 1.0 + 0.14 * prog_s, 0.5
        elif cam_move in ("zoom_out", "out"):
            zoom, pan_x = 1.14 - 0.14 * prog_s, 0.5
        elif cam_move == "pan_right":
            zoom, pan_x = 1.12, 0.15 + 0.70 * prog_s
        else:
            zoom, pan_x = 1.12, 0.85 - 0.70 * prog_s

        cw, ch = int(W / zoom), int(H / zoom)
        x0 = int((BW - cw) * pan_x)
        y0 = (BH - ch) // 2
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

def draw_human_character(d, cx, fy, top_col, pants_col, hair_col, is_girl, t, mouth_open=0.0, action="talk_gesture", look_dir=0, scale=1.0):
    s = scale
    walk = (action == "walk_to_center")
    point = (action == "point_board")
    step = math.sin(t * 7.5) * 16 * s if walk else 0
    bob = abs(math.sin(t * 7.5)) * 6 * s if walk else abs(math.sin(t * 2.2)) * 2 * s
    fy = int(fy - bob)

    # Двойная мягкая тень под ногами
    d.ellipse([cx - int(40*s), fy - int(4*s), cx + int(40*s), fy + int(11*s)], fill=(18, 22, 32))
    d.ellipse([cx - int(26*s), fy - int(2*s), cx + int(26*s), fy + int(8*s)], fill=(10, 14, 22))

    # Ноги с коленями и кроссовки
    for side in (-1, 1):
        hip_x, hip_y = cx + int(side * 12 * s), fy - int(68 * s)
        foot_x, foot_y = cx + int(side * 14 * s + side * step), fy - int(8 * s)
        knee_x, knee_y = (hip_x + foot_x) // 2 + int(side * 3 * s), (hip_y + foot_y) // 2
        d.line([hip_x, hip_y, knee_x, knee_y], fill=pants_col, width=max(5, int(14 * s)))
        d.line([knee_x, knee_y, foot_x, foot_y], fill=pants_col, width=max(5, int(13 * s)))
        d.rounded_rectangle([foot_x - int(11*s), foot_y - int(8*s), foot_x + int(15*s), foot_y + int(5*s)], radius=int(5*s), fill=(42, 48, 68))
        d.line([foot_x - int(10*s), foot_y + int(4*s), foot_x + int(14*s), foot_y + int(4*s)], fill=(245, 248, 255), width=max(2, int(3*s)))

    # Торс с воротником
    d.polygon([(cx - int(27*s), fy - int(132*s)), (cx + int(27*s), fy - int(132*s)), (cx + int(23*s), fy - int(64*s)), (cx - int(23*s), fy - int(64*s))], fill=top_col)
    d.rounded_rectangle([cx - int(29*s), fy - int(136*s), cx + int(29*s), fy - int(110*s)], radius=int(14*s), fill=top_col)

    # Руки: либо указывает рукой на объект (доску/пиццу), либо активно жестикулирует
    gest = math.sin(t * 6.5) * 18 * s if mouth_open > 0.12 else math.sin(t * 2.5) * 4 * s
    for side in (-1, 1):
        sh_x, sh_y = cx + int(side * 28 * s), fy - int(124 * s)
        if point and ((side == 1 and look_dir >= 0) or (side == -1 and look_dir < 0)):
            el_x = cx + int(side * 46 * s)
            el_y = fy - int(138 * s)
            ha_x = cx + int(side * 66 * s)
            ha_y = fy - int(154 * s) + int(math.sin(t * 4.0) * 5 * s)
        else:
            el_x = cx + int(side * 38 * s)
            el_y = fy - int(94 * s)
            ha_x = cx + int(side * 34 * s)
            ha_y = fy - int(68 * s) - (int(gest) if side == 1 else -int(gest * 0.4))
        d.line([sh_x, sh_y, el_x, el_y], fill=top_col, width=max(4, int(11 * s)))
        d.line([el_x, el_y, ha_x, ha_y], fill=top_col, width=max(4, int(10 * s)))
        d.ellipse([ha_x - int(6*s), ha_y - int(6*s), ha_x + int(6*s), ha_y + int(6*s)], fill=(242, 204, 176))

    # Шея и голова со смещением взгляда (look_dir: -1 влево, 0 прямо, +1 вправо)
    d.rectangle([cx - int(8*s), fy - int(146*s), cx + int(8*s), fy - int(132*s)], fill=(224, 182, 154))
    if is_girl:
        d.rounded_rectangle([cx - int(28*s), fy - int(185*s), cx + int(28*s), fy - int(130*s)], radius=int(18*s), fill=hair_col)
    d.ellipse([cx - int(24*s), fy - int(192*s), cx + int(24*s), fy - int(140*s)], fill=(242, 204, 176))
    d.pieslice([cx - int(26*s), fy - int(196*s), cx + int(26*s), fy - int(156*s)], start=175, end=365, fill=hair_col)

    gaze_x = int(look_dir * 4 * s)
    for side in (-1, 1):
        ex = cx + int(side * 9 * s) + gaze_x
        ey = fy - int(166 * s)
        d.arc([ex - int(6*s), ey - int(10*s), ex + int(6*s), ey - int(4*s)], start=190, end=350, fill=hair_col, width=max(1, int(2*s)))
        d.ellipse([ex - int(4*s), ey - int(4*s), ex + int(4*s), ey + int(4*s)], fill=(255, 255, 255))
        d.ellipse([ex - int(2*s) + int(look_dir*1.5*s), ey - int(2*s), ex + int(2*s) + int(look_dir*1.5*s), ey + int(2*s)], fill=(30, 40, 60))

    mx = cx + gaze_x
    if mouth_open > 0.14:
        mh = max(2, int(8 * s * mouth_open))
        d.ellipse([mx - int(7*s), fy - int(149*s) - mh//2, mx + int(7*s), fy - int(149*s) + mh], fill=(185, 60, 70))
    else:
        d.arc([mx - int(7*s), fy - int(153*s), mx + int(7*s), fy - int(145*s)], start=15, end=165, fill=(120, 65, 65), width=max(1, int(2*s)))

def draw_detailed_school_bg(d, BW, BH, is_hall=False):
    d.rectangle([0, 0, BW, 980], fill=(238, 242, 232))
    d.rectangle([0, 620, BW, 980], fill=(195, 215, 195))
    d.rectangle([0, 980, BW, BH], fill=(185, 145, 95))
    if is_hall:
        # Школьный коридор со шкафчиками и большим окном
        for lx in range(60, 460, 95):
            d.rounded_rectangle([lx, 360, lx + 82, 975], radius=8, fill=(95, 145, 205), outline=(45, 75, 115), width=4)
            d.line([lx + 15, 400, lx + 67, 400], fill=(45, 75, 115), width=3)
            d.line([lx + 15, 415, lx + 67, 415], fill=(45, 75, 115), width=3)
            d.ellipse([lx + 65, 660, lx + 73, 668], fill=(240, 210, 75))
        d.rounded_rectangle([520, 220, 760, 560], radius=14, fill=(145, 205, 248), outline=(255, 255, 255), width=10)
    else:
        # Школьный класс: большая зелёная доска с формулами, мелом и парта с учебниками
        d.rounded_rectangle([130, 190, 690, 520], radius=14, fill=(36, 92, 62), outline=(145, 95, 50), width=12)
        d.rectangle([130, 515, 690, 535], fill=(165, 112, 62))
        d.rectangle([220, 505, 255, 515], fill=(250, 250, 250))
        d.line([185, 265, 385, 265], fill=(235, 245, 235), width=4)
        d.line([185, 315, 465, 315], fill=(235, 245, 235), width=4)
        d.ellipse([510, 255, 625, 370], outline=(250, 215, 95), width=4)
        # Школьная парта на переднем плане с тетрадью и ручкой
        d.rectangle([190, 810, 630, 835], fill=(215, 155, 85), outline=(120, 80, 40), width=4)
        d.rectangle([220, 835, 242, 980], fill=(80, 90, 105))
        d.rectangle([578, 835, 600, 980], fill=(80, 90, 105))
        d.polygon([(270, 785), (370, 785), (385, 810), (255, 810)], fill=(115, 175, 240), outline=(45, 75, 120), width=3)
        d.line([415, 802, 475, 795], fill=(235, 75, 75), width=5)

def draw_detailed_kitchen_bg(d, BW, BH, t):
    d.rectangle([0, 0, BW, 860], fill=(248, 243, 230))
    for wy in range(60, 860, 60): d.line([0, wy, BW, wy], fill=(235, 228, 212), width=2)
    d.arc([20, 10, BW - 20, 110], start=0, end=180, fill=(45, 50, 60), width=4)
    bulb_cols = [(245, 75, 75), (250, 200, 50), (75, 195, 105), (75, 155, 245)]
    for b_i, bx in enumerate(range(70, BW - 60, 75)):
        by = int(58 + math.sin((bx / BW) * math.pi) * 48)
        d.ellipse([bx - 10, by - 6, bx + 10, by + 16], fill=bulb_cols[(b_i + int(t * 2)) % 4], outline=(40, 40, 45), width=2)
    d.rounded_rectangle([65, 165, 265, 385], radius=14, fill=(135, 200, 248), outline=(255, 255, 255), width=9)
    d.line([165, 165, 165, 385], fill=(255, 255, 255), width=6)
    d.line([65, 275, 265, 275], fill=(255, 255, 255), width=6)
    d.rectangle([420, 225, 755, 245], fill=(198, 138, 75))
    for j_i, j_col in enumerate([(230, 75, 70), (245, 190, 50), (75, 155, 235), (85, 185, 95)]):
        jx = 440 + j_i * 76
        d.rounded_rectangle([jx, 155, jx + 52, 225], radius=10, fill=j_col, outline=(45, 45, 50), width=3)
    d.rectangle([0, 860, BW, BH], fill=(198, 128, 62))
    for ty in range(905, BH, 68): d.line([0, ty, BW, ty], fill=(172, 106, 46), width=4)

def make_animated_2d_clip(sc, dur, c1, c2, mouth_env):
    W, H = 720, 1280
    sc_type = sc.get("scene_type", "room")
    cam_move = sc.get("cam_move", sc.get("zoom", "zoom_in"))
    action = sc.get("action", "talk_gesture")
    show_ppl = sc.get("show_people", True)
    spk = sc.get("speaker", c1)
    text = sc.get("text", "")
    is_c1 = (spk.lower() == c1.lower())
    words = text.split()
    rng = random.Random(hash(text) & 0xFFFF)
    stars = [(rng.randint(15, W - 15), rng.randint(20, 820), rng.randint(2, 5), rng.uniform(0, 6.28)) for _ in range(65)]
    try:
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 50)
        f_ui = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
    except:
        f_sub = f_ui = ImageFont.load_default()

    def render_frame(t):
        BW, BH = 860, 1528
        img = Image.new("RGB", (BW, BH), (20, 26, 44))
        d = ImageDraw.Draw(img)
        floor_y = 980
        f_idx = min(len(mouth_env) - 1, int(t * 24))
        m_val = mouth_env[f_idx] if mouth_env else 0.0
        m1, m2 = (m_val if is_c1 else 0.0), (m_val if not is_c1 else 0.0)
        prog_s = min(1.0, t / max(0.1, dur))

        # Реальное перемещение персонажей (подходят к цели, а не стоят на месте!)
        walk_shift = int((1.0 - prog_s) * 95) if action == "walk_to_center" else 0

        if sc_type in ("school_class", "school_hall"):
            draw_detailed_school_bg(d, BW, BH, is_hall=(sc_type == "school_hall"))
            draw_human_character(d, 250 - walk_shift, floor_y, (55, 130, 235), (42, 54, 82), (75, 50, 32), False, t, mouth_open=m1, action=action if is_c1 else "talk_gesture", look_dir=1, scale=1.15)
            draw_human_character(d, 610 + walk_shift, floor_y, (235, 95, 145), (48, 58, 86), (195, 105, 45), True, t, mouth_open=m2, action=action if not is_c1 else "talk_gesture", look_dir=-1, scale=1.15)

        elif sc_type in ("brownie_cup", "pizza_base", "pizza_toppings", "cook_cut", "cook_oven", "pizza_done"):
            draw_detailed_kitchen_bg(d, BW, BH, t)
            if show_ppl:
                draw_human_character(d, 155, 865, (55, 130, 235), (42, 54, 82), (75, 50, 32), False, t, mouth_open=m1, action=action, look_dir=1, scale=0.95)
                draw_human_character(d, 705, 865, (235, 95, 145), (48, 58, 86), (195, 105, 45), True, t, mouth_open=m2, action=action, look_dir=-1, scale=0.95)
            if sc_type == "pizza_base":
                d.ellipse([190, 765, 670, 985], fill=(135, 80, 35))
                d.ellipse([195, 745, 665, 965], fill=(238, 198, 132), outline=(65, 45, 30), width=6)
                sr_w, sr_h = int(195 * prog_s), int(85 * prog_s)
                if sr_w > 28 and sr_h > 15:
                    d.ellipse([430 - sr_w, 855 - sr_h, 430 + sr_w, 855 + sr_h], fill=(210, 48, 42))
                lx, ly = int(430 + math.cos(t * 7.0) * 110), int(780 + math.sin(t * 7.0) * 35)
                d.line([lx, ly, lx + 125, ly - 155], fill=(185, 195, 212), width=11)
                d.ellipse([lx - 28, ly - 15, lx + 28, ly + 15], fill=(210, 48, 42), outline=(50, 40, 40), width=3)
            elif sc_type == "pizza_toppings":
                d.ellipse([190, 765, 670, 985], fill=(135, 80, 35))
                d.ellipse([195, 745, 665, 965], fill=(238, 198, 132), outline=(65, 45, 30), width=6)
                d.ellipse([235, 770, 625, 940], fill=(210, 48, 42))
                for idx_t, (tx, ty) in enumerate([(315, 825), (430, 810), (535, 835), (365, 895), (495, 890)]):
                    cur_y = int(min(ty, 420 + prog_s * 700 - idx_t * 45))
                    if cur_y > 430:
                        d.ellipse([tx - 26, cur_y - 12, tx + 26, cur_y + 18], fill=(135, 28, 28))
                        d.ellipse([tx - 28, cur_y - 16, tx + 28, cur_y + 15], fill=(192, 42, 52), outline=(60, 30, 30), width=3)
                for ch_i, (cx_f, cy_f) in enumerate([(285, 810), (375, 800), (475, 805), (555, 825), (295, 865), (405, 855), (505, 860), (335, 905), (435, 910)]):
                    fall_y = int(min(cy_f, 380 + prog_s * 850 - ch_i * 35))
                    if fall_y > 390:
                        d.rounded_rectangle([cx_f - 14, fall_y - 4, cx_f + 16, fall_y + 7], radius=3, fill=(180, 130, 30))
                        d.rounded_rectangle([cx_f - 15, fall_y - 6, cx_f + 15, fall_y + 5], radius=3, fill=(254, 224, 78))
            elif sc_type == "cook_oven":
                d.rounded_rectangle([160, 470, 700, 920], radius=24, fill=(245, 242, 235), outline=(45, 50, 60), width=7)
                d.rounded_rectangle([200, 520, 540, 870], radius=14, fill=(255, 215, 110), outline=(45, 50, 60), width=5)
                d.rounded_rectangle([565, 530, 675, 595], radius=10, fill=(25, 32, 42))
                rem_sec = max(0, int(15 - prog_s * 15))
                d.text((620, 562), f"0:{rem_sec:02d}", fill=(95, 240, 130), font=f_ui, anchor="mm")
            else:
                d.ellipse([190, 740, 670, 970], fill=(232, 178, 95), outline=(60, 40, 25), width=6)
                d.ellipse([225, 765, 635, 945], fill=(250, 206, 75))
                for bx, by in [(385, 845), (465, 865), (410, 905)]:
                    d.ellipse([bx - 16, by - 9, bx + 16, by + 9], fill=(55, 175, 75), outline=(25, 90, 35), width=2)

        elif sc_type in ("porthole_view", "cabin_prep", "launchpad", "moon_landing"):
            for sx, sy, sr, ph in stars:
                br = int(150 + 105 * math.sin(t * 3.2 + ph))
                d.ellipse([sx + 70, sy, sx + 70 + sr, sy + sr], fill=(br, br, min(255, br + 30)))
            draw_human_character(d, 260, floor_y, (235, 240, 250), (190, 200, 220), (75, 50, 32), False, t, mouth_open=m1, action=action, look_dir=1, scale=1.15)
            draw_human_character(d, 600, floor_y, (245, 215, 230), (210, 185, 200), (195, 105, 45), True, t, mouth_open=m2, action=action, look_dir=-1, scale=1.15)

        else:
            # Улица или комната с движением персонажей
            d.rectangle([0, 0, BW, floor_y], fill=(145, 205, 248) if sc_type == "street_walk" else (235, 230, 218))
            d.rectangle([0, floor_y, BW, BH], fill=(95, 105, 120) if sc_type == "street_walk" else (185, 145, 95))
            if sc_type == "street_walk":
                for hx, hh, hcol in [(80, 420, (225, 175, 125)), (330, 510, (195, 155, 135)), (610, 390, (215, 185, 145))]:
                    d.rectangle([hx, floor_y - hh, hx + 210, floor_y], fill=hcol, outline=(80, 70, 60), width=4)
            draw_human_character(d, 270 - walk_shift, floor_y, (55, 130, 235), (42, 54, 82), (75, 50, 32), False, t, mouth_open=m1, action=action, look_dir=1, scale=1.15)
            draw_human_character(d, 590 + walk_shift, floor_y, (235, 95, 145), (48, 58, 86), (195, 105, 45), True, t, mouth_open=m2, action=action, look_dir=-1, scale=1.15)

        # Облет камеры: плавный наезд, отъезд или панорамирование слева направо / справа налево
        if cam_move in ("zoom_in", "in"):
            zoom, pan_x = 1.0 + 0.14 * prog_s, 0.5
        elif cam_move in ("zoom_out", "out"):
            zoom, pan_x = 1.14 - 0.14 * prog_s, 0.5
        elif cam_move == "pan_right":
            zoom, pan_x = 1.12, 0.15 + 0.70 * prog_s
        else:
            zoom, pan_x = 1.12, 0.85 - 0.70 * prog_s

        cw, ch = int(W / zoom), int(H / zoom)
        x0 = int((BW - cw) * pan_x)
        y0 = (BH - ch) // 2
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
        if progress_cb: progress_cb(0, 1, 0, 1, "Сценарий", "Режиссёр продумывает сюжет и детали...")
        scenes, c1, c2 = build_script(topic_text, prev_scenes, is_edit)
        tot = len(scenes)
        for i, sc in enumerate(scenes, 1):
            wait_if_paused(ctrl_dict)
            au = f"a_{uid}_{i}.mp3"
            files.append(au)
            spk = sc.get("speaker", c1)
            v_style = sc.get("voice_style", "active_boy")
            is_girl = (spk.lower() == c2.lower()) or (v_style == "girl")
            if progress_cb: progress_cb(i, tot, i, tot, "Озвучка", f"Озвучиваю с живой эмоцией ({spk})...")
            make_reference_voice(sc["text"], v_style, is_girl, au)
            ac = AudioFileClip(au)
            mouth_env = get_mouth_envelope(ac, 24)
            dur = ac.duration + 0.25
            if progress_cb: progress_cb(i, tot, i, tot, "Анимация", f"Отрисовываю сцену {i} из {tot} в высоком качестве...")
            clips.append(make_animated_2d_clip(sc, dur, c1, c2, mouth_env).set_audio(ac))
        wait_if_paused(ctrl_dict)
        total_vid_dur = sum(c.duration for c in clips)
        if progress_cb: progress_cb(tot, tot, total_vid_dur, total_vid_dur, "Финал", f"Финальный рендер {int(total_vid_dur)} сек видео...")
        concatenate_videoclips(clips, method="compose").write_videofile(out, fps=24, codec="libx264", audio_codec="aac", ffmpeg_params=["-crf", "19"], logger=None)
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
                    bot.reply_to(m, "Привет! Напиши любую тему (про школу, пиццу, космос, историю) или правку («Добавь людей», «Сделай смешнее»). Можешь также скинуть свои MP3 с подписью male / female / incidents / mita!")

                @bot.message_handler(content_types=["audio", "voice"])
                def save_voice_ref(m):
                    cap = (m.caption or "male").strip().lower()
                    name_map = {"1": "male_professional.mp3", "male": "male_professional.mp3", "2": "incidents.mp3", "incidents": "incidents.mp3", "3": "mita.mp3", "mita": "mita.mp3", "4": "calm_female.mp3", "female": "calm_female.mp3"}
                    fname = name_map.get(cap, "male_professional.mp3")
                    f_obj = m.audio or m.voice
                    info = bot.get_file(f_obj.file_id)
                    open(os.path.join("voices", fname), "wb").write(bot.download_file(info.file_path))
                    bot.reply_to(m, f"✅ Образец голоса сохранён в voices/{fname}!")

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

                    has_new = any(w in low for w in ("тема", "сюжет", "рецепт", "готов", "пицц", "брауни", "космос", "школ", "урок", "ситуац", "персонажи", "герои", "сделай", "анимац", "видео", "мульт"))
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
                    init_sec = int(18 * get_avg_step_time())
                    st_msg = bot.reply_to(m, f"🤔 Продумываю подробный сценарий, облет камеры и озвучку...\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~{init_sec // 60} мин {init_sec % 60} сек\n\n<i>Анализирую тему...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id

                    def worker():
                        with GEN_LOCK:
                            video_file = None
                            t_start = time.monotonic()
                            state = {"head": "📝 Пишу подробный сценарий...", "det": "Определяю тему и детали...", "rem": init_sec, "done": False, "last_text": ""}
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
                                        state["rem"] = max(5, int(done_m * spd))
                                        state["head"] = f"🎬 Сборка всех {tot} сцен в высоком качестве..."
                                    elif cur == 0: state["head"] = "📝 Пишу подробный сценарий..."
                                    else:
                                        state["rem"] = max(6, int(tot * 5.0 * spd) + (tot - cur))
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
