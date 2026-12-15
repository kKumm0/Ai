import os, re, asyncio, textwrap, random, edge_tts
import streamlit as st
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

st.set_page_config(page_title="2D Видео ИИ", page_icon="🎬")
st.title("🎬 Генератор 2D-анимаций (без ключей)")

def parse_script_offline(topic_text):
    lines = [l.strip() for l in topic_text.splitlines() if l.strip()]
    theme = ""
    for l in lines:
        if l.lower().startswith("тема"):
            theme = re.sub(r"^тема[:\s-]*", "", l, flags=re.I).strip()
            break
    if not theme and lines:
        theme = re.sub(r"^сделай\s+2[дd]\s+анимаци[юя][:\s-]*", "", lines[0], flags=re.I).strip()

    raw_nums = re.findall(r"(?:через\s+)?(\d+)(?:\s*(минут\w*|мин|час\w*|дн\w*|день))?", topic_text, flags=re.I)
    timings = []
    last_unit = "минут"
    for num, unit in raw_nums:
        if num == "2" and not unit:
            continue
        if unit:
            u_low = unit.lower()
            if u_low.startswith("мин"): last_unit = "минут"
            elif u_low.startswith("час"): last_unit = "часов"
            elif u_low.startswith("д"): last_unit = "дней"
        elif not timings:
            continue
        n_int = int(num)
        u_word = last_unit
        if last_unit == "минут":
            u_word = "минуту" if n_int % 10 == 1 and n_int != 11 else ("минуты" if 2 <= n_int % 10 <= 4 and not 12 <= n_int <= 14 else "минут")
        elif last_unit == "часов":
            u_word = "час" if n_int % 10 == 1 and n_int != 11 else ("часа" if 2 <= n_int % 10 <= 4 and not 12 <= n_int <= 14 else "часов")
        elif last_unit == "дней":
            u_word = "день" if n_int % 10 == 1 and n_int != 11 else ("дня" if 2 <= n_int % 10 <= 4 and not 12 <= n_int <= 14 else "дней")
        label = f"Через {n_int} {u_word}"
        if label not in timings:
            timings.append(label)

    if len(timings) < 2:
        timings = ["Начало", "Через 10 минут", "Через 1 час", "Через 6 часов", "Через 24 часа", "Через 7 дней"]

    bgs = ["room", "meteor", "city_fire", "bunker", "camp", "day_camp"]
    t_egor = [
        f"Ситуация критическая: {theme}. Первым делом проверяем запасы и закрываем окна и двери!",
        "Не паникуем! Срочно собираем тревожный рюкзак: документы, фонарик, аптечку и фильтры.",
        "Выходить на открытую местность опасно. Ищем надёжное укрытие подальше от разрушений.",
        "Главное сейчас — экономить силы и следить за обстановкой вокруг, чтобы не попасть в беду."
    ]
    t_liza = [
        "Я уже проверяю запасы еды и ищу безопасный маршрут, куда можно выбраться при необходимости!",
        "Посмотри, что творится снаружи! Нужно действовать строго по плану и держаться вместе.",
        "Если правильно распределить ресурсы и не тратить энергию зря, мы точно продержимся!",
        "Самое страшное позади, но расслабляться рано — обустраиваем наш базовый лагерь."
    ]

    scenes = []
    for i, t_lbl in enumerate(timings):
        is_egor = (i % 2 == 0)
        speaker = "Егор" if is_egor else "Лиза"
        bg = bgs[min(i, len(bgs) - 1)]
        if i == 0:
            txt = f"{t_lbl}. {theme} — ситуация развивается стремительно, срочно начинаем действовать!"
        elif i == len(timings) - 1:
            txt = f"{t_lbl}. Благодаря чёткому плану выживания мы адаптировались и смогли пережить этот кризис!"
        else:
            pool = t_egor if is_egor else t_liza
            txt = f"{t_lbl}. " + pool[i % len(pool)]
        scenes.append({"time": t_lbl, "bg": bg, "speaker": speaker, "text": txt})
    return scenes

