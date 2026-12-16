import os, re, json, time, math, html, random, tempfile, threading, urllib.request, telebot
import re

def generate_own_script(topic_text, prev_scenes=None, is_edit=False):
    t = topic_text.lower()
    if is_edit and prev_scenes:
        if any(w in t for w in ("короче", "сократи")):
            return prev_scenes[:max(4, len(prev_scenes) // 2)]
        extra = re.sub(r"^(?:измени|исправь|поменяй|переделай|добавь|убери)[:\s,-]*", "", topic_text, flags=re.I).strip()
        if extra:
            prev_scenes[-1]["text"] = f"{prev_scenes[-1]['text']} Уточнение: {extra}."
        return prev_scenes

    if any(w in t for w in ("лимонад", "мохито", "напиток", "сок", "компот", "морс", "чай", "смузи")):
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "lemonade_pitcher", "badge": "ДОМАШНИЙ ЛИМОНАД", "text": "Разберём точный рецепт освежающего домашнего лимонада на полтора литра."},
            {"speaker": "male", "cam": "pan_right", "art_type": "lemonade_ing", "badge": "ПРОПОРЦИИ", "text": "Берём четыре лимона, двадцать граммов мяты, сто двадцать граммов сахара, двести граммов льда и литр газировки."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "lemon_cut", "badge": "ШАГ 1 · ЦЕДРА И СОК", "text": "Снимаем с двух лимонов тонкую жёлтую цедру, а из всех четырёх выжимаем сто восемьдесят миллилитров сока."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "syrup_boil", "badge": "ШАГ 2 · СИРОП", "text": "Заливаем сто двадцать граммов сахара и цедру двумястами миллилитрами кипятка, размешиваем и остужаем десять минут."},
            {"speaker": "male", "cam": "pan_left", "art_type": "lemonade_pitcher", "badge": "ШАГ 3 · МЯТА И ЛЁД", "text": "В кувшин кладём мяту, слегка приминаем ложкой, добавляем дольки лимона и двести граммов льда."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "lemonade_pitcher", "badge": "ШАГ 4 · ГАЗИРОВКА", "text": "Вливаем остывший сироп, лимонный сок и доливаем литр холодной газированной воды."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "lemonade_pitcher", "badge": "ПОДАЧА", "text": "Аккуратно перемешиваем и разливаем по стаканам. Идеальный лимонад готов!"}
        ]

    if "блин" in t:
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "pancake_intro", "badge": "ТОНКИЕ БЛИНЫ", "text": "Разберём проверенный рецепт тонких кружевных блинов с точными пропорциями."},
            {"speaker": "male", "cam": "pan_right", "art_type": "ingredients_table", "badge": "ИНГРЕДИЕНТЫ", "text": "Берём два яйца, пятьсот миллилитров тёплого молока, двести граммов муки, тридцать граммов сахара и три грамма соли."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "bowl_whisk", "badge": "ШАГ 1 · ЯЙЦА", "text": "Взбиваем в миске два яйца с сахаром и солью одну минуту до лёгкой пенки."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "milk_pour", "badge": "ШАГ 2 · МОЛОКО", "text": "Вливаем двести пятьдесят миллилитров молока и перемешиваем, чтобы не было комочков."},
            {"speaker": "male", "cam": "pan_left", "art_type": "flour_sieve", "badge": "ШАГ 3 · МУКА", "text": "Просеиваем через сито двести граммов муки и замешиваем гладкое тесто."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "milk_pour", "badge": "ШАГ 4 · МАСЛО", "text": "Доливаем оставшиеся двести пятьдесят миллилитров молока и две ложки растительного масла."},
            {"speaker": "male", "cam": "zoom_out", "art_type": "timer_rest", "badge": "ШАГ 5 · ОТДЫХ", "text": "Оставляем тесто на пятнадцать минут, чтобы оно стало эластичным."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "frying_pan", "badge": "ШАГ 6 · ЖАРКА", "text": "На разогретую сковороду выливаем половник теста и распределяем по дну."},
            {"speaker": "male", "cam": "pan_right", "art_type": "flip_pancake", "badge": "ШАГ 7 · ПЕРЕВОРОТ", "text": "Через сорок секунд переворачиваем блин лопаткой и жарим ещё двадцать секунд."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "pancake_intro", "badge": "ПОДАЧА", "text": "Смазываем блины сливочным маслом и подаём с ягодами. Приятного аппетита!"}
        ]

    if "пицц" in t:
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "ingredients_table", "badge": "ДОМАШНЯЯ ПИЦЦА", "text": "Готовим хрустящую домашнюю пиццу диаметром тридцать сантиметров."},
            {"speaker": "male", "cam": "pan_right", "art_type": "flour_sieve", "badge": "ТЕСТО", "text": "Смешиваем двести пятьдесят граммов муки, сто пятьдесят миллилитров воды, пять граммов дрожжей, соль и ложку масла."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "timer_rest", "badge": "РАССТОЙКА", "text": "Замешиваем тесто семь минут и оставляем в тепле на сорок минут."},
            {"speaker": "male", "cam": "pan_left", "art_type": "lemon_cut", "badge": "НАЧИНКА", "text": "Нарезаем сто граммов колбасы, сто граммов томатов и натираем сто пятьдесят граммов моцареллы."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "frying_pan", "badge": "ВЫПЕЧКА", "text": "Смазываем основу томатным соусом, выкладываем начинку и печём десять минут при двухстах тридцати градусах."}
        ]

    if any(w in t for w in ("готов", "рецепт", "еда", "кухн", "суп", "салат", "омлет", "торт", "паст")):
        clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|рецепт|как\s+готовить)", " ", topic_text, flags=re.I).strip() or "блюдо"
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "ingredients_table", "badge": clean.upper()[:20], "text": f"Разберём точный рецепт блюда «{clean}» на две порции с выверенными пропорциями."},
            {"speaker": "male", "cam": "pan_right", "art_type": "lemon_cut", "badge": "ШАГ 1 · ПРОДУКТЫ", "text": "Берём триста граммов основного продукта, сто граммов овощей, две ложки масла и пять граммов соли."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "bowl_whisk", "badge": "ШАГ 2 · СМЕШИВАНИЕ", "text": "Соединяем нарезанные ингредиенты в миске и равномерно распределяем специи."},
            {"speaker": "male", "cam": "zoom_in", "art_type": "frying_pan", "badge": "ШАГ 3 · ГОТОВКА", "text": "Готовим двенадцать минут на среднем огне до румяной корочки и подаём к столу!"}
        ]

    if any(w in t for w in ("школ", "урок", "класс", "учител")):
        return [
            {"speaker": "male", "cam": "zoom_in", "art_type": "school_class", "badge": "НАЧАЛО УРОКА", "text": "Утренний звонок открывает учебный день: в классе готова зелёная доска, а на партах лежат тетради."},
            {"speaker": "male", "cam": "pan_right", "art_type": "school_class", "badge": "РАЗБОР ТЕМЫ", "text": "Сначала разбирается ключевое правило, а затем оно закрепляется на конкретных примерах."}
        ]

    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip()
    return [
        {"speaker": "male", "cam": "zoom_in", "art_type": "space_earth", "badge": clean.upper()[:20], "text": f"Давайте подробно и наглядно разберёмся в теме: {clean[:65]}."},
        {"speaker": "male", "cam": "pan_right", "art_type": "city_detailed", "badge": "МАСШТАБ", "text": "Посмотрим на то, как эта система взаимодействует с окружающим миром и повседневной жизнью."},
        {"speaker": "male", "cam": "zoom_out", "art_type": "school_class", "badge": "ДЕТАЛИ", "text": "Если разложить процесс на части, видно, как каждая мелкая деталь влияет на общий результат."},
        {"speaker": "male", "cam": "pan_left", "art_type": "space_earth", "badge": "ИТОГ", "text": f"Последовательный разбор помогает по-настоящему понять суть темы «{clean[:40]}»."}
    ]

