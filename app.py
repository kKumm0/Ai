import os, re, json, time, html, asyncio, textwrap, random, threading, subprocess, urllib.parse, requests, telebot, edge_tts
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
if not hasattr(Image, "ANTIALIAS"): Image.ANTIALIAS = Image.LANCZOS
from moviepy.editor import ImageClip, AudioFileClip, CompositeVideoClip, concatenate_videoclips

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
GEN_LOCK = threading.Lock()
GLOBAL_SESSIONS = {}
SPEED_FILE = "speed_stats.json"
SKETCH_DIR = "sketches_bank"
os.makedirs(SKETCH_DIR, exist_ok=True)
SKETCH_INDEX = os.path.join(SKETCH_DIR, "index.json")

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7!")

def get_avg_step_time():
    if os.path.exists(SPEED_FILE):
        try: return float(json.load(open(SPEED_FILE)).get("sec_per_step", 11.0))
        except Exception: pass
    return 11.0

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
            if len(names) == 1: return names[0].capitalize(), "Аня"
    return "Максим", "Аня"

def is_female_name(name, gender_hint=""):
    g = str(gender_hint).lower()
    if any(w in g for w in ("girl", "female", "жен", "дев")): return True
    if any(w in g for w in ("boy", "male", "муж", "мал")): return False
    n = name.strip().lower()
    boys = {"никита", "илья", "данила", "даня", "лёша", "леша", "саша", "женя", "миша", "дима", "ваня", "петя", "коля", "вова", "гоша", "стёпа", "степа", "рома", "тима", "артём", "артем", "егор", "максим", "денис", "кирилл", "антон", "влад", "глеб", "марк", "матвей", "тимур", "руслан", "богдан", "ярослав", "захар", "серёжа", "сережа", "андрей", "паша", "костя", "вадим", "олег", "игорь"}
    return False if n in boys else n.endswith(("а", "я", "ь"))


def ask_free_ai(prompt_text, c1, c2, prev_scenes=None, is_edit=False):
    uniq = random.randint(1000, 999999)
    sys_p = (
        f"Ты креативный режиссёр 2D-мультфильмов (вариация #{uniq}). Создай УНИКАЛЬНЫЙ ролик из 5–6 сцен с героями '{c1}' и '{c2}'. "
        "Придумай свежие диалоги и ракурсы! Запрещено говорить слова 'Тема:', 'Сюжет:'. "
        "Верни СТРОГО JSON-массив без markdown: "
        "[{'time':'Сцена 1','speaker':'" + c1 + "','gender':'boy|girl','voice_style':'active_boy|deep_boy|girl|narrator',"
        "'text':'Живая реплика 1-2 предложения на русском','char_desc':'consistent 2d cartoon characters in english',"
        "'bg_desc':'detailed 2d background in english','key_object':'main visual landmark e.g. glowing moon or tree',"
        "'frame1':'unique pose 1 in english','frame2':'unique pose 2 in english','frame3':'unique pose 3 in english'}]"
    )
    user_msg = f"Прошлый сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\nПравка: {prompt_text}" if (is_edit and prev_scenes) else f"{prompt_text} (уникальная постановка #{uniq})"
    for ep in ["https://" + "api.llm7.io/v1/chat/completions", "https://" + "text.pollinations.ai/openai"]:
        try:
            r = requests.post(ep, json={"model": "gpt-4o-mini", "temperature": 0.9, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]}, timeout=12)
            if r.status_code == 200:
                raw = r.json()["choices"][0]["message"]["content"].strip()
                data = json.loads(raw[raw.find("["):raw.rfind("]")+1])
                if isinstance(data, list) and len(data) > 0: return data
        except Exception: pass
    return None

