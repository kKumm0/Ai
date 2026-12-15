import os, re, json, time, math, asyncio, textwrap, random, threading, subprocess, urllib.parse, requests, telebot, edge_tts
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
if not hasattr(Image, "ANTIALIAS"): Image.ANTIALIAS = Image.LANCZOS
from moviepy.editor import ImageClip, AudioFileClip, CompositeVideoClip, concatenate_videoclips

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
GEN_LOCK = threading.Lock()

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7: покадровая 2D-анимация действий и 4 эталонных голоса!")

def extract_characters(text):
    for pat in [r"(?:персонажи|герои|имена)[:\s-]+([^\n\.]+)", r"дети\s+[\"«]?([А-ЯЁа-яё]+\s+и\s+[А-ЯЁа-яё]+)"]:
        m = re.search(pat, text, flags=re.I)
        if m:
            names = [n.strip(" \"'«».,!?:;") for n in re.split(r"[,и&/]+", m.group(1)) if len(n.strip(" \"'«».,!?:;")) >= 2]
            if len(names) >= 2: return names[0].capitalize(), names[1].capitalize()
            if len(names) == 1: return names[0].capitalize(), "Аня"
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
    sys_p = (
        "Ты профессиональный режиссёр 2D-мультфильмов (Shorts/TikTok). Пойми запрос пользователя на 100% (рецепт, ситуация, праздник, история, лайфхаки) "
        f"и создай полноценный, логически завершённый 2D-ролик (столько сцен, сколько нужно — обычно 6–9 сцен, или строго по всем таймингам пользователя), чтобы в нём ПОЛНОСТЬЮ поместились вся тема, сюжет, развитие событий и понятный финал, с героями '{c1}' и '{c2}'. "
        "ЗАПРЕЩЕНО произносить вслух слова 'Тема:', 'Сюжет:', 'Сделай анимацию'. Пиши живую речь героев! "
        "Чтобы в каждой сцене была НАСТОЯЩАЯ АНИМАЦИЯ ДЕЙСТВИЯ (а не статичная картинка), для КАЖДОЙ сцены опиши 3 последовательные фазы движения на английском языке ('frame1', 'frame2', 'frame3') в едином стиле 2D-мультфильма! "
        "Верни СТРОГО JSON-массив без markdown: "
        "[{"
        f"'time': 'Этап 1', 'speaker': '{c1}', 'gender': 'boy|girl', "
        "'voice_style': 'narrator|deep_boy|active_boy|girl', "
        "'text': 'Живая реплика 1-2 предложения на русском', "
        "'char_desc': 'consistent 2D character design description in english (hair, clothes, colors)', "
        "'bg_desc': 'consistent detailed 2D cartoon background description in english', "
        "'frame1': 'character pose and action phase 1 in english', "
        "'frame2': 'character pose and action phase 2 (mid-motion) in english', "
        "'frame3': 'character pose and action phase 3 (completion/reaction) in english'"
        "}]"
    )
    user_msg = f"Прошлый сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\n\nПравка: {prompt_text}" if (is_edit and prev_scenes) else prompt_text

    endpoints = ["https://" + "api.llm7.io/v1/chat/completions", "https://" + "text.pollinations.ai/openai"]
    for ep in endpoints:
        try:
            r = requests.post(ep, json={"model": "gpt-4o-mini", "temperature": 0.75, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]}, timeout=40)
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
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:|персонажи\s*:)", " ", topic_text, flags=re.I).strip()
    return [
        {"time": "Сцена 1", "speaker": c1, "voice_style": "active_boy", "text": f"{c2}, смотри, с чего всё начинается! Пора действовать!",
         "char_desc": "two expressive 2d cartoon kids, boy in blue hoodie, girl in pink sweater", "bg_desc": "vibrant detailed 2d cartoon room",
         "frame1": "standing and pointing excitedly", "frame2": "stepping forward with wide smile", "frame3": "gesturing with both hands"},
        {"time": "Сцена 2", "speaker": c2, "voice_style": "girl", "text": f"Я уже в деле! Смотри, как быстро всё получается!",
         "char_desc": "two expressive 2d cartoon kids, boy in blue hoodie, girl in pink sweater", "bg_desc": "vibrant detailed 2d cartoon room",
         "frame1": "preparing hands for action", "frame2": "actively doing the task in motion", "frame3": "jumping happily with results"}
    ], c1, c2

