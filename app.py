import os, re, io, json, time, math, html, random, tempfile, threading, urllib.parse, urllib.request, requests, telebot
import numpy as np
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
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
        try: return float(json.load(open(SPEED_FILE)).get("sec_per_step", 3.0))
        except Exception: pass
    return 3.0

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
        "Ты главный сценарист и режиссёр обучающего YouTube-канала в стиле Kurzgesagt. "
        "Твоя задача: создать ПОДРОБНЫЙ, ПОШАГОВЫЙ, УВЛЕКАТЕЛЬНЫЙ сценарий из 10–14 сцен (длительностью 60–110 секунд). "
        "КРИТИЧЕСКИ ВАЖНО:\n"
        "1. НИКОГДА не произноси слова 'Сделай анимацию', 'Тема', 'Сюжет' или текст запроса пользователя! Сразу начинай по делу.\n"
        "2. Если просят рецепт (например блины, пицца, брауни) — дай РЕАЛЬНЫЙ подробный рецепт с точными граммовками, пропорциями, температурой, секретами приготовления и пошаговым процессом.\n"
        "3. Используй ОДИН стабильный голос 'male' для всего повествования, чтобы голос не прыгал.\n"
        "4. Для каждой сцены напиши уникальное подробное описание картинки на английском ('visual_en') строго по действию в этой сцене (без текста на картинке!).\n"
        "Верни СТРОГО JSON-массив из 10–14 объектов без markdown:\n"
        "[{\"speaker\":\"male\",\"cam\":\"zoom_in\",\"badge\":\"КОРОТКИЙ ТЕГ\",\"visual_en\":\"flat vector 2D illustration ...\",\"text\":\"Подробная, неспешная, обучающая фраза на русском с буквой ё\"}]"
    )
    user_msg = f"Текущий сценарий: {json.dumps(prev_scenes, ensure_ascii=False)}\nПравка: {prompt_text}" if (is_edit and prev_scenes) else f"Напиши подробный сценарий на 10–14 сцен по запросу: {prompt_text}"
    try:
        url = "https://" + "text.pollinations.ai/openai"
        r = requests.post(url, json={"model": "openai", "temperature": 0.7, "messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": user_msg}]}, timeout=25)
        if r.status_code == 200:
            raw = r.json()["choices"][0]["message"]["content"].strip()
            data = json.loads(raw[raw.find("["):raw.rfind("]")+1])
            if isinstance(data, list) and len(data) >= 6: return data
    except Exception:
        pass
    return None

