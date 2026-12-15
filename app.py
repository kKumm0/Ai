import os, re, json, asyncio, textwrap, random, threading, requests, telebot, edge_tts
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
GEN_LOCK = threading.Lock()

st.set_page_config(page_title="2D Видео ИИ", page_icon="🎬")
st.title("🎬 Генератор 2D-анимаций + Telegram-бот 24/7")
st.success("✅ Telegram-бот @VideoAI_free активен в облаке и отвечает 24/7!")

def ask_free_ai(topic_text):
    sys_p = (
        "Ты сценарист коротких вертикальных 2D-анимаций (Shorts) о выживании в стиле 'Что будет если...'. "
        "Пойми запрос пользователя на 100% — какая бы ни была тема (вода, электричество, зомби, космос, мороз, интернет, остров и т.д.), "
        "даже если текст написан с опечатками. "
        "Если указаны тайминги (например: 10 минут, 30, 1 час, 5, 10, 24 часа, 7 дней), сделай сцены СТРОГО по ним и в том же порядке! "
        "В каждой сцене персонажи Егор и Лиза должны давать конкретные, умные советы по выживанию ИМЕННО по заданной пользователем теме. "
        "Для каждой сцены выбери фон из списка: 'room', 'meteor', 'city_fire', 'bunker', 'camp', 'day_camp' "
        "и говорящего строго 'Егор' или 'Лиза'. Верни СТРОГО JSON-массив без markdown: "
        '[{"time": "Через 10 минут", "bg": "room", "speaker": "Егор", "text": "Реплика на русском (2 предложения) строго по теме пользователя"}]'
    )
    try:
        r = requests.post(
            "https://" + "api.llm7.io/v1/chat/completions",
            json={
                "model": "gpt-4o-mini",
                "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": topic_text}]
            },
            timeout=35
        )
        if r.status_code == 200:
            raw = r.json()["choices"][0]["message"]["content"].strip()
            return json.loads(raw[raw.find("["):raw.rfind("]")+1])
    except Exception:
        pass
    return None

def build_script(topic_text):
    ai_res = ask_free_ai(topic_text)
    if ai_res and isinstance(ai_res, list) and len(ai_res) > 0:
        return ai_res
    lines = [l.strip() for l in topic_text.splitlines() if l.strip()]
    theme = re.sub(r"^(?:сделай\s+2[дd]\s+анимаци[юя]|тема)[:\s-]*", "", lines[0], flags=re.I).strip() if lines else "Чрезвычайная ситуация"
    raw_nums = re.findall(r"(?:через\s+)?(\d+)(?:\s*(минут\w*|мин|час\w*|дн\w*|день))?", topic_text, flags=re.I)
    timings, last_unit = [], "минут"
    for num, unit in raw_nums:
        if num == "2" and not unit: continue
        if unit:
            u = unit.lower()
            last_unit = "минут" if u.startswith("мин") else ("часов" if u.startswith("час") else "дней")
        elif not timings: continue
        n = int(num)
        uw = ("минуту" if n%10==1 and n!=11 else "минуты" if 2<=n%10<=4 and not 12<=n<=14 else "минут") if last_unit=="минут" else (
             ("час" if n%10==1 and n!=11 else "часа" if 2<=n%10<=4 and not 12<=n<=14 else "часов") if last_unit=="часов" else
             ("день" if n%10==1 and n!=11 else "дня" if 2<=n%10<=4 and not 12<=n<=14 else "дней"))
        lbl = f"Через {n} {uw}"
        if lbl not in timings: timings.append(lbl)
    if len(timings) < 2:
        timings = ["Начало", "Через 10 минут", "Через 1 час", "Через 6 часов", "Через 24 часа", "Через 7 дней"]
    bgs = ["room", "meteor", "city_fire", "bunker", "camp", "day_camp"]
    return [{"time": t, "bg": bgs[min(i, 5)], "speaker": "Егор" if i%2==0 else "Лиза",
             "text": f"{t}. {theme} — оцениваем ситуацию, собираем ресурсы и действуем строго по плану выживания!"} for i, t in enumerate(timings)]

