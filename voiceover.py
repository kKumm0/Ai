import os, re, wave, time, asyncio, subprocess, urllib.request
from pathlib import Path
import numpy as np

SR, PAUSE, ORANGE = 24000, 0.25, "&H0000A5FF&"
STRESS_DICT = {
    "молоко": "молок+о", "молока": "молок+а", "сковорода": "сковород+а", "сковороду": "ск+овороду",
    "ингредиенты": "ингреди+енты", "блины": "блин+ы", "яиц": "я+иц", "яйца": "я+йца",
    "муки": "мук+и", "муку": "мук+у", "сахара": "с+ахара", "венчиком": "в+енчиком",
    "лимонад": "лимон+ад", "лимоны": "лим+оны", "сироп": "сир+оп", "кувшин": "кувш+ин", "цедру": "ц+едру"
}
VOICES = {"male": {"silero": "eugene", "edge": "ru-RU-DmitryNeural"}, "female": {"silero": "xenia", "edge": "ru-RU-SvetlanaNeural"}}
_silero_model = None

def apply_silero_stress(text):
    for w, st in STRESS_DICT.items(): text = re.sub(rf"\b{w}\b", st, text, flags=re.I)
    return text

def _run(cmd): subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
def _to_wav(src, dst, sr=SR): _run(["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-ar", str(sr), "-sample_fmt", "s16", str(dst)])
def _read_wav(path):
    with wave.open(str(path), "rb") as wf: return np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
def _write_wav(path, arr, sr=SR):
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(arr.astype(np.int16).tobytes())

def get_silero():
    global _silero_model
    if _silero_model is not None: return _silero_model
    try:
        import torch
        pt = Path("v4_ru.pt")
        if not pt.exists() or pt.stat().st_size < 10000000:
            urllib.request.urlretrieve("https://" + "models.silero.ai/models/tts/ru/v4_ru.pt", str(pt))
        m = torch.package.PackageImporter(str(pt)).load_pickle("tts_models", "model")
        m.to(torch.device("cpu")); _silero_model = m; return m
    except Exception: return None

def synth_line(speaker, text, out_wav, tmp):
    cfg = VOICES.get(speaker, VOICES["male"])
    sil = get_silero()
    if sil is not None:
        try:
            rw = Path(tmp) / (Path(out_wav).stem + "_sil.wav")
            sil.save_wav(text=apply_silero_stress(text), speaker=cfg["silero"], sample_rate=48000, audio_path=str(rw))
            if rw.exists() and rw.stat().st_size > 500: _to_wav(rw, out_wav); return
        except Exception: pass
    try:
        import edge_tts
        mp3 = Path(tmp) / (Path(out_wav).stem + ".mp3")
        async def go(): await edge_tts.Communicate(text, cfg["edge"], rate="-3%", max_retries=3, retry_delay=1.5).save(str(mp3))
        lp = asyncio.new_event_loop(); asyncio.set_event_loop(lp); lp.run_until_complete(go()); lp.close()
        if mp3.exists() and mp3.stat().st_size > 200: _to_wav(mp3, out_wav); return
    except Exception: pass
    from gtts import gTTS
    mp3 = Path(tmp) / (Path(out_wav).stem + "_g.mp3")
    gTTS(text=text, lang="ru").save(str(mp3)); _to_wav(mp3, out_wav)

def _t(sec):
    h, r = divmod(sec, 3600); m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"

def build_ass(words, path):
    head = "[Script Info]\nScriptType: v4.00+\nPlayResX: 720\nPlayResY: 1280\nWrapStyle: 2\n\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\nStyle: Sub,DejaVu Sans,44,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,3,0,5,55,55,0,1\n\n[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    lines, groups, cur_g, cur_len = [], [], [], 0
    for item in words:
        if cur_g and (len(cur_g) >= 3 or cur_len + len(item[0]) > 21):
            groups.append(cur_g); cur_g, cur_len = [], 0
        cur_g.append(item); cur_len += len(item[0]) + 1
    if cur_g: groups.append(cur_g)
    for gi, grp in enumerate(groups):
        for i, (_, st, _) in enumerate(grp):
            nxt = grp[i+1][1] if i+1 < len(grp) else (groups[gi+1][0][1] if gi+1 < len(groups) else grp[i][2])
            txt = " ".join((f"{{\\c{ORANGE}}}{w}{{\\c&H00FFFFFF&}}" if j == i else w) for j, (w, _, _) in enumerate(grp))
            lines.append(f"Dialogue: 0,{_t(st)},{_t(max(nxt, st + 0.08))},Sub,,0,0,0,,{{\\pos(360,1065)}}{txt}")
    Path(path).write_text(head + "\n".join(lines) + "\n", encoding="utf-8")

def build_voice_and_durations(lines, tmp, step_cb=None):
    chunks, all_words, durs, t = [], [], [], 0.0
    gap = np.zeros(int(SR * PAUSE), dtype=np.int16)
    tot, vowels = len(lines), set("аеёиоуыэюяaeiouy")
    for n, (spk, text, title) in enumerate(lines, 1):
        if step_cb: step_cb(n, tot, f"Сцена {n}/{tot}: {title}")
        raw, wav = Path(tmp) / f"l{n}_r.wav", Path(tmp) / f"l{n}.wav"
        synth_line(spk, text, raw, tmp); _to_wav(raw, wav)
        audio = _read_wav(wav)
        nz = np.where(np.abs(audio) > 350)[0]
        if len(nz) > 0: audio = audio[max(0, nz[0]-960):min(len(audio), nz[-1]+1440)]
        dur = len(audio) / SR
        ws = [w for w in text.split() if w.strip()]
        wts = [max(1, sum(1 for c in w.lower() if c in vowels)) + (1.5 if w[-1] in ".!?" else (0.8 if w[-1] in ",;:-" else 0.0)) for w in ws]
        tw = max(1.0, sum(wts)); ct = 0.0
        for w, wt in zip(ws, wts):
            wd = dur * (wt / tw); all_words.append((w, t + ct, t + ct + wd)); ct += wd
        chunks += [audio, gap]; durs.append(dur + PAUSE); t += dur + PAUSE
    out = Path(tmp) / "voice.wav"
    _write_wav(out, np.concatenate(chunks), SR)
    return out, all_words, durs

def mux_final(silent_video, voice_wav, ass_path, out_path):
    _run(["ffmpeg", "-y", "-i", str(silent_video), "-i", str(voice_wav), "-filter_complex", f"[0:v]ass={ass_path}[v];[1:a]anull[a]", "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out_path)])
