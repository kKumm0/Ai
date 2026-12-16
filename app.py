import os, re, json, time, math, html, random, tempfile, threading, urllib.request, telebot
import re

def build_script(topic_text, prev_scenes=None, is_edit=False):
    return build_smart_script(topic_text, prev_scenes, is_edit)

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