def build_script(topic_text, prev_scenes=None, is_edit=False):
    c1, c2 = extract_characters(topic_text)
    ai_res = ask_free_ai(topic_text, c1, c2, prev_scenes, is_edit)
    if ai_res: return ai_res, c1, c2
    t = topic_text.lower()
    ang = random.choice(["wide cinematic angle", "dynamic low angle", "close-up expressive shot", "dramatic side view"])
    if any(w in t for w in ("космос", "ракет", "лун", "планет", "звезд")):
        return [
            {"time": "Старт с Земли", "speaker": c1, "voice_style": "active_boy", "key_object": "bright rocket on launchpad",
             "text": f"{c2}, двигатели прогреты! Три, два, один — отправляемся в уникальное космическое путешествие!",
             "char_desc": "two 2d cartoon astronauts in spacesuits", "bg_desc": f"2d cartoon launchpad on Earth, {ang}",
             "frame1": "inside rocket cockpit pressing launch button", "frame2": "rocket blasting off with bright fire", "frame3": "rocket soaring high into clouds"},
            {"time": "Открытый космос", "speaker": c2, "voice_style": "girl", "key_object": "glowing stars and nebula",
             "text": f"Посмотри в иллюминатор, {c1}! Вокруг тысячи звёзд, а наша Земля светится вдали!",
             "char_desc": "two 2d cartoon astronauts in spacesuits", "bg_desc": f"deep outer space with glowing stars, {ang}",
             "frame1": "looking out rocket window in amazement", "frame2": "floating happily in zero gravity", "frame3": "pointing at distant galaxies"},
            {"time": "Подлёт к Луне", "speaker": c1, "voice_style": "deep_boy", "key_object": "beautiful detailed cratered Moon",
             "text": f"Вижу огромную красивую Луну прямо по курсу! Включаю мягкую посадку!",
             "char_desc": "two 2d cartoon astronauts in spacesuits", "bg_desc": f"giant detailed cratered Moon in 2d cartoon style, {ang}",
             "frame1": "steering rocket controls towards the Moon", "frame2": "rocket descending slowly toward craters", "frame3": "landing legs touching down on Moon"},
            {"time": "На Луне", "speaker": c2, "voice_style": "girl", "key_object": "beautiful detailed cratered Moon",
             "text": f"Мы на Луне! Каждый прыжок здесь словно полёт в невесомости!",
             "char_desc": "two 2d cartoon astronauts in spacesuits", "bg_desc": f"2d cartoon Moon surface with starry sky, {ang}",
             "frame1": "opening rocket hatch on the Moon", "frame2": "jumping high in low lunar gravity", "frame3": "planting a flag and waving"}
        ], c1, c2
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip()
    return [
        {"time": "Начало", "speaker": c1, "voice_style": "active_boy", "key_object": clean[:30], "text": f"{c2}, смотри, что начинается! {clean[:60]}!",
         "char_desc": "two expressive 2d cartoon characters", "bg_desc": f"vibrant detailed 2d cartoon scene, {ang}",
         "frame1": "standing excited and pointing", "frame2": "stepping forward into action", "frame3": "smiling ready to start"},
        {"time": "Развитие", "speaker": c2, "voice_style": "girl", "key_object": clean[:30], "text": f"Не отставай! Всё развивается прямо на наших глазах!",
         "char_desc": "two expressive 2d cartoon characters", "bg_desc": f"vibrant detailed 2d cartoon scene, {ang}",
         "frame1": "running into the scene", "frame2": "actively doing the main action", "frame3": "surprised by what happens"},
        {"time": "Финал", "speaker": c1, "voice_style": "narrator", "key_object": clean[:30], "text": f"Отлично справились, {c2}! Это было потрясающе!",
         "char_desc": "two expressive 2d cartoon characters", "bg_desc": f"vibrant detailed 2d cartoon scene, {ang}",
         "frame1": "completing the task", "frame2": "celebrating together", "frame3": "happy waving finale"}
    ], c1, c2

SILERO_CACHE = {"model": None, "loading": False}
def _bg_load_silero():
    if SILERO_CACHE["loading"] or SILERO_CACHE["model"] is not None: return
    SILERO_CACHE["loading"] = True
    try:
        import torch
        m, _ = torch.hub.load(repo_or_dir="snakers4/silero-models", model="silero_tts", language="ru", speaker="v4_ru")
        m.to(torch.device("cpu"))
        SILERO_CACHE["model"] = m
    except Exception: pass
    finally: SILERO_CACHE["loading"] = False

