import numpy as np
import os, re, json, time, math, html, asyncio, tempfile, threading, urllib.request, telebot
import streamlit as st
from animator import background, hero, prop, speak, pcm, music, encode

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
APP_URL = "https://" + "videoaiconsol.streamlit.app"
GEN_LOCK = threading.Lock()
GLOBAL_SESSIONS = {}
MEMORY_FILE = "learned_topics.json"

st.set_page_config(page_title="2D Анимация ИИ", page_icon="🎬")
st.title("🎬 Студия 2D-анимаций")
st.success("✅ Бот @VideoAI_free онлайн 24/7!")

def is_meaningful_request(text):
    clean = re.sub(r"[^а-яёa-z0-9\s]", " ", text.lower()).strip()
    stop_w = {"как", "сделать", "сделай", "анимацию", "анимация", "видео", "мульт", "мультик", "про", "о", "об", "тема", "сюжет", "что", "если", "напиши", "создай", "готовить", "приготовить"}
    words = [w for w in clean.split() if len(w) >= 2 and w not in stop_w]
    if not words: return False
    vowels = set("аеёиоуыэюяaeiouy")
    mash = ("аолы", "олыв", "фыва", "ывап", "вапр", "апро", "прол", "ролдж", "йцук", "цуке", "укен", "кенг", "ячсм", "чсми", "смит", "asdf", "qwer", "zxcv")
    for w in words:
        if any(m in w for m in mash) or not any(c in vowels for c in w): return False
        if re.search(r"(.)\1{2,}", w) or re.search(r"[бвгджзйклмнпрстфхцчшщ]{4,}", w) or re.search(r"[аеёиоуыэюя]{4,}", w): return False
    return True

