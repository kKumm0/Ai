import os, re, json, time, math, html, asyncio, tempfile, threading, urllib.request, telebot
import numpy as np
import streamlit as st
from animator import speak, pcm, music, encode

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
APP_URL = "https://" + "videoaiconsol.streamlit.app"
GEN_LOCK = threading.Lock()
GLOBAL_SESSIONS = {}

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7!")

def is_meaningful_request(text):
    clean = re.sub(r"[^а-яёa-z0-9\s]", " ", text.lower()).strip()
    stop_w = {"как", "сделать", "сделай", "анимацию", "анимация", "видео", "мульт", "мультик", "про", "о", "об", "тема", "сюжет", "что", "если", "напиши", "создай", "готовить", "приготовить", "выжить", "при", "атаке", "атака"}
    words = [w for w in clean.split() if len(w) >= 2 and w not in stop_w]
    if not words: return False
    vowels = set("аеёиоуыэюяaeiouy")
    bad = ("авжо", "уорщ", "кака", "аолы", "олыв", "фыва", "ывап", "вапр", "апро", "прол", "ролдж", "йцук", "цуке", "укен", "кенг", "ячсм", "чсми", "asdf", "qwer", "zxcv")
    known_abbr = {"бпла", "мчс", "дтп", "чп", "чс", "пво"}
    for w in words:
        if w in known_abbr: continue
        if any(b in w for b in bad): return False
        v_cnt = sum(1 for c in w if c in vowels)
        c_cnt = len(w) - v_cnt
        if v_cnt == 0 or (len(w) >= 4 and c_cnt / max(1, v_cnt) > 3.5): return False
        if re.search(r"(.)\1{2,}", w) or re.search(r"[бвгджзйклмнпрстфхцчшщ]{4,}", w) or re.search(r"[аеёиоуыэюя]{4,}", w): return False
    return True