threading.Thread(target=_bg_load_silero, daemon=True).start()

def make_reference_voice(text, voice_style, is_girl, out):
    silero = SILERO_CACHE.get("model")
    if silero is not None:
        try:
            if is_girl or voice_style == "girl": sp, af = "baya", "atempo=1.04"
            elif voice_style == "deep_boy": sp, af = "aidar", "asetrate=48000*0.94,aresample=48000,atempo=1.04"
            elif voice_style == "narrator": sp, af = "eugene", "atempo=1.03"
            else: sp, af = "aidar", "asetrate=48000*1.04,aresample=48000,atempo=1.02"
            wav_tmp = out + "_sil.wav"
            silero.save_wav(text=text, speaker=sp, sample_rate=48000, audio_path=wav_tmp)
            if os.path.exists(wav_tmp) and os.path.getsize(wav_tmp) > 500:
                subprocess.run(["ffmpeg", "-y", "-i", wav_tmp, "-af", af, "-c:a", "libmp3lame", "-q:a", "2", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                os.remove(wav_tmp)
                if os.path.exists(out) and os.path.getsize(out) > 200: return
        except Exception: pass
    try:
        v_name = "ru-RU-SvetlanaNeural" if (is_girl or voice_style == "girl") else "ru-RU-DmitryNeural"
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(edge_tts.Communicate(text, v_name, rate="+6%").save(out))
        loop.close()
        if os.path.exists(out) and os.path.getsize(out) > 150: return
    except Exception: pass
    from gtts import gTTS
    gTTS(text=text, lang="ru").save(out)

def find_or_save_sketch(tags_text, pose_desc, seed, out_path, key_obj=""):
    W, H = 720, 1280
    words = set(re.findall(r"[а-яёa-z]{4,}", (tags_text + " " + key_obj).lower()))
    bank = []
    if os.path.exists(SKETCH_INDEX):
        try: bank = json.load(open(SKETCH_INDEX, encoding="utf-8"))
        except Exception: bank = []

    best_item, best_score = None, 0
    for item in bank:
        overlap = len(words & set(item.get("words", [])))
        if overlap > best_score and overlap >= 2:
            best_score, best_item = overlap, item

    # Берём не саму старую картинку точь-в-точь, а её стиль и лучший визуальный образ как вдохновение
    style_ref = f", inspired by aesthetic and colors of {best_item['key_obj']}" if (best_item and best_item.get("key_obj")) else ""
    unique_salt = random.randint(1, 999999)
    prompt = (
        f"2D flat vector cartoon animation still, bold clean black ink outlines, cel-shaded vibrant colors, "
        f"modern YouTube 2D storytime animation style, {tags_text}, {pose_desc}{style_ref}, "
        f"fresh unique composition #{unique_salt}, expressive face, rich detailed 2D art, NO 3D, NO photorealism, vertical 9:16, no text"
    )
    enc = urllib.parse.quote(prompt)
    urls = [
        "https://" + f"image.pollinations.ai/prompt/{enc}?width=768&height=1344&nologo=true&model=flux&seed={seed + unique_salt}",
        "https://" + f"image.pollinations.ai/prompt/{enc}?width=768&height=1344&nologo=true&model=turbo&seed={seed + unique_salt}"
    ]
    for url in urls:
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=35)
            if r.status_code == 200 and len(r.content) > 8000:
                with open(out_path, "wb") as f: f.write(r.content)
                im = Image.open(out_path).convert("RGB").resize((W, H), Image.LANCZOS)
                im.save(out_path, quality=95)
                sk_file = os.path.join(SKETCH_DIR, f"sk_{int(time.monotonic()*1000)}_{random.randint(10,99)}.jpg")
                im.save(sk_file, quality=90)
                bank.append({"file": sk_file, "words": list(words)[:25], "key_obj": key_obj or pose_desc[:40]})
                if len(bank) > 100:
                    old = bank.pop(0)
                    if os.path.exists(old["file"]): os.remove(old["file"])
                json.dump(bank, open(SKETCH_INDEX, "w", encoding="utf-8"), ensure_ascii=False)
                return True, bool(style_ref)
        except Exception: time.sleep(1)
    return False, False

def create_hud_overlay(out_path, time_label, speaker, subtitle, is_girl):
    W, H = 720, 1280
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    try:
        f_time = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        f_spk = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 35)
    except: f_time = f_spk = f_sub = ImageFont.load_default()

    if time_label:
        d.rounded_rectangle([W//2 - 205, 48, W//2 + 205, 102], radius=24, fill=(245, 190, 35, 245), outline=(0, 0, 0, 255), width=4)
        d.text((W//2, 75), time_label, fill=(0, 0, 0, 255), font=f_time, anchor="mm")

    lines = textwrap.wrap(subtitle, width=24)
    y_start = H - len(lines) * 45 - 95
    if speaker:
        spk_col = (235, 80, 140, 245) if is_girl else (40, 125, 245, 245)
        d.rounded_rectangle([W//2 - 110, y_start - 54, W//2 + 110, y_start - 14], radius=16, fill=spk_col, outline=(0, 0, 0, 255), width=3)
        d.text((W//2, y_start - 34), speaker, fill=(255, 255, 255, 255), font=f_spk, anchor="mm")

    y = y_start + 15
    for l in lines:
        d.text((W//2, y), l, fill=(255, 255, 255, 255), font=f_sub, anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0, 255))
        y += 45
    ov.save(out_path)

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
            if progress_cb: progress_cb(i, tot, done_micro, total_micro, t_lbl, f"Озвучиваю персонажа {spk}: «{sc['text'][:38]}...»")
            make_reference_voice(sc["text"], v_style, is_girl, au)
            done_micro += 1
            ac = AudioFileClip(au)
            dur = ac.duration + 0.25

            poses = [sc.get("frame1", "starting action"), sc.get("frame2", "mid action"), sc.get("frame3", "finishing action")]
            act_names = ["Отрисовываю фон и стартовую позу", "Дорисовываю основное движение и эмоции", "Прорисовываю финальную фазу действия"]
            frame_paths = []
            tags_ctx = f"{topic_text} {sc.get('char_desc', '')} {sc.get('bg_desc', '')}"

            for f_idx, pose in enumerate(poses):
                wait_if_paused(ctrl_dict)
                fp = f"act_{uid}_{i}_{f_idx}.png"
                files.append(fp)
                if progress_cb: progress_cb(i, tot, done_micro, total_micro, t_lbl, f"{act_names[f_idx]} ({f_idx+1}/3 фазы)...")
                ok, from_sketch = find_or_save_sketch(tags_ctx, pose, base_seed + i, fp, sc.get("key_object", ""))
                done_micro += 1
                if not ok:
                    if frame_paths: Image.open(frame_paths[-1]).save(fp)
                    else: Image.new("RGB", (W, H), (45, 75, 130)).save(fp)
                frame_paths.append(fp)

            wait_if_paused(ctrl_dict)
            if progress_cb: progress_cb(i, tot, done_micro, total_micro, t_lbl, f"Анимирую переходы между 3 фазами сцены {i}...")
            part_dur = dur / 3.0
            cf = min(0.22, part_dur * 0.3)
            c_f1 = ImageClip(frame_paths[0]).set_duration(part_dur + cf)
            c_f2 = ImageClip(frame_paths[1]).set_duration(part_dur + cf).crossfadein(cf)
            c_f3 = ImageClip(frame_paths[2]).set_duration(part_dur + cf).crossfadein(cf)
            anim_bg = concatenate_videoclips([c_f1, c_f2, c_f3], padding=-cf, method="compose").set_duration(dur)

            hud_clip = ImageClip(hud_p).set_duration(dur)
            clips.append(CompositeVideoClip([anim_bg, hud_clip], size=(W, H)).set_duration(dur).set_audio(ac))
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
                bot.remove_webhook()

                @bot.message_handler(commands=["start"])
                def start_cmd(m):
                    bot.reply_to(m, "Привет! Напиши тему, рецепт, ситуацию или сюжет — сделаю 2D-мультфильм! Во время работы можешь написать «Стоп» или «Продолжи».")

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
                        else:
                            bot.reply_to(m, "Сейчас ничего не создаётся.")
                        return

                    if any(w in low for w in ("продолжи", "продолжай", "возобнови", "дальше")) and len(low.split()) <= 4:
                        if sess["working"] and sess["ctrl"]["paused"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = False
                            try: bot.edit_message_text("▶️ <b>Продолжаю создание проекта...</b>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        else:
                            bot.reply_to(m, "Нет приостановленного проекта. Напиши новую тему!")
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
                    init_sec = int(17 * get_avg_step_time())
                    mode_txt = "✏️ Переделываю ролик по правкам..." if is_edit else "🤔 Пишу сценарий и проверяю зарисовки..."
                    st_msg = bot.reply_to(m, f"{mode_txt}\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~{init_sec // 60} мин {init_sec % 60} сек\n\n<i>Анализирую запрос...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id

                    def worker():
                        with GEN_LOCK:
                            video_file = None
                            t_start = time.monotonic()
                            state = {"head": "📝 Пишу сценарий...", "det": "Анализирую тему, сюжет и распределяю роли...", "rem": init_sec, "done": False, "last_text": ""}

                            def push_status():
                                if sess["ctrl"]["paused"] or state["done"]: return
                                el_i = int(time.monotonic() - t_start)
                                rem = max(0, state["rem"])
                                txt = f"{state['head']}\n⏱ Прошло: {el_i // 60} мин {el_i % 60} сек | ⏳ Осталось: ~{rem // 60} мин {rem % 60} сек\n\n<i>{html.escape(state['det'])}</i>"
                                if txt == state["last_text"]: return
                                state["last_text"] = txt
                                try:
                                    bot.edit_message_text(txt, cid, st_msg.message_id, parse_mode="HTML")
                                except Exception:
                                    try: bot.edit_message_text(re.sub(r"<[^>]+>", "", txt), cid, st_msg.message_id)
                                    except Exception: pass

                            def ticker():
                                while not state["done"] and not sess["ctrl"]["abort"]:
                                    time.sleep(1.1)
                                    state["rem"] = (state["rem"] - 1) if state["rem"] > 2 else (0 if state.get("finalizing") else state["rem"] + 15)
                                    push_status()

                            threading.Thread(target=ticker, daemon=True).start()

                            try:
                                def on_step(*args):
                                    cur, tot, done_m, total_m, t_lbl, detail_txt = args[:6] if len(args) >= 6 else (args[0], args[1], args[0], args[1], args[2], args[3] if len(args) > 3 else "")
                                    elapsed = time.monotonic() - t_start
                                    rate = (elapsed / done_m) if done_m >= 1 else get_avg_step_time()
                                    state["rem"] = int(max(1, total_m - done_m) * rate)
                                    state["head"] = "📝 Пишу сценарий..." if cur == 0 else f"🎨 Анимирую сцену {cur} из {tot} ({html.escape(str(t_lbl))})..."
                                    state["det"] = str(detail_txt)
                                    push_status()

                                res = render_video_pipeline(prompt_text, cid, sess["scenes"], is_edit, on_step, sess["ctrl"])
                                state["done"] = True
                                video_file, sess["scenes"] = res[0], res[1]
                                total_el = time.monotonic() - t_start
                                if len(res) > 2 and res[2] > 0 and total_el > 10: save_avg_step_time(total_el / res[2])
                                try: bot.edit_message_text("📤 Сборка 24 FPS завершена! Отправляю видео...", cid, st_msg.message_id)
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
            except Exception as err:
                print("Bot polling restart:", err)
                time.sleep(3)

    threading.Thread(target=_run_poll, daemon=True).start()
    return True

start_telegram_bot()
st.info("Бот @VideoAI_free работает 24/7 в Telegram.")
