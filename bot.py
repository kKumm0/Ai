import os, json, asyncio, textwrap, random, threading, urllib.parse, requests, telebot, edge_tts
from flask import Flask
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

TG_TOKEN = "9038530092:AAE0qWBh9fKLDspa38_w_ObE1FYJ8YOm3pw"
bot = telebot.TeleBot(TG_TOKEN)
GEN_LOCK = threading.Lock()
app = Flask(__name__)

@app.route("/")
def health():
    return "Bot is alive!", 200

def run_web():
    port = int(os.environ.get("PORT", 7860))
    app.run(host="0.0.0.0", port=port)

def make_script(topic):
    sys_p = (
        "Ты сценарист вертикальных 2D-анимаций (Shorts) о выживании. Пойми запрос на 100%, даже с опечатками. "
        "Если указаны тайминги (10 минут, 30, 1 час, 5, 10, 24 часа, 7 дней), сделай сцены СТРОГО по ним и в том же порядке! "
        "Для каждой сцены выбери фон из списка: 'meteor', 'city_fire', 'room', 'bunker', 'camp', 'day_camp' "
        "и говорящего строго 'Егор' или 'Лиза'. Верни СТРОГО JSON-массив без лишнего текста: "
        "[{\"time\": \"Через 10 минут\", \"bg\": \"meteor\", \"speaker\": \"Егор\", \"text\": \"Реплика на русском (1-2 предложения)\"}]"
    )
    url = "https://" + "text.pollinations.ai/"
    r = requests.post(url, json={"messages": [{"role": "system", "content": sys_p}, {"role": "user", "content": topic}], "model": "openai"}, timeout=60)
    r.raise_for_status()
    raw = r.text.strip()
    return json.loads(raw[raw.find("["):raw.rfind("]")+1])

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
        d.rounded_rectangle([160, 60, 560, 125], radius=25, fill=(230, 180, 34), outline=(0, 0, 0), width=4)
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
    asyncio.run(edge_tts.Communicate(text, v_name).save(out))

@bot.message_handler(commands=["start"])
def start(m):
    bot.reply_to(m, "Пиши тему и сюжет в любом виде — сделаю 2D-анимацию с Егором и Лизой!")

@bot.message_handler(func=lambda m: True)
def run_gen(m):
    if GEN_LOCK.locked():
        bot.reply_to(m, "⏳ Бот сейчас делает видео другому человеку, вы в очереди...")
    with GEN_LOCK:
        cid = m.chat.id
        st = bot.reply_to(m, "📝 1/3 Пишу сценарий по твоим таймингам...")
        files, clips = [], []
        try:
            scenes = make_script(m.text)
            for i, sc in enumerate(scenes, 1):
                bot.edit_message_text(f"🎨 2/3 Собираю сцену {i}/{len(scenes)}...", cid, st.message_id)
                im, au = f"s_{cid}_{i}.png", f"a_{cid}_{i}.mp3"
                files += [im, au]
                spk = sc.get("speaker", "Егор")
                draw_2d_scene(im, sc.get("bg", "room"), sc.get("time", ""), spk, sc["text"])
                make_voice(sc["text"], spk, au)
                ac = AudioFileClip(au)
                clips.append(ImageClip(im).set_duration(ac.duration + 0.3).set_audio(ac))
            bot.edit_message_text("🎬 3/3 Склеиваю видео...", cid, st.message_id)
            out = f"v_{cid}.mp4"
            files.append(out)
            concatenate_videoclips(clips, method="compose").write_videofile(out, fps=24, codec="libx264", audio_codec="aac", logger=None)
            bot.send_video(cid, open(out, "rb"), caption="✅ Готово!")
            bot.delete_message(cid, st.message_id)
        except Exception as e:
            bot.edit_message_text(f"❌ Ошибка: {e}", cid, st.message_id)
        finally:
            for c in clips:
                try: c.close()
                except: pass
            for f in files:
                if os.path.exists(f): os.remove(f)

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    print("🚀 Бот-аниматор запущен!")
    bot.polling(none_stop=True)