def build_own_data(topic_text, prev_data=None, is_edit=False):
    t = topic_text.lower()
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|как\s+готовить|как\s+приготовить|как\s+сделать|рецепт|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip() or "Советы"
    if is_edit and prev_data:
        extra = re.sub(r"^(?:измени|исправь|поменяй|переделай|добавь|убери)[:\s,-]*", "", topic_text, flags=re.I).strip()
        if extra: prev_data["scenes"][-1]["text"] += f" Важно: {extra}."
        return prev_data

    # 1. РЕАЛЬНЫЕ ПОШАГОВЫЕ ИНСТРУКЦИИ: КАК ВЫЖИТЬ ПРИ АТАКЕ БПЛА / ДРОНОВ
    if any(w in t for w in ("бпла", "дрон", "беспилотник", "воздушн", "тревог")):
        return {"title": "ВЫЖИТЬ ПРИ АТАКЕ БПЛА", "scenes": [
            {"label": "ОБНАРУЖЕНИЕ", "place": "city", "action": "uav_fly", "pose": "stand", "mood": "scared",
             "text": "Вы слышите характерное жужжание мотора в небе и видите силуэт БПЛА! Счёт идёт на секунды — действовать нужно мгновенно."},
            {"label": "ШАГ 1 · ПАДАЙ НА ЗЕМЛЮ", "place": "city", "action": "wall_cover", "pose": "duck", "mood": "scared",
             "text": "Если вы на улице: не бегите и не снимайте на телефон! Сразу падайте на землю за бетонный бордюр, в канаву или подземный переход и накройте голову руками."},
            {"label": "ШАГ 2 · ПРАВИЛО ДВУХ СТЕН", "place": "shelter", "action": "", "pose": "duck", "mood": "calm",
             "text": "Если вы дома: немедленно отойдите от окон! Перейдите в коридор или ванную — между вами и улицей должно быть минимум две глухие стены."},
            {"label": "ШАГ 3 · НИКАКОГО ЛИФТА", "place": "shelter", "action": "", "pose": "stand", "mood": "calm",
             "text": "Никогда не пользуйтесь лифтом — при отключении электричества вы окажетесь в ловушке. Спускайтесь в подвал только по лестнице."},
            {"label": "ШАГ 4 · ВЫЗОВ СПАСАТЕЛЕЙ", "place": "shelter", "action": "phone_112", "pose": "stand", "mood": "happy",
             "text": "Не подходите к обломкам упавшего аппарата — внутри может быть взрывчатка. Отойдите на сто метров и позвоните в службу сто двенадцать!"}
        ]}

    # 2. РЕЦЕПТ ЛИМОНАДА (ПОКАЗЫВАЕТСЯ И РАССКАЗЫВАЕТСЯ ПО ШАГАМ)
    if any(w in t for w in ("лимон", "лайм", "мохито", "напиток", "сок", "морс")):
        return {"title": "ДОМАШНИЙ ЛИМОНАД", "scenes": [
            {"label": "ЗАДАЧА", "place": "kitchen", "action": "citrus_pitcher", "pose": "stand", "mood": "happy",
             "text": "Берём три спелых лимона, пучок мяты, сто двадцать граммов сахара и литр холодной воды — сейчас сделаем настоящий лимонад!"},
            {"label": "ШАГ 1 · ЦЕДРА И СОК", "place": "kitchen", "action": "citrus_pitcher", "pose": "stand", "mood": "calm",
             "text": "Срезаем с двух лимонов тонкую жёлтую цедру, а из всех трёх выжимаем сто восемьдесят миллилитров чистого сока без косточек."},
            {"label": "ШАГ 2 · СИРОП И ЛЁД", "place": "kitchen", "action": "citrus_pitcher", "pose": "stand", "mood": "happy",
             "text": "Растворяем сахар с цедрой в горячей воде, остужаем, переливаем в кувшин со льдом и мятой, доливаем газировку и перемешиваем!"}
        ]}

    # 3. РЕЦЕПТ БЛИНОВ
    if "блин" in t:
        return {"title": "ТОНКИЕ БЛИНЫ", "scenes": [
            {"label": "ПРОДУКТЫ", "place": "kitchen", "action": "pancake_pan", "pose": "stand", "mood": "happy",
             "text": "Берём два яйца, пол-литра тёплого молока, двести граммов муки, тридцать граммов сахара и щепотку соли."},
            {"label": "ШАГ 1 · ТЕСТО БЕЗ КОМКОВ", "place": "kitchen", "action": "pancake_pan", "pose": "stand", "mood": "calm",
             "text": "Взбиваем яйца с сахаром, вливаем половину молока, просеиваем муку, затем доливаем остальное молоко и две ложки масла."},
            {"label": "ШАГ 2 · ЖАРКА НА СКОВОРОДЕ", "place": "kitchen", "action": "pancake_pan", "pose": "stand", "mood": "happy",
             "text": "Выливаем половник теста на раскалённую сковороду, жарим сорок секунд до кружевных краёв и переворачиваем лопаткой!"}
        ]}

    # 4. ЛЮБОЕ ДРУГОЕ ВЫЖИВАНИЕ (ЛЕС, ПОЖАР, ЗЕМЛЕТРЯСЕНИЕ)
    if any(w in t for w in ("выжить", "спастись", "пожар", "лес", "землетряс", "опасн", "чс")):
        pl = "forest" if "лес" in t else "shelter"
        return {"title": clean.upper()[:24], "scenes": [
            {"label": "ОПАСНОСТЬ", "place": pl, "action": "wall_cover", "pose": "duck", "mood": "scared",
             "text": f"Вы попали в ситуацию «{clean}»! Первым делом остановитесь, пригнитесь в безопасном месте и оцените источник угрозы."},
            {"label": "ШАГ 1 · УКРЫТИЕ", "place": pl, "action": "wall_cover", "pose": "duck", "mood": "calm",
             "text": "Укройтесь за капитальной преградой или под плотным навесом, защитите дыхательные пути тканью и не поддавайтесь панике."},
            {"label": "ШАГ 2 · СВЯЗЬ 112", "place": pl, "action": "phone_112", "pose": "stand", "mood": "happy",
             "text": "Наберите номер экстренных служб сто двенадцать, назовите точные ориентиры и оставайтесь на безопасной точке до прибытия помощи!"}
        ]}

    # 5. ОСТАЛЬНЫЕ ОСМЫСЛЕННЫЕ ТЕМЫ
    return {"title": clean.upper()[:24], "scenes": [
        {"label": "КАК ЭТО ПРОИСХОДИТ", "place": "city", "action": "", "pose": "stand", "mood": "happy",
         "text": f"Смотрим на практике, как устроен процесс «{clean[:55]}»: сначала формируется основа и запускается главный механизм."},
        {"label": "ШАГ 1 · ДЕЙСТВИЕ", "place": "kitchen", "action": "", "pose": "stand", "mood": "calm",
         "text": "На каждом этапе элементы соединяются в чёткой последовательности, где одно действие сразу запускает следующее."},
        {"label": "РЕЗУЛЬТАТ", "place": "city", "action": "", "pose": "stand", "mood": "happy",
         "text": f"Именно такая пошаговая работа приводит к точному результату в теме «{clean[:40]}»!"}
    ]}