def draw_2d_scene(out_path, bg_type, time_label, speaker, subtitle):
    W, H = 720, 1280
    palettes = {
        "meteor": ((45, 15, 25), (120, 35, 20)),
        "city_fire": ((35, 20, 15), (160, 65, 20)),
        "room": ((215, 200, 175), (140, 110, 80)),
        "bunker": ((25, 30, 45), (50, 55, 75)),
        "camp": ((15, 20, 45), (30, 40, 70)),
        "day_camp": ((135, 195, 230), (95, 155, 85)),
    }
    top_c, bot_c = palettes.get(bg_type, ((30, 35, 55), (60, 70, 100)))
    img = Image.new("RGB", (W, H), top_c)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 820, W, H], fill=bot_c)
    if bg_type in ("meteor", "city_fire"):
        for x in range(20, W, 110):
            bh = random.randint(180, 340)
            d.rectangle([x, 820 - bh, x + 90, 820], fill=(20, 15, 20))
        if bg_type == "meteor":
            d.line([60, 60, 240, 300], fill=(240, 130, 40), width=28)
            d.ellipse([190, 250, 290, 350], fill=(255, 200, 50), outline=(0, 0, 0), width=5)
        else:
            for fx in (160, 360, 560):
                d.polygon([(fx, 520), (fx - 45, 680), (fx + 45, 680)], fill=(255, 140, 30))
    elif bg_type == "room":
        d.rectangle([220, 220, 500, 520], fill=(20, 25, 45), outline=(40, 30, 20), width=10)
        d.line([360, 220, 360, 520], fill=(40, 30, 20), width=8)
        d.line([220, 370, 500, 370], fill=(40, 30, 20), width=8)
    elif bg_type in ("camp", "day_camp"):
        d.polygon([(180, 560), (60, 820), (300, 820)], fill=(210, 140, 50), outline=(0, 0, 0), width=5)
        if bg_type == "camp":
            d.polygon([(540, 600), (480, 820), (600, 820)], fill=(255, 120, 20))
    d.rounded_rectangle([150, 680, 290, 860], radius=30, fill=(40, 100, 220), outline=(0, 0, 0), width=5)
    d.ellipse([155, 530, 285, 670], fill=(245, 205, 175), outline=(0, 0, 0), width=5)
    d.polygon([(155, 560), (175, 500), (200, 545), (220, 495), (245, 545), (270, 505), (285, 560)], fill=(110, 70, 40), outline=(0, 0, 0))
    for ex in (195, 245):
        d.ellipse([ex - 16, 575, ex + 16, 610], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        d.ellipse([ex - 5, 588, ex + 5, 598], fill=(0, 0, 0))
    d.ellipse([205, 625, 235, 650], fill=(150, 40, 40), outline=(0, 0, 0), width=3)
    d.rounded_rectangle([430, 700, 560, 860], radius=30, fill=(235, 105, 145), outline=(0, 0, 0), width=5)
    d.ellipse([435, 550, 555, 680], fill=(245, 205, 175), outline=(0, 0, 0), width=5)
    d.arc([425, 540, 565, 690], start=180, end=360, fill=(215, 115, 45), width=18)
    for ex in (472, 518):
        d.ellipse([ex - 15, 590, ex + 15, 622], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        d.ellipse([ex - 5, 601, ex + 5, 611], fill=(0, 0, 0))
    d.arc([480, 635, 510, 655], start=0, end=180, fill=(0, 0, 0), width=4)
    try:
        f_time = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
        f_spk = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
    except:
        f_time = f_spk = f_sub = ImageFont.load_default()
    if time_label:
        d.rounded_rectangle([140, 60, 580, 125], radius=25, fill=(230, 180, 34), outline=(0, 0, 0), width=4)
        d.text((360, 92), time_label, fill=(0, 0, 0), font=f_time, anchor="mm")
    if speaker:
        spk_color = (40, 100, 220) if "егор" in speaker.lower() else (235, 105, 145)
        d.rounded_rectangle([280, 880, 440, 925], radius=18, fill=spk_color)
        d.text((360, 902), speaker, fill=(255, 255, 255), font=f_spk, anchor="mm")
    lines = textwrap.wrap(subtitle, width=28)
    y = 980
    for l in lines:
        d.text((362, y + 2), l, fill=(0, 0, 0), font=f_sub, anchor="mm")
        d.text((360, y), l, fill=(255, 255, 255), font=f_sub, anchor="mm")
        y += 44
    img.save(out_path)

def make_voice(text, speaker, out):
    try:
        v_name = "ru-RU-DmitryNeural" if "егор" in speaker.lower() else "ru-RU-SvetlanaNeural"
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(edge_tts.Communicate(text, v_name).save(out))
        loop.close()
        if os.path.exists(out) and os.path.getsize(out) > 100:
            return
    except Exception:
        pass
    from gtts import gTTS
    gTTS(text=text, lang="ru").save(out)

def render_video_pipeline(topic_text, uid, progress_cb=None):
    files, clips = [], []
    out = f"video_{uid}.mp4"
    try:
        scenes = build_script(topic_text)
        for i, sc in enumerate(scenes, 1):
            if progress_cb:
                progress_cb(i, len(scenes), sc.get("time", ""))
            im, au = f"s_{uid}_{i}.png", f"a_{uid}_{i}.mp3"
            files += [im, au]
            spk = sc.get("speaker", "Егор")
            draw_2d_scene(im, sc.get("bg", "room"), sc.get("time", ""), spk, sc["text"])
            make_voice(sc["text"], spk, au)
            ac = AudioFileClip(au)
            clips.append(ImageClip(im).set_duration(ac.duration + 0.3).set_audio(ac))
        concatenate_videoclips(clips, method="compose").write_videofile(out, fps=24, codec="libx264", audio_codec="aac", logger=None)
        return out
    finally:
        for c in clips:
            try: c.close()
            except: pass
        for f in files:
            if os.path.exists(f): os.remove(f)

@st.cache_resource
def start_telegram_bot():
    bot = telebot.TeleBot(TG_TOKEN)
    @bot.message_handler(commands=["start"])
    def start_cmd(m):
        bot.reply_to(m, "Привет! Напиши тему и сюжет в любом свободном виде — я напишу сценарий, нарисую 2D-сцены и пришлю озвученное видео!")

    @bot.message_handler(func=lambda m: True)
    def handle_tg(m):
        if GEN_LOCK.locked():
            bot.reply_to(m, "⏳ Сейчас делаю видео другому пользователю, вы в очереди...")
        with GEN_LOCK:
            cid = m.chat.id
            st_msg = bot.reply_to(m, "📝 1/3 Пишу сценарий строго по твоей теме и таймингам...")
            video_file = None
            try:
                def on_step(cur, tot, t_lbl):
                    try:
                        bot.edit_message_text(f"🎨 2/3 Собираю сцену {cur}/{tot} ({t_lbl})...", cid, st_msg.message_id)
                    except Exception:
                        pass
                video_file = render_video_pipeline(m.text, cid, on_step)
                bot.edit_message_text("📤 3/3 Отправляю готовое видео...", cid, st_msg.message_id)
                with open(video_file, "rb") as v:
                    bot.send_video(cid, v, caption="✅ Готово!")
                bot.delete_message(cid, st_msg.message_id)
            except Exception as e:
                bot.edit_message_text(f"❌ Ошибка: {e}", cid, st_msg.message_id)
            finally:
                if video_file and os.path.exists(video_file):
                    os.remove(video_file)

    threading.Thread(target=lambda: bot.polling(none_stop=True, skip_pending=True), daemon=True).start()
    return True

start_telegram_bot()

topic = st.text_area("Также можно создать видео прямо здесь на сайте:", height=140,
    placeholder="Сделай 2Д анимацию\nТема: Что будет если... Вся вода пропадёт через 1 день?\nСюжет: Что будет через 10 минут, 30, 1 час, 5, 10, 24 часа и через 7 дней...")

if st.button("Создать 2D-анимацию", type="primary") and topic.strip():
    prog = st.progress(0, text="Готовлю сцены...")
    with GEN_LOCK:
        v_path = render_video_pipeline(topic, "web", lambda c, t, l: prog.progress(int(c / (t + 1) * 90), text=f"Сцена {c}/{t} ({l})..."))
    prog.progress(100, text="Готово!")
    st.video(v_path)
    with open(v_path, "rb") as f:
        st.download_button("⬇️ Скачать MP4", f, file_name="animation.mp4", mime="video/mp4")
