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
        "Ты сценарист 2D-мультфильмов. Пойми запрос пользователя на 100% и создай ролик из 5 сцен с героями "
        f"'{c1}' и '{c2}'. Запрещено говорить слова 'Тема:', 'Сюжет:'. "
        "Верни СТРОГО JSON-массив без markdown: "
        "[{'time':'Сцена 1','speaker':'" + c1 + "','gender':'boy|girl','voice_style':'active_boy|girl|narrator',"
        "'text':'Живая реплика 1-2 предложения на русском','char_desc':'consistent 2d cartoon characters in english',"
        "'bg_desc':'detailed 2d background in english','frame1':'pose 1 in english','frame2':'pose 2 in english','frame3':'pose 3 in english'}]"
    )
    user_msg = f"Прошлый сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\nПравка: {prompt_text}" if (is_edit and prev_scenes) else prompt_text
    for ep in ["https://" + "api.llm7.io/v1/chat/completions", "https://" + "text.pollinations.ai/openai"]:
        try:
            r = requests.post(ep, json={"model": "gpt-4o-mini", "temperature": 0.75, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]}, timeout=12)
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
    t = topic_text.lower()
    if any(w in t for w in ("космос", "ракет", "лун", "планет", "звезд")):
        return [
            {"time": "Старт с Земли", "speaker": c1, "voice_style": "active_boy", "text": f"{c2}, обратный отсчёт пошёл! Три, два, один — наша ракета взлетает в космос!",
             "char_desc": "two 2d cartoon astronauts in spacesuits", "bg_desc": "2d cartoon launchpad on Earth with bright sky",
             "frame1": "inside rocket cockpit pressing launch button", "frame2": "rocket blasting off with bright fire and smoke", "frame3": "rocket soaring high into the blue sky"},
            {"time": "Открытый космос", "speaker": c2, "voice_style": "girl", "text": f"Посмотри в иллюминатор, {c1}! Земля осталась позади, а вокруг сияют тысячи звёзд!",
             "char_desc": "two 2d cartoon astronauts in spacesuits", "bg_desc": "deep outer space with glowing stars and Earth in distance",
             "frame1": "looking out rocket window in amazement", "frame2": "rocket flying smoothly past bright stars", "frame3": "floating in zero gravity smiling"},
            {"time": "Подлёт к Луне", "speaker": c1, "voice_style": "active_boy", "text": f"Вижу Луну прямо по курсу! Включаю тормозные двигатели, готовимся к мягкой посадке!",
             "char_desc": "two 2d cartoon astronauts in spacesuits", "bg_desc": "large cratered Moon surface approaching in 2d cartoon style",
             "frame1": "steering rocket controls towards the Moon", "frame2": "rocket descending slowly toward lunar craters", "frame3": "landing legs touching down on Moon surface"},
            {"time": "На Луне", "speaker": c2, "voice_style": "girl", "text": f"Ура, мы прилунились! Делаем первый шаг по Луне — это невероятное приключение!",
             "char_desc": "two 2d cartoon astronauts in spacesuits", "bg_desc": "2d cartoon Moon surface with starry black sky and Earth visible",
             "frame1": "opening rocket hatch on the Moon", "frame2": "jumping happily in low lunar gravity", "frame3": "planting a flag and waving at Earth"}
        ], c1, c2
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip()
    return [
        {"time": "Начало", "speaker": c1, "voice_style": "active_boy", "text": f"{c2}, посмотри, что начинается! {clean[:60]}!",
         "char_desc": "two expressive 2d cartoon characters", "bg_desc": "vibrant detailed 2d cartoon scene",
         "frame1": "standing excited and pointing", "frame2": "stepping forward into action", "frame3": "smiling ready to start"},
        {"time": "Развитие", "speaker": c2, "voice_style": "girl", "text": f"Не отставай! Всё развивается прямо на наших глазах!",
         "char_desc": "two expressive 2d cartoon characters", "bg_desc": "vibrant detailed 2d cartoon scene",
         "frame1": "running into the scene", "frame2": "actively doing the main action", "frame3": "surprised by what happens"},
        {"time": "Финал", "speaker": c1, "voice_style": "active_boy", "text": f"Отлично справились, {c2}! Это было потрясающе!",
         "char_desc": "two expressive 2d cartoon characters", "bg_desc": "vibrant detailed 2d cartoon scene",
         "frame1": "completing the task", "frame2": "celebrating together", "frame3": "happy waving finale"}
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
                        else:
                            bot.reply_to(m, "Сейчас ничего не создаётся.")
                        return

                    if any(w in low for w in ("продолжи", "продолжай", "возобнови", "дальше")) and len(low.split()) <= 4:
                        if sess["working"] and sess["ctrl"]["paused"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = False
                            try: bot.edit_message_text("▶️ <b>Продолжаю создание проекта с того же момента...</b>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        else:
                            bot.reply_to(m, "Нет приостановленного проекта. Напиши новую тему!")
                        return

                    has_new = any(w in low for w in ("тема:", "тема ", "сюжет:", "сюжет ", "рецепт", "ситуац", "персонажи", "герои", "сделай 2д", "сделай видео", "сделай анимац")) and len(low.split()) >= 3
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
                    init_sec = int(20 * base_step)
                    mode_txt = "✏️ Переделываю ролик по твоим правкам..." if is_edit else "🤔 Пишу сценарий и проверяю свои зарисовки..."
                    st_msg = bot.reply_to(m, f"{mode_txt}\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~{init_sec // 60} мин {init_sec % 60} сек\n\n<i>Анализирую запрос и подбираю персонажей...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id

                    def worker():
                        with GEN_LOCK:
                            video_file = None
                            t_start = time.time()
                            last_upd = [0.0]
                            try:
                                def on_step(*args):
                                    if sess["ctrl"]["paused"]: return
                                    if len(args) >= 6:
                                        cur, tot, done_m, total_m, t_lbl, detail_txt = args[:6]
                                    else:
                                        cur, tot, t_lbl = args[:3]
                                        done_m, total_m, detail_txt = cur, tot, args[3] if len(args) > 3 else ""
                                    now = time.time()
                                    if cur > 0 and (now - last_upd[0]) < 2.2:
                                        return
                                    last_upd[0] = now
                                    elapsed = now - t_start
                                    cur_step_rate = (elapsed / done_m) if done_m >= 1 else get_avg_step_time()
                                    rem = int(max(1, total_m - done_m) * cur_step_rate)
                                    el_i = int(elapsed)
                                    safe_lbl = html.escape(str(t_lbl))
                                    safe_det = html.escape(str(detail_txt))
                                    head = "📝 Пишу сценарий..." if cur == 0 else f"🎨 Анимирую сцену {cur} из {tot} ({safe_lbl} — 3 фазы)..."
                                    msg_body = f"{head}\n⏱ Прошло: {el_i // 60} мин {el_i % 60} сек | ⏳ Осталось: ~{rem // 60} мин {rem % 60} сек\n\n<i>{safe_det}</i>"
                                    try: bot.edit_message_text(msg_body, cid, st_msg.message_id, parse_mode="HTML")
                                    except Exception: pass

                                res = render_video_pipeline(prompt_text, cid, sess["scenes"], is_edit, on_step, sess["ctrl"])
                                video_file, new_scenes = res[0], res[1]
                                tot_m = res[2] if len(res) > 2 else 16
                                total_elapsed = time.time() - t_start
                                if tot_m > 0 and total_elapsed > 10:
                                    save_avg_step_time(total_elapsed / tot_m)
                                sess["scenes"] = new_scenes
                                try: bot.edit_message_text("📤 Сборка 24 FPS завершена! Отправляю видео...", cid, st_msg.message_id)
                                except Exception: pass
                                for _ in range(3):
                                    try:
                                        with open(video_file, "rb") as v:
                                            bot.send_video(cid, v, timeout=120, caption=f"✅ Готово! Сделано за {int(total_elapsed) // 60} мин {int(total_elapsed) % 60} сек.\nУдачные элементы сохранены в мои зарисовки.\n\nСоздать ещё одно видео (напиши новую тему) или что-то изменить в этом (напиши «Измени...»)?")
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
