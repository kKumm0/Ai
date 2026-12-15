import os, re, json, asyncio, textwrap, random, threading, requests, telebot, edge_tts
import streamlit as st
from PIL import Image, ImageDraw, ImageFont, ImageStat
from moviepy.editor import ImageClip, AudioFileClip, VideoFileClip, concatenate_videoclips

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
GEN_LOCK = threading.Lock()

st.set_page_config(page_title="2D Видео ИИ", page_icon="🎬")
st.title("🎬 Генератор 2D-анимаций по образцу + Telegram 24/7")
st.success("✅ Бот @VideoAI_free принимает видео/фото-образцы и делает ролики в их стиле!")

def analyze_reference(ref_path):
    """Извлекает стиль, пропорции, темп и цветовую палитру из присланного образца."""
    info = {"aspect": "9:16", "w": 720, "h": 1280, "top_color": (35, 25, 45), "bot_color": (80, 50, 60), "sec_per_scene": 4.0, "style_note": "вертикальный динамичный 2D-ролик"}
    if not ref_path or not os.path.exists(ref_path):
        return info
    try:
        frame_img = None
        if ref_path.lower().endswith((".mp4", ".mov", ".avi", ".mkv")):
            vc = VideoFileClip(ref_path)
            dur = vc.duration or 20.0
            info["sec_per_scene"] = max(2.5, min(6.0, dur / 6.0))
            raw_frame = vc.get_frame(min(1.0, dur * 0.2))
            frame_img = Image.fromarray(raw_frame)
            vc.close()
        else:
            frame_img = Image.open(ref_path).convert("RGB")

        if frame_img:
            iw, ih = frame_img.size
            if iw > ih:
                info["aspect"], info["w"], info["h"] = "16:9", 1280, 720
                info["style_note"] = "горизонтальный 2D-ролик 16:9 как в образце"
            top_crop = frame_img.crop((0, 0, iw, max(1, ih // 3)))
            bot_crop = frame_img.crop((0, ih * 2 // 3, iw, ih))
            tc = ImageStat.Stat(top_crop).mean[:3]
            bc = ImageStat.Stat(bot_crop).mean[:3]
            info["top_color"] = tuple(int(c) for c in tc)
            info["bot_color"] = tuple(int(c) for c in bc)
    except Exception:
        pass
    return info

def ask_free_ai(topic_text, ref_info):
    sys_p = (
        "Ты сценарист 2D-анимаций о выживании и познавательных роликов. "
        f"Пользователь прислал образец ({ref_info['style_note']}, темп ~{ref_info['sec_per_scene']:.1f} сек на сцену). "
        "Твоя задача — скопировать структуру, ритм и подачу образца, но сюжет, факты и советы сделать СТРОГО по тексту пользователя! "
        "Пойми запрос на 100%, даже если он написан с опечатками. "
        "Если пользователь указал тайминги (например: 10 минут, 30, 1 час, 5, 10, 24 часа, 7 дней), сделай сцены СТРОГО по ним и в том же порядке! "
        "Для каждой сцены выбери фон из списка: 'ref_style' (в цветах образца), 'room', 'meteor', 'city_fire', 'bunker', 'camp', 'day_camp' "
        "и говорящего строго 'Егор' или 'Лиза'. Верни СТРОГО JSON-массив без markdown: "
        '[{"time": "Через 10 минут", "bg": "ref_style", "speaker": "Егор", "text": "Живая реплика на русском (1-2 предложения) строго по заданию пользователя"}]'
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

def build_script(topic_text, ref_info):
    ai_res = ask_free_ai(topic_text, ref_info)
    if ai_res and isinstance(ai_res, list) and len(ai_res) > 0:
        return ai_res
    lines = [l.strip() for l in topic_text.splitlines() if l.strip()]
    theme = re.sub(r"^(?:сделай\s+2[дd]\s+анимаци[юя]|тема)[:\s-]*", "", lines[0], flags=re.I).strip() if lines else "Сюжет по образцу"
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
    return [{"time": t, "bg": "ref_style", "speaker": "Егор" if i%2==0 else "Лиза",
             "text": f"{t}. {theme} — действуем по шагам и соблюдаем правила выживания!"} for i, t in enumerate(timings)]

def draw_2d_scene(out_path, bg_type, time_label, speaker, subtitle, ref_info):
    W, H = ref_info["w"], ref_info["h"]
    palettes = {
        "ref_style": (ref_info["top_color"], ref_info["bot_color"]),
        "meteor": ((45, 15, 25), (120, 35, 20)),
        "city_fire": ((35, 20, 15), (160, 65, 20)),
        "room": ((215, 200, 175), (140, 110, 80)),
        "bunker": ((25, 30, 45), (50, 55, 75)),
        "camp": ((15, 20, 45), (30, 40, 70)),
        "day_camp": ((135, 195, 230), (95, 155, 85)),
    }
    top_c, bot_c = palettes.get(bg_type, (ref_info["top_color"], ref_info["bot_color"]))
    img = Image.new("RGB", (W, H), top_c)
    d = ImageDraw.Draw(img)
    floor_y = int(H * 0.64)
    d.rectangle([0, floor_y, W, H], fill=bot_c)

    cx1, cx2 = int(W * 0.30), int(W * 0.70)
    # Егор
    d.rounded_rectangle([cx1 - 70, floor_y - 140, cx1 + 70, floor_y + 40], radius=30, fill=(40, 100, 220), outline=(0, 0, 0), width=5)
    d.ellipse([cx1 - 65, floor_y - 290, cx1 + 65, floor_y - 150], fill=(245, 205, 175), outline=(0, 0, 0), width=5)
    d.polygon([(cx1 - 65, floor_y - 260), (cx1 - 45, floor_y - 320), (cx1, floor_y - 275), (cx1 + 45, floor_y - 320), (cx1 + 65, floor_y - 260)], fill=(110, 70, 40), outline=(0, 0, 0))
    for ex in (cx1 - 25, cx1 + 25):
        d.ellipse([ex - 15, floor_y - 245, ex + 15, floor_y - 210], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        d.ellipse([ex - 5, floor_y - 232, ex + 5, floor_y - 222], fill=(0, 0, 0))
    d.ellipse([cx1 - 15, floor_y - 195, cx1 + 15, floor_y - 170], fill=(150, 40, 40), outline=(0, 0, 0), width=3)

    # Лиза
    d.rounded_rectangle([cx2 - 65, floor_y - 120, cx2 + 65, floor_y + 40], radius=30, fill=(235, 105, 145), outline=(0, 0, 0), width=5)
    d.ellipse([cx2 - 60, floor_y - 270, cx2 + 60, floor_y - 140], fill=(245, 205, 175), outline=(0, 0, 0), width=5)
    d.arc([cx2 - 70, floor_y - 280, cx2 + 70, floor_y - 130], start=180, end=360, fill=(215, 115, 45), width=18)
    for ex in (cx2 - 22, cx2 + 22):
        d.ellipse([ex - 14, floor_y - 230, ex + 14, floor_y - 198], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        d.ellipse([ex - 5, floor_y - 219, ex + 5, floor_y - 209], fill=(0, 0, 0))
    d.arc([cx2 - 15, floor_y - 185, cx2 + 15, floor_y - 165], start=0, end=180, fill=(0, 0, 0), width=4)

    try:
        f_time = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
        f_spk = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
    except:
        f_time = f_spk = f_sub = ImageFont.load_default()

    if time_label:
        d.rounded_rectangle([W//2 - 210, 45, W//2 + 210, 105], radius=22, fill=(230, 180, 34), outline=(0, 0, 0), width=4)
        d.text((W//2, 75), time_label, fill=(0, 0, 0), font=f_time, anchor="mm")
    if speaker:
        spk_color = (40, 100, 220) if "егор" in speaker.lower() else (235, 105, 145)
        d.rounded_rectangle([W//2 - 75, floor_y + 55, W//2 + 75, floor_y + 98], radius=16, fill=spk_color)
        d.text((W//2, floor_y + 76), speaker, fill=(255, 255, 255), font=f_spk, anchor="mm")

    wrap_w = 42 if W > H else 28
    lines = textwrap.wrap(subtitle, width=wrap_w)
    y = floor_y + 135
    for l in lines:
        d.text((W//2 + 2, y + 2), l, fill=(0, 0, 0), font=f_sub, anchor="mm")
        d.text((W//2, y), l, fill=(255, 255, 255), font=f_sub, anchor="mm")
        y += 42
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

def render_video_pipeline(topic_text, uid, ref_path=None, progress_cb=None):
    files, clips = [], []
    out = f"video_{uid}.mp4"
    try:
        ref_info = analyze_reference(ref_path)
        scenes = build_script(topic_text, ref_info)
        for i, sc in enumerate(scenes, 1):
            if progress_cb:
                progress_cb(i, len(scenes), sc.get("time", ""))
            im, au = f"s_{uid}_{i}.png", f"a_{uid}_{i}.mp3"
            files += [im, au]
            spk = sc.get("speaker", "Егор")
            draw_2d_scene(im, sc.get("bg", "ref_style"), sc.get("time", ""), spk, sc["text"], ref_info)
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
    user_refs = {}

    @bot.message_handler(commands=["start"])
    def start_cmd(m):
        bot.reply_to(
            m,
            "Привет! Отправь мне **видео-образец или картинку** и в подписи к ней напиши, про что сделать ролик!\n"
            "Либо просто напиши тему текстом — я сделаю 2D-анимацию с озвучкой."
        )

    @bot.message_handler(content_types=["video", "photo", "document", "text"])
    def handle_any(m):
        cid = m.chat.id
        ref_file = user_refs.get(cid)
        prompt_text = m.caption or m.text or ""

        # Если пользователь прислал видео или фото
        file_id, ext = None, ".mp4"
        if m.content_type == "video":
            file_id, ext = m.video.file_id, ".mp4"
        elif m.content_type == "photo":
            file_id, ext = m.photo[-1].file_id, ".jpg"
        elif m.content_type == "document" and m.document.mime_type and ("video" in m.document.mime_type or "image" in m.document.mime_type):
            file_id = m.document.file_id
            ext = ".mp4" if "video" in m.document.mime_type else ".jpg"

        if file_id:
            try:
                f_info = bot.get_file(file_id)
                downloaded = bot.download_file(f_info.file_path)
                ref_file = f"ref_{cid}{ext}"
                with open(ref_file, "wb") as f:
                    f.write(downloaded)
                user_refs[cid] = ref_file
            except Exception as e:
                bot.reply_to(m, f"⚠️ Не удалось скачать образец ({e}), сделаю в стандартном стиле.")

        if not prompt_text.strip():
            bot.reply_to(m, "✅ Образец сохранён! Теперь напиши в сообщении тему и сюжет, который нужно сделать в стиле этого образца.")
            return

        if GEN_LOCK.locked():
            bot.reply_to(m, "⏳ Сейчас делаю видео другому пользователю, вы в очереди...")
        with GEN_LOCK:
            st_msg = bot.reply_to(m, "🎬 1/3 Анализирую образец и пишу сценарий по твоему заданию...")
            video_file = None
            try:
                def on_step(cur, tot, t_lbl):
                    try:
                        bot.edit_message_text(f"🎨 2/3 Собираю сцену {cur}/{tot} ({t_lbl}) в стиле образца...", cid, st_msg.message_id)
                    except Exception:
                        pass
                video_file = render_video_pipeline(prompt_text, cid, ref_file, on_step)
                bot.edit_message_text("📤 3/3 Отправляю готовый ролик...", cid, st_msg.message_id)
                with open(video_file, "rb") as v:
                    bot.send_video(cid, v, caption="✅ Готово! Сделано по твоему образцу и сюжету.")
                bot.delete_message(cid, st_msg.message_id)
            except Exception as e:
                bot.edit_message_text(f"❌ Ошибка: {e}", cid, st_msg.message_id)
            finally:
                if video_file and os.path.exists(video_file):
                    os.remove(video_file)

    threading.Thread(target=lambda: bot.polling(none_stop=True, skip_pending=True), daemon=True).start()
    return True

start_telegram_bot()

st.info("Отправь видео или фото в Telegram-бот @VideoAI_free с подписью (или просто напиши тему) — он скопирует стиль образца и сделает видео по твоему сюжету.")
