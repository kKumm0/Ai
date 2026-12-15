import os, re, json, time, math, asyncio, textwrap, random, threading, subprocess, urllib.parse, requests, telebot, edge_tts
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
if not hasattr(Image, "ANTIALIAS"): Image.ANTIALIAS = Image.LANCZOS
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
GEN_LOCK = threading.Lock()

st.set_page_config(page_title="2D Видео ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7: детальная 2D-графика, движение объектов и раздельные голоса!")

BOY_VOICES = [
    ("ru-RU-DmitryNeural", "+0%", "+0Hz"), ("ru-RU-DmitryNeural", "+5%", "+4Hz"),
    ("ru-RU-DmitryNeural", "+8%", "+8Hz"), ("ru-RU-DmitryNeural", "-4%", "-3Hz"),
    ("ru-RU-DmitryNeural", "+10%", "+12Hz"), ("ru-RU-DmitryNeural", "+3%", "+2Hz"),
    ("ru-RU-DmitryNeural", "-2%", "+6Hz"), ("ru-RU-DmitryNeural", "+6%", "-2Hz"),
    ("ru-RU-DmitryNeural", "+12%", "+15Hz"), ("ru-RU-DmitryNeural", "+2%", "+10Hz"),
    ("ru-RU-DmitryNeural", "-5%", "+3Hz"), ("ru-RU-DmitryNeural", "+7%", "+5Hz"),
    ("ru-RU-DmitryNeural", "+4%", "-4Hz"), ("ru-RU-DmitryNeural", "+9%", "+7Hz")
]

GIRL_VOICES = [
    ("ru-RU-SvetlanaNeural", "+0%", "+0Hz"), ("ru-RU-SvetlanaNeural", "+6%", "+5Hz"),
    ("ru-RU-SvetlanaNeural", "+10%", "+10Hz"), ("ru-RU-SvetlanaNeural", "-3%", "-2Hz"),
    ("ru-RU-DariyaNeural", "+0%", "+0Hz"), ("ru-RU-DariyaNeural", "+5%", "+4Hz"),
    ("ru-RU-DariyaNeural", "+9%", "+8Hz"), ("ru-RU-DariyaNeural", "-4%", "-3Hz"),
    ("ru-RU-SvetlanaNeural", "+8%", "+12Hz"), ("ru-RU-DariyaNeural", "+7%", "+10Hz"),
    ("ru-RU-SvetlanaNeural", "+3%", "+3Hz"), ("ru-RU-DariyaNeural", "+4%", "+6Hz"),
    ("ru-RU-SvetlanaNeural", "-2%", "+7Hz"), ("ru-RU-DariyaNeural", "+11%", "+12Hz")
]

def extract_characters(text):
    for pat in [r"(?:персонажи|герои|имена)[:\s-]+([^\n\.]+)", r"дети\s+[\"«]?([А-ЯЁа-яё]+\s+и\s+[А-ЯЁа-яё]+)"]:
        m = re.search(pat, text, flags=re.I)
        if m:
            names = [n.strip(" \"'«».,!?:;") for n in re.split(r"[,и&/]+", m.group(1)) if len(n.strip(" \"'«».,!?:;")) >= 2]
            if len(names) >= 2: return names[0].capitalize(), names[1].capitalize()
            if len(names) == 1: return names[0].capitalize(), "Маша"
    return "Максим", "Аня"

def is_female_name(name, gender_hint=""):
    g = str(gender_hint).lower()
    if any(w in g for w in ("girl", "female", "жен", "дев")): return True
    if any(w in g for w in ("boy", "male", "муж", "мал")): return False
    n = name.strip().lower()
    boys = {"никита", "илья", "данила", "даня", "лёша", "леша", "саша", "женя", "миша", "дима", "ваня", "петя", "коля", "вова", "гоша", "стёпа", "степа", "рома", "тима", "артём", "артем", "егор", "максим", "денис", "кирилл", "антон", "влад", "глеб", "марк", "матвей", "тимур", "руслан", "богдан", "ярослав", "захар", "серёжа", "сережа", "андрей", "паша", "костя", "вадим", "олег", "игорь"}
    if n in boys: return False
    return n.endswith(("а", "я", "ь"))