def build_script(topic_text, prev_scenes=None, is_edit=False):
    ai_res = ask_smart_director(topic_text, prev_scenes, is_edit)
    if ai_res: return ai_res
    if is_edit and prev_scenes:
        for sc in prev_scenes: sc["text"] = f"{sc['text']} {topic_text}"
        return prev_scenes

    t = topic_text.lower()
    if "блин" in t:
        return [
            {"speaker": "male", "cam": "zoom_in", "badge": "ТОНКИЕ БЛИНЫ",
             "visual_en": "Stack of golden thin Russian pancakes on a white plate with berries and honey on a wooden kitchen table, flat vector 2D art, warm lighting, no text",
             "text": "Хочешь приготовить тонкие, кружевные блины, которые не рвутся и не прилипают? Сейчас разберём точный рецепт по шагам."},
            {"speaker": "male", "cam": "pan_right", "badge": "ИНГРЕДИЕНТЫ",
             "visual_en": "Kitchen table with glass bowl, two eggs, bottle of milk, bag of flour, sugar and salt in flat vector 2D illustration style, clean shapes, no text",
             "text": "Нам понадобятся два куриных яйца, пол-литра тёплого молока, двести граммов пшеничной муки, две столовые ложки сахара и щепотка соли."},
            {"speaker": "male", "cam": "zoom_in", "badge": "ШАГ 1 · ЯЙЦА И САХАР",
             "visual_en": "Close up of whisk beating two eggs with sugar and salt in a ceramic bowl in flat vector 2D style, soft shadows, no text",
             "text": "Сначала разбиваем в глубокую миску два яйца, добавляем сахар и соль, после чего тщательно взбиваем венчиком до лёгкой пенки."},
            {"speaker": "male", "cam": "zoom_out", "badge": "ШАГ 2 · ПОЛОВИНА МОЛОКА",
             "visual_en": "Pouring milk from a glass jug into egg mixture in a bowl on kitchen counter, flat vector 2D art style, no text",
             "text": "Вливаем ровно половину тёплого молока и перемешиваем. Это главный секрет, благодаря которому в тесте никогда не будет комочков."},
            {"speaker": "male", "cam": "pan_left", "badge": "ШАГ 3 · ПРОСЕИВАЕМ МУКУ",
             "visual_en": "Sifting white flour through a metal sieve into a bowl with pancake batter, flat vector 2D illustration, no text",
             "text": "Теперь просеиваем через сито двести граммов муки и аккуратно замешиваем густое, однородное тесто без единого комочка."},
            {"speaker": "male", "cam": "zoom_in", "badge": "ШАГ 4 · ОСТАЛЬНОЕ МОЛОКО",
             "visual_en": "Smooth creamy pancake batter in a bowl with milk stream and spoon of vegetable oil, flat vector 2D art, no text",
             "text": "Постепенно доливаем оставшееся молоко до консистенции жидких сливок и добавляем две столовые ложки растительного масла прямо в тесто."},
            {"speaker": "male", "cam": "zoom_out", "badge": "ШАГ 5 · ОТДЫХ 15 МИНУТ",
             "visual_en": "Bowl of pancake batter resting on kitchen table next to a round analog timer showing 15 minutes, flat vector 2D style, no text",
             "text": "Оставляем тесто постоять на столе пятнадцать минут, чтобы клейковина разошлась и блины стали эластичными при переворачивании."},
            {"speaker": "male", "cam": "zoom_in", "badge": "ШАГ 6 · ЖАРКА НА СКОВОРОДЕ",
             "visual_en": "Black frying pan on gas stove with golden round pancake cooking and gentle steam rising, flat vector 2D art, no text",
             "text": "Хорошо разогреваем сковороду на среднем огне, выливаем половник теста и распределяем его круговым движением по всему дну."},
            {"speaker": "male", "cam": "pan_right", "badge": "ШАГ 7 · ПЕРЕВОРАЧИВАЕМ",
             "visual_en": "Kitchen spatula flipping a golden brown thin pancake in mid-air above a frying pan, flat vector 2D style, no text",
             "text": "Как только края подрумянились и стали слегка кружевными, поддеваем блин лопаткой и переворачиваем на другую сторону ещё на тридцать секунд."},
            {"speaker": "male", "cam": "zoom_in", "badge": "ПОДАЧА К СТОЛУ",
             "visual_en": "Tall stack of golden pancakes with melting butter square, fresh strawberries and cup of hot tea, flat vector 2D art, no text",
             "text": "Складываем горячие блины стопкой, смазываем каждый кусочком сливочного масла и подаём с ягодами, мёдом или сметаной. Приятного аппетита!"}
        ]

    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip()
    return [
        {"speaker": "male", "cam": "zoom_in", "badge": "ВВЕДЕНИЕ",
         "visual_en": f"Kurzgesagt flat vector 2D illustration introducing {clean}, rich colors, soft lighting, no text",
         "text": f"Давайте подробно разберёмся, как устроено и работает то, о чём вы спросили: {clean[:55]}."},
        {"speaker": "male", "cam": "pan_right", "badge": "ОСНОВНЫЕ ЭЛЕМЕНТЫ",
         "visual_en": f"Detailed flat vector 2D diagram showing key components of {clean}, clean geometric shapes, no text",
         "text": "Чтобы получить качественный результат, важно учитывать последовательность действий и базовые правила с самого первого этапа."},
        {"speaker": "male", "cam": "zoom_out", "badge": "ПРОЦЕСС В ДЕТАЛЯХ",
         "visual_en": f"Step by step flat vector 2D visual process of {clean}, vibrant modern illustration, no text",
         "text": "На втором этапе все элементы соединяются в единую систему, где каждый шаг напрямую влияет на финальное качество."},
        {"speaker": "male", "cam": "zoom_in", "badge": "ВАЖНЫЙ НЮАНС",
         "visual_en": f"Close up flat vector 2D illustration highlighting an important detail of {clean}, glowing accents, no text",
         "text": "Главный секрет кроется в внимании к мелочам: не спешите, контролируйте каждый этап и проверяйте промежуточный результат."},
        {"speaker": "male", "cam": "pan_left", "badge": "ИТОГОВЫЙ РЕЗУЛЬТАТ",
         "visual_en": f"Completed successful outcome of {clean} in polished flat vector 2D art style, warm atmosphere, no text",
         "text": "Следуя этим простым и понятным шагам, вы гарантированно получите отличный результат с первого раза."}
    ]


