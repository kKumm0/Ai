import os, re, json, asyncio, textwrap, random, threading, subprocess, requests, telebot, edge_tts
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import ImageClip, AudioFileClip, VideoFileClip, concatenate_videoclips

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
GEN_LOCK = threading.Lock()

st.set_page_config(page_title="2D Видео ИИ", page_icon="🎬")
st.title("🎬 Генератор 2D-анимаций по твоему сюжету")
st.success("✅ Бот @VideoAI_free работает 24/7: понимает любые темы, праздники, сюжеты и имена персонажей!")

def extract_characters(text):
    m = re.search(r"(?:персонажи|герои|имена|действующие лица)[:\s-]+([^\n\.]+)", text, flags=re.I)
    if m:
        raw = m.group(1)
        names = [n.strip(" ,.!?:;") for n in re.split(r"[,и&/]+", raw) if len(n.strip()) >= 2]
        if len(names) >= 2:
            return names[0].capitalize(), names[1].capitalize()
        elif len(names) == 1:
            return names[0].capitalize(), "Лиза"
    return "Егор", "Лиза"

def detect_scene_theme(text):
    t = text.lower()
    if any(w in t for w in ("нов", "год", "ёлк", "елк", "дед мороз", "снег", "подарк")): return "new_year"
    if any(w in t for w in ("рожден", "торт", "праздник", "вечеринк", "шарик")): return "birthday"
    if any(w in t for w in ("школ", "урок", "класс", "учител")): return "school"
    if any(w in t for w in ("космос", "планет", "ракет", "луна", "звезд")): return "space"
    if any(w in t for w in ("лес", "поход", "костер", "костёр", "палатк", "природ")): return "camp"
    if any(w in t for w in ("вод", "жажд", "пустын", "засух")): return "water"
    if any(w in t for w in ("метеорит", "пожар", "взрыв", "катастроф", "апокалипсис")): return "meteor"
    return "street"

def ask_free_ai(prompt_text, c1, c2, prev_scenes=None, is_edit=False):
    if is_edit and prev_scenes:
        sys_p = (
            f"Ты редактор сценариев 2D-анимаций. Персонажи ролика: '{c1}' и '{c2}'. "
            "Внеси изменения пользователя в прошлый JSON-сценарий. Верни СТРОГО JSON-массив без markdown. "
            "Поля: 'time' (подпись времени/этапа), 'bg' ('new_year', 'birthday', 'school', 'space', 'camp', 'water', 'meteor', 'room', 'street'), "
            f"'action' ('run', 'jump', 'happy', 'panic', 'talk'), 'speaker' ('{c1}' или '{c2}'), 'text' (живая реплика 1-2 предложения)."
        )
        user_msg = f"Прошлый сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\n\nПравка: {prompt_text}"
    else:
        sys_p = (
            "Ты сценарист 2D-анимаций. Пользователь сам задаёт тему, сюжет, праздники (Новый год, День рождения и др.) и имена персонажей. "
            f"Используй строго имена персонажей: '{c1}' и '{c2}'. "
            "Если в тексте есть тайминги (10 минут, 30, 1 час и т.д.) — сделай сцены строго по ним. Если нет — придумай 5-6 сцен развития сюжета "
            "с описанием происходящего и живыми диалогами. "
            "Верни СТРОГО JSON-массив без markdown. Поля: 'time' (например 'Сцена 1' или 'Через 10 минут'), "
            "'bg' ('new_year', 'birthday', 'school', 'space', 'camp', 'water', 'meteor', 'room', 'street'), "
            "'action' ('run' если бегают, 'jump' если прыгают/веселятся, 'happy' если праздник, 'panic' если тревога, 'talk' если говорят), "
            f"'speaker' ('{c1}' или '{c2}'), 'text' (реплика 1-2 предложения на русском)."
        )
        user_msg = prompt_text

    try:
        r = requests.post(
            "https://" + "api.llm7.io/v1/chat/completions",
            json={"model": "gpt-4o-mini", "temperature": 0.75, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]},
            timeout=35
        )
        if r.status_code == 200:
            raw = r.json()["choices"][0]["message"]["content"].strip()
            data = json.loads(raw[raw.find("["):raw.rfind("]")+1])
            if isinstance(data, list) and len(data) > 0:
                return data
    except Exception:
        pass
    return None