def ask_free_ai(prompt_text, c1, c2, prev_scenes=None, is_edit=False):
    if is_edit and prev_scenes:
        sys_p = (
            f"Ты универсальный сценарист 2D-видео (рецепты, ситуации, истории, факты, мультфильмы). Герои: '{c1}' и '{c2}'. "
            "Внеси правки пользователя в прошлый JSON-сценарий. Не произноси вслух слова 'Тема:', 'Сюжет:', 'Сделай видео'. "
            "Верни СТРОГО JSON-массив без markdown: "
            f"[{{ 'time': 'Шаг 1', 'speaker': '{c1}', 'gender': 'boy|girl', 'text': 'Живая реплика', 'motion': 'snow|sparkles|leaves|bubbles|zoom', 'art_prompt': 'detailed 2d cartoon illustration in english' }}]"
        )
        user_msg = f"Прошлый сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\n\nПравка: {prompt_text}"
    else:
        sys_p = (
            "Ты универсальный режиссёр и сценарист коротких 2D-видео любого жанра: кулинарные рецепты, жизненные и смешные ситуации, познавательные факты, лайфхаки, сказки и любые мультфильмы! "
            "Пойми запрос пользователя на 100% (даже с опечатками) и адаптируй формат под его задачу: "
            "- Если это РЕЦЕПТ: сделай 5 пошаговых этапов готовки (ингредиенты, процесс, лайфхак, готовое блюдо), в art_prompt описывай красивую 2D-кухню, еду и процесс готовки! "
            "- Если это СИТУАЦИЯ или ИСТОРИЯ: сделай 5 динамичных сцен с юмором, действием и живыми диалогами! "
            "- Если это ФАКТЫ или СОВЕТЫ: сделай 5 ярких сцен с наглядными примерами! "
            f"Главные ведущие/герои: '{c1}' и '{c2}'. "
            "СТРОГОЕ ПРАВИЛО: Никогда не зачитывай технические слова пользователя ('Сделай 2Д анимацию', 'Тема:', 'Сюжет:'). "
            "Верни СТРОГО JSON-массив без markdown. Поля каждого объекта: "
            "'time' (короткая плашка этапа, например 'Шаг 1: Ингредиенты', 'Ситуация 1' или время), "
            f"'speaker' ('{c1}' или '{c2}'), "
            "'gender' ('boy' если мальчик/мужчина, 'girl' если девочка/женщина), "
            "'text' (живая, естественная реплика на русском, 1-2 предложения), "
            "'motion' ('sparkles', 'bubbles', 'leaves', 'snow' или 'zoom'), "
            "'art_prompt' (детальное описание красивой 2D-сцены мультфильма на английском языке: Pixar/Disney 2d cartoon art style, expressive characters, rich detailed environment, vibrant lighting)."
        )
        user_msg = prompt_text

    endpoints = ["https://" + "api.llm7.io/v1/chat/completions", "https://" + "text.pollinations.ai/openai"]
    for ep in endpoints:
        try:
            r = requests.post(ep, json={"model": "gpt-4o-mini", "temperature": 0.8, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]}, timeout=35)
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
        for sc in prev_scenes: sc["text"] = f"{sc['text']} {topic_text}"
        return prev_scenes, c1, c2

    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:|персонажи\s*:|герои\s*:)", " ", topic_text, flags=re.I)
    clean = re.sub(r"\s+", " ", clean).strip()
    t_low = clean.lower()

    if any(w in t_low for w in ("нов", "год", "ёлк", "елк", "снег", "подарк")):
        return [
            {"time": "Подготовка", "speaker": c1, "motion": "snow", "text": f"{c2}, смотри, за окном уже пушистый снег идёт! Пора наряжать нашу большую ёлку!", "art_prompt": "cozy living room, two happy kids decorating a huge glowing Christmas tree, snow outside window, warm lights, 2d cartoon animation"},
            {"time": "Украшаем ёлку", "speaker": c2, "motion": "sparkles", "text": f"Я достала самые красивые стеклянные шары и золотую мишуру! Давай вешать их повыше!", "art_prompt": "close up of two kids hanging shiny ornaments and tinsel on a Christmas tree, smiling faces, vibrant 2d cartoon style"},
            {"time": "Волшебный момент", "speaker": c1, "motion": "sparkles", "text": f"Осторожно, сейчас я поставлю звезду на самую макушку... Готово! Включаем гирлянду!", "art_prompt": "kid placing a glowing golden star on top of a Christmas tree, magical sparkles, warm cozy lighting, 2d animation art"},
            {"time": "Праздник", "speaker": c2, "motion": "bubbles", "text": f"Ура, она светится разноцветными огоньками! И посмотри — под ёлкой уже появились подарки!", "art_prompt": "two excited kids looking at colorful wrapped gifts under a glowing Christmas tree, festive atmosphere, 2d cartoon"}
        ], c1, c2

    return [
        {"time": "Начало истории", "speaker": c1, "motion": "sparkles", "text": f"{c2}, ты только посмотри, что сегодня происходит вокруг! Нас ждёт настоящее приключение!", "art_prompt": f"two expressive cartoon characters excited at the start of an adventure, {clean[:80]}, detailed colorful 2d animation background"},
        {"time": "В разгаре событий", "speaker": c2, "motion": "leaves", "text": f"Не отставай, бежим скорее! Нужно успеть всё рассмотреть и ничего не пропустить!", "art_prompt": f"two cartoon characters running happily through a vibrant detailed scene, dynamic motion, {clean[:80]}, 2d cartoon art"},
        {"time": "Неожиданный поворот", "speaker": c1, "motion": "bubbles", "text": f"Ого, вот это да! Я даже не ожидал, что всё повернётся так интересно!", "art_prompt": f"two cartoon characters amazed by a magical glowing surprise in a detailed environment, {clean[:80]}, 2d animation"},
        {"time": "Счастливый финал", "speaker": c2, "motion": "sparkles", "text": f"Это был самый лучший день! Мы обязательно запомнил его надолго!", "art_prompt": f"two happy cartoon characters celebrating together under a bright sky, cinematic lighting, {clean[:80]}, 2d cartoon"}
    ], c1, c2