@st.cache_resource
def load_silero_tts():
    try:
        import torch
        model, _ = torch.hub.load(repo_or_dir="snakers4/silero-models", model="silero_tts", language="ru", speaker="v4_ru")
        model.to(torch.device("cpu"))
        return model
    except Exception:
        return None

def make_reference_voice(text, voice_style, is_girl, out):
    # Подбор строго под 4 твоих голосовых примера:
    # Голос 1 (чёткий диктор) -> eugene
    # Голос 2 (низкий бархатистый мужской) -> aidar (чуть ниже тон)
    # Голос 3 (живой активный парень) -> aidar (живой темп)
    # Голос 4 (звонкий девчачий) -> baya / kseniya
    silero = load_silero_tts()
    if silero is not None:
        try:
            if is_girl or voice_style == "girl":
                sp = "baya"
                af = "atempo=1.04"
            elif voice_style == "deep_boy":
                sp = "aidar"
                af = "asetrate=48000*0.94,aresample=48000,atempo=1.04"
            elif voice_style == "narrator":
                sp = "eugene"
                af = "atempo=1.03"
            else:
                sp = "aidar"
                af = "asetrate=48000*1.04,aresample=48000,atempo=1.02"

            wav_tmp = out + "_sil.wav"
            silero.save_wav(text=text, speaker=sp, sample_rate=48000, audio_path=wav_tmp)
            if os.path.exists(wav_tmp) and os.path.getsize(wav_tmp) > 500:
                subprocess.run(["ffmpeg", "-y", "-i", wav_tmp, "-af", af, "-c:a", "libmp3lame", "-q:a", "2", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                os.remove(wav_tmp)
                if os.path.exists(out) and os.path.getsize(out) > 200:
                    return
        except Exception:
            pass

    try:
        v_name = "ru-RU-SvetlanaNeural" if (is_girl or voice_style == "girl") else "ru-RU-DmitryNeural"
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(edge_tts.Communicate(text, v_name, rate="+6%").save(out))
        loop.close()
        if os.path.exists(out) and os.path.getsize(out) > 150:
            return
    except Exception:
        pass

    from gtts import gTTS
    gTTS(text=text, lang="ru").save(out)

def generate_action_frame(char_desc, bg_desc, pose_desc, seed, out_path):
    W, H = 720, 1280
    prompt = (
        f"2D flat vector cartoon animation still, bold clean black ink outlines, cel-shaded vibrant colors, "
        f"modern YouTube 2D storytime animation style, {char_desc}, {pose_desc}, background: {bg_desc}, "
        f"expressive face, rich detailed 2D art, NO 3D, NO photorealism, vertical 9:16, no text"
    )
    enc = urllib.parse.quote(prompt)
    urls = [
        "https://" + f"image.pollinations.ai/prompt/{enc}?width=768&height=1344&nologo=true&model=flux&seed={seed}",
        "https://" + f"image.pollinations.ai/prompt/{enc}?width=768&height=1344&nologo=true&model=turbo&seed={seed}"
    ]
    for url in urls:
        for _ in range(2):
            try:
                r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=45)
                if r.status_code == 200 and len(r.content) > 8000:
                    with open(out_path, "wb") as f: f.write(r.content)
                    Image.open(out_path).convert("RGB").resize((W, H), Image.LANCZOS).save(out_path, quality=95)
                    return True
            except Exception:
                time.sleep(1)
    return False

def create_hud_overlay(out_path, time_label, speaker, subtitle, is_girl):
    W, H = 720, 1280
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    try:
        f_time = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        f_spk = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 35)
    except:
        f_time = f_spk = f_sub = ImageFont.load_default()

    if time_label:
        d.rounded_rectangle([W//2 - 205, 48, W//2 + 205, 102], radius=24, fill=(245, 190, 35, 245), outline=(0, 0, 0, 255), width=4)
        d.text((W//2, 75), time_label, fill=(0, 0, 0, 255), font=f_time, anchor="mm")

    lines = textwrap.wrap(subtitle, width=24)
    total_h = len(lines) * 45
    y_start = H - total_h - 95

    if speaker:
        spk_col = (235, 80, 140, 245) if is_girl else (40, 125, 245, 245)
        d.rounded_rectangle([W//2 - 110, y_start - 54, W//2 + 110, y_start - 14], radius=16, fill=spk_col, outline=(0, 0, 0, 255), width=3)
        d.text((W//2, y_start - 34), speaker, fill=(255, 255, 255, 255), font=f_spk, anchor="mm")

    y = y_start + 15
    for l in lines:
        d.text((W//2, y), l, fill=(255, 255, 255, 255), font=f_sub, anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0, 255))
        y += 45
    ov.save(out_path)

def render_video_pipeline(topic_text, uid, prev_scenes=None, is_edit=False, progress_cb=None):
    files, clips = [], []
    out = f"video_{uid}.mp4"
    W, H = 720, 1280
    base_seed = random.randint(1000, 900000)
    try:
        scenes, c1, c2 = build_script(topic_text, prev_scenes, is_edit)
        tot = len(scenes)
        for i, sc in enumerate(scenes, 1):
            if progress_cb: progress_cb(i, tot, sc.get("time", ""))
            hud_p, au = f"hud_{uid}_{i}.png", f"a_{uid}_{i}.mp3"
            files += [hud_p, au]
            spk = sc.get("speaker", c1)
            v_style = sc.get("voice_style", "active_boy")
            is_girl = is_female_name(spk, sc.get("gender", "")) or (v_style == "girl")

            create_hud_overlay(hud_p, sc.get("time", ""), spk, sc["text"], is_girl)
            make_reference_voice(sc["text"], v_style, is_girl, au)
            ac = AudioFileClip(au)
            dur = ac.duration + 0.25

            # Генерируем 3 последовательных кадра действия внутри одной сцены с единым seed
            poses = [sc.get("frame1", "starting action"), sc.get("frame2", "mid action"), sc.get("frame3", "finishing action")]
            frame_paths = []
            for f_idx, pose in enumerate(poses):
                fp = f"act_{uid}_{i}_{f_idx}.png"
                files.append(fp)
                ok = generate_action_frame(sc.get("char_desc", "2d cartoon characters"), sc.get("bg_desc", "detailed 2d room"), pose, base_seed + i, fp)
                if not ok:
                    if frame_paths:
                        Image.open(frame_paths[-1]).save(fp)
                    else:
                        Image.new("RGB", (W, H), (45, 75, 130)).save(fp)
                frame_paths.append(fp)

            # Склеиваем 3 фазы движения с плавным морф-переходом (crossfade) между ними
            part_dur = dur / 3.0
            cf = min(0.22, part_dur * 0.3)
            c_f1 = ImageClip(frame_paths[0]).set_duration(part_dur + cf)
            c_f2 = ImageClip(frame_paths[1]).set_duration(part_dur + cf).crossfadein(cf)
            c_f3 = ImageClip(frame_paths[2]).set_duration(part_dur + cf).crossfadein(cf)
            anim_bg = concatenate_videoclips([c_f1, c_f2, c_f3], padding=-cf, method="compose").set_duration(dur)

            hud_clip = ImageClip(hud_p).set_duration(dur)
            scene_clip = CompositeVideoClip([anim_bg, hud_clip], size=(W, H)).set_duration(dur).set_audio(ac)
            clips.append(scene_clip)
            import gc; gc.collect()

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
                    bot.reply_to(m, "Привет! Напиши любую тему, рецепт, ситуацию или сюжет — я нарисую покадровую 2D-анимацию действий и озвучу живыми голосами!")

                @bot.message_handler(content_types=["text", "video", "photo", "document"])
                def handle_any(m):
                    cid = m.chat.id
                    sess = sessions.setdefault(cid, {"scenes": None})
                    prompt_text = (m.caption or m.text or "").strip()
                    if not prompt_text:
                        bot.reply_to(m, "Напиши текстом тему, рецепт, ситуацию или сюжет!")
                        return
                    low = prompt_text.lower()
                    has_new = any(w in low for w in ("тема:", "тема ", "сюжет:", "сюжет ", "рецепт", "ситуац", "персонажи", "герои", "сделай 2д", "сделай видео", "сделай анимац"))
                    has_edit = any(w in low for w in ("измени", "измини", "исправь", "испарвь", "поменяй", "переделай", "добавь", "убери"))
                    is_edit = bool(sess["scenes"]) and (has_edit or not has_new)

                    mode_txt = "✏️ Переделываю анимацию по твоим правкам..." if is_edit else "🤔 Пишу сценарий и раскадровку движений..."
                    st_msg = bot.reply_to(m, f"{mode_txt}\n⏳ Примерное время создания: ~2.5–3.5 мин (рисую по 3 фазы движения на каждую сцену в высоком качестве)")

                    if GEN_LOCK.locked():
                        bot.edit_message_text(f"{mode_txt}\n⏳ Вы в очереди, старт через ~40 сек...", cid, st_msg.message_id)

                    with GEN_LOCK:
                        video_file = None
                        t_start = time.time()
                        try:
                            def on_step(cur, tot, t_lbl):
                                elapsed = time.time() - t_start
                                avg_s = (elapsed / (cur - 1)) if cur > 1 else 28.0
                                rem = int((tot - cur + 1) * avg_s + 15)
                                try: bot.edit_message_text(f"🎨 Анимирую сцену {cur} из {tot} ({t_lbl} — 3 фазы движения)...\n⏳ Осталось примерно {rem // 60} мин {rem % 60} сек.", cid, st_msg.message_id)
                                except Exception: pass
                            video_file, new_scenes = render_video_pipeline(prompt_text, cid, sess["scenes"], is_edit, on_step)
                            sess["scenes"] = new_scenes
                            bot.edit_message_text("📤 Сборка 24 FPS завершена! Отправляю видео...", cid, st_msg.message_id)
                            for attempt in range(3):
                                try:
                                    with open(video_file, "rb") as v:
                                        bot.send_video(cid, v, timeout=120, caption="✅ Готово! (Сделано в облаке — можно было смело закрывать Telegram)\n\nСоздать ещё одно видео (напиши новую тему, рецепт или ситуацию) или что-то изменить в этом (напиши «Измени...» или «Исправь...»)?")
                                    break
                                except Exception:
                                    time.sleep(4)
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
import html

SPEED_FILE = "speed_stats.json"

def get_avg_step_time():
    if os.path.exists(SPEED_FILE):
        try: return float(json.load(open(SPEED_FILE)).get("sec_per_step", 12.0))
        except Exception: pass
    return 12.0

def save_avg_step_time(val):
    try: json.dump({"sec_per_step": round(val, 2)}, open(SPEED_FILE, "w"))
    except Exception: pass

def is_meaningful_request(text):
    clean = re.sub(r"[^а-яёa-z0-9\s]", " ", text.lower()).strip()
    words = [w for w in clean.split() if len(w) >= 2]
    if len(words) < 2:
        return False
    vowels = set("аеёиоуыэюяaeiouy")
    valid_words = 0
    for w in words:
        if any(ch in vowels for ch in w) and not re.search(r"(.)\1{3,}", w):
            if not re.search(r"[бвгджзйклмнпрстфхцчшщ]{5,}", w):
                valid_words += 1
    return valid_words >= 2

def wait_if_paused(ctrl_dict):
    while ctrl_dict.get("paused", False) and not ctrl_dict.get("abort", False):
        time.sleep(0.5)
    if ctrl_dict.get("abort", False):
        raise RuntimeError("ABORTED_BY_NEW_TASK")

def render_video_pipeline(topic_text, uid, prev_scenes=None, is_edit=False, progress_cb=None, ctrl_dict=None):
    if ctrl_dict is None: ctrl_dict = {"paused": False, "abort": False}
    files, clips = [], []
    out = f"video_{uid}.mp4"
    W, H = 720, 1280
    base_seed = random.randint(1000, 900000)
    try:
        wait_if_paused(ctrl_dict)
        if progress_cb: progress_cb(0, 1, 0, 1, "Сценарий", "Анализирую тему, сюжет и распределяю роли героев...")
        scenes, c1, c2 = build_script(topic_text, prev_scenes, is_edit)
        tot = len(scenes)
        total_micro = tot * 4 + 1
        done_micro = 0

        for i, sc in enumerate(scenes, 1):
            wait_if_paused(ctrl_dict)
            t_lbl = sc.get("time", f"Сцена {i}")
            hud_p, au = f"hud_{uid}_{i}.png", f"a_{uid}_{i}.mp3"
            files += [hud_p, au]
            spk = sc.get("speaker", c1)
            v_style = sc.get("voice_style", "active_boy")
            is_girl = is_female_name(spk, sc.get("gender", "")) or (v_style == "girl")

            create_hud_overlay(hud_p, t_lbl, spk, sc["text"], is_girl)
            if progress_cb: progress_cb(i, tot, done_micro, total_micro, t_lbl, f"Озвучиваю персонажа {spk}: «{sc['text'][:40]}...»")
            make_reference_voice(sc["text"], v_style, is_girl, au)
            done_micro += 1
            ac = AudioFileClip(au)
            dur = ac.duration + 0.25

            poses = [sc.get("frame1", "starting action"), sc.get("frame2", "mid action"), sc.get("frame3", "finishing action")]
            act_names = [
                "Отрисовываю фон, декорации и стартовую позу героев",
                "Дорисовываю основное движение, жесты и эмоции в кадре",
                "Прорисовываю финальную фазу движения и детали окружения"
            ]
            frame_paths = []
            tags_ctx = f"{topic_text} {sc.get('char_desc', '')} {sc.get('bg_desc', '')}"

            for f_idx, pose in enumerate(poses):
                wait_if_paused(ctrl_dict)
                fp = f"act_{uid}_{i}_{f_idx}.png"
                files.append(fp)
                if progress_cb:
                    progress_cb(i, tot, done_micro, total_micro, t_lbl, f"{act_names[f_idx]} ({f_idx+1}/3 фазы)...")
                ok, from_sketch = find_or_save_sketch(tags_ctx, pose, base_seed + i, fp)
                done_micro += 1
                if from_sketch and progress_cb:
                    progress_cb(i, tot, done_micro, total_micro, t_lbl, f"Взял подходящую заготовку из зарисовок и адаптирую ({f_idx+1}/3 фазы)...")
                if not ok:
                    if frame_paths: Image.open(frame_paths[-1]).save(fp)
                    else: Image.new("RGB", (W, H), (45, 75, 130)).save(fp)
                frame_paths.append(fp)

            wait_if_paused(ctrl_dict)
            if progress_cb: progress_cb(i, tot, done_micro, total_micro, t_lbl, f"Анимирую переходы между 3 фазами и свожу звук сцены {i}...")
            part_dur = dur / 3.0
            cf = min(0.22, part_dur * 0.3)
            c_f1 = ImageClip(frame_paths[0]).set_duration(part_dur + cf)
            c_f2 = ImageClip(frame_paths[1]).set_duration(part_dur + cf).crossfadein(cf)
            c_f3 = ImageClip(frame_paths[2]).set_duration(part_dur + cf).crossfadein(cf)
            anim_bg = concatenate_videoclips([c_f1, c_f2, c_f3], padding=-cf, method="compose").set_duration(dur)

            hud_clip = ImageClip(hud_p).set_duration(dur)
            scene_clip = CompositeVideoClip([anim_bg, hud_clip], size=(W, H)).set_duration(dur).set_audio(ac)
            clips.append(scene_clip)
            import gc; gc.collect()

        wait_if_paused(ctrl_dict)
        if progress_cb: progress_cb(tot, tot, done_micro, total_micro, "Финал", "Выполняю финальный рендер всего мультфильма в 24 FPS...")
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
    def _run_poll():
        while True:
            try:
                bot = telebot.TeleBot(TG_TOKEN)
                sessions = {}

                @bot.message_handler(commands=["start"])
                def start_cmd(m):
                    bot.reply_to(m, "Привет! Напиши тему, рецепт, ситуацию или сюжет — сделаю 2D-мультфильм! Во время работы можешь написать «Стоп» или «Продолжи».")

                @bot.message_handler(content_types=["text", "video", "photo", "document"])
                def handle_any(m):
                    cid = m.chat.id
                    sess = sessions.setdefault(cid, {"scenes": None, "ctrl": {"paused": False, "abort": False}, "working": False, "msg_id": None})
                    prompt_text = (m.caption or m.text or "").strip()
                    if not prompt_text:
                        bot.reply_to(m, "Мне мало материала для того чтобы собрать мульт! Пожалуйста, пришлите мне больше информации: «Сюжет, тема».")
                        return

                    low = prompt_text.lower()
                    if any(w in low for w in ("стоп", "остановись", "останови", "пауза", "подожди")) and len(low.split()) <= 4:
                        if sess["working"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = True
                            try: bot.edit_message_text("⏸ <b>Создание было приостановлено.</b>\n<i>Напиши «Продолжи», чтобы возобновить с этого же места.</i>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return

                    if any(w in low for w in ("продолжи", "продолжай", "возобнови", "дальше")) and len(low.split()) <= 4:
                        if sess["working"] and sess["ctrl"]["paused"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = False
                            try: bot.edit_message_text("▶️ <b>Продолжаю создание проекта с того же момента...</b>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return

                    has_new = any(w in low for w in ("тема:", "тема ", "сюжет:", "сюжет ", "рецепт", "ситуац", "персонажи", "герои", "сделай 2д", "сделай видео", "сделай анимац"))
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

                    base_step = get_avg_step_time()
                    init_sec = int(25 * base_step)
                    mode_txt = "✏️ Переделываю ролик по твоим правкам..." if is_edit else "🤔 Пишу сценарий и проверяю свои зарисовки..."
                    st_msg = bot.reply_to(m, f"{mode_txt}\n⏳ Ориентировочное время: ~{init_sec // 60} мин {init_sec % 60} сек (уточню после 1-го кадра).\n\n<i>Анализирую запрос и подбираю персонажей...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id

                    def worker():
                        with GEN_LOCK:
                            video_file = None
                            t_start = time.time()
                            last_upd = [0.0]
                            try:
                                def on_step(cur, tot, done_m, total_m, t_lbl, detail_txt=""):
                                    if sess["ctrl"]["paused"]: return
                                    now = time.time()
                                    if cur > 0 and (now - last_upd[0]) < 2.2:
                                        return
                                    last_upd[0] = now
                                    elapsed = now - t_start
                                    cur_step_rate = (elapsed / done_m) if done_m >= 1 else get_avg_step_time()
                                    rem_steps = max(1, total_m - done_m)
                                    rem = int(rem_steps * cur_step_rate)
                                    safe_lbl = html.escape(str(t_lbl))
                                    safe_det = html.escape(str(detail_txt))
                                    head = "📝 Пишу сценарий..." if cur == 0 else f"🎨 Анимирую сцену {cur} из {tot} ({safe_lbl} — 3 фазы)..."
                                    msg_body = f"{head}\n⏳ Осталось примерно {rem // 60} мин {rem % 60} сек (уточняется по скорости кадров).\n\n<i>{safe_det}</i>"
                                    try: bot.edit_message_text(msg_body, cid, st_msg.message_id, parse_mode="HTML")
                                    except Exception: pass

                                video_file, new_scenes, tot_m = render_video_pipeline(prompt_text, cid, sess["scenes"], is_edit, on_step, sess["ctrl"])
                                total_elapsed = time.time() - t_start
                                if tot_m > 0 and total_elapsed > 10:
                                    save_avg_step_time(total_elapsed / tot_m)
                                sess["scenes"] = new_scenes
                                try: bot.edit_message_text("📤 Сборка 24 FPS завершена! Отправляю видео...", cid, st_msg.message_id)
                                except Exception: pass
                                for _ in range(3):
                                    try:
                                        with open(video_file, "rb") as v:
                                            bot.send_video(cid, v, timeout=120, caption="✅ Готово! Удачные элементы сохранены в мои зарисовки.\n\nСоздать ещё одно видео (напиши новую тему) или что-то изменить в этом (напиши «Измени...»)?")
                                        break
                                    except Exception:
                                        time.sleep(4)
                                try: bot.delete_message(cid, st_msg.message_id)
                                except Exception: pass
                            except RuntimeError as re_err:
                                if "ABORTED" not in str(re_err):
                                    try: bot.edit_message_text(f"❌ Ошибка: {re_err}", cid, st_msg.message_id)
                                    except Exception: pass
                            except Exception as e:
                                try: bot.edit_message_text(f"❌ Ошибка: {e}", cid, st_msg.message_id)
                                except Exception: pass
                            finally:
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
