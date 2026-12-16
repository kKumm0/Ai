import os, re, wave, time, asyncio, subprocess, urllib.request
from pathlib import Path
import numpy as np

SR = 24000
PAUSE = 0.25
WORDS_PER_LINE = 3
ORANGE = "&H0000A5FF&"

STRESS_DICT = {
    "молоко": "молок+о", "молока": "молок+а", "сковорода": "сковород+а", "сковороду": "ск+овороду",
    "сковороде": "сковород+е", "ингредиенты": "ингреди+енты", "блины": "блин+ы", "блинов": "блин+ов",
    "блин": "бл+ин", "яиц": "я+иц", "яйца": "я+йца", "муки": "мук+и", "муку": "мук+у",
    "сахара": "с+ахара", "венчиком": "в+енчиком", "половник": "пол+овник", "лопаткой": "лоп+аткой",
    "сливочного": "сл+ивочного", "растительного": "раст+ительного", "клейковина": "клейков+ина",
    "иллюминатор": "иллюмин+атор", "прилунились": "прилун+ились", "невесомости": "невес+омости",
    "пиццу": "п+иццу", "пицца": "п+ицца", "духовку": "дух+овку", "блендер": "бл+ендер",
    "шоколада": "шокол+ада", "пломбир": "пломб+ир", "брауни": "бр+ауни", "переворачиваем": "перевор+ачиваем",
    "подрумянились": "подрум+янились", "консистенции": "консист+енции", "однородное": "однор+одное"
}

VOICES = {
    "male":   {"silero": "eugene", "edge": "ru-RU-DmitryNeural"},
    "female": {"silero": "xenia",  "edge": "ru-RU-SvetlanaNeural"},
}

_silero_model = None

def apply_silero_stress(text):
    for w, stressed in STRESS_DICT.items():
        text = re.sub(rf"\b{w}\b", stressed, text, flags=re.I)
    return text

def _run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

def _to_wav(src, dst, sr=SR):
    _run(["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-ar", str(sr), "-sample_fmt", "s16", str(dst)])

def _read_wav(path):
    with wave.open(str(path), "rb") as wf:
        return np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)

def _write_wav(path, arr, sr=SR):
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(arr.astype(np.int16).tobytes())

def get_silero():
    global _silero_model
    if _silero_model is not None: return _silero_model
    try:
        import torch
        pt = Path("v4_ru.pt")
        url = "https://" + "models.silero.ai/models/tts/ru/v4_ru.pt"
        if not pt.exists() or pt.stat().st_size < 10000000:
            urllib.request.urlretrieve(url, str(pt))
        m = torch.package.PackageImporter(str(pt)).load_pickle("tts_models", "model")
        m.to(torch.device("cpu"))
        _silero_model = m
        return m
    except Exception:
        return None

def synth_line(speaker, text, out_wav, tmp):
    cfg = VOICES.get(speaker, VOICES["male"])
    spoken = apply_silero_stress(text)
    silero = get_silero()
    if silero is not None:
        try:
            raw_w = Path(tmp) / (Path(out_wav).stem + "_sil.wav")
            silero.save_wav(text=spoken, speaker=cfg["silero"], sample_rate=48000, audio_path=str(raw_w))
            if raw_w.exists() and raw_w.stat().st_size > 500:
                _to_wav(raw_w, out_wav)
                return
        except Exception:
            pass
    try:
        import edge_tts
        mp3 = Path(tmp) / (Path(out_wav).stem + ".mp3")
        async def go():
            await edge_tts.Communicate(text, cfg["edge"], rate="-3%", max_retries=3, retry_delay=1.5).save(str(mp3))
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(go())
        loop.close()
        if mp3.exists() and mp3.stat().st_size > 200:
            _to_wav(mp3, out_wav)
            return
    except Exception:
        pass
    from gtts import gTTS
    mp3 = Path(tmp) / (Path(out_wav).stem + "_g.mp3")
    gTTS(text=text, lang="ru").save(str(mp3))
    _to_wav(mp3, out_wav)

def _t(sec):
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"

def build_ass(words, path, margin_v=215):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Sub,DejaVu Sans,52,&H00FFFFFF,&H00FFFFFF,&H00000000,&H95000000,1,0,0,0,100,100,0,0,1,4,1,2,40,40,{margin_v},1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    lines = []
    for g in range(0, len(words), WORDS_PER_LINE):
        group = words[g:g + WORDS_PER_LINE]
        for i, (_, start, _end) in enumerate(group):
            nxt = group[i + 1][1] if i + 1 < len(group) else (
                words[g + WORDS_PER_LINE][1] if g + WORDS_PER_LINE < len(words) else group[i][2])
            text = " ".join(
                (f"{{\\c{ORANGE}}}{w}{{\\c&H00FFFFFF&}}" if j == i else w)
                for j, (w, _, _) in enumerate(group)
            )
            lines.append(f"Dialogue: 0,{_t(start)},{_t(max(nxt, start + 0.08))},Sub,,0,0,0,,{text}")
    Path(path).write_text(head + "\n".join(lines) + "\n", encoding="utf-8")

def build_voice_and_durations(lines, tmp, step_cb=None):
    chunks, all_words, durs, t = [], [], [], 0.0
    gap = np.zeros(int(SR * PAUSE), dtype=np.int16)
    tot = len(lines)
    for n, (speaker, text) in enumerate(lines, 1):
        if step_cb: step_cb(n, tot, f"Озвучиваю реплику {n} из {tot}...")
        raw = Path(tmp) / f"line{n}_raw.wav"
        wav = Path(tmp) / f"line{n}.wav"
        synth_line(speaker, text, raw, tmp)
        _to_wav(raw, wav)
        audio = _read_wav(wav)
        dur = len(audio) / SR
        ws = [w for w in text.split() if w.strip()]
        weights = [max(1, len(re.sub(r"[^а-яёa-z0-9]", "", w.lower()))) for w in ws]
        tot_w = max(1, sum(weights))
        cur_t = 0.0
        for w, wt in zip(ws, weights):
            w_dur = dur * (wt / tot_w)
            all_words.append((w, t + cur_t, t + cur_t + w_dur))
            cur_t += w_dur
        chunks += [audio, gap]
        durs.append(dur + PAUSE)
        t += dur + PAUSE
    out = Path(tmp) / "voice.wav"
    _write_wav(out, np.concatenate(chunks), SR)
    return out, all_words, durs

def mux_final(silent_video, voice_wav, ass_path, out_path):
    vf = f"ass={ass_path}"
    cmd = ["ffmpeg", "-y", "-i", str(silent_video), "-i", str(voice_wav),
           "-filter_complex", f"[0:v]{vf}[v];[1:a]anull[a]",
           "-map", "[v]", "-map", "[a]",
           "-c:v", "libx264", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac",
           "-shortest", str(out_path)]
    _run(cmd)