def generate_base_art(art_prompt, out_path):
    W, H = 720, 1280
    full_prompt = f"{art_prompt}, vibrant 2d animated movie still, rich detailed background, expressive characters, crisp lineart, no text, vertical 9:16"
    enc = urllib.parse.quote(full_prompt)
    seed = random.randint(10, 99999)
    urls = [
        "https://" + f"image.pollinations.ai/prompt/{enc}?width=720&height=1280&nologo=true&model=flux&seed={seed}",
        "https://" + f"image.pollinations.ai/prompt/{enc}?width=720&height=1280&nologo=true&model=turbo&seed={seed+1}"
    ]
    for url in urls:
        for _ in range(2):
            try:
                r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=45)
                if r.status_code == 200 and len(r.content) > 8000:
                    with open(out_path, "wb") as f: f.write(r.content)
                    im = Image.open(out_path).convert("RGB").resize((W, H), Image.LANCZOS)
                    im.save(out_path)
                    return True
            except Exception:
                time.sleep(1)
    return False

def render_animated_overlay(base_img, out_path, motion, time_label, speaker, subtitle, is_girl, frame_idx, particles):
    W, H = 720, 1280
    zoom = 1.0 + 0.008 * frame_idx
    nw, nh = int(W * zoom), int(H * zoom)
    zoomed = base_img.resize((nw, nh), Image.LANCZOS)
    ox = int((nw - W) * (0.5 + 0.3 * math.sin(frame_idx * 0.25)))
    oy = int((nh - H) * (0.5 + 0.2 * math.cos(frame_idx * 0.2)))
    frame = zoomed.crop((ox, oy, ox + W, oy + H)).convert("RGBA")

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    for px, py, sz, spd in particles:
        if motion == "snow":
            nx = int((px + math.sin(frame_idx * 0.4 + py) * 18) % W)
            ny = int((py + frame_idx * spd * 14) % H)
            d.ellipse([nx, ny, nx + sz, ny + sz], fill=(255, 255, 255, 210))
        elif motion == "sparkles":
            nx = int((px + math.cos(frame_idx * 0.3 + px) * 12) % W)
            ny = int((py - frame_idx * spd * 10) % H)
            pulse = max(2, int(sz * (0.6 + 0.5 * abs(math.sin(frame_idx * 0.6 + px)))))
            d.ellipse([nx - pulse, ny - pulse, nx + pulse, ny + pulse], fill=(255, 235, 110, 230))
        elif motion == "leaves":
            nx = int((px + frame_idx * spd * 18) % W)
            ny = int((py + math.sin(frame_idx * 0.5 + px) * 22 + frame_idx * 6) % H)
            d.ellipse([nx, ny, nx + sz + 5, ny + sz], fill=(245, 165, 55, 210))
        else:
            nx = int((px + math.sin(frame_idx * 0.3 + py) * 14) % W)
            ny = int((py - frame_idx * spd * 12) % H)
            d.ellipse([nx, ny, nx + sz, ny + sz], fill=(180, 235, 255, 160))

    try:
        f_time = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        f_spk = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 25)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 31)
    except:
        f_time = f_spk = f_sub = ImageFont.load_default()

    if time_label:
        d.rounded_rectangle([W//2 - 200, 42, W//2 + 200, 96], radius=22, fill=(245, 190, 40, 235), outline=(0, 0, 0, 255), width=3)
        d.text((W//2, 69), time_label, fill=(0, 0, 0, 255), font=f_time, anchor="mm")

    lines = textwrap.wrap(subtitle, width=28)
    box_h = 80 + len(lines) * 40
    y_top = H - box_h - 45
    d.rounded_rectangle([35, y_top, W - 35, H - 38], radius=26, fill=(12, 16, 28, 205), outline=(255, 255, 255, 80), width=2)

    if speaker:
        spk_col = (235, 85, 145, 255) if is_girl else (45, 125, 245, 255)
        d.rounded_rectangle([58, y_top - 20, 260, y_top + 20], radius=15, fill=spk_col)
        d.text((159, y_top), speaker, fill=(255, 255, 255, 255), font=f_spk, anchor="mm")

    y = y_top + 45
    for l in lines:
        d.text((W//2, y), l, fill=(255, 255, 255, 255), font=f_sub, anchor="mm")
        y += 40

    Image.alpha_composite(frame, overlay).convert("RGB").save(out_path)

def make_human_voice(text, speaker_name, is_girl, out):
    pool = GIRL_VOICES if is_girl else BOY_VOICES
    idx = sum(ord(ch) for ch in speaker_name) % len(pool)
    v_name, rate, pitch = pool[idx]
    for candidate in [(v_name, rate, pitch), (pool[0][0], "+0%", "+0Hz")]:
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            comm = edge_tts.Communicate(text, candidate[0], rate=candidate[1], pitch=candidate[2])
            loop.run_until_complete(comm.save(out))
            loop.close()
            if os.path.exists(out) and os.path.getsize(out) > 150:
                return
        except Exception:
            pass
    from gtts import gTTS
    raw = out + "_raw.mp3"
    gTTS(text=text, lang="ru").save(raw)
    af = "asetrate=24000*1.18,aresample=24000,atempo=0.95" if is_girl else "asetrate=24000*0.86,aresample=24000,atempo=1.16"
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
            base_p, au = f"base_{uid}_{i}.png", f"a_{uid}_{i}.mp3"
            files += [base_p, au]
            spk = sc.get("speaker", c1)
            is_girl = is_female_name(spk, sc.get("gender", ""))
            ok = generate_base_art(sc.get("art_prompt", "2d cartoon scene"), base_p)
            base_img = Image.open(base_p).convert("RGB") if ok else Image.new("RGB", (720, 1280), (45, 75, 135))
            make_human_voice(sc["text"], spk, is_girl, au)
            ac = AudioFileClip(au)
            dur = ac.duration + 0.3
            steps = max(6, int(dur * 4))
            step_dur = dur / steps
            particles = [(random.randint(0, 720), random.randint(0, 1280), random.randint(4, 10), random.uniform(0.7, 1.5)) for _ in range(28)]
            sub_clips = []
            for f_idx in range(steps):
                fp = f"fr_{uid}_{i}_{f_idx}.png"
                files.append(fp)
                render_animated_overlay(base_img, fp, sc.get("motion", "sparkles"), sc.get("time", ""), spk, sc["text"], is_girl, f_idx, particles)
                sub_clips.append(ImageClip(fp).set_duration(step_dur))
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
                    bot.reply_to(m, "Привет! Напиши любую тему, сюжет и имена персонажей — я нарисую детальный 2D-мультфильм с движением объектов и раздельными голосами!")

                @bot.message_handler(content_types=["text", "video", "photo", "document"])
                def handle_any(m):
                    cid = m.chat.id
                    sess = sessions.setdefault(cid, {"scenes": None})
                    prompt_text = (m.caption or m.text or "").strip()
                    if not prompt_text:
                        bot.reply_to(m, "Напиши текстом тему, сюжет или персонажей!")
                        return
                    low = prompt_text.lower()
                    has_new = any(w in low for w in ("тема:", "тема ", "сюжет:", "сюжет ", "персонажи", "герои", "сделай 2д", "сделай видео", "сделай анимац"))
                    has_edit = any(w in low for w in ("измени", "измини", "исправь", "испарвь", "поменяй", "переделай", "добавь", "убери"))
                    is_edit = bool(sess["scenes"]) and (has_edit or not has_new)

                    mode_txt = "✏️ Вношу правки в прошлый ролик..." if is_edit else "🤔 Придумываю живой сценарий по твоей теме..."
                    st_msg = bot.reply_to(m, f"{mode_txt}\n⏳ Примерное время ожидания: ~45 сек.")

                    if GEN_LOCK.locked():
                        bot.edit_message_text(f"{mode_txt}\n⏳ Вы в очереди, старт через ~30 сек...", cid, st_msg.message_id)

                    with GEN_LOCK:
                        video_file = None
                        t_start = time.time()
                        try:
                            def on_step(cur, tot, t_lbl):
                                elapsed = time.time() - t_start
                                avg_s = max(8.0, elapsed / max(1, cur - 1)) if cur > 1 else 10.0
                                rem = int((tot - cur + 1) * avg_s)
                                try: bot.edit_message_text(f"🎨 Рисую и анимирую сцену {cur} из {tot} ({t_lbl})...\n⏳ Осталось примерно {rem} сек.", cid, st_msg.message_id)
                                except Exception: pass
                            video_file, new_scenes = render_video_pipeline(prompt_text, cid, sess["scenes"], is_edit, on_step)
                            sess["scenes"] = new_scenes
                            bot.edit_message_text("📤 Почти готово! Отправляю мини-ролик...", cid, st_msg.message_id)
                            with open(video_file, "rb") as v:
                                bot.send_video(cid, v, caption="✅ Готово!\n\nХочешь создать ещё один ролик (напиши новую тему и сюжет) или что-то изменить в этом (напиши «Измени...» или «Исправь...»)?")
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
