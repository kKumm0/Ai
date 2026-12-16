import os, re, wave, asyncio, subprocess
from pathlib import Path
import numpy as np

SR = 24000
PAUSE = 0.25
WORDS_PER_LINE = 3
ORANGE = "&H0000A5FF&"

CHARACTER_VOICE = {}
VOICE_GENDER = {"male": "m", "female": "f", "incidents": "m", "mita": "f"}
VOICES = {
    "male":      {"dir": "voices/male",      "edge": "ru-RU-DmitryNeural"},
    "female":    {"dir": "voices/female",    "edge": "ru-RU-SvetlanaNeural"},
    "incidents": {"dir": "voices/incidents", "edge": "ru-RU-DmitryNeural"},
    "mita":      {"dir": "voices/mita",      "edge": "ru-RU-SvetlanaNeural"},
}

_assigned = {}
_MALE_A = {"никита", "илья", "данила", "лёва", "лева", "саша", "женя", "валера", "костя", "миша", "дима", "вова", "паша", "гоша", "коля", "ваня", "петя", "серёжа", "серега", "тёма", "тема", "стёпа", "федя", "юра", "лёша", "лёня", "гена", "слава", "зига"}

def guess_gender(name):
    n = name.strip().lower()
    if any(w in n for w in ("девоч", "мама", "бабушк", "сестр", "она")): return "f"
    if any(w in n for w in ("мальчик", "папа", "дедушк", "брат", "он")): return "m"
    if n in _MALE_A: return "m"
    return "f" if n.endswith(("а", "я")) else "m"

def resolve_voice(character, gender=None):
    if character in CHARACTER_VOICE: return CHARACTER_VOICE[character]
    if character in VOICES: return character
    if character in _assigned: return _assigned[character]
    g = gender or guess_gender(character)
    pool = [v for v in VOICES if VOICE_GENDER[v] == g] or list(VOICES)
    free = [v for v in pool if v not in _assigned.values()]
    _assigned[character] = (free or pool)[0]
    return _assigned[character]

def reset_voices():
    _assigned.clear()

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

_silero_model = None

def _get_silero():
    global _silero_model
    if _silero_model is not None:
        return _silero_model
    try:
        import torch, urllib.request
        pt = Path("v4_ru.pt")
        if not pt.exists() or pt.stat().st_size < 10000000:
            urllib.request.urlretrieve("https://silero.ai", str(pt))
        m = torch.package.PackageImporter(str(pt)).load_pickle("tts_models", "model")
        m.to(torch.device("cpu"))
        _silero_model = m
        return m
    except Exception:
        return None

def synth_line(character, text, out_wav, tmp, gender=None):
    import time, edge_tts
    v_key = resolve_voice(character, gender)
    voice = VOICES[v_key]["edge"]
    mp3 = Path(tmp) / (Path(out_wav).stem + ".mp3")
    for attempt in range(3):
        try:
            async def go():
                await edge_tts.Communicate(text, voice, rate="-3%", max_retries=4, retry_delay=2.0).save(str(mp3))
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(go())
            loop.close()
            if mp3.exists() and mp3.stat().st_size > 200:
                _to_wav(mp3, out_wav)
                return
        except Exception:
            time.sleep(1.5)
    silero = _get_silero()
    if silero is not None:
        try:
            sp = "xenia" if VOICE_GENDER.get(v_key) == "f" else "eugene"
            raw_w = Path(tmp) / (Path(out_wav).stem + "_sil.wav")
            silero.save_wav(text=text, speaker=sp, sample_rate=48000, audio_path=str(raw_w))
            _to_wav(raw_w, out_wav)
            return
        except Exception:
            pass
    from gtts import gTTS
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

def build_voice_and_durations(lines, tmp):
    reset_voices()
    chunks, all_words, durs, t = [], [], [], 0.0
    gap = np.zeros(int(SR * PAUSE), dtype=np.int16)
    for n, line in enumerate(lines):
        speaker, text = line[0], line[1]
        gender = line[2] if len(line) > 2 else None
        raw = Path(tmp) / f"line{n}_raw.wav"
        wav = Path(tmp) / f"line{n}.wav"
        synth_line(speaker, text, raw, tmp, gender)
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
