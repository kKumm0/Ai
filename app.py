import os, re, json, time, asyncio, textwrap, random, threading, subprocess, requests, telebot, edge_tts
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips


def detect_bg(text):
    t = text.lower()
    if any(w in t for w in ("нов", "год", "ёлк", "елк", "дед мороз", "снег", "подарк")): return "new_year"
    if any(w in t for w in ("рожден", "торт", "праздник", "вечеринк", "шарик")): return "birthday"
    if any(w in t for w in ("школ", "урок", "класс", "учител")): return "school"
    if any(w in t for w in ("космос", "планет", "ракет", "луна", "звезд")): return "space"
    if any(w in t for w in ("лес", "поход", "костер", "костёр", "палатк", "природ")): return "camp"
    if any(w in t for w in ("дом", "комнат", "квартир", "кухн")): return "room"
    return "street"

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
GEN_LOCK = threading.Lock()

st.set_page_config(page_title="2D Видео ИИ", page_icon="🎬")
st.title("🎬 Генератор 2D-анимаций + Telegram 24/7")
st.success("✅ Бот @VideoAI_free онлайн 24/7!")

def extract_characters(text):
    for pat in [r"(?:персонажи|герои|имена)[:\s-]+([^\n]+)", r"дети\s+[\"«]?([А-ЯЁа-яё]+\s+и\s+[А-ЯЁа-яё]+)"]:
        m = re.search(pat, text, flags=re.I)
        if m:
            names = [n.strip(" \"'«».,!?:;") for n in re.split(r"[,и&/]+", m.group(1)) if len(n.strip(" \"'«».,!?:;")) >= 2]
            if len(names) >= 2: return names[0].capitalize(), names[1].capitalize()
            if len(names) == 1: return names[0].capitalize(), "Лиза"
    return "Егор", "Лиза"

def detect_scene_theme(text):
    t = text.lower()
    if any(w in t for w in ("нов", "год", "ёлк", "елк", "дед мороз", "снег", "подарк")): return "new_year"
    if any(w in t for w in ("рожден", "торт", "праздник", "вечеринк", "шарик")): return "birthday"
    if any(w in t for w in ("школ", "урок", "класс", "учител")): return "school"
    if any(w in t for w in ("космос", "планет", "ракет", "луна", "звезд")): return "space"
    if any(w in t for w in ("лес", "поход", "костер", "костёр", "палатк", "природ")): return "camp"
    if any(w in t for w in ("вод", "жажд", "пустын", "засух")): return "water"
    if any(w in t for w in ("метеорит", "пожар", "взрыв", "катастроф")): return "meteor"
    return "street"

def detect_bg(text):
    t = text.lower()
    if any(w in t for w in ("нов", "год", "ёлк", "елк", "дед мороз", "снег", "подарк")): return "new_year"
    if any(w in t for w in ("рожден", "торт", "праздник", "вечеринк", "шарик")): return "birthday"
    if any(w in t for w in ("школ", "урок", "класс", "учител")): return "school"
    if any(w in t for w in ("космос", "планет", "ракет", "луна", "звезд")): return "space"
    if any(w in t for w in ("лес", "поход", "костер", "костёр", "палатк", "природ")): return "camp"
    if any(w in t for w in ("дом", "комнат", "квартир", "кухн")): return "room"
    return "street"

