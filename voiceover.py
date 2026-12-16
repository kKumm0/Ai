import os, asyncio, subprocess, tempfile
from pathlib import Path
import numpy as np
import soundfile as sf

SR = 24000
PAUSE = 0.22
WORDS_PER_LINE = 3
ORANGE = "&H0000A5FF&"

VOICES = {
    "male":      {"ref": "voices/male_professional.mp3", "edge": "ru-RU-DmitryNeural"},
    "female":    {"ref": "voices/calm_female.mp3",       "edge": "ru-RU-SvetlanaNeural"},
    "incidents": {"ref": "voices/incidents.mp3",         "edge": "ru-RU-DmitryNeural"},
    "mita":      {"ref": "voices/mita.mp3",              "edge": "ru-RU-SvetlanaNeural"},
}

_whisper = None

def _run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

def _to_wav(src, dst, sr=SR):
    _run(["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-ar", str(sr), str(dst)])

def _tts_edge(text, voice, out_wav, tmp):
    import edge_tts
    mp3 = Path(tmp) / (Path(out_wav).stem + ".mp3")
    async def go():
        await edge_tts.Communicate(text, voice, rate="+2%").save(str(mp3))
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(go())
    loop.close()
    _to_wav(mp3, out_wav)

def synth_line(speaker, text, out_wav, tmp):
    cfg = VOICES.get(speaker, VOICES["male"])
    _tts_edge(text, cfg["edge"], out_wav, tmp)

def word_times(wav_path):
    global _whisper
    try:
        from faster_whisper import WhisperModel
        if _whisper is None:
            _whisper = WhisperModel("tiny", device="cpu", compute_type="int8")
        segs, _ = _whisper.transcribe(str(wav_path), language="ru", word_timestamps=True)
        res = [(w.word.strip(), w.start, w.end) for s in segs for w in s.words if w.word.strip()]
        if res: return res
    except Exception:
        pass
    return []

def _t(sec):
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"

def build_ass(words, path, margin_v=220):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Sub,DejaVu Sans,54,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,1,0,0,0,100,100,0,0,1,4,1,2,40,40,{margin_v},1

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
    chunks, all_words, durs, t = [], [], [], 0.0
    gap = np.zeros(int(SR * PAUSE), dtype=np.float32)
    for n, (speaker, text) in enumerate(lines):
        raw = Path(tmp) / f"line{n}_raw.wav"
        wav = Path(tmp) / f"line{n}.wav"
        synth_line(speaker, text, raw, tmp)
        _to_wav(raw, wav)
        audio, _ = sf.read(wav, dtype="float32")
        dur = len(audio) / SR
        w_list = word_times(wav)
        if not w_list:
            ws = text.split()
            step = dur / max(1, len(ws))
            w_list = [(w, idx * step, (idx + 1) * step) for idx, w in enumerate(ws)]
        for w, s, e in w_list:
            all_words.append((w, s + t, e + t))
        chunks += [audio, gap]
        durs.append(dur + PAUSE)
        t += dur + PAUSE
    out = Path(tmp) / "voice.wav"
    sf.write(out, np.concatenate(chunks), SR)
    return out, all_words, durs

def mux_final(silent_video, voice_wav, ass_path, out_path):
    vf = f"ass={ass_path}"
    cmd = ["ffmpeg", "-y", "-i", str(silent_video), "-i", str(voice_wav),
           "-filter_complex", f"[0:v]{vf}[v];[1:a]anull[a]",
           "-map", "[v]", "-map", "[a]",
           "-c:v", "libx264", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac",
           "-shortest", str(out_path)]
    _run(cmd)