def run_pipeline(topic_text, uid, prev_data, is_edit, on_step, ctrl):
    out = f"video_{uid}.mp4"
    on_step(0, 1, "Сценарий", "Строю пошаговое действие...")
    data = build_own_data(topic_text, prev_data, is_edit)
    tot = len(data["scenes"])
    with tempfile.TemporaryDirectory() as tmp:
        from pathlib import Path
        tdir = Path(tmp); scenes = []
        for i, s in enumerate(data["scenes"]):
            while ctrl.get("paused") and not ctrl.get("abort"): time.sleep(0.05)
            if ctrl.get("abort"): raise RuntimeError("ABORTED")
            on_step(i + 1, tot, "Озвучка", f"Озвучка {i + 1}/{tot}: {s['label']}")
            p = tdir / f"{i}.mp3"
            loop = asyncio.new_event_loop(); asyncio.set_event_loop(loop)
            words = loop.run_until_complete(speak(s["text"], p, mood=s.get("mood", "calm"))); loop.close()
            a = np.concatenate([pcm(p), np.zeros(int(.35 * 44100), np.float32)])
            n = math.ceil(len(a) / 44100 * 18); a = np.pad(a, (0, int(n / 18 * 44100) - len(a)))
            scenes.append((s, words, a, n))
        audio = np.concatenate([x[2] for x in scenes]); audio = np.clip(audio + music(len(audio)), -1, 1)
        import wave
        with wave.open(str(tdir / "a.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes((audio * 32767).astype(np.int16).tobytes())
        encode(data, scenes, tdir / "a.wav", out, on_step, ctrl)
    return out, data, len(audio) / 44100

@st.cache_resource
def start_telegram_bot():
    def _ka():
        while True:
            time.sleep(240)
            try: urllib.request.urlopen(APP_URL, timeout=10)
            except Exception: pass
    threading.Thread(target=_ka, daemon=True).start()
    def _poll():
        while True:
            try:
                bot = telebot.TeleBot(TG_TOKEN, threaded=True, num_threads=4)
                bot.remove_webhook()
                @bot.message_handler(commands=["start"])
                def scmd(m): bot.reply_to(m, "Привет! Напиши понятную тему (например: «Как выжить при атаке БПЛА», «Как сделать лимонад»)!")
                @bot.message_handler(content_types=["text", "video", "photo", "document"])
                def hany(m):
                    cid = m.chat.id
                    sess = GLOBAL_SESSIONS.setdefault(cid, {"data": None, "ctrl": {"paused": False, "abort": False}, "working": False, "msg_id": None})
                    pt = (m.caption or m.text or "").strip()
                    if not pt: return
                    low = re.sub(r"[^а-яёa-z0-9\s]", "", pt.lower()).strip()
                    if low in ("стоп", "пауза", "остановись", "останови", "подожди"):
                        if sess["working"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = True
                            try: bot.edit_message_text("⏸ <b>Создание приостановлено.</b>\n<i>Напиши «Продолжи» или «Отмена».</i>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        else: bot.reply_to(m, "Сейчас ничего не создаётся.")
                        return
                    if low in ("продолжи", "продолжай", "дальше", "возобнови"):
                        if sess["working"] and sess["ctrl"]["paused"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = False
                            try: bot.edit_message_text("▶️ <b>Продолжаю...</b>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return
                    if low in ("отмена", "отмени", "сброс"):
                        if sess["working"]:
                            sess["ctrl"]["abort"] = True; sess["ctrl"]["paused"] = False
                            if sess["msg_id"]:
                                try: bot.edit_message_text("🛑 <b>Создание остановлено.</b>", cid, sess["msg_id"], parse_mode="HTML")
                                except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return
                    is_edit = bool(sess["data"]) and any(w in low for w in ("измени", "исправь", "добавь", "переделай"))
                    if not is_edit and not is_meaningful_request(pt):
                        bot.reply_to(m, "Мне мало материала или запрос непонятен! Пришлите осмысленную тему (например: «Как выжить при атаке БПЛА» или «Рецепт лимонада»).")
                        return
                    if sess["working"]: sess["ctrl"]["abort"] = True; time.sleep(0.5)
                    sess["ctrl"] = {"paused": False, "abort": False}; sess["working"] = True
                    st_msg = bot.reply_to(m, "🎬 Запускаю студию...\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~0 мин 25 сек\n\n<i>Анализирую тему...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id
                    def worker():
                        with GEN_LOCK:
                            vf = None; ts = time.monotonic()
                            st_d = {"h": "📝 Пишу сценарий...", "d": "Продумываю действия...", "r": 25, "done": False, "last": ""}
                            def push():
                                if st_d["done"] or sess["ctrl"]["paused"]: return
                                el = int(time.monotonic() - ts); rem = max(0, st_d["r"])
                                txt = f"{st_d['h']}\n⏱ Прошло: {el // 60} мин {el % 60} сек | ⏳ Осталось: ~{rem // 60} мин {rem % 60} сек\n\n<i>{html.escape(st_d['d'])}</i>"
                                if txt != st_d["last"]:
                                    st_d["last"] = txt
                                    try: bot.edit_message_text(txt, cid, st_msg.message_id, parse_mode="HTML")
                                    except Exception: pass
                            def tick():
                                while not st_d["done"] and not sess["ctrl"]["abort"]:
                                    time.sleep(1.0)
                                    if not sess["ctrl"]["paused"]:
                                        if st_d["r"] > 1:
                                            st_d["r"] -= 1
                                        else:
                                            # Если таймер дошёл до нуля, динамически корректируем оценку, не замирая на 0
                                            st_d["r"] = 12
                                    push()
                            threading.Thread(target=tick, daemon=True).start()
                            def on_s(c, tot, lbl, det):
                                st_d["h"] = "🧠 Рассуждаю над темой..." if lbl == "Рассуждение" else (f"🎙 Озвучка {c}/{tot}..." if lbl == "Озвучка" else f"🎨 Отрисовка {c}/{tot}...")
                                st_d["r"] = max(4, (tot - c + 1) * 2); st_d["d"] = det; push()
                            try:
                                vf, sess["data"], dur = run_pipeline(pt, cid, sess["data"], is_edit, on_s, sess["ctrl"])
                                st_d["done"] = True; el = int(time.monotonic() - ts)
                                with open(vf, "rb") as v:
                                    bot.send_video(cid, v, timeout=120, caption=f"✅ Готово! Длительность: {int(dur)} сек (сделано за {el // 60} мин {el % 60} сек).")
                                try: bot.delete_message(cid, st_msg.message_id)
                                except Exception: pass
                            except Exception as e:
                                st_d["done"] = True
                                if "ABORTED" not in str(e):
                                    try: bot.edit_message_text(f"❌ Ошибка: {e}", cid, st_msg.message_id)
                                    except Exception: pass
                            finally:
                                st_d["done"] = True; sess["working"] = False; sess["msg_id"] = None
                                if vf and os.path.exists(vf): os.remove(vf)
                    threading.Thread(target=worker, daemon=True).start()
                bot.polling(none_stop=True, timeout=30)
            except Exception: time.sleep(3)
    threading.Thread(target=_poll, daemon=True).start()
    return True

start_telegram_bot()
st.info("Бот @VideoAI_free работает 24/7 в Telegram.")
