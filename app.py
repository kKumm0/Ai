import os, re, json, time, asyncio, textwrap, random, threading, subprocess, urllib.parse, requests, telebot, edge_tts
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
if not hasattr(Image, "ANTIALIAS"): Image.ANTIALIAS = Image.LANCZOS
if not hasattr(Image, "ANTIALIAS"): Image.ANTIALIAS = Image.LANCZOS
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
GEN_LOCK = threading.Lock()

st.set_page_config(page_title="2D Видео ИИ", page_icon="🎬")
st.title("🎬 Генератор красивых 2D-анимаций")
st.success("✅ Бот @VideoAI_free активен 24/7!")

def extract_characters(text):
    for pat in [r"(?:персонажи|герои|имена)[:\s-]+([^\n\.]+)", r"дети\s+[\"«]?([А-ЯЁа-яё]+\s+и\s+[А-ЯЁа-яё]+)"]:
        m = re.search(pat, text, flags=re.I)
        if m:
            names = [n.strip(" \"'«».,!?:;") for n in re.split(r"[,и&/]+", m.group(1)) if len(n.strip(" \"'«».,!?:;")) >= 2]
            if len(names) >= 2: return names[0].capitalize(), names[1].capitalize()
            if len(names) == 1: return names[0].capitalize(), "Лиза"
    return "Егор", "Лиза"

def ask_free_ai(prompt_text, c1, c2, prev_scenes=None, is_edit=False):
    if is_edit and prev_scenes:
        sys_p = (
            f"Ты редактор сценариев 2D-анимаций. Персонажи: '{c1}' и '{c2}'. "
            "Внеси правки пользователя в прошлый JSON-сценарий. Верни СТРОГО JSON-массив без markdown. "
            "Поля каждого объекта: 'time' (подпись этапа), 'speaker' ('" + c1 + "' или '" + c2 + "'), "
            "'text' (живая реплика 1-2 предложения на русском), "
            "'art_prompt' (детальное описание красивой 2D-иллюстрации этой сцены на английском языке, стиль modern 2d cartoon animation, Disney/Pixar 2d concept art style, vibrant lighting, expressive characters)."
        )
        user_msg = f"Прошлый сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\n\nПравка: {prompt_text}"
    else:
        sys_p = (
            "Ты топовый сценарист 2D-анимаций. Пойми ЛЮБОЙ запрос пользователя на 100% (даже с опечатками) и раскрой именно его тему, сюжет и праздники! "
            f"Персонажи ролика: '{c1}' и '{c2}'. Придумай 5 ярких, последовательных сцен развития сюжета. "
            "Верни СТРОГО JSON-массив без markdown. Поля каждого объекта: "
            "'time' (короткий заголовок сцены на русском, например 'Сцена 1' или время), "
            f"'speaker' ('{c1}' или '{c2}'), "
            "'text' (живая, эмоциональная реплика 1-2 предложения на русском строго по сюжету), "
            "'art_prompt' (детальное описание красивой 2D-сцены на английском языке: modern 2d cartoon animation, rich colors, cinematic lighting, expressive characters, detailed background)."
        )
        user_msg = prompt_text

    try:
        r = requests.post("https://" + "api.llm7.io/v1/chat/completions",
                          json={"model": "gpt-4o-mini", "temperature": 0.75, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]},
                          timeout=35)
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

    clean = re.sub(r"^(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+видео|тема|сюжет)[:\s-]*", "", topic_text, flags=re.I).strip()
    parts = [x.strip() for x in re.split(r"[\n\.!?]+", clean) if len(x.strip()) > 3]
    base = parts[0] if parts else clean
    t_low = topic_text.lower()
    en_theme = "cozy Christmas evening, decorated glowing Christmas tree, snow outside, gifts, two happy kids" if ("нов" in t_low and "год" in t_low) else "colorful adventure, two expressive cartoon characters in a detailed vibrant world"

    return [
        {"time": "Сцена 1", "speaker": c1, "text": f"Смотри, {c2}! Сегодня нас ждёт невероятная история: {base}.", "art_prompt": f"modern 2d cartoon animation style, {en_theme}, beginning of story, warm lighting"},
        {"time": "Сцена 2", "speaker": c2, "text": f"Давай скорее начинать! Всё происходит прямо на наших глазах!", "art_prompt": f"modern 2d cartoon animation style, {en_theme}, characters running and smiling, dynamic action"},
        {"time": "Сцена 3", "speaker": c1, "text": f"Ого, посмотри, как здорово получается! Продолжаем в том же духе!", "art_prompt": f"modern 2d cartoon animation style, {en_theme}, exciting moment, magical atmosphere"},
        {"time": "Финал", "speaker": c2, "text": f"Отлично справились, {c1}! Вот такая замечательная получилась история!", "art_prompt": f"modern 2d cartoon animation style, {en_theme}, happy celebration finale, fireworks and sparkles"}
    ], c1, c2