def build_own_data(topic_text, prev_data=None, is_edit=False):
    t = topic_text.lower()
    clean = re.sub(r"(?:сделай\s+2[дd]\s+анимаци[юя]|сделай\s+анимаци[юя]|сделай\s+видео|как\s+готовить|как\s+приготовить|как\s+сделать|рецепт|тема\s*:|сюжет\s*:)", " ", topic_text, flags=re.I).strip() or "Советы"
    if is_edit and prev_data:
        extra = re.sub(r"^(?:измени|исправь|поменяй|переделай|добавь|убери)[:\s,-]*", "", topic_text, flags=re.I).strip()
        if extra: prev_data["scenes"][-1]["text"] += f" Важно: {extra}."
        return prev_data

    if any(w in t for w in ("лимон", "лайм", "мохито", "напиток", "сок", "морс", "компот", "чай")):
        return {"title": "ДОМАШНИЙ ЛИМОНАД", "scenes": [
            {"label": "КРЮЧОК", "place": "kitchen", "prop": "citrus", "mood": "happy", "text": "Хочешь сделать освежающий домашний лимонад за десять минут, как в лучшем кафе? Разберём точный рецепт!"},
            {"label": "ПРОДУКТЫ", "place": "kitchen", "prop": "citrus", "mood": "calm", "text": "Достаём три спелых лимона весом триста граммов, двадцать граммов свежей мяты, сто двадцать граммов сахара и литр газированной воды."},
            {"label": "ШАГ 1 · ЦЕДРА", "place": "kitchen", "prop": "citrus", "mood": "calm", "text": "Тщательно моем лимоны, снимаем тонкую жёлтую цедру без белой прослойки и разрезаем плоды пополам."},
            {"label": "ШАГ 2 · СИРОП", "place": "kitchen", "prop": "water", "mood": "calm", "text": "Заливаем сто двадцать граммов сахара и цедру двумястами миллилитрами горячей воды, размешиваем до растворения и остужаем."},
            {"label": "ШАГ 3 · ОТЖИМ СОКА", "place": "kitchen", "prop": "pitcher", "mood": "happy", "text": "Выжимаем сто восемьдесят миллилитров чистого лимонного сока в стеклянный кувшин, убирая все косточки."},
            {"label": "ШАГ 4 · МЯТА И ЛЁД", "place": "kitchen", "prop": "pitcher", "mood": "happy", "text": "Кладём в кувшин листья мяты, слегка приминаем их ложкой, засыпаем двести граммов льда и доливаем холодную воду."},
            {"label": "ИТОГ", "place": "kitchen", "prop": "pitcher", "mood": "happy", "text": "Аккуратно перемешиваем и разливаем по бокалам. Идеальный витаминный лимонад полностью готов!"}
        ]}
    if "блин" in t:
        return {"title": "ТОНКИЕ БЛИНЫ", "scenes": [
            {"label": "СЕКРЕТ БЛИНОВ", "place": "kitchen", "prop": "pancake", "mood": "happy", "text": "Разберём проверенный рецепт тонких кружевных блинов, которые никогда не рвутся и не прилипают к сковороде."},
            {"label": "ИНГРЕДИЕНТЫ", "place": "kitchen", "prop": "food", "mood": "calm", "text": "Берём два куриных яйца, пятьсот миллилитров тёплого молока, двести граммов муки, тридцать граммов сахара и три грамма соли."},
            {"label": "ШАГ 1 · ЗАМЕС", "place": "kitchen", "prop": "food", "mood": "calm", "text": "Взбиваем яйца с сахаром и солью, вливаем половину молока и просеиваем двести граммов муки, чтобы не было комочков."},
            {"label": "ШАГ 2 · ТЕКСТУРА", "place": "kitchen", "prop": "water", "mood": "calm", "text": "Доливаем оставшееся молоко, вводим две ложки растительного масла и оставляем тесто отдохнуть на пятнадцать минут."},
            {"label": "ШАГ 3 · ЖАРКА", "place": "kitchen", "prop": "pan", "mood": "happy", "text": "Выливаем половник теста на горячую сковороду и жарим по сорок секунд с каждой стороны до румяной корочки."},
            {"label": "ПОДАЧА", "place": "kitchen", "prop": "pancake", "mood": "happy", "text": "Складываем блины стопкой, смазываем сливочным маслом и подаём с ягодами или сметаной!"}
        ]}
    if any(w in t for w in ("готов", "рецепт", "еда", "кухн", "пицц", "суп", "салат", "омлет", "торт", "паст")):
        return {"title": clean.upper()[:24], "scenes": [
            {"label": "РЕЦЕПТ", "place": "kitchen", "prop": "food", "mood": "happy", "text": f"Разберём точный пошаговый рецепт блюда «{clean}» на две порции с выверенными пропорциями."},
            {"label": "ПРОДУКТЫ", "place": "kitchen", "prop": "food", "mood": "calm", "text": "Достаём триста граммов основного продукта, сто граммов свежих овощей, две столовые ложки масла и пять граммов соли."},
            {"label": "ШАГ 1 · ПОДГОТОВКА", "place": "kitchen", "prop": "pan", "mood": "calm", "text": "Очищаем и нарезаем ингредиенты ровными кусочками по полтора сантиметра, чтобы всё приготовилось одновременно."},
            {"label": "ШАГ 2 · ГОТОВКА", "place": "kitchen", "prop": "fire", "mood": "happy", "text": "Готовим двенадцать минут на умеренном огне, контролируя температуру до появления золотистой корочки."},
            {"label": "ПОДАЧА", "place": "kitchen", "prop": "food", "mood": "happy", "text": f"Выкладываем горячее блюдо «{clean}» на тарелку, украшаем свежей зеленью и подаём к столу!"}
        ]}
    if any(w in t for w in ("выжить", "спастись", "пожар", "лес", "пустын", "землетряс", "опасн", "чс")):
        pl = "forest" if "лес" in t else ("desert" if "пустын" in t else "city")
        return {"title": clean.upper()[:24], "scenes": [
            {"label": "ГЛАВНОЕ ПРАВИЛО", "place": pl, "prop": "warning", "mood": "scared", "text": f"Если вы оказались в ситуации «{clean}», главное правило — сохранять спокойствие и не тратить силы впустую."},
            {"label": "ШАГ 1 · БЕЗОПАСНОСТЬ", "place": pl, "prop": "home", "mood": "calm", "text": "Оцените обстановку вокруг, найдите безопасное укрытие и при первой возможности наберите единый номер экстренных служб сто двенадцать."},
            {"label": "ШАГ 2 · ВОДА И ТЕПЛО", "place": pl, "prop": "water", "mood": "calm", "text": "Берегите запасы чистой воды и защищайтесь от переохлаждения или перегрева подручными средствами."},
            {"label": "ШАГ 3 · СИГНАЛ", "place": pl, "prop": "radio", "mood": "happy", "text": "Оставайтесь на открытом заметном участке, экономьте заряд телефона и подавайте звуковые или световые сигналы спасателям."}
        ]}
    return {"title": clean.upper()[:24], "scenes": [
        {"label": "ВВЕДЕНИЕ", "place": "city", "prop": "warning", "mood": "happy", "text": f"Давайте подробно, наглядно и по шагам разберёмся в теме: {clean[:65]}."},
        {"label": "ШАГ 1 · ОСНОВА", "place": "room", "prop": "home", "mood": "calm", "text": "Любой сложный процесс начинается с базовых правил: если выделить главные элементы, картина сразу становится ясной."},
        {"label": "ШАГ 2 · МЕХАНИКА", "place": "city", "prop": "radio", "mood": "calm", "text": "На втором этапе все детали соединяются в единую систему, где каждое действие влияет на конечный результат."},
        {"label": "ВЫВОД", "place": "city", "prop": "happy" if False else "home", "mood": "happy", "text": f"Именно последовательный разбор помогает по-настоящему понять суть темы «{clean[:40]}»."}
    ]}