def ask_free_ai(prompt_text, c1, c2, prev_scenes=None, is_edit=False):
    if is_edit and prev_scenes:
        sys_p = (
            f"Ты редактор сценариев 2D-анимаций. Персонажи: '{c1}' и '{c2}'. "
            "Внеси правки пользователя в прошлый JSON-сценарий. Верни СТРОГО JSON-массив без markdown. "
            "Поля: 'time' (подпись сцены), 'bg' ('new_year','birthday','school','space','camp','room','street'), "
            f"'action' ('run','jump','happy','talk'), 'speaker' ('{c1}' или '{c2}'), 'text' (реплика 1-2 предложения)."
        )
        user_msg = f"Прошлый сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\n\nПравка: {prompt_text}"
    else:
        sys_p = (
            "Ты сценарист 2D-анимаций уровня Claude. Пользователь может написать всё разом, только тему или только сюжет. "
            "Пойми его идею на 100% (даже с опечатками) и раскрой именно её, без посторонних шаблонов! "
            f"Персонажи ролика: '{c1}' и '{c2}'. Придумай 5 последовательных сцен развития сюжета: как всё начинается, развивается и заканчивается. "
            "Верни СТРОГО JSON-массив без markdown. Поля: 'time' (например 'Сцена 1' или тайминг из текста), "
            "'bg' ('new_year','birthday','school','space','camp','room','street'), "
            f"'action' ('run','jump','happy','talk'), 'speaker' ('{c1}' или '{c2}'), 'text' (живая реплика 1-2 предложения на русском)."
        )
        user_msg = prompt_text

    for ep in ["https://" + "api.llm7.io/v1/chat/completions"]:
        try:
            r = requests.post(ep, json={"model": "gpt-4o-mini", "temperature": 0.75, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]}, timeout=35)
            if r.status_code == 200:
                raw = r.json()["choices"][0]["message"]["content"].strip()
                data = json.loads(raw[raw.find("["):raw.rfind("]")+1])
                if isinstance(data, list) and len(data) > 0: return data
        except Exception:
            pass
    return None

def build_script(topic_text, prev_scenes=None, is_edit=False):
    c1, c2 = extract_characters(topic_text)
    ai_res = ask_free_ai(topic_text, c1, c2, prev_scenes, is_edit)
    if ai_res: return ai_res, c1, c2
    if is_edit and prev_scenes:
        for sc in prev_scenes: sc["text"] = f"{sc['text']} ({topic_text})"
        return prev_scenes, c1, c2

    def detect_bg(text):
        t = text.lower()
        if any(w in t for w in ("нов", "год", "ёлк", "елк", "дед мороз", "снег", "подарк")): return "new_year"
        if any(w in t for w in ("рожден", "торт", "праздник", "вечеринк", "шарик")): return "birthday"
        if any(w in t for w in ("школ", "урок", "класс", "учител")): return "school"
        if any(w in t for w in ("космос", "планет", "ракет", "луна", "звезд")): return "space"
        if any(w in t for w in ("лес", "поход", "костер", "костёр", "палатк", "природ")): return "camp"
        if any(w in t for w in ("дом", "комнат", "квартир", "кухн")): return "room"
        return "street"
    bg = detect_bg(topic_text)
    t_low = topic_text.lower()
    act = "run" if "бег" in t_low else ("happy" if bg in ("new_year", "birthday") else "talk")
    clean = re.sub(r"^(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+видео|тема|сюжет)[:\s-]*", "", topic_text, flags=re.I).strip()
    parts = [p.strip() for p in re.split(r"[\n\.!?]+", clean) if len(p.strip()) > 3]
    base = parts[0] if parts else clean
    detail = parts[1] if len(parts) > 1 else base

    scenes = [
        {"time": "Сцена 1", "bg": bg, "action": act, "speaker": c1, "text": f"Смотри, {c2}! У нас сегодня особая история: {base}."},
        {"time": "Сцена 2", "bg": bg, "action": "run", "speaker": c2, "text": f"Давай скорее начинать! {detail} — всё развивается прямо на глазах!"},
        {"time": "Сцена 3", "bg": bg, "action": "jump", "speaker": c1, "text": f"Ого, посмотри, как здорово получается! Продолжаем в том же духе, {c2}!"},
        {"time": "Сцена 4", "bg": bg, "action": act, "speaker": c2, "text": f"Самый важный момент в нашей истории про {base.lower()} уже совсем близко!"},
        {"time": "Финал", "bg": bg, "action": "happy", "speaker": c1, "text": f"Отлично справились, {c2}! Вот такая получилась история: {base}."}
    ]
    return scenes, c1, c2