def draw_beautiful_scene(out_path, art_prompt, time_label, speaker, subtitle, is_c1):
    W, H = 720, 1280
    full_prompt = f"{art_prompt}, masterpiece 2d cartoon illustration, clean lineart, vibrant colors, vertical 9:16"
    img = None
    try:
        url = "https://" + f"image.pollinations.ai/prompt/{urllib.parse.quote(full_prompt)}?width=720&height=1280&nologo=true&model=flux&seed={random.randint(1,99999)}"
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=45)
        if r.status_code == 200 and len(r.content) > 5000:
            with open(out_path, "wb") as f: f.write(r.content)
            img = Image.open(out_path).convert("RGB").resize((W, H))
    except Exception:
        pass

    if img is None:
        img = Image.new("RGB", (W, H), (25, 35, 70))
        d_bg = ImageDraw.Draw(img)
        for y in range(H):
            c = (int(25 + 40 * y / H), int(35 + 60 * y / H), int(70 + 80 * y / H))
            d_bg.line([(0, y), (W, y)], fill=c)

    d = ImageDraw.Draw(img, "RGBA")
    try:
        f_time = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
        f_spk = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32)
    except:
        f_time = f_spk = f_sub = ImageFont.load_default()

    if time_label:
        d.rounded_rectangle([W//2 - 190, 45, W//2 + 190, 102], radius=24, fill=(245, 190, 40, 240), outline=(0, 0, 0, 255), width=3)
        d.text((W//2, 73), time_label, fill=(0, 0, 0, 255), font=f_time, anchor="mm")

    lines = textwrap.wrap(subtitle, width=28)
    box_h = 85 + len(lines) * 42
    y_top = H - box_h - 50
    d.rounded_rectangle([35, y_top, W - 35, H - 40], radius=28, fill=(15, 20, 35, 210), outline=(255, 255, 255, 90), width=2)

    if speaker:
        spk_col = (50, 130, 245, 255) if is_c1 else (235, 90, 145, 255)
        d.rounded_rectangle([60, y_top - 22, 260, y_top + 22], radius=16, fill=spk_col)
        d.text((160, y_top), speaker, fill=(255, 255, 255, 255), font=f_spk, anchor="mm")

    y = y_top + 48
    for l in lines:
        d.text((W//2, y), l, fill=(255, 255, 255, 255), font=f_sub, anchor="mm")
        y += 42
    img.convert("RGB").save(out_path)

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
            im, au = f"s_{uid}_{i}.png", f"a_{uid}_{i}.mp3"
            files += [im, au]
            spk = sc.get("speaker", c1)
            is_c1 = (spk.lower() == c1.lower())
            draw_beautiful_scene(im, sc.get("art_prompt", "2d cartoon scene"), sc.get("time", ""), spk, sc["text"], is_c1)
            make_voice(sc["text"], is_c1, au)
            ac = AudioFileClip(au)
            dur = ac.duration + 0.3
            clip = ImageClip(im).resize(lambda t: 1 + 0.04 * t).set_position(("center", "center")).set_duration(dur).set_audio(ac)
            clips.append(clip)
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
                    bot.reply_to(m, "Привет! Напиши любую тему, сюжет и персонажей — я нарисую красивые 2D-сцены и сделаю видео с озвучкой!")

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

                    mode_txt = "✏️ Вношу правки в прошлое видео..." if is_edit else "🤔 Думаю над твоим сюжетом и персонажами..."
                    st_msg = bot.reply_to(m, f"{mode_txt}\n⏳ Примерное время ожидания: ~45 сек.")

                    if GEN_LOCK.locked():
                        bot.edit_message_text(f"{mode_txt}\n⏳ Вы в очереди, старт через ~30 сек...", cid, st_msg.message_id)

                    with GEN_LOCK:
                        video_file = None
                        t_start = time.time()
                        try:
                            def on_step(cur, tot, t_lbl):
                                elapsed = time.time() - t_start
                                avg_s = max(7.0, elapsed / max(1, cur - 1)) if cur > 1 else 9.0
                                rem = int((tot - cur + 1) * avg_s)
                                try: bot.edit_message_text(f"🎨 Рисую сцену {cur} из {tot} ({t_lbl})...\n⏳ Осталось примерно {rem} сек.", cid, st_msg.message_id)
                                except Exception: pass
                            video_file, new_scenes = render_video_pipeline(prompt_text, cid, sess["scenes"], is_edit, on_step)
                            sess["scenes"] = new_scenes
                            bot.edit_message_text("📤 Почти готово! Отправляю видео...", cid, st_msg.message_id)
                            with open(video_file, "rb") as v:
                                bot.send_video(cid, v, caption="✅ Готово!\n\nХочешь создать ещё одно видео (напиши новую тему или сюжет) или что-то изменить в этом (напиши «Измени...» или «Исправь...»)?")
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
