import os, re, io, json, time, math, html, random, tempfile, threading, urllib.parse, urllib.request, requests, telebot
import numpy as np
import streamlit as st
from PIL import Image, ImageDraw, ImageFont, ImageFilter
if not hasattr(Image, "ANTIALIAS"): Image.ANTIALIAS = Image.LANCZOS
from moviepy.editor import VideoClip, concatenate_videoclips
from voiceover import build_voice_and_durations, build_ass, mux_final

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
APP_URL = "https://" + "videoaiconsol.streamlit.app"
GEN_LOCK = threading.Lock()
GLOBAL_SESSIONS = {}
SPEED_FILE = "speed_stats.json"

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7!")

def get_avg_step_time():
    if os.path.exists(SPEED_FILE):
        try: return float(json.load(open(SPEED_FILE)).get("sec_per_step", 2.5))
        except Exception: pass
    return 2.5

def save_avg_step_time(val):
    try: json.dump({"sec_per_step": round(val, 2)}, open(SPEED_FILE, "w"))
    except Exception: pass

def is_meaningful_request(text):
    clean = re.sub(r"[^а-яёa-z0-9\s]", " ", text.lower()).strip()
    words = [w for w in clean.split() if len(w) >= 2]
    if len(words) < 2: return False
    vowels = set("аеёиоуыэюяaeiouy")
    valid = [w for w in words if any(c in vowels for c in w) and not re.search(r"(.)\1{3,}", w)]
    return len(valid) >= 2

def ask_smart_director(prompt_text, prev_scenes=None, is_edit=False):
    sys_p = (
        "Ты главный режиссёр топового YouTube/Shorts-канала в стиле Kurzgesagt / А что если. "
        "Твоя задача: превратить запрос пользователя в увлекательный, динамичный сценарий из 8–9 насыщенных, подробно объясняющих тему сцен (по 14–20 слов на сцену, чтобы каждый этап был раскрыт глубоко, понятно и с конкретными фактами, чтобы кадры менялись каждые 3–4 секунды!). "
        "ВАЖНО: Строго держись темы пользователя! Пиши живым, захватывающим языком с конкретными деталями, фактами и визуальными образами. "
        "Для каждой сцены укажи: "
        "- 'speaker': 'male' (основной харизматичный диктор) или 'female' (второй голос для диалога/акцента). "
        "- 'cam': 'zoom_in' | 'zoom_out' | 'pan_right' | 'pan_left'. "
        "- 'badge': короткая плашка сверху (2–3 слова ЗАГЛАВНЫМИ, например 'ДЕНЬ 1 · 07:00', 'УРОК МАТЕМАТИКИ', 'ЧТО ДАЛЬШЕ?'). "
        "- 'visual_en': подробное описание иллюстрации на АНГЛИЙСКОМ языке в стиле Kurzgesagt flat vector 2D animation (БЕЗ текста на картинке, clean minimalist flat vector art, vibrant colors, soft shadows, rich details). "
        "- 'text': озвучиваемый текст на русском с буквой ё и правильным смыслом. "
        "Верни ТОЛЬКО JSON-массив без markdown: "
        "[{'speaker':'male','cam':'zoom_in','badge':'ПЛАШКА','visual_en':'...','text':'...'}]"
    )
    user_msg = f"Текущий сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\nПравка: {prompt_text}" if (is_edit and prev_scenes) else f"Создай 7-сценный динамичный сценарий строго по теме: {prompt_text}"
    for url, mdl in [("https://" + "text.pollinations.ai/openai", "openai"), ("https://" + "api.llm7.io/v1/chat/completions", "gpt-4o-mini")]:
        try:
            r = requests.post(url, json={"model": mdl, "temperature": 0.75, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]}, timeout=20)
            if r.status_code == 200:
                raw = r.json()["choices"][0]["message"]["content"].strip()
                data = json.loads(raw[raw.find("["):raw.rfind("]")+1])
                if isinstance(data, list) and len(data) >= 3: return data
        except Exception: pass
    return None

def build_script(topic_text, prev_scenes=None, is_edit=False):
    ai_res = ask_smart_director(topic_text, prev_scenes, is_edit)
    if ai_res: return ai_res
    if is_edit and prev_scenes:
        for sc in prev_scenes: sc["text"] = f"{sc['text']} {topic_text}"
        return prev_scenes
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip()
    return [
        {"speaker": "male", "cam": "zoom_in", "badge": "НАЧАЛО ИСТОРИИ",
         "visual_en": f"Kurzgesagt flat vector 2D illustration about {clean}, vibrant minimalist style, clean shapes, no text",
         "text": f"Представь, что прямо сейчас начинается история: {clean[:60]}."},
        {"speaker": "female", "cam": "pan_right", "badge": "ДЕТАЛИ ВНУТРИ",
         "visual_en": f"Detailed flat vector 2D scene showing main characters interacting with objects for {clean}, warm lighting, no text",
         "text": "Каждая мелкая деталь здесь играет важную роль и меняет ход событий."},
        {"speaker": "male", "cam": "zoom_out", "badge": "ГЛАВНЫЙ ПОВОРОТ",
         "visual_en": f"Dramatic wide flat vector 2D illustration of {clean}, glowing highlights, soft shadows, no text",
         "text": "Именно в этот момент происходит самое неожиданное развитие событий!"},
        {"speaker": "male", "cam": "zoom_in", "badge": "ИТОГ",
         "visual_en": f"Inspiring final flat vector 2D scene of {clean}, starry night sky, clean modern vector art, no text",
         "text": "Вот так последовательные действия приводят к впечатляющему результату."}
    ]