def run_pipeline(topic_text, uid, prev_data, is_edit, on_step, ctrl):
    out = f"video_{uid}.mp4"
    on_step(0, 1, "Сценарий", "Собираю пошаговый сценарий...")
    data = build_own_data(topic_text, prev_data, is_edit)
    tot = len(data["scenes"])
    with tempfile.TemporaryDirectory() as tmp:
        from pathlib import Path
        tdir = Path(tmp); scenes = []
        for i, s in enumerate(data["scenes"]):
            if ctrl.get("abort"): raise RuntimeError("ABORTED")
            on_step(i + 1, tot, "Озвучка", f"Озвучка {i + 1}/{tot}: {s['label']}")
            p = tdir / f"{i}.mp3"
            loop = asyncio.new_event_loop(); asyncio.set_event_loop(loop)
            words = loop.run_until_complete(speak(s["text"], p)); loop.close()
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
                bot = telebot.TeleBot(TG_TOKEN); bot.remove_webhook()
                @bot.message_handler(commands=["start"])
                def scmd(m): bot.reply_to(m, "Привет! Напиши тему или рецепт (например: «Сделай как готовить лимонад» или «Как выжить в лесу»)!")
                @bot.message_handler(content_types=["text", "video", "photo", "document"])
                def hany(m):
                    cid = m.chat.id
                    sess = GLOBAL_SESSIONS.setdefault(cid, {"data": None, "ctrl": {"paused": False, "abort": False}, "working": False, "msg_id": None})
                    pt = (m.caption or m.text or "").strip()
                    if not pt: return
                    low = pt.lower()
                    if any(w in low for w in ("стоп", "пауза", "остановись")) and len(low.split()) <= 3:
                        if sess["working"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = True
                            try: bot.edit_message_text("⏸ <b>Создание приостановлено.</b>\n<i>Напиши «Продолжи» или «Отмена».</i>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return
                    if any(w in low for w in ("продолжи", "дальше")) and len(low.split()) <= 3:
                        if sess["working"] and sess["ctrl"]["paused"] and sess["msg_id"]:
                            sess["ctrl"]["paused"] = False
                            try: bot.edit_message_text("▶️ <b>Продолжаю...</b>", cid, sess["msg_id"], parse_mode="HTML")
                            except Exception: pass
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return
                    if any(w in low for w in ("отмена", "отмени")) and len(low.split()) <= 3:
                        if sess["working"]:
                            sess["ctrl"]["abort"] = True; sess["ctrl"]["paused"] = False
                            try: bot.delete_message(cid, m.message_id)
                            except Exception: pass
                        return
                    is_edit = bool(sess["data"]) and any(w in low for w in ("измени", "исправь", "добавь", "переделай"))
                    if not is_edit and not is_meaningful_request(pt):
                        bot.reply_to(m, "Мне мало материала для того чтобы собрать мульт! Пришлите понятную тему или рецепт.")
                        return
                    if sess["working"]: sess["ctrl"]["abort"] = True; time.sleep(1.0)
                    sess["ctrl"] = {"paused": False, "abort": False}; sess["working"] = True
                    st_msg = bot.reply_to(m, "🎬 Запускаю студию...\n⏱ Прошло: 0 мин 0 сек | ⏳ Осталось: ~0 мин 30 сек\n\n<i>Анализирую тему...</i>", parse_mode="HTML")
                    sess["msg_id"] = st_msg.message_id
                    def worker():
                        with GEN_LOCK:
                            vf = None; ts = time.monotonic()
                            st_d = {"h": "📝 Пишу сценарий...", "d": "Продумываю шаги...", "r": 30, "done": False, "last": ""}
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
                                    if not sess["ctrl"]["paused"] and st_d["r"] > 0: st_d["r"] -= 1
                                    push()
                            threading.Thread(target=tick, daemon=True).start()
                            def on_s(c, tot, lbl, det):
                                st_d["h"] = f"🎙 Озвучка {c}/{tot}..." if lbl == "Озвучка" else (f"🎨 Отрисовка {c}/{tot}..." if c > 0 else "📝 Сценарий...")
                                st_d["r"] = max(5, (tot - c + 1) * 3); st_d["d"] = det; push()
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