def build_script(topic_text, prev_scenes=None, is_edit=False):
    c1, c2 = extract_characters(topic_text)
    ai_res = ask_free_ai(topic_text, c1, c2, prev_scenes, is_edit)
    if ai_res:
        return ai_res, c1, c2
    if is_edit and prev_scenes:
        for sc in prev_scenes:
            sc["text"] = f"{sc['text']} ({topic_text})"
        return prev_scenes, c1, c2

    bg = detect_scene_theme(topic_text)
    t_low = topic_text.lower()
    act = "run" if "бег" in t_low else ("happy" if bg in ("new_year", "birthday") else "talk")
    raw_nums = re.findall(r"(?:через\s+)?(\d+)(?:\s*(минут\w*|мин|час\w*|дн\w*|день))?", topic_text, flags=re.I)
    timings, last_unit = [], "минут"
    for num, unit in raw_nums:
        if num == "2" and not unit: continue
        if unit:
            u = unit.lower()
            last_unit = "минут" if u.startswith("мин") else ("часов" if u.startswith("час") else "дней")
        elif not timings: continue
        lbl = f"Через {int(num)} {last_unit}"
        if lbl not in timings: timings.append(lbl)
    if len(timings) < 2:
        timings = ["Начало", "Развитие событий", "Кульминация", "Неожиданный поворот", "Финал"]

    clean_theme = re.sub(r"^(?:сделай\s+2[дd]\s+анимаци[юя]|тема)[:\s-]*", "", topic_text.splitlines()[0], flags=re.I).strip()
    scenes = []
    for i, t_lbl in enumerate(timings):
        spk = c1 if i % 2 == 0 else c2
        scenes.append({"time": t_lbl, "bg": bg, "action": act, "speaker": spk,
                       "text": f"{t_lbl}. {clean_theme} — {c1} и {c2} активно участвуют в событиях!"})
    return scenes, c1, c2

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

def get_ref_size(ref_path):
    if ref_path and os.path.exists(ref_path):
        try:
            if ref_path.lower().endswith((".mp4", ".mov")):
                vc = VideoFileClip(ref_path)
                w, h = vc.size
                vc.close()
            else:
                w, h = Image.open(ref_path).size
            if w > h: return (1280, 720)
        except Exception: pass
    return (720, 1280)

def render_video_pipeline(topic_text, uid, ref_path=None, prev_scenes=None, is_edit=False, progress_cb=None):
    files, clips = [], []
    out = f"video_{uid}.mp4"
    try:
        sz = get_ref_size(ref_path)
        scenes, c1, c2 = build_script(topic_text, prev_scenes, is_edit)
        for i, sc in enumerate(scenes, 1):
            if progress_cb: progress_cb(i, len(scenes), sc.get("time", ""))
            im1, im2, au = f"s_{uid}_{i}_1.png", f"s_{uid}_{i}_2.png", f"a_{uid}_{i}.mp3"
            files += [im1, im2, au]
            spk = sc.get("speaker", c1)
            is_c1 = (spk.lower() == c1.lower())
            draw_frame(im1, sc.get("bg", "street"), sc.get("action", "talk"), sc.get("time", ""), spk, sc["text"], c1, c2, sz, 0)
            draw_frame(im2, sc.get("bg", "street"), sc.get("action", "talk"), sc.get("time", ""), spk, sc["text"], c1, c2, sz, 1)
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
    bot = telebot.TeleBot(TG_TOKEN)
    bot.remove_webhook()
    sessions = {}

    @bot.message_handler(commands=["start"])
    def start_cmd(m):
        bot.reply_to(
            m,
            "Привет! Придумай любую тему, сюжет, праздник и имена персонажей — я сразу сделаю 2D-анимацию!\n\n"
            "Пример:\nСделай 2д анимацию\nТема: Новый год\nПерсонажи: Максим и Аня\nСюжет: Дети бегают вокруг ёлки и ищут подарки"
        )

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
            bot.reply_to(m, "✅ Образец сохранён! Теперь напиши свою тему, сюжет и имена персонажей.")
            return

        low = prompt_text.lower()
        has_new = any(w in low for w in ("тема:", "тема ", "сюжет:", "сюжет ", "персонажи", "герои", "сделай 2д", "сделай видео"))
        has_edit = any(w in low for w in ("измени", "измини", "исправь", "испарвь", "поменяй", "переделай", "добавь", "убери"))
        is_edit = bool(sess["scenes"]) and (has_edit or not has_new)

        mode_txt = "✏️ Вношу правки в прошлое видео..." if is_edit else "🤔 Думаю над твоим сюжетом и персонажами..."
        st_msg = bot.reply_to(m, f"{mode_txt}\n⏳ Примерное время ожидания: 45–60 секунд.")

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
                    bot.send_video(cid, v, caption="✅ Готово!\n\nСоздать ещё одно видео (напиши новую тему, сюжет и героев) или что-то изменить в этом (напиши «Измени...» или «Исправь...»)?")
                bot.delete_message(cid, st_msg.message_id)
            except Exception as e:
                bot.edit_message_text(f"❌ Ошибка: {e}", cid, st_msg.message_id)
            finally:
                if video_file and os.path.exists(video_file): os.remove(video_file)

    threading.Thread(target=lambda: bot.polling(none_stop=True, skip_pending=True), daemon=True).start()
    return True

start_telegram_bot()
st.info("Бот @VideoAI_free работает 24/7 в Telegram.")