def draw_2d_scene(out_path, bg_type, time_label, speaker, subtitle):
    W, H = 720, 1280
    palettes = {
        "meteor": ((45, 15, 25), (120, 35, 20)),
        "city_fire": ((35, 20, 15), (160, 65, 20)),
        "room": ((215, 200, 175), (140, 110, 80)),
        "bunker": ((25, 30, 45), (50, 55, 75)),
        "camp": ((15, 20, 45), (30, 40, 70)),
        "day_camp": ((135, 195, 230), (95, 155, 85)),
    }
    top_c, bot_c = palettes.get(bg_type, ((30, 35, 55), (60, 70, 100)))
    img = Image.new("RGB", (W, H), top_c)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 820, W, H], fill=bot_c)
    if bg_type in ("meteor", "city_fire"):
        for x in range(20, W, 110):
            bh = random.randint(180, 340)
            d.rectangle([x, 820 - bh, x + 90, 820], fill=(20, 15, 20))
        if bg_type == "meteor":
            d.line([60, 60, 240, 300], fill=(240, 130, 40), width=28)
            d.ellipse([190, 250, 290, 350], fill=(255, 200, 50), outline=(0, 0, 0), width=5)
        else:
            for fx in (160, 360, 560):
                d.polygon([(fx, 520), (fx - 45, 680), (fx + 45, 680)], fill=(255, 140, 30))
    elif bg_type == "room":
        d.rectangle([220, 220, 500, 520], fill=(20, 25, 45), outline=(40, 30, 20), width=10)
        d.line([360, 220, 360, 520], fill=(40, 30, 20), width=8)
        d.line([220, 370, 500, 370], fill=(40, 30, 20), width=8)
    elif bg_type in ("camp", "day_camp"):
        d.polygon([(180, 560), (60, 820), (300, 820)], fill=(210, 140, 50), outline=(0, 0, 0), width=5)
        if bg_type == "camp":
            d.polygon([(540, 600), (480, 820), (600, 820)], fill=(255, 120, 20))
    d.rounded_rectangle([150, 680, 290, 860], radius=30, fill=(40, 100, 220), outline=(0, 0, 0), width=5)
    d.ellipse([155, 530, 285, 670], fill=(245, 205, 175), outline=(0, 0, 0), width=5)
    d.polygon([(155, 560), (175, 500), (200, 545), (220, 495), (245, 545), (270, 505), (285, 560)], fill=(110, 70, 40), outline=(0, 0, 0))
    for ex in (195, 245):
        d.ellipse([ex - 16, 575, ex + 16, 610], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        d.ellipse([ex - 5, 588, ex + 5, 598], fill=(0, 0, 0))
    d.ellipse([205, 625, 235, 650], fill=(150, 40, 40), outline=(0, 0, 0), width=3)
    d.rounded_rectangle([430, 700, 560, 860], radius=30, fill=(235, 105, 145), outline=(0, 0, 0), width=5)
    d.ellipse([435, 550, 555, 680], fill=(245, 205, 175), outline=(0, 0, 0), width=5)
    d.arc([425, 540, 565, 690], start=180, end=360, fill=(215, 115, 45), width=18)
    for ex in (472, 518):
        d.ellipse([ex - 15, 590, ex + 15, 622], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        d.ellipse([ex - 5, 601, ex + 5, 611], fill=(0, 0, 0))
    d.arc([480, 635, 510, 655], start=0, end=180, fill=(0, 0, 0), width=4)
    try:
        f_time = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
        f_spk = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 26)
        f_sub = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)
    except:
        f_time = f_spk = f_sub = ImageFont.load_default()
    if time_label:
        d.rounded_rectangle([140, 60, 580, 125], radius=25, fill=(230, 180, 34), outline=(0, 0, 0), width=4)
        d.text((360, 92), time_label, fill=(0, 0, 0), font=f_time, anchor="mm")
    if speaker:
        spk_color = (40, 100, 220) if "егор" in speaker.lower() else (235, 105, 145)
        d.rounded_rectangle([280, 880, 440, 925], radius=18, fill=spk_color)
        d.text((360, 902), speaker, fill=(255, 255, 255), font=f_spk, anchor="mm")
    lines = textwrap.wrap(subtitle, width=26)
    y = 1000
    for l in lines:
        d.text((362, y + 2), l, fill=(0, 0, 0), font=f_sub, anchor="mm")
        d.text((360, y), l, fill=(255, 255, 255), font=f_sub, anchor="mm")
        y += 46
    img.save(out_path)

def make_voice(text, speaker, out):
    v_name = "ru-RU-DmitryNeural" if "егор" in speaker.lower() else "ru-RU-SvetlanaNeural"
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(edge_tts.Communicate(text, v_name).save(out))
    loop.close()

topic = st.text_area("Опиши тему и сюжет в любом свободном виде:", height=160, placeholder="Тема: Что будет если вся вода пропадёт через 1 день?\nСюжет: Что будет через 10 минут, 30, 1 час, 5, 10, 24 часа и через 7 дней...")

if st.button("Создать 2D-анимацию", type="primary") and topic.strip():
    prog = st.progress(0, text="Разбираю сюжет и тайминги...")
    files, clips = [], []
    try:
        scenes = parse_script_offline(topic)
        for i, sc in enumerate(scenes, 1):
            prog.progress(int(i / (len(scenes) + 1) * 90), text=f"Собираю сцену {i}/{len(scenes)} ({sc.get('time','')})...")
            im, au = f"s_{i}.png", f"a_{i}.mp3"
            files += [im, au]
            spk = sc.get("speaker", "Егор")
            draw_2d_scene(im, sc.get("bg", "room"), sc.get("time", ""), spk, sc["text"])
            make_voice(sc["text"], spk, au)
            ac = AudioFileClip(au)
            clips.append(ImageClip(im).set_duration(ac.duration + 0.3).set_audio(ac))
        prog.progress(95, text="Склеиваю видео...")
        out = "final_video.mp4"
        concatenate_videoclips(clips, method="compose").write_videofile(out, fps=24, codec="libx264", audio_codec="aac", logger=None)
        prog.progress(100, text="Готово!")
        st.video(out)
        with open(out, "rb") as f:
            st.download_button("⬇️ Скачать MP4", f, file_name="animation.mp4", mime="video/mp4")
    except Exception as e:
        st.error(f"Ошибка: {e}")
    finally:
        for c in clips:
            try: c.close()
            except: pass
        for f in files:
            if os.path.exists(f): os.remove(f)