def fetch_flat_vector_art(visual_en, seed):
    prompt = f"{visual_en}, flat vector 2D animation art style like Kurzgesagt, clean geometric shapes, soft gradients, rich background details, vertical 9:16 composition, no text, no letters, no watermark"
    encoded = urllib.parse.quote(prompt)
    url = f"https://pollinations.ai{encoded}?width=864&height=1536&seed={seed}&nologo=true&model=flux"
    try:
        r = requests.get(url, timeout=28)
        if r.status_code == 200 and len(r.content) > 5000:
            return Image.open(io.BytesIO(r.content)).convert("RGB").resize((864, 1536), Image.LANCZOS)
    except Exception:
        pass
    # Стильный запасной градиентный фон в стиле Kurzgesagt (без уродливых кругов)
    img = Image.new("RGB", (864, 1536), (18, 24, 48))
    d = ImageDraw.Draw(img)
    for y in range(1536):
        c = int(20 + (y / 1536) * 35)
        d.line([0, y, 864, y], fill=(c, c + 12, c + 45))
    rng = random.Random(seed)
    for _ in range(70):
        sx, sy, sr = rng.randint(20, 840), rng.randint(40, 1100), rng.randint(2, 5)
        d.ellipse([sx, sy, sx + sr, sy + sr], fill=(220, 235, 255))
    return img