import numpy as np
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
if not hasattr(Image, "ANTIALIAS"): Image.ANTIALIAS = Image.LANCZOS
from moviepy.editor import VideoClip, concatenate_videoclips
from voiceover import build_voice_and_durations, build_ass, mux_final
from sketch_bank import draw_rich_scene

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
APP_URL = "https://" + "videoaiconsol.streamlit.app"
GEN_LOCK = threading.Lock()
GLOBAL_SESSIONS = {}

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7!")

def is_meaningful_request(text):
    clean = re.sub(r"[^а-яёa-z0-9\s]", " ", text.lower()).strip()
    words = [w for w in clean.split() if len(w) >= 2]
    if len(words) < 2: return False
    vowels = set("аеёиоуыэюяaeiouy")
    valid = [w for w in words if any(c in vowels for c in w) and not re.search(r"(.)\1{3,}", w)]
    return len(valid) >= 2

def build_script(topic_text, prev_scenes=None, is_edit=False):
    return generate_own_script(topic_text, prev_scenes, is_edit)

def draw_kurzgesagt_vector_scene(art_type, BW=864, BH=1536):
    img = Image.new("RGB", (BW, BH), (246, 240, 226))
    d = ImageDraw.Draw(img)
    if art_type in ("pancake_intro", "ingredients_table", "bowl_whisk", "milk_pour", "flour_sieve", "timer_rest", "frying_pan", "flip_pancake"):
        d.rectangle([0, 0, BW, 880], fill=(248, 242, 228))
        d.rounded_rectangle([75, 175, 290, 410], radius=18, fill=(142, 205, 248), outline=(255, 255, 255), width=10)
        d.line([182, 175, 182, 410], fill=(255, 255, 255), width=7)
        d.line([75, 292, 290, 292], fill=(255, 255, 255), width=7)
        d.rectangle([450, 245, 785, 265], fill=(195, 135, 72))
        for j_i, j_col in enumerate([(235, 82, 75), (248, 195, 55), (75, 165, 238), (85, 195, 105)]):
            jx = 470 + j_i * 78
            d.rounded_rectangle([jx, 170, jx + 54, 245], radius=12, fill=j_col)
        d.rectangle([0, 880, BW, BH], fill=(208, 138, 68))
        d.rectangle([0, 880, BW, 896], fill=(230, 160, 88))
        if art_type == "pancake_intro":
            d.ellipse([175, 855, 689, 985], fill=(165, 102, 46))
            d.ellipse([185, 835, 679, 965], fill=(252, 252, 255), outline=(215, 220, 230), width=5)
            for layer in range(8):
                ly = 895 - layer * 16
                d.ellipse([235, ly - 24, 629, ly + 24], fill=(235, 168, 62), outline=(195, 128, 38), width=3)
            d.rounded_rectangle([395, 745, 469, 775], radius=6, fill=(255, 235, 115))
            for bx, by in [(345, 765), (505, 770), (425, 785)]:
                d.ellipse([bx - 18, by - 14, bx + 18, by + 14], fill=(225, 48, 62))
                d.ellipse([bx - 8, by - 18, bx + 8, by - 10], fill=(65, 180, 75))
        elif art_type == "ingredients_table":
            d.rounded_rectangle([180, 620, 290, 910], radius=24, fill=(245, 250, 255), outline=(180, 200, 220), width=5)
            d.rectangle([205, 575, 265, 620], fill=(75, 155, 235))
            d.rounded_rectangle([560, 650, 710, 910], radius=18, fill=(242, 228, 198), outline=(195, 175, 140), width=5)
            d.ellipse([365, 845, 425, 915], fill=(245, 215, 175))
            d.ellipse([435, 845, 495, 915], fill=(245, 215, 175))
        elif art_type in ("bowl_whisk", "milk_pour", "flour_sieve"):
            d.pieslice([260, 700, 604, 960], start=0, end=180, fill=(85, 155, 225), outline=(55, 115, 180), width=6)
            d.ellipse([265, 815, 599, 855], fill=(252, 232, 165))
            if art_type == "milk_pour":
                d.line([432, 520, 432, 830], fill=(255, 255, 255), width=24)
            elif art_type == "flour_sieve":
                d.rounded_rectangle([320, 640, 544, 675], radius=12, fill=(185, 195, 210))
                for sx in range(345, 525, 22): d.line([sx, 675, sx, 815], fill=(255, 252, 245), width=4)
            else:
                d.line([432, 830, 530, 610], fill=(165, 175, 190), width=12)
        elif art_type == "timer_rest":
            d.pieslice([180, 720, 460, 940], start=0, end=180, fill=(85, 155, 225))
            d.ellipse([510, 690, 710, 890], fill=(255, 255, 255), outline=(55, 65, 80), width=8)
            d.pieslice([525, 705, 695, 875], start=270, end=360, fill=(245, 115, 65))
        else:
            d.rectangle([220, 860, 610, 940], fill=(65, 72, 85))
            d.rectangle([230, 800, 600, 845], fill=(45, 50, 60))
            d.rounded_rectangle([600, 795, 760, 820], radius=12, fill=(45, 50, 60))
            by_off = -110 if art_type == "flip_pancake" else 0
            d.ellipse([255, 795 + by_off, 575, 830 + by_off], fill=(238, 172, 65), outline=(195, 125, 35), width=4)
    elif art_type == "school_class":
        d.rectangle([0, 0, BW, 980], fill=(236, 242, 232))
        d.rectangle([0, 980, BW, BH], fill=(188, 148, 95))
        d.rounded_rectangle([140, 210, 724, 540], radius=16, fill=(36, 92, 62), outline=(145, 95, 50), width=12)
        d.line([200, 290, 450, 290], fill=(240, 248, 240), width=5)
        d.line([200, 350, 560, 350], fill=(240, 248, 240), width=5)
        d.rectangle([200, 820, 664, 855], fill=(215, 155, 85))
    else:
        d.rectangle([0, 0, BW, BH], fill=(16, 22, 46))
        rng = random.Random(42)
        for _ in range(85):
            sx, sy, sr = rng.randint(20, 840), rng.randint(40, 1100), rng.randint(2, 5)
            d.ellipse([sx, sy, sx + sr, sy + sr], fill=(225, 238, 255))
        d.ellipse([232, 420, 632, 820], fill=(35, 115, 215), outline=(75, 165, 250), width=12)
        d.ellipse([310, 490, 440, 610], fill=(75, 185, 95))
        d.ellipse([450, 580, 570, 710], fill=(75, 185, 95))
    return img

