import os, re, json, asyncio, textwrap, random, threading, subprocess, requests, telebot, edge_tts
import streamlit as st
from PIL import Image, ImageDraw, ImageFont, ImageStat
from moviepy.editor import ImageClip, AudioFileClip, VideoFileClip, concatenate_videoclips

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
GEN_LOCK = threading.Lock()

st.set_page_config(page_title="2D Видео ИИ", page_icon="🎬")
st.title("🎬 Генератор 2D-анимаций + Telegram 24/7")
st.success("✅ Бот @VideoAI_free обновлён: мгновенный ответ, режим правок и 2D-анимация сцен!")

def analyze_reference(ref_path):
    info = {"w": 720, "h": 1280, "top_color": (35, 25, 45), "bot_color": (80, 50, 60), "style_note": "вертикальный 2D-ролик"}
    if not ref_path or not os.path.exists(ref_path):
        return info
    try:
        if ref_path.lower().endswith((".mp4", ".mov", ".avi", ".mkv")):
            vc = VideoFileClip(ref_path)
            frame_img = Image.fromarray(vc.get_frame(min(1.0, (vc.duration or 5.0) * 0.2)))
            vc.close()
        else:
            frame_img = Image.open(ref_path).convert("RGB")
        iw, ih = frame_img.size
        if iw > ih:
            info["w"], info["h"], info["style_note"] = 1280, 720, "горизонтальный 2D-ролик 16:9"
        info["top_color"] = tuple(int(c) for c in ImageStat.Stat(frame_img.crop((0, 0, iw, max(1, ih // 3)))).mean[:3])
        info["bot_color"] = tuple(int(c) for c in ImageStat.Stat(frame_img.crop((0, ih * 2 // 3, iw, ih))).mean[:3])
    except Exception:
        pass
    return info

def ask_free_ai(prompt_text, prev_scenes=None, is_edit=False):
    if is_edit and prev_scenes:
        sys_p = (
            "Ты редактор сценариев 2D-анимаций. У тебя есть прошлый сценарий (JSON) и правка пользователя ('измени', 'исправь' и т.д.). "
            "Внеси изменения строго по просьбе пользователя, сохранив формат JSON-массива без markdown. "
            "Поля: 'time' (короткая плашка сверху или пусто), 'bg' ('new_year', 'water', 'meteor', 'city_fire', 'room', 'bunker', 'camp', 'street', 'ref_style'), "
            "'action' ('run', 'panic', 'happy', 'talk'), 'speaker' ('Егор' или 'Лиза'), 'text' (живая реплика 1-2 предложения)."
        )
        user_msg = f"Прошлый сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\n\nЧто изменить: {prompt_text}"
    else:
        sys_p = (
            "Ты топовый сценарист 2D-анимаций (как на YouTube Shorts/TikTok). Пойми ЛЮБУЮ тему пользователя на 100% "
            "(Новый год, дети бегают, пропала вода, метеорит, школа, зомби и т.д.), даже с опечатками! "
            "Если указаны тайминги (10 минут, 30, 1 час и т.д.) — сделай сцены СТРОГО по ним. Если таймингов нет — придумай 5-6 динамичных сцен развития сюжета, "
            "показывая, как всё происходит и что делают герои. "
            "Верни СТРОГО JSON-массив без markdown. Поля каждого объекта: "
            "'time' (например 'Через 10 минут' или 'Сцена 1'), "
            "'bg' (выбери лучший фон: 'new_year', 'water', 'meteor', 'city_fire', 'room', 'bunker', 'camp', 'street', 'ref_style'), "
            "'action' ('run' если бегают/спешат, 'happy' если праздник/радость, 'panic' если тревога, 'talk' если обсуждают), "
            "'speaker' ('Егор' или 'Лиза'), "
            "'text' (живая, эмоциональная реплика 1-2 предложения строго по сюжету!)."
        )
        user_msg = prompt_text

    for url in ["https://" + "api.llm7.io/v1/chat/completions"]:
        try:
            r = requests.post(url, json={"model": "gpt-4o-mini", "temperature": 0.75, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]}, timeout=35)
            if r.status_code == 200:
                raw = r.json()["choices"][0]["message"]["content"].strip()
                data = json.loads(raw[raw.find("["):raw.rfind("]")+1])
                if isinstance(data, list) and len(data) > 0:
                    return data
        except Exception:
            pass
    return None

def build_script(topic_text, ref_info, prev_scenes=None, is_edit=False):
    ai_res = ask_free_ai(topic_text, prev_scenes, is_edit)
    if ai_res:
        return ai_res
    if is_edit and prev_scenes:
        for sc in prev_scenes:
            sc["text"] = f"{sc['text']} ({topic_text})"
        return prev_scenes
    t_low = topic_text.lower()
    bg_default = "new_year" if ("нов" in t_low and "год" in t_low) else ("water" if "вод" in t_low else "street")
    raw_nums = re.findall(r"(?:через\s+)?(\d+)(?:\s*(минут\w*|мин|час\w*|дн\w*|день))?", topic_text, flags=re.I)
    timings, last_unit = [], "минут"
    for num, unit in raw_nums:
        if num == "2" and not unit: continue
        if unit:
            u = unit.lower()
            last_unit = "минут" if u.startswith("мин") else ("часов" if u.startswith("час") else "дней")
        elif not timings: continue
        n = int(num)
        lbl = f"Через {n} {last_unit}"
        if lbl not in timings: timings.append(lbl)
    if len(timings) < 2:
        timings = ["Начало", "Через 10 минут", "Через 30 минут", "Через 1 час", "Финал"]
    clean_theme = re.sub(r"^(?:сделай\s+2[дd]\s+анимаци[юя]|тема)[:\s-]*", "", topic_text.splitlines()[0], flags=re.I).strip()
    return [{"time": t, "bg": bg_default, "action": "run" if "бег" in t_low else "talk",
             "speaker": "Егор" if i%2==0 else "Лиза", "text": f"{t}. {clean_theme} — смотрим, что происходит дальше!"} for i, t in enumerate(timings)]
def draw_frame(out_path, bg_type, action, time_label, speaker, subtitle, ref_info, mouth_open=True):
    W, H = ref_info["w"], ref_info["h"]
    palettes = {
        "new_year": ((15, 25, 65), (235, 245, 255)),
        "water": ((230, 175, 95), (195, 135, 65)),
        "meteor": ((45, 15, 25), (120, 35, 20)),
        "city_fire": ((35, 20, 15), (160, 65, 20)),
        "room": ((215, 200, 175), (140, 110, 80)),
        "bunker": ((25, 30, 45), (50, 55, 75)),
        "camp": ((15, 20, 45), (30, 40, 70)),
        "street": ((135, 195, 235), (85, 155, 75)),
        "ref_style": (ref_info["top_color"], ref_info["bot_color"]),
    }
    top_c, bot_c = palettes.get(bg_type, ((135, 195, 235), (85, 155, 75)))
    img = Image.new("RGB", (W, H), top_c)
    d = ImageDraw.Draw(img)
    floor_y = int(H * 0.64)
    d.rectangle([0, floor_y, W, H], fill=bot_c)

    if bg_type == "new_year":
        random.seed(42)
        for _ in range(35):
            sx, sy = random.randint(20, W - 20), random.randint(20, floor_y - 20)
            d.ellipse([sx, sy, sx + 8, sy + 8], fill=(255, 255, 255))
        tx = W // 2
        for tier in range(3):
            y_top = floor_y - 380 + tier * 95
            w_half = 60 + tier * 45
            d.polygon([(tx, y_top), (tx - w_half, y_top + 130), (tx + w_half, y_top + 130)], fill=(25, 130, 55), outline=(0, 0, 0))
        d.polygon([(tx, floor_y - 415), (tx - 15, floor_y - 380), (tx + 15, floor_y - 380)], fill=(255, 215, 0))
    elif bg_type == "water":
        d.ellipse([W - 180, 90, W - 70, 200], fill=(255, 220, 60))
        for bx in (120, 210, W - 180):
            d.rounded_rectangle([bx, floor_y - 70, bx + 40, floor_y], radius=8, fill=(120, 200, 240), outline=(0, 0, 0), width=3)
    elif bg_type in ("meteor", "city_fire"):
        for x in range(20, W, 110):
            d.rectangle([x, floor_y - 240, x + 90, floor_y], fill=(20, 15, 20))
        if bg_type == "meteor":
            d.line([60, 60, 240, 300], fill=(240, 130, 40), width=28)
            d.ellipse([190, 250, 290, 350], fill=(255, 200, 50), outline=(0, 0, 0), width=5)
    elif bg_type == "room":
        d.rectangle([W//2 - 130, floor_y - 400, W//2 + 130, floor_y - 140], fill=(40, 60, 95), outline=(60, 40, 25), width=10)

    shift = 25 if (action == "run" and mouth_open) else 0
    cx1, cx2 = int(W * 0.28) + shift, int(W * 0.72) - shift
    egor_talks = "егор" in speaker.lower()

    d.rounded_rectangle([cx1 - 70, floor_y - 140, cx1 + 70, floor_y + 40], radius=30, fill=(40, 100, 220), outline=(0, 0, 0), width=5)
    d.ellipse([cx1 - 65, floor_y - 290, cx1 + 65, floor_y - 150], fill=(245, 205, 175), outline=(0, 0, 0), width=5)
    d.polygon([(cx1 - 65, floor_y - 260), (cx1 - 45, floor_y - 320), (cx1, floor_y - 275), (cx1 + 45, floor_y - 320), (cx1 + 65, floor_y - 260)], fill=(110, 70, 40), outline=(0, 0, 0))
    for ex in (cx1 - 25, cx1 + 25):
        d.ellipse([ex - 15, floor_y - 245, ex + 15, floor_y - 210], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        d.ellipse([ex - 5, floor_y - 232, ex + 5, floor_y - 222], fill=(0, 0, 0))
    if egor_talks and mouth_open:
        d.ellipse([cx1 - 18, floor_y - 195, cx1 + 18, floor_y - 165], fill=(170, 40, 40), outline=(0, 0, 0), width=3)
    else:
        d.line([cx1 - 18, floor_y - 180, cx1 + 18, floor_y - 180], fill=(0, 0, 0), width=5)

    d.rounded_rectangle([cx2 - 65, floor_y - 120, cx2 + 65, floor_y + 40], radius=30, fill=(235, 105, 145), outline=(0, 0, 0), width=5)
    d.ellipse([cx2 - 60, floor_y - 270, cx2 + 60, floor_y - 140], fill=(245, 205, 175), outline=(0, 0, 0), width=5)
    d.arc([cx2 - 70, floor_y - 280, cx2 + 70, floor_y - 130], start=180, end=360, fill=(215, 115, 45), width=18)
    for ex in (cx2 - 22, cx2 + 22):
        d.ellipse([ex - 14, floor_y - 230, ex + 14, floor_y - 198], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        d.ellipse([ex - 5, floor_y - 219, ex + 5, floor_y - 209], fill=(0, 0, 0))
    if (not egor_talks) and mouth_open:
        d.ellipse([cx2 - 16, floor_y - 188, cx2 + 16, floor_y - 160], fill=(170, 40, 40), outline=(0, 0, 0), width=3)
    else:
        d.arc([cx2 - 16, floor_y - 185, cx2 + 16, floor_y - 165], start=0, end=180, fill=(0, 0, 0), width=4)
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
        spk_color = (40, 100, 220) if egor_talks else (235, 105, 145)
        d.rounded_rectangle([W//2 - 75, floor_y + 55, W//2 + 75, floor_y + 98], radius=16, fill=spk_color)
        d.text((W//2, floor_y + 76), speaker, fill=(255, 255, 255), font=f_spk, anchor="mm")

    lines = textwrap.wrap(subtitle, width=42 if W > H else 28)
    y = floor_y + 135
    for l in lines:
        d.text((W//2 + 2, y + 2), l, fill=(0, 0, 0), font=f_sub, anchor="mm")
        d.text((W//2, y), l, fill=(255, 255, 255), font=f_sub, anchor="mm")
        y += 42
    img.save(out_path)

def make_voice(text, speaker, out):
    egor = "егор" in speaker.lower()
    try:
        v_name = "ru-RU-DmitryNeural" if egor else "ru-RU-SvetlanaNeural"
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(edge_tts.Communicate(text, v_name, rate="+10%").save(out))
        loop.close()
        if os.path.exists(out) and os.path.getsize(out) > 100: return
    except Exception: pass
    from gtts import gTTS
    raw = out + "_raw.mp3"
    gTTS(text=text, lang="ru").save(raw)
    af = "atempo=1.15" if egor else "asetrate=24000*1.16,aresample=24000,atempo=1.02"
    subprocess.run(["ffmpeg", "-y", "-i", raw, "-af", af, out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if os.path.exists(raw): os.remove(raw)

def render_video_pipeline(topic_text, uid, ref_path=None, prev_scenes=None, is_edit=False, progress_cb=None):
    files, clips = [], []
    out = f"video_{uid}.mp4"
    try:
        ref_info = analyze_reference(ref_path)
        scenes = build_script(topic_text, ref_info, prev_scenes, is_edit)
        for i, sc in enumerate(scenes, 1):
            if progress_cb: progress_cb(i, len(scenes), sc.get("time", ""))
            im1, im2, au = f"s_{uid}_{i}_1.png", f"s_{uid}_{i}_2.png", f"a_{uid}_{i}.mp3"
            files += [im1, im2, au]
            spk = sc.get("speaker", "Егор")
            draw_frame(im1, sc.get("bg", "street"), sc.get("action", "talk"), sc.get("time", ""), spk, sc["text"], ref_info, True)
            draw_frame(im2, sc.get("bg", "street"), sc.get("action", "talk"), sc.get("time", ""), spk, sc["text"], ref_info, False)
            make_voice(sc["text"], spk, au)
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
    bot = telebot.TeleBot(TG_TOKEN)
    bot.remove_webhook()
    sessions = {}

    @bot.message_handler(commands=["start"])
    def start_cmd(m):
        bot.reply_to(m, "Привет! Напиши тему и сюжет (или скинь видео-образец с подписью), и я сразу начну делать 2D-анимацию!")

    @bot.message_handler(content_types=["video", "photo", "document", "text"])
    def handle_any(m):
        cid = m.chat.id
        sess = sessions.setdefault(cid, {"ref": None, "scenes": None})
        prompt_text = (m.caption or m.text or "").strip()

        file_id, ext = None, ".mp4"
        if m.content_type == "video": file_id, ext = m.video.file_id, ".mp4"
        elif m.content_type == "photo": file_id, ext = m.photo[-1].file_id, ".jpg"
        elif m.content_type == "document" and m.document.mime_type and ("video" in m.document.mime_type or "image" in m.document.mime_type):
            file_id = m.document.file_id
            ext = ".mp4" if "video" in m.document.mime_type else ".jpg"

        if file_id:
            try:
                f_info = bot.get_file(file_id)
                ref_file = f"ref_{cid}{ext}"
                with open(ref_file, "wb") as f: f.write(bot.download_file(f_info.file_path))
                sess["ref"] = ref_file
            except Exception: pass

        if not prompt_text:
            bot.reply_to(m, "✅ Образец получил! Теперь напиши, про что сделать видео (например: Сделай 2Д анимацию Тема: ... Сюжет: ...).")
            return

        low = prompt_text.lower()
        has_new_markers = any(w in low for w in ("тема:", "тема ", "сюжет:", "сюжет ", "сделай 2д", "сделай видео"))
        has_edit_markers = any(w in low for w in ("измени", "измини", "исправь", "испарвь", "поменяй", "переделай", "добавь", "убери"))
        is_edit = bool(sess["scenes"]) and (has_edit_markers or not has_new_markers)

        mode_txt = "✏️ Вношу правки в прошлое видео..." if is_edit else "🤔 Думаю над новым сценарием и сценками..."
        st_msg = bot.reply_to(m, f"{mode_txt}\n⏳ Примерное время создания: 45–60 секунд.")

        if GEN_LOCK.locked():
            bot.edit_message_text(f"{mode_txt}\n⏳ Вы в очереди, старт через ~30 секунд...", cid, st_msg.message_id)

        with GEN_LOCK:
            video_file = None
            try:
                def on_step(cur, tot, t_lbl):
                    try: bot.edit_message_text(f"🎨 Анимирую сцену {cur} из {tot} ({t_lbl})...\n⏳ Осталось примерно {(tot - cur + 1) * 6} сек.", cid, st_msg.message_id)
                    except Exception: pass
                video_file, new_scenes = render_video_pipeline(prompt_text, cid, sess["ref"], sess["scenes"], is_edit, on_step)
                sess["scenes"] = new_scenes
                bot.edit_message_text("📤 Почти готово! Отправляю видео...", cid, st_msg.message_id)
                with open(video_file, "rb") as v:
                    bot.send_video(cid, v, caption="✅ Готово!\n\nХочешь создать ещё одно видео (напиши новую тему и сюжет) или что-то изменить в этом (напиши «Измени...» или «Исправь...»)?")
                bot.delete_message(cid, st_msg.message_id)
            except Exception as e:
                bot.edit_message_text(f"❌ Ошибка: {e}", cid, st_msg.message_id)
            finally:
                if video_file and os.path.exists(video_file): os.remove(video_file)

    threading.Thread(target=lambda: bot.polling(none_stop=True, skip_pending=True), daemon=True).start()
    return True

start_telegram_bot()
st.info("Бот @VideoAI_free работает 24/7 в Telegram.")