def make_scene_clip(sc, dur, idx):
    W, H = 720, 1280
    cam = sc.get("cam", "zoom_in")
    badge = sc.get("badge", "").strip()
    art = fetch_flat_vector_art(sc.get("visual_en", "2d flat animation scene"), 1000 + idx * 77)
    try:
        f_badge = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
    except Exception:
        f_badge = ImageFont.load_default()

    def render_frame(t):
        prog = min(1.0, t / max(0.1, dur))
        # Плавная синусоидальная кривая движения камеры (ease-in-out)
        ease = 0.5 - 0.5 * math.cos(prog * math.pi)
        if cam == "zoom_in":
            zoom, px = 1.0 + 0.16 * ease, 0.5
        elif cam == "zoom_out":
            zoom, px = 1.16 - 0.16 * ease, 0.5
        elif cam == "pan_right":
            zoom, px = 1.14, 0.15 + 0.70 * ease
        else:
            zoom, px = 1.14, 0.85 - 0.70 * ease

        cw, ch = int(W / zoom), int(H / zoom)
        x0 = int((864 - cw) * px)
        y0 = (1536 - ch) // 2
        frame = art.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.LANCZOS)

        if badge:
            fd = ImageDraw.Draw(frame)
            tw = len(badge) * 16 + 44
            fd.rounded_rectangle([W//2 - tw//2, 54, W//2 + tw//2, 102], radius=14, fill=(235, 224, 195), outline=(35, 35, 42), width=3)
            fd.text((W//2, 78), badge.upper(), fill=(28, 30, 36), font=f_badge, anchor="mm")

        return np.array(frame)

    return VideoClip(render_frame, duration=dur)

def wait_if_paused(ctrl_dict):
    while ctrl_dict.get("paused", False) and not ctrl_dict.get("abort", False): time.sleep(0.5)
    if ctrl_dict.get("abort", False): raise RuntimeError("ABORTED_BY_NEW_TASK")

def render_video_pipeline(topic_text, uid, prev_scenes=None, is_edit=False, progress_cb=None, ctrl_dict=None):
    if ctrl_dict is None: ctrl_dict = {"paused": False, "abort": False}
    out = f"video_{uid}.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        wait_if_paused(ctrl_dict)
        if progress_cb: progress_cb(0, 1, 0, 1, "Сценарий", "Режиссёр пишет динамичный сценарий из 7–8 сцен...")
        scenes = build_script(topic_text, prev_scenes, is_edit)
        tot = len(scenes)

        if progress_cb: progress_cb(1, tot, 1, tot, "Озвучка", "Озвучиваю реплики и расставляю тайминги слов...")
        lines = [(sc.get("speaker", "male"), sc.get("text", "")) for sc in scenes]
        voice_wav, words, durs = build_voice_and_durations(lines, tmp)
        ass_path = os.path.join(tmp, "subs.ass")
        build_ass(words, ass_path)

        clips = []
        try:
            for i, (sc, dur) in enumerate(zip(scenes, durs), 1):
                wait_if_paused(ctrl_dict)
                if progress_cb: progress_cb(i, tot, i, tot, "Арт", f"Рисую Flat-иллюстрацию для сцены {i} из {tot}...")
                clips.append(make_scene_clip(sc, dur, i))

            wait_if_paused(ctrl_dict)
            total_vid_dur = sum(durs)
            silent_mp4 = os.path.join(tmp, "silent.mp4")
            if progress_cb: progress_cb(tot, tot, total_vid_dur, total_vid_dur, "Финал", f"Склеиваю {tot} сцен ({int(total_vid_dur)} сек) и накладываю оранжевые субтитры...")
            concatenate_videoclips(clips, method="compose").write_videofile(silent_mp4, fps=24, codec="libx264", audio=False, logger=None)
            mux_final(silent_mp4, voice_wav, ass_path, out)
            return out, scenes, total_vid_dur
        finally:
            for c in clips:
                try: c.close()
                except Exception: pass

@st.cache_resource
def start_telegram_bot():
    os.makedirs("voices", exist_ok=True)
    def _keep_alive():
        while True:
            time.sleep(240)
            try: urllib.request.urlopen(APP_URL, timeout=10)
            except Exception: pass
    threading.Thread(target=_keep_alive, daemon=True).start()

    def _run_poll():
        while True:
            try:
                bot = telebot.TeleBot(TG_TOKEN)
                bot.remove_webhook()

                @bot.message_handler(commands=["start"])
                def start_cmd(m):
                    bot.reply_to(m, "Привет! Напиши любую тему или историю — я создам 7–8 динамичных Flat-иллюстраций с плавным движением камеры, живым голосом и субтитрами с подсветкой каждого слова!")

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
                            try: bot.edit_message_text("⏸ <b>Создание приостановлено.</b>\n<i>Напиши «Продолжи», чтобы возобновить.</i>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                        else: bot.reply_to(m, "Сейчас ничего не создаётся.")
                        return
                    if any(w in low for w in ("продолжи", "продолжай", "возобнови", "дальше")) and len(low.split()) <= 4:
                        if sess["working"] and sess["ctrl"]["paused"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = False
                            try: bot.edit_message_text("▶️ <b>Продолжаю создание проекта...</b>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                        else: bot.reply_to(m, "Нет приостановленного проекта.")
                        return

                    has_new = any(w in low for w in ("тема", "сюжет", "рецепт", "готов", "пицц", "космос", "школ", "урок", "что если", "сделай", "анимац", "видео", "мульт", "истори"))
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
                    init_sec = int(24 * get_avg_step_time())
                    st_msg = bot.reply_to(m, f"🎬 Запускаю студию: пишу сценарий на 7–8 сцен, рисую Flat-арты и озвучиваю...\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~{init_sec // 60} мин {init_sec % 60} сек", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id

                    def worker():
                        with GEN_LOCK:
                            video_file = None
                            t_start = time.monotonic()
                            state = {"head": "📝 Пишу сценарий...", "det": "Продумываю детали...", "rem": init_sec, "done": False, "last_text": ""}
                            def push_status():
                                if sess["ctrl"]["paused"] or state["done"]: return
                                el_i = int(time.monotonic() - t_start)
                                rem = max(0, state["rem"])
                                txt = f"{state['head']}\n⏱ Прошло: {el_i // 60} мин {el_i % 60} сек | ⏳ Осталось: ~{rem // 60} мин {rem % 60} сек\n\n<i>{html.escape(state['det'])}</i>"
                                if txt == state["last_text"]: return
                                state["last_text"] = txt
                                try: bot.edit_message_text(txt, cid, st_msg.message_id, parse_mode="HTML")
                                except Exception: pass
                            def ticker():
                                while not state["done"] and not sess["ctrl"]["abort"]:
                                    time.sleep(1.0)
                                    if state["rem"] > 0: state["rem"] -= 1
                                    push_status()
                            threading.Thread(target=ticker, daemon=True).start()
                            try:
                                def on_step(*args):
                                    cur, tot, done_m, total_m, t_lbl, detail_txt = args[:6]
                                    if str(t_lbl) == "Финал":
                                        state["rem"] = max(6, int(done_m * 1.4))
                                        state["head"] = f"🎬 Финальный монтаж {tot} сцен + субтитры..."
                                    elif cur == 0: state["head"] = "📝 Пишу сценарий..."
                                    else:
                                        state["rem"] = max(8, (tot - cur + 1) * 5 + 10)
                                        state["head"] = f"🎨 Сцена {cur} из {tot}..."
                                    state["det"] = str(detail_txt)
                                    push_status()
                                res = render_video_pipeline(prompt_text, cid, sess["scenes"], is_edit, on_step, sess["ctrl"])
                                state["done"] = True
                                video_file, sess["scenes"] = res[0], res[1]
                                total_el = time.monotonic() - t_start
                                if len(res) > 2 and res[2] > 0 and total_el > 5: save_avg_step_time(total_el / res[2])
                                try: bot.edit_message_text("📤 Отправляю готовое видео...", cid, st_msg.message_id)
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
            except Exception:
                time.sleep(3)

    threading.Thread(target=_run_poll, daemon=True).start()
    return True

start_telegram_bot()
st.info("Бот @VideoAI_free работает 24/7 в Telegram.")