def fetch_flat_vector_art(visual_en, seed):
    prompt = f"{visual_en}, Kurzgesagt flat vector 2D illustration, clean solid colors, minimalist geometric shapes, vertical 9:16, no text, no watermark"
    url = "https://" + f"image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}?width=864&height=1620&seed={seed}&nologo=true&model=flux"
    try:
        r = requests.get(url, timeout=30)
        if r.status_code == 200 and len(r.content) > 6000:
            im = Image.open(io.BytesIO(r.content)).convert("RGB")
            return im.crop((0, 0, im.width, int(im.height * 0.92))).resize((864, 1536), Image.LANCZOS)
    except Exception:
        pass
    img = Image.new("RGB", (864, 1536), (20, 28, 54))
    d = ImageDraw.Draw(img)
    for y in range(1536):
        c = int(20 + (y / 1536) * 40)
        d.line([0, y, 864, y], fill=(c, c + 15, c + 50))
    return img

def make_scene_clip(sc, dur, idx):
    W, H = 720, 1280
    cam = sc.get("cam", "zoom_in")
    badge = sc.get("badge", "").strip()
    art = fetch_flat_vector_art(sc.get("visual_en", "2d flat vector scene"), 3030 + idx * 97)
    try: f_badge = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 25)
    except Exception: f_badge = ImageFont.load_default()

    def render_frame(t):
        prog = min(1.0, t / max(0.1, dur))
        ease = 0.5 - 0.5 * math.cos(prog * math.pi)
        if cam == "zoom_in": zoom, px = 1.0 + 0.14 * ease, 0.5
        elif cam == "zoom_out": zoom, px = 1.14 - 0.14 * ease, 0.5
        elif cam == "pan_right": zoom, px = 1.13, 0.15 + 0.70 * ease
        else: zoom, px = 1.13, 0.85 - 0.70 * ease
        cw, ch = int(W / zoom), int(H / zoom)
        frame = art.crop((int((864 - cw) * px), (1536 - ch) // 2, int((864 - cw) * px) + cw, (1536 - ch) // 2 + ch)).resize((W, H), Image.LANCZOS)
        fd = ImageDraw.Draw(frame)
        fd.rounded_rectangle([36, 985, W - 36, 1145], radius=22, fill=(14, 18, 30))
        if badge:
            bbox = fd.textbbox((0, 0), badge.upper(), font=f_badge)
            tw = (bbox[2] - bbox[0]) + 48
            fd.rounded_rectangle([W//2 - tw//2, 54, W//2 + tw//2, 104], radius=14, fill=(238, 226, 196), outline=(35, 35, 42), width=3)
            fd.text((W//2, 79), badge.upper(), fill=(25, 28, 34), font=f_badge, anchor="mm")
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
        if progress_cb: progress_cb(0, 1, 0, 1, "Сценарий", "Пишу подробный обучающий сценарий...")
        scenes = build_script(topic_text, prev_scenes, is_edit)
        tot = len(scenes)
        if progress_cb: progress_cb(1, tot, 1, tot, "Озвучка", f"Озвучиваю {tot} сцен единым дикторским голосом...")
        lines = [(sc.get("speaker", "male"), sc.get("text", "")) for sc in scenes]
        voice_wav, words, durs = build_voice_and_durations(lines, tmp)
        ass_path = os.path.join(tmp, "subs.ass")
        build_ass(words, ass_path)
        clips = []
        try:
            for i, (sc, dur) in enumerate(zip(scenes, durs), 1):
                wait_if_paused(ctrl_dict)
                if progress_cb: progress_cb(i, tot, i, tot, "Арт", f"Рисую иллюстрацию для сцены {i} из {tot}...")
                clips.append(make_scene_clip(sc, dur, i))
            wait_if_paused(ctrl_dict)
            total_vid_dur = sum(durs)
            silent_mp4 = os.path.join(tmp, "silent.mp4")
            if progress_cb: progress_cb(tot, tot, total_vid_dur, total_vid_dur, "Финал", f"Монтирую {tot} сцен ({int(total_vid_dur)} сек)...")
            concatenate_videoclips(clips, method="compose").write_videofile(silent_mp4, fps=24, codec="libx264", audio=False, logger=None)
            mux_final(silent_mp4, voice_wav, ass_path, out)
            return out, scenes, total_vid_dur
        finally:
            for c in clips:
                try: c.close()
                except Exception: pass

@st.cache_resource
def start_telegram_bot():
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
                    bot.reply_to(m, "Привет! Напиши любую тему или рецепт (например: «Как готовить блины», «Что если исчезнет интернет») — сделаю подробный ролик на 1–2 минуты!")

                @bot.message_handler(content_types=["text", "video", "photo", "document"])
                def handle_any(m):
                    cid = m.chat.id
                    sess = GLOBAL_SESSIONS.setdefault(cid, {"scenes": None, "ctrl": {"paused": False, "abort": False}, "working": False, "msg_id": None})
                    prompt_text = (m.caption or m.text or "").strip()
                    if not prompt_text:
                        bot.reply_to(m, "Мне мало материала! Пришлите сюжет или тему.")
                        return
                    low = prompt_text.lower()
                    has_new = any(w in low for w in ("тема", "сюжет", "рецепт", "готов", "пицц", "блин", "космос", "школ", "урок", "что если", "сделай", "анимац", "видео", "мульт", "истори"))
                    has_edit = any(w in low for w in ("измени", "исправь", "поменяй", "переделай", "добавь", "убери"))
                    is_edit = bool(sess["scenes"]) and (has_edit or not has_new)
                    if not is_edit and not is_meaningful_request(prompt_text):
                        bot.reply_to(m, "Мне мало материала! Пришлите сюжет или тему.")
                        return
                    if sess["working"]:
                        sess["ctrl"]["abort"] = True
                        time.sleep(1.2)
                    sess["ctrl"] = {"paused": False, "abort": False}
                    sess["working"] = True
                    st_msg = bot.reply_to(m, "🎬 Готовлю подробный сценарий и иллюстрации...\n⏱ Прошло: 0 мин 0 сек", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id

                    def worker():
                        with GEN_LOCK:
                            video_file = None
                            t_start = time.monotonic()
                            state = {"head": "📝 Пишу сценарий...", "det": "Продумываю шаги...", "done": False, "last": ""}
                            def push():
                                if state["done"]: return
                                el = int(time.monotonic() - t_start)
                                txt = f"{state['head']}\n⏱ Прошло: {el // 60} мин {el % 60} сек\n\n<i>{html.escape(state['det'])}</i>"
                                if txt != state["last"]:
                                    state["last"] = txt
                                    try: bot.edit_message_text(txt, cid, st_msg.message_id, parse_mode="HTML")
                                    except Exception: pass
                            def on_step(*args):
                                cur, tot, _, _, t_lbl, det = args[:6]
                                state["head"] = f"🎬 Монтаж {tot} сцен..." if str(t_lbl) == "Финал" else (f"🎨 Сцена {cur} из {tot}..." if cur > 0 else "📝 Пишу сценарий...")
                                state["det"] = str(det)
                                push()
                            try:
                                res = render_video_pipeline(prompt_text, cid, sess["scenes"], is_edit, on_step, sess["ctrl"])
                                state["done"] = True
                                video_file, sess["scenes"] = res[0], res[1]
                                total_el = int(time.monotonic() - t_start)
                                with open(video_file, "rb") as v:
                                    bot.send_video(cid, v, timeout=120, caption=f"✅ Готово! Длительность: {int(res[2])} сек (сделано за {total_el // 60} мин {total_el % 60} сек).")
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
