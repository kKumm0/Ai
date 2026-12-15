import os, re, json, time, math, html, textwrap, random, threading, subprocess, telebot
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

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7 без блокировок!")

@st.cache_resource
def get_silero_model():
    try:
        import torch
        model, _ = torch.hub.load(repo_or_dir="snakers4/silero-models", model="silero_tts", language="ru", speaker="v4_ru")
        model.to(torch.device("cpu"))
        return model
    except Exception:
        return None

def get_avg_step_time():
    if os.path.exists(SPEED_FILE):
        try: return float(json.load(open(SPEED_FILE)).get("sec_per_step", 3.5))
        except Exception: pass
    return 3.5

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
    silero = get_silero_model()
    if silero is not None:
        try:
            if is_girl or voice_style == "girl": sp, af = "baya", "atempo=1.03"
            elif voice_style == "deep_boy": sp, af = "aidar", "asetrate=48000*0.95,aresample=48000,atempo=1.03"
            elif voice_style == "narrator": sp, af = "eugene", "atempo=1.02"
            else: sp, af = "aidar", "asetrate=48000*1.03,aresample=48000,atempo=1.02"
            wav_tmp = out + "_sil.wav"
            silero.save_wav(text=text, speaker=sp, sample_rate=48000, audio_path=wav_tmp)
            if os.path.exists(wav_tmp) and os.path.getsize(wav_tmp) > 500:
                subprocess.run(["ffmpeg", "-y", "-i", wav_tmp, "-af", af, "-c:a", "libmp3lame", "-q:a", "2", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                os.remove(wav_tmp)
                if os.path.exists(out) and os.path.getsize(out) > 200: return
        except Exception: pass

    # Полностью локальный резерв без сетевых запросов и банов по IP
    raw_wav = out + "_esp.wav"
    pitch = "68" if (is_girl or voice_style == "girl") else ("35" if voice_style == "deep_boy" else "45")
    subprocess.run(["espeak-ng", "-v", "ru", "-s", "155", "-p", pitch, "-w", raw_wav, text], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if os.path.exists(raw_wav) and os.path.getsize(raw_wav) > 200:
        subprocess.run(["ffmpeg", "-y", "-i", raw_wav, "-c:a", "libmp3lame", "-q:a", "2", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.remove(raw_wav)

def build_script(topic_text, prev_scenes=None, is_edit=False):
    c1, c2 = extract_characters(topic_text)
    if is_edit and prev_scenes:
        for sc in prev_scenes:
            sc["text"] = f"{sc['text']} {topic_text}"
        return prev_scenes, c1, c2

    t = topic_text.lower()
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+2\s*д\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:|персонажи\s*:)", " ", topic_text, flags=re.I)
    clean = re.sub(r"\s+", " ", clean).strip()

    if any(w in t for w in ("космос", "ракет", "лун", "планет", "звезд")):
        return [
            {"time": "ЭТАП 1 · СТАРТ", "speaker": c1, "voice_style": "active_boy", "scene_type": "launchpad", "badge": "ЗАПУСК РАКЕТЫ",
             "text": f"{c2}, обратный отсчёт пошёл! Три, два, один — наша ракета отрывается от Земли!"},
            {"time": "ЭТАП 2 · ОРБИТА", "speaker": c2, "voice_style": "girl", "scene_type": "space_flight", "badge": "ОТКРЫТЫЙ КОСМОС",
             "text": f"Посмотри в иллюминатор, {c1}! Вокруг тысячи звёзд, а Земля осталась далеко позади!"},
            {"time": "ЭТАП 3 · ПОДЛЁТ", "speaker": c1, "voice_style": "deep_boy", "scene_type": "moon_landing", "badge": "ПОСАДКА НА ЛУНУ",
             "text": f"Вижу огромную Луну прямо по курсу! Включаю двигатели и садимся прямо в кратер!"},
            {"time": "ЭТАП 4 · НА ЛУНЕ", "speaker": c2, "voice_style": "girl", "scene_type": "moon_landing", "badge": "МЫ НА ЛУНЕ!",
             "text": f"Ура, мы на Луне! Каждый прыжок здесь словно полёт в невесомости!"}
        ], c1, c2

    if any(w in t for w in ("нов", "год", "ёлк", "елк", "снег", "подарк")):
        return [
            {"time": "ПОДГОТОВКА", "speaker": c1, "voice_style": "active_boy", "scene_type": "new_year", "badge": "СКОРО НОВЫЙ ГОД",
             "text": f"{c2}, за окном уже идёт снег! Пора наряжать нашу большую новогоднюю ёлку!"},
            {"time": "УКРАШАЕМ ЁЛКУ", "speaker": c2, "voice_style": "girl", "scene_type": "new_year", "badge": "ОГОНЬКИ И ШАРЫ",
             "text": f"Смотри, какие яркие гирлянды! Раз, два, три — ёлочка гори!"},
            {"time": "ПОДАРКИ", "speaker": c1, "voice_style": "narrator", "scene_type": "new_year", "badge": "С ПРАЗДНИКОМ!",
             "text": f"Под ёлкой уже появились коробки с подарками! С Новым годом, {c2}!"}
        ], c1, c2

    if any(w in t for w in ("интернет", "телефон", "связ", "сеть", "вайфай", "wi-fi")):
        return [
            {"time": "ДЕНЬ 1 · 07:00", "speaker": c1, "voice_style": "narrator", "scene_type": "city_night", "badge": "СВЯЗЬ ПРОПАЛА",
             "text": f"Представь: утром просыпается весь город, а сеть полностью исчезла!"},
            {"time": "БЕЗ СЕТИ", "speaker": c2, "voice_style": "girl", "scene_type": "phone_alert", "badge": "НЕТ ПОДКЛЮЧЕНИЯ",
             "text": f"{c1}, сообщения не отправляются и карты не грузятся! Что теперь делать?"},
            {"time": "ЖИВОЕ ОБЩЕНИЕ", "speaker": c1, "voice_style": "active_boy", "scene_type": "adventure", "badge": "ГОРОД ОЖИВАЕТ",
             "text": f"Люди выходят на улицы и снова начинают общаться вживую!"}
        ], c1, c2

    parts = [p.strip() for p in re.split(r"[\n\.!?]+", clean) if len(p.strip()) > 3]
    s1 = parts[0] if parts else clean
    s2 = parts[1] if len(parts) > 1 else "события разворачиваются прямо на наших глазах"
    return [
        {"time": "СЦЕНА 1 · НАЧАЛО", "speaker": c1, "voice_style": "narrator", "scene_type": "city_night", "badge": "НАЧАЛО ИСТОРИИ",
         "text": f"Представь: прямо сейчас начинается новая история — {s1[:60]}!"},
        {"time": "СЦЕНА 2 · ДЕЙСТВИЕ", "speaker": c2, "voice_style": "girl", "scene_type": "phone_alert", "badge": "ВНИМАНИЕ!",
         "text": f"{c1}, посмотри скорее! {s2[:65]}!"},
        {"time": "СЦЕНА 3 · ПОВОРОТ", "speaker": c1, "voice_style": "active_boy", "scene_type": "adventure", "badge": "ВПЕРЁД!",
         "text": f"Не теряем ни секунды! Двигаемся дальше и решаем задачу!"},
        {"time": "СЦЕНА 4 · ФИНАЛ", "speaker": c2, "voice_style": "girl", "scene_type": "city_night", "badge": "ФИНАЛ",
         "text": f"Отлично справились, {c1}! Вот так всё и завершилось!"}
    ], c1, c2

def draw_kurz_character(d, cx, fy, shirt_col, hair_col, is_girl, t, talk=False, walk=False):
    swing = math.sin(t * 9.0) * 16 if walk else math.sin(t * 3.0) * 3
    bounce = abs(math.sin(t * 9.0)) * 8 if walk else abs(math.sin(t * 2.5)) * 2
    fy = int(fy - bounce)
    d.line([cx - 10, fy - 45, cx - 10 - swing, fy], fill=(30, 35, 50), width=9)
    d.line([cx + 10, fy - 45, cx + 10 + swing, fy], fill=(30, 35, 50), width=9)
    d.rounded_rectangle([cx - 24, fy - 115, cx + 24, fy - 40], radius=22, fill=shirt_col)
    arm_ang = math.sin(t * 7.0) * 22 if talk else math.sin(t * 3.0) * 6
    d.line([cx - 22, fy - 100, cx - 38, fy - 65 - arm_ang], fill=shirt_col, width=8)
    d.line([cx + 22, fy - 100, cx + 38, fy - 65 + arm_ang], fill=shirt_col, width=8)
    d.ellipse([cx - 23, fy - 162, cx + 23, fy - 116], fill=(235, 195, 165))
    d.arc([cx - 24, fy - 164, cx + 24, fy - 125], start=180, end=360, fill=hair_col, width=10)
    if is_girl:
        d.ellipse([cx + 14, fy - 155, cx + 30, fy - 132], fill=hair_col)
    d.ellipse([cx - 10, fy - 144, cx - 4, fy - 138], fill=(20, 25, 35))
    d.ellipse([cx + 4, fy - 144, cx + 10, fy - 138], fill=(20, 25, 35))
    if talk and int(t * 8) % 2 == 0:
        d.ellipse([cx - 6, fy - 131, cx + 6, fy - 122], fill=(180, 60, 70))
    else:
        d.arc([cx - 7, fy - 132, cx + 7, fy - 124], start=0, end=180, fill=(40, 30, 30), width=2)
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
    stars = [(rng.randint(15, W - 15), rng.randint(20, 780), rng.randint(2, 5), rng.uniform(0, 6.28)) for _ in range(55)]
    buildings = [(x, rng.randint(260, 520)) for x in range(10, W, 115)]

    try:
        f_badge = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
        f_time = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 48)
        f_ui = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
    except:
        f_badge = f_time = f_sub = f_ui = ImageFont.load_default()

    def render_frame(t):
        img = Image.new("RGB", (W, H), (14, 19, 36))
        d = ImageDraw.Draw(img)
        floor_y = 860
        d.rectangle([0, floor_y, W, H], fill=(10, 14, 26))

        for sx, sy, sr, ph in stars:
            br = int(160 + 95 * math.sin(t * 3.5 + ph))
            d.ellipse([sx, sy, sx + sr, sy + sr], fill=(br, br, min(255, br + 25)))

        if sc_type in ("launchpad", "space_flight"):
            if sc_type == "launchpad":
                d.rectangle([0, 0, W, floor_y], fill=(22, 36, 72))
                for sx, sy, sr, ph in stars[:25]:
                    d.ellipse([sx, sy, sx + sr, sy + sr], fill=(220, 230, 255))
                d.rectangle([230, 420, 265, floor_y], fill=(70, 80, 105))
                ry = int(floor_y - 120 - (t / max(0.1, dur)) * 460)
            else:
                d.ellipse([-120, 740, W + 120, 1380], fill=(35, 115, 210))
                d.ellipse([140, 780, 380, 920], fill=(65, 175, 95))
                ry = int(560 - math.sin(t * 2.0) * 35 - (t / max(0.1, dur)) * 120)

            rx = 360 + int(math.sin(t * 8.0) * 3)
            flame_h = 75 + int(28 * abs(math.sin(t * 22.0)))
            d.polygon([(rx - 26, ry + 70), (rx + 26, ry + 70), (rx, ry + 70 + flame_h)], fill=(255, 115, 30))
            d.polygon([(rx - 14, ry + 70), (rx + 14, ry + 70), (rx, ry + 70 + int(flame_h * 0.65))], fill=(255, 225, 70))
            d.polygon([(rx - 36, ry + 70), (rx - 58, ry + 95), (rx - 36, ry + 30)], fill=(225, 65, 65))
            d.polygon([(rx + 36, ry + 70), (rx + 58, ry + 95), (rx + 36, ry + 30)], fill=(225, 65, 65))
            d.rounded_rectangle([rx - 36, ry - 90, rx + 36, ry + 75], radius=30, fill=(235, 240, 250))
            d.polygon([(rx - 36, ry - 60), (rx + 36, ry - 60), (rx, ry - 135)], fill=(225, 65, 65))
            d.ellipse([rx - 18, ry - 45, rx + 18, ry - 9], fill=(60, 175, 245), outline=(45, 55, 75), width=5)

        elif sc_type == "moon_landing":
            d.ellipse([-140, 680, W + 140, 1320], fill=(195, 200, 215))
            for cx_m, cy_m, cr_m in [(180, 760, 45), (510, 740, 60), (350, 810, 35), (110, 830, 30)]:
                d.ellipse([cx_m - cr_m, cy_m - cr_m//2, cx_m + cr_m, cy_m + cr_m//2], fill=(155, 160, 178))
            d.rounded_rectangle([95, 570, 195, 675], radius=20, fill=(235, 185, 50))
            jump1 = abs(math.sin(t * 3.2)) * 75
            jump2 = abs(math.cos(t * 3.2)) * 75
            draw_kurz_character(d, 340, 740 - jump1, (240, 245, 255), (90, 60, 40), False, t, talk=is_c1, walk=True)
            draw_kurz_character(d, 500, 740 - jump2, (255, 220, 235), (210, 110, 50), True, t, talk=not is_c1, walk=True)

        elif sc_type == "phone_alert":
            draw_kurz_character(d, 250, floor_y, (65, 110, 185), (70, 50, 35), not is_c1, t, talk=True, walk=False)
            d.rounded_rectangle([380, 360, 560, 680], radius=32, fill=(24, 30, 48), outline=(90, 110, 150), width=6)
            pulse = int(45 + 20 * math.sin(t * 6.0))
            d.ellipse([470 - pulse, 510 - pulse, 470 + pulse, 510 + pulse], outline=(245, 85, 65), width=5)
            d.text((470, 405), badge or "ВНИМАНИЕ", fill=(255, 195, 55), font=f_ui, anchor="mm")

        elif sc_type == "new_year":
            tx = 360
            for tier in range(3):
                yt = 360 + tier * 110
                wh = 70 + tier * 55
                d.polygon([(tx, yt), (tx - wh, yt + 150), (tx + wh, yt + 150)], fill=(30, 145, 65))
            d.polygon([(tx, 315), (tx - 18, 360), (tx + 18, 360)], fill=(255, 215, 40))
            for idx_b, (bx, by) in enumerate([(330, 470), (390, 490), (300, 590), (420, 600), (270, 710), (440, 720)]):
                col = (255, 80, 90) if (idx_b + int(t * 3)) % 2 == 0 else (255, 225, 70)
                d.ellipse([bx - 10, by - 10, bx + 10, by + 10], fill=col)
            draw_kurz_character(d, 175, floor_y, (55, 130, 235), (80, 55, 35), False, t, talk=is_c1, walk=True)
            draw_kurz_character(d, 545, floor_y, (235, 95, 145), (210, 115, 50), True, t, talk=not is_c1, walk=True)

        else:
            for bx, bh in buildings:
                d.rectangle([bx, floor_y - bh, bx + 98, floor_y], fill=(24, 32, 56))
                for wy in range(floor_y - bh + 25, floor_y - 30, 42):
                    for wx in (bx + 18, bx + 58):
                        lit = ((wx + wy + int(t * 1.5)) % 3 != 0)
                        d.rectangle([wx, wy, wx + 22, wy + 24], fill=(245, 195, 65) if lit else (16, 22, 38))
            draw_kurz_character(d, 260, floor_y, (55, 130, 235), (80, 55, 35), False, t, talk=is_c1, walk=(sc_type == "adventure"))
            draw_kurz_character(d, 460, floor_y, (235, 95, 145), (210, 115, 50), True, t, talk=not is_c1, walk=(sc_type == "adventure"))

        if badge:
            d.rounded_rectangle([W//2 - 220, 42, W//2 + 220, 102], radius=16, fill=(225, 70, 50), outline=(255, 255, 255), width=3)
            d.text((W//2, 72), badge[:22].upper(), fill=(255, 255, 255), font=f_badge, anchor="mm")
        if t_lbl:
            d.rounded_rectangle([W//2 - 175, 116, W//2 + 175, 160], radius=10, fill=(235, 220, 185))
            d.text((W//2, 138), t_lbl[:24].upper(), fill=(30, 30, 35), font=f_time, anchor="mm")

        if words:
            chunk_size = 3
            total_chunks = max(1, math.ceil(len(words) / chunk_size))
            c_idx = min(total_chunks - 1, int((t / max(0.1, dur)) * total_chunks))
            chunk = words[c_idx * chunk_size : (c_idx + 1) * chunk_size]
            y_sub = 980
            for w_i, w_str in enumerate(chunk):
                col = (245, 130, 45) if (w_i == len(chunk) - 1 and len(chunk) > 1) else (255, 255, 255)
                d.text((W//2, y_sub), w_str, fill=col, font=f_sub, anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
                y_sub += 58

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
        if progress_cb: progress_cb(0, 1, 0, 1, "Сценарий", "Подбираю случайных героев и пишу сценарий...")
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

            if progress_cb: progress_cb(i, tot, done_micro, total_micro, t_lbl, f"Озвучиваю персонажа {spk}: «{sc['text'][:38]}...»")
            make_reference_voice(sc["text"], v_style, is_girl, au)
            done_micro += 1
            ac = AudioFileClip(au)
            dur = ac.duration + 0.2

            if progress_cb: progress_cb(i, tot, done_micro, total_micro, t_lbl, f"Анимирую 24 FPS сцену: {sc.get('badge', t_lbl)}...")
            clips.append(make_animated_2d_clip(sc, dur, c1, c2).set_audio(ac))
            done_micro += 1

        wait_if_paused(ctrl_dict)
        if progress_cb: progress_cb(tot, tot, done_micro, total_micro, "Финал", "Выполняю финальный рендер 24 FPS...")
        concatenate_videoclips(clips, method="compose").write_videofile(out, fps=24, codec="libx264", audio_codec="aac", logger=None)
        return out, scenes, total_micro
    finally:
        for c in clips:
            try: c.close()
            except: pass
        for f in files:
            if os.path.exists(f): os.remove(f)

@st.cache_resource
def start_telegram_bot():
    threading.Thread(target=get_silero_model, daemon=True).start()
    def _run_poll():
        while True:
            try:
                bot = telebot.TeleBot(TG_TOKEN)
                bot.remove_webhook()

                @bot.message_handler(commands=["start"])
                def start_cmd(m):
                    bot.reply_to(m, "Привет! Напиши любую тему, рецепт или сюжет — я подберу случайных персонажей, нарисую 2D-анимацию и озвучу живыми голосами!")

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
                            try: bot.edit_message_text("⏸ <b>Создание было приостановлено.</b>\n<i>Напиши «Продолжи», чтобы возобновить.</i>", cid, sess["msg_id"], parse_mode="HTML")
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
                        else: bot.reply_to(m, "Нет приостановленного проекта. Напиши новую тему!")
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
                    init_sec = int(9 * get_avg_step_time())
                    mode_txt = "✏️ Переделываю анимацию по правкам..." if is_edit else "🤔 Пишу сценарий и подбираю случайных героев..."
                    st_msg = bot.reply_to(m, f"{mode_txt}\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~{init_sec // 60} мин {init_sec % 60} сек\n\n<i>Анализирую запрос...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id

                    def worker():
                        with GEN_LOCK:
                            video_file = None
                            t_start = time.monotonic()
                            state = {"head": "📝 Пишу сценарий...", "det": "Подбираю героев...", "rem": init_sec, "done": False, "finalizing": False, "last_text": ""}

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
                                    time.sleep(1.1)
                                    if state["finalizing"]:
                                        if state["rem"] > 0: state["rem"] -= 1
                                    else:
                                        state["rem"] = (state["rem"] - 1) if state["rem"] > 2 else (state["rem"] + 8)
                                    push_status()

                            threading.Thread(target=ticker, daemon=True).start()

                            try:
                                def on_step(*args):
                                    cur, tot, done_m, total_m, t_lbl, detail_txt = args[:6]
                                    elapsed = time.monotonic() - t_start
                                    if str(t_lbl) == "Финал":
                                        state["finalizing"] = True
                                        state["rem"] = 6
                                        state["head"] = f"🎬 Финальный рендер всех {tot} сцен в 24 FPS..."
                                    elif cur == 0:
                                        state["head"] = "📝 Пишу сценарий..."
                                    else:
                                        rate = (elapsed / done_m) if done_m >= 1 else get_avg_step_time()
                                        state["rem"] = max(2, int((total_m - done_m) * rate + 5))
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