def make_scene_clip(sc, dur, idx):
    W, H = 720, 1280
    cam, badge, art_type = sc.get("cam", "zoom_in"), sc.get("badge", "").strip(), sc.get("art_type", "pancake_intro")
    try: f_badge = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 25)
    except Exception: f_badge = ImageFont.load_default()
    def render_frame(t):
        art = draw_rich_scene(art_type, t, dur)
        prog = min(1.0, t / max(0.1, dur))
        ease = 0.5 - 0.5 * math.cos(prog * math.pi)
        if cam == "zoom_in": zoom, px = 1.0 + 0.14 * ease, 0.5
        elif cam == "zoom_out": zoom, px = 1.14 - 0.14 * ease, 0.5
        elif cam == "pan_right": zoom, px = 1.13, 0.15 + 0.70 * ease
        else: zoom, px = 1.13, 0.85 - 0.70 * ease
        cw, ch = int(W / zoom), int(H / zoom)
        frame = art.crop((int((864 - cw) * px), (1536 - ch) // 2, int((864 - cw) * px) + cw, (1536 - ch) // 2 + ch)).resize((W, H), Image.LANCZOS)
        fd = ImageDraw.Draw(frame)
        fd.rounded_rectangle([32, 995, W - 32, 1135], radius=22, fill=(14, 18, 30), outline=(55, 65, 88), width=3)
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
        if progress_cb: progress_cb(0, 1, 0, 1, "Сценарий", "Пишу подробный пошаговый сценарий...")
        scenes = build_script(topic_text, prev_scenes, is_edit)
        tot = len(scenes)
        lines = [(sc.get("speaker", "male"), sc.get("text", ""), sc.get("badge", f"Сцена {k}")) for k, sc in enumerate(scenes, 1)]
        def on_v(c, t_v, msg):
            wait_if_paused(ctrl_dict)
            if progress_cb: progress_cb(c, t_v, c, t_v, "Озвучка", msg)
        voice_wav, words, durs = build_voice_and_durations(lines, tmp, on_v)
        ass_path = os.path.join(tmp, "subs.ass")
        build_ass(words, ass_path)
        clips = []
        try:
            for i, (sc, dur) in enumerate(zip(scenes, durs), 1):
                wait_if_paused(ctrl_dict)
                if progress_cb: progress_cb(i, tot, i, tot, "Арт", f"Сцена {i}/{tot}: {sc.get('badge', 'Отрисовка')} — {sc.get('text', '')[:42]}...")
                clips.append(make_scene_clip(sc, dur, i))
            wait_if_paused(ctrl_dict)
            total_vid_dur = sum(durs)
            silent_mp4 = os.path.join(tmp, "silent.mp4")
            if progress_cb: progress_cb(tot, tot, total_vid_dur, total_vid_dur, "Финал", f"Монтирую {tot} сцен ({int(total_vid_dur)} сек) и накладываю субтитры...")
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
                    bot.reply_to(m, "Привет! Напиши любую тему или рецепт (например: «Как готовить блины») — сделаю подробный 2D-ролик с правильными ударениями и живым таймером!")
                @bot.message_handler(content_types=["text", "video", "photo", "document"])
                def handle_any(m):
                    cid = m.chat.id
                    sess = GLOBAL_SESSIONS.setdefault(cid, {"scenes": None, "ctrl": {"paused": False, "abort": False}, "working": False, "msg_id": None})
                    prompt_text = (m.caption or m.text or "").strip()
                    if not prompt_text:
                        bot.reply_to(m, "Мне мало материала! Пришлите сюжет или тему.")
                        return
                    low = prompt_text.lower()
                    if any(w in low for w in ("стоп", "остановись", "останови", "пауза", "подожди")) and len(low.split()) <= 4:
                        if sess["working"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = True
                            try: bot.edit_message_text("⏸ <b>Создание приостановлено.</b>\n<i>Напиши «Продолжи» или «Отмена».</i>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return
                    if any(w in low for w in ("продолжи", "продолжай", "возобнови", "дальше")) and len(low.split()) <= 4:
                        if sess["working"] and sess["ctrl"]["paused"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = False
                            try: bot.edit_message_text("▶️ <b>Продолжаю создание...</b>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return
                    if any(w in low for w in ("отмена", "отмени", "сброс")) and len(low.split()) <= 3:
                        if sess["working"]:
                            sess["ctrl"]["abort"] = True; sess["ctrl"]["paused"] = False
                            if sess["msg_id"]:
                                try: bot.edit_message_text("🛑 <b>Создание остановлено.</b>", cid, sess["msg_id"], parse_mode="HTML")
                                except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return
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
                    st_msg = bot.reply_to(m, "🎬 Запускаю студию...\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~0 мин 45 сек\n\n<i>Анализирую тему...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id
                    def worker():
                        with GEN_LOCK:
                            video_file = None
                            t_start = time.monotonic()
                            state = {"head": "📝 Пишу сценарий...", "det": "Продумываю шаги...", "rem": 45, "done": False, "last": ""}
                            def push():
                                if state["done"] or sess["ctrl"]["paused"]: return
                                el = int(time.monotonic() - t_start)
                                rem = max(0, state["rem"])
                                txt = f"{state['head']}\n⏱ Прошло: {el // 60} мин {el % 60} сек | ⏳ Осталось: ~{rem // 60} мин {rem % 60} сек\n\n<i>{html.escape(state['det'])}</i>"
                                if txt != state["last"]:
                                    state["last"] = txt
                                    try: bot.edit_message_text(txt, cid, st_msg.message_id, parse_mode="HTML")
                                    except Exception: pass
                            def ticker():
                                while not state["done"] and not sess["ctrl"]["abort"]:
                                    time.sleep(1.0)
                                    if not sess["ctrl"]["paused"] and state["rem"] > 0: state["rem"] -= 1
                                    push()
                            threading.Thread(target=ticker, daemon=True).start()
                            def on_step(*args):
                                cur, tot, done_m, _, t_lbl, det = args[:6]
                                lbl = str(t_lbl)
                                if lbl == "Финал":
                                    state["rem"] = max(8, int(done_m * 0.45))
                                    state["head"] = f"🎬 Финальный монтаж {tot} сцен + субтитры..."
                                elif lbl == "Озвучка":
                                    state["rem"] = max(12, tot * 2 + (tot - cur))
                                    state["head"] = f"🎙 Озвучка {cur} из {tot}..."
                                elif cur == 0:
                                    state["head"] = "📝 Пишу подробный сценарий..."
                                else:
                                    state["rem"] = max(6, (tot - cur + 1) * 2 + 8)
                                    state["head"] = f"🎨 Отрисовка сцены {cur} из {tot}..."
                                state["det"] = str(det)
                                push()
                            try:
                                res = render_video_pipeline(prompt_text, cid, sess["scenes"], is_edit, on_step, sess["ctrl"])
                                state["done"] = True
                                video_file, sess["scenes"] = res[0], res[1]
                                total_el = int(time.monotonic() - t_start)
                                try: bot.edit_message_text("📤 Отправляю готовое видео...", cid, st_msg.message_id)
                                except Exception: pass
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