def draw_frame(out_path, bg_type, action, time_label, speaker, subtitle, c1_name, c2_name, step_idx=0):
    W, H = 720, 1280
    palettes = {
        "new_year": ((15, 25, 65), (235, 245, 255)),
        "birthday": ((255, 225, 235), (245, 190, 120)),
        "school": ((235, 230, 210), (165, 125, 85)),
        "space": ((10, 12, 30), (45, 50, 75)),
        "camp": ((20, 45, 35), (65, 115, 55)),
        "room": ((215, 200, 175), (140, 110, 80)),
        "street": ((135, 195, 235), (85, 155, 75)),
    }
    top_c, bot_c = palettes.get(bg_type, ((135, 195, 235), (85, 155, 75)))
    img = Image.new("RGB", (W, H), top_c)
    d = ImageDraw.Draw(img)
    floor_y = int(H * 0.64)
    d.rectangle([0, floor_y, W, H], fill=bot_c)

    if bg_type == "new_year":
        random.seed(10 + step_idx)
        for _ in range(35):
            sx, sy = random.randint(20, W - 20), random.randint(20, floor_y - 20)
            d.ellipse([sx, sy, sx + 8, sy + 8], fill=(255, 255, 255))
        tx = W // 2
        for tier in range(3):
            y_top = floor_y - 380 + tier * 95
            w_half = 60 + tier * 45
            d.polygon([(tx, y_top), (tx - w_half, y_top + 130), (tx + w_half, y_top + 130)], fill=(25, 130, 55), outline=(0, 0, 0))
        d.polygon([(tx, floor_y - 415), (tx - 15, floor_y - 380), (tx + 15, floor_y - 380)], fill=(255, 215, 0))
    elif bg_type == "birthday":
        for bx, bc in ((120, (255, 80, 100)), (W - 150, (80, 180, 255))):
            d.ellipse([bx - 25, 130, bx + 25, 195], fill=bc, outline=(0, 0, 0), width=3)
            d.line([bx, 195, bx, 280], fill=(80, 80, 80), width=2)
        d.rectangle([W//2 - 60, floor_y - 60, W//2 + 60, floor_y], fill=(255, 240, 245), outline=(0, 0, 0), width=3)
    elif bg_type == "space":
        random.seed(7)
        for _ in range(45):
            sx, sy = random.randint(10, W - 10), random.randint(10, floor_y - 10)
            d.ellipse([sx, sy, sx + 4, sy + 4], fill=(255, 255, 220))
    elif bg_type == "room":
        d.rectangle([W//2 - 130, floor_y - 400, W//2 + 130, floor_y - 140], fill=(40, 60, 95), outline=(60, 40, 25), width=10)

    dx = (30 if step_idx % 2 == 1 else -15) if action == "run" else 0
    dy = (-22 if step_idx % 2 == 1 else 0) if action in ("jump", "happy", "run") else 0
    mouth_open = (step_idx % 2 == 0)
    cx1, cx2 = int(W * 0.28) + dx, int(W * 0.72) - dx
    fy1, fy2 = floor_y + (dy if step_idx % 2 == 1 else 0), floor_y + (dy if step_idx % 2 == 0 else 0)
    c1_talks = (speaker.lower() == c1_name.lower())

    d.rounded_rectangle([cx1 - 70, fy1 - 140, cx1 + 70, fy1 + 40], radius=30, fill=(40, 100, 220), outline=(0, 0, 0), width=5)
    d.ellipse([cx1 - 65, fy1 - 290, cx1 + 65, fy1 - 150], fill=(245, 205, 175), outline=(0, 0, 0), width=5)
    for ex in (cx1 - 25, cx1 + 25):
        d.ellipse([ex - 15, fy1 - 245, ex + 15, fy1 - 210], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        d.ellipse([ex - 5, fy1 - 232, ex + 5, fy1 - 222], fill=(0, 0, 0))
    if c1_talks and mouth_open: d.ellipse([cx1 - 18, fy1 - 195, cx1 + 18, fy1 - 165], fill=(170, 40, 40), outline=(0, 0, 0), width=3)
    else: d.arc([cx1 - 18, fy1 - 190, cx1 + 18, fy1 - 170], start=0, end=180, fill=(0, 0, 0), width=4)

    d.rounded_rectangle([cx2 - 65, fy2 - 120, cx2 + 65, fy2 + 40], radius=30, fill=(235, 105, 145), outline=(0, 0, 0), width=5)
    d.ellipse([cx2 - 60, fy2 - 270, cx2 + 60, fy2 - 140], fill=(245, 205, 175), outline=(0, 0, 0), width=5)
    for ex in (cx2 - 22, cx2 + 22):
        d.ellipse([ex - 14, fy2 - 230, ex + 14, fy2 - 198], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        d.ellipse([ex - 5, fy2 - 219, ex + 5, fy2 - 209], fill=(0, 0, 0))
    if (not c1_talks) and mouth_open: d.ellipse([cx2 - 16, fy2 - 188, cx2 + 16, fy2 - 160], fill=(170, 40, 40), outline=(0, 0, 0), width=3)
    else: d.arc([cx2 - 16, fy2 - 185, cx2 + 16, fy2 - 165], start=0, end=180, fill=(0, 0, 0), width=4)

    try:
        f_time = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
        f_spk = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
    except: f_time = f_spk = f_sub = ImageFont.load_default()

    if time_label:
        d.rounded_rectangle([W//2 - 210, 45, W//2 + 210, 105], radius=22, fill=(230, 180, 34), outline=(0, 0, 0), width=4)
        d.text((W//2, 75), time_label, fill=(0, 0, 0), font=f_time, anchor="mm")
    if speaker:
        spk_color = (40, 100, 220) if c1_talks else (235, 105, 145)
        d.rounded_rectangle([W//2 - 95, floor_y + 55, W//2 + 95, floor_y + 98], radius=16, fill=spk_color)
        d.text((W//2, floor_y + 76), speaker, fill=(255, 255, 255), font=f_spk, anchor="mm")

    y = floor_y + 135
    for l in textwrap.wrap(subtitle, width=28):
        d.text((W//2 + 2, y + 2), l, fill=(0, 0, 0), font=f_sub, anchor="mm")
        d.text((W//2, y), l, fill=(255, 255, 255), font=f_sub, anchor="mm")
        y += 42
    img.save(out_path)

def make_voice(text, is_first_char, out):
    try:
        v_name = "ru-RU-DmitryNeural" if is_first_char else "ru-RU-SvetlanaNeural"
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(edge_tts.Communicate(text, v_name, rate="+10%").save(out))
        loop.close()
        if os.path.exists(out) and os.path.getsize(out) > 100: return
    except Exception: pass
    from gtts import gTTS
    raw = out + "_raw.mp3"
    gTTS(text=text, lang="ru").save(raw)
    af = "atempo=1.15" if is_first_char else "asetrate=24000*1.16,aresample=24000,atempo=1.02"
    subprocess.run(["ffmpeg", "-y", "-i", raw, "-af", af, out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if os.path.exists(raw): os.remove(raw)

def render_video_pipeline(topic_text, uid, prev_scenes=None, is_edit=False, progress_cb=None):
    files, clips = [], []
    out = f"video_{uid}.mp4"
    try:
        scenes, c1, c2 = build_script(topic_text, prev_scenes, is_edit)
        tot = len(scenes)
        for i, sc in enumerate(scenes, 1):
            if progress_cb: progress_cb(i, tot, sc.get("time", ""))
            im1, im2, au = f"s_{uid}_{i}_1.png", f"s_{uid}_{i}_2.png", f"a_{uid}_{i}.mp3"
            files += [im1, im2, au]
            spk = sc.get("speaker", c1)
            is_c1 = (spk.lower() == c1.lower())
            draw_frame(im1, sc.get("bg", "street"), sc.get("action", "talk"), sc.get("time", ""), spk, sc["text"], c1, c2, 0)
            draw_frame(im2, sc.get("bg", "street"), sc.get("action", "talk"), sc.get("time", ""), spk, sc["text"], c1, c2, 1)
            make_voice(sc["text"], is_c1, au)
            ac = AudioFileClip(au)
            dur = ac.duration + 0.25
            sub_clips, t_cur, toggle = [], 0.0, True
            while t_cur < dur:
                step = min(0.28, dur - t_cur)
                sub_clips.append(ImageClip(im1 if toggle else im2).set_duration(step))
                t_cur += step
                toggle = not toggle
            clips.append(concatenate_videoclips(sub_clips, method="compose").set_audio(ac))
        concatenate_videoclips(clips, method="compose").write_videofile(out, fps=24, codec="libx264", audio_codec="aac", logger=None)
        return out, scenes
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
                sessions = {}

                @bot.message_handler(commands=["start"])
                def start_cmd(m):
                    bot.reply_to(m, "Привет! Напиши любую тему, сюжет и имена персонажей — я сразу сделаю 2D-анимацию!")

                @bot.message_handler(content_types=["text", "video", "photo", "document"])
                def handle_any(m):
                    cid = m.chat.id
                    sess = sessions.setdefault(cid, {"scenes": None})
                    prompt_text = (m.caption or m.text or "").strip()
                    if not prompt_text:
                        bot.reply_to(m, "Напиши текстом тему, сюжет или имена персонажей!")
                        return
                    low = prompt_text.lower()
                    has_new = any(w in low for w in ("тема:", "тема ", "сюжет:", "сюжет ", "персонажи", "герои", "сделай 2д", "сделай видео", "сделай анимац"))
                    has_edit = any(w in low for w in ("измени", "измини", "исправь", "испарвь", "поменяй", "переделай", "добавь", "убери"))
                    is_edit = bool(sess["scenes"]) and (has_edit or not has_new)

                    mode_txt = "✏️ Вношу правки в прошлое видео..." if is_edit else "🤔 Думаю над твоим сюжетом и персонажами..."
                    st_msg = bot.reply_to(m, f"{mode_txt}\n⏳ Примерное время ожидания: ~35 сек.")

                    if GEN_LOCK.locked():
                        bot.edit_message_text(f"{mode_txt}\n⏳ Вы в очереди, старт через ~25 сек...", cid, st_msg.message_id)

                    with GEN_LOCK:
                        video_file = None
                        t_start = time.time()
                        try:
                            def on_step(cur, tot, t_lbl):
                                elapsed = time.time() - t_start
                                avg_s = max(5.0, elapsed / max(1, cur - 1)) if cur > 1 else 6.5
                                rem = int((tot - cur + 1) * avg_s)
                                try: bot.edit_message_text(f"🎨 Анимирую сцену {cur} из {tot} ({t_lbl})...\n⏳ Осталось примерно {rem} сек.", cid, st_msg.message_id)
                                except Exception: pass
                            video_file, new_scenes = render_video_pipeline(prompt_text, cid, sess["scenes"], is_edit, on_step)
                            sess["scenes"] = new_scenes
                            bot.edit_message_text("📤 Почти готово! Отправляю видео...", cid, st_msg.message_id)
                            with open(video_file, "rb") as v:
                                bot.send_video(cid, v, caption="✅ Готово!\n\nСоздать ещё одно видео (напиши новую тему или сюжет) или что-то изменить в этом (напиши «Измени...» или «Исправь...»)?")
                            bot.delete_message(cid, st_msg.message_id)
                        except Exception as e:
                            bot.edit_message_text(f"❌ Ошибка: {e}", cid, st_msg.message_id)
                        finally:
                            if video_file and os.path.exists(video_file): os.remove(video_file)

                bot.polling(none_stop=True, timeout=30)
            except Exception:
                time.sleep(3)

    threading.Thread(target=_run_poll, daemon=True).start()
    return True

start_telegram_bot()
st.info("Бот @VideoAI_free работает 24/7 в Telegram.")
