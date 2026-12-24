"""Narration for each part: Chatterbox cloning a Kokoro am_michael clip, "slower" setting ("voice M", picked Dec 24).
Fallbacks, in order: Kokoro am_michael, then Chatterbox cloning the "michael" reference ("voice G"), then ElevenLabs (if ELEVENLABS_API_KEY and
ELEVENLABS_VOICE_ID are set), then Pocket TTS "michael" directly.
Every take is checked with faster-whisper; bad takes are regenerated with the next seed (up to 3 for Chatterbox, 5 otherwise).
Writes work/PartN_narration.wav (polished) and work/PartN_beats.json (beat start/end in seconds).
"""
import json, os, re, subprocess, pathlib, difflib
import numpy as np, soundfile as sf

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
ROOT = pathlib.Path(__file__).resolve().parents[1]
WORK = pathlib.Path(os.environ.get("WORK", "work"))
REF = ROOT / "assets" / "ref_michael.wav"
REF_TEXT = ("Steven Callahan spent seventy-six days alone on a rubber raft in the middle of the Atlantic Ocean. "
            "He built his own small sailboat, and in late January he set out alone from the Canary Islands.")
SR = 24000
story = json.loads((WORK / "story.json").read_text())
problems = []


def trim(a, sr, pre=0.03, post=0.08, thr=0.01):
    idx = np.where(np.abs(a) > thr * max(1e-6, np.abs(a).max()))[0]
    if not len(idx):
        return a
    return a[max(0, idx[0] - int(pre * sr)): min(len(a), idx[-1] + int(post * sr))]


def resample(a, sr, to):
    if sr == to:
        return a
    n = int(len(a) * to / sr)
    return np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)


# ---------- engines ----------
def make_ref():
    if REF.exists():
        return
    from pocket_tts import TTSModel
    m = TTSModel.load_model(); m.temp = 0.51
    st = m.get_state_for_audio_prompt("michael")
    ref = np.asarray(m.generate_audio(st, REF_TEXT), dtype=np.float32).squeeze()
    REF.parent.mkdir(parents=True, exist_ok=True)
    sf.write(REF, trim(ref, m.sample_rate), m.sample_rate)


engine, gen = None, None
MAX_TAKES = 5
# Voice M (Demetre's pick, Dec 24: samples/voices/michael/5-michael-slower.mp3): Chatterbox cloning a Kokoro
# am_michael clip, with emotion. exaggeration 0.75, cfg_weight 0.5 (slower, more careful), temperature 0.9.
REF_M = ROOT / "assets" / "ref_kokoro_michael.wav"
try:
    import torch
    from chatterbox.tts import ChatterboxTTS
    model = ChatterboxTTS.from_pretrained(device="cpu")

    def gen(text, take):
        torch.manual_seed(7 + take)
        w = model.generate(text, audio_prompt_path=str(REF_M), exaggeration=0.75, cfg_weight=0.5, temperature=0.9)
        return resample(w.squeeze(0).numpy().astype(np.float32), model.sr, SR)
    engine = "Chatterbox (voice M: michael, slower)"
    MAX_TAKES = 3  # Chatterbox is slow on the CPU runner
except Exception as e:  # noqa: BLE001
    gen = None
    problems.append(f"Chatterbox voice M unavailable ({type(e).__name__}: {str(e)[:120]}); used a fallback voice.")

# Fallback 1: Kokoro am_michael (plain, no emotion). Keep the name KOKORO_BLEND: the nightly task checks for it.
if gen is None:
    try:
        import urllib.request
        from kokoro_onnx import Kokoro
        KOKORO_BLEND = {"am_michael": 1.0}
        KOKORO_SPEED = 1.0
        KOKORO_LANG = "en-us"
        KDIR = pathlib.Path.home() / ".cache" / "kokoro"
        KDIR.mkdir(parents=True, exist_ok=True)
        KURL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
        for fn in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
            if not (KDIR / fn).exists():
                urllib.request.urlretrieve(KURL + fn, str(KDIR / (fn + ".part")))
                (KDIR / (fn + ".part")).rename(KDIR / fn)
        kok = Kokoro(str(KDIR / "kokoro-v1.0.onnx"), str(KDIR / "voices-v1.0.bin"))
        style = sum(kok.get_voice_style(v) * w for v, w in KOKORO_BLEND.items())

        def gen(text, take):
            audio, sample_rate = kok.create(text, voice=style, speed=KOKORO_SPEED - 0.03 * take, lang=KOKORO_LANG)
            return resample(np.asarray(audio, dtype=np.float32), sample_rate, SR)
        engine = "Kokoro am_michael (fallback)"
    except Exception as e:  # noqa: BLE001
        gen = None
        problems.append(f"Kokoro unavailable ({type(e).__name__}: {str(e)[:120]}); used a fallback voice.")

if gen is None:
    try:
        make_ref()
        import torch
        from chatterbox.tts import ChatterboxTTS
        model = ChatterboxTTS.from_pretrained(device="cpu")

        def gen(text, take):
            torch.manual_seed(7 + take)
            w = model.generate(text, audio_prompt_path=str(REF), exaggeration=0.85, cfg_weight=0.3, temperature=1.0)
            return resample(w.squeeze(0).numpy().astype(np.float32), model.sr, SR)
        engine = "Chatterbox (voice G)"
    except Exception as e:  # noqa: BLE001
        problems.append(f"Chatterbox unavailable ({type(e).__name__}: {str(e)[:120]}); used a fallback voice.")
        if os.environ.get("ELEVENLABS_API_KEY") and os.environ.get("ELEVENLABS_VOICE_ID"):
            import requests

            def gen(text, take):
                r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{os.environ['ELEVENLABS_VOICE_ID']}",
                                  params={"output_format": "pcm_24000"},
                                  headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                                  json={"text": text, "model_id": "eleven_multilingual_v2", "seed": 7 + take,
                                        "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.35}},
                                  timeout=120)
                r.raise_for_status()
                return np.frombuffer(r.content, dtype=np.int16).astype(np.float32) / 32768
            engine = "ElevenLabs"
        else:
            from pocket_tts import TTSModel
            pm = TTSModel.load_model(); pm.temp = 0.51
            pst = pm.get_state_for_audio_prompt("michael")

            def gen(text, take):
                a = np.asarray(pm.generate_audio(pst, text), dtype=np.float32).squeeze()
                return resample(a, pm.sample_rate, SR)
            engine = "Pocket TTS michael (fallback)"
print("voice engine:", engine)

from faster_whisper import WhisperModel
asr = WhisperModel("base.en", device="cpu", compute_type="int8")
NUM = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
       "eight": "8", "nine": "9", "ten": "10"}


def words(s):
    s = re.sub(r"[^a-z0-9' ]", " ", s.lower().replace("-", " "))
    return [NUM.get(w, w) for w in s.split()]


def score(audio, text):
    """0..1 match between the take and the script, plus a reason when it fails."""
    a16 = resample(audio, SR, 16000)
    segs, _ = asr.transcribe(a16, language="en", beam_size=1)
    heard = words(" ".join(s.text for s in segs))
    want = words(text)
    ratio = difflib.SequenceMatcher(None, heard, want).ratio()
    dur = len(audio) / SR
    reason = None
    if ratio < 0.9 or len(heard) > len(want) + 1:
        reason = f"words off ({ratio:.2f})"
    elif dur > len(want) * 0.6 + 1.5:
        reason = "too long"
    else:  # silence over 1 s inside
        env = np.convolve(np.abs(audio) > 0.01, np.ones(240), "same") > 0
        loud = np.flatnonzero(env)
        mx = np.diff(loud).max() if len(loud) > 1 else 0
        if mx > SR:
            reason = "long silence"
    wpm = len(want) / dur * 60 if dur else 999
    if reason is None and wpm > 210 and len(want) >= 4:
        reason = "rushed"
    return ratio, wpm, reason


def polish(src, dst):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af",
                    "highpass=f=60,equalizer=f=170:t=q:w=1:g=1.5,"
                    "acompressor=threshold=-20dB:ratio=1.4:attack=20:release=250,loudnorm=I=-16:TP=-1.5",
                    "-ar", str(SR), dst], check=True)


for part in story["parts"]:
    n = part["part"]
    out = WORK / f"Part{n}_narration.wav"
    if out.exists() and (WORK / f"Part{n}_beats.json").exists():
        continue
    beats = part["beats"]
    big = max(range(len(beats)), key=lambda i: (beats[i].get("reveal", False), i)) if any(b.get("reveal") for b in beats) else -1
    clips, timing, t = [], [], 0.0
    for i, b in enumerate(beats):
        best = None
        for take in range(MAX_TAKES):
            try:
                a = trim(gen(b["spoken"], take), SR)
            except Exception as e:  # noqa: BLE001
                print("take failed", e); continue
            ratio, wpm, reason = score(a, b["spoken"])
            key = (reason is None, ratio, -wpm)
            if best is None or key > best[0]:
                best = (key, a, reason)
            if reason is None:
                break
        if best is None:
            raise SystemExit(f"no audio for part {n} beat {i + 1}")
        if best[2]:
            problems.append(f"Part {n}, beat {i + 1} never got a clean take ({best[2]}): \"{b['text'][:60]}\"")
        if i:
            gap = 0.60 if i == big else 0.45
            clips.append(np.zeros(int(gap * SR), np.float32)); t += gap
        clips.append(best[1])
        timing.append({"start": round(t, 3), "end": round(t + len(best[1]) / SR, 3), "text": b["text"]})
        t += len(best[1]) / SR
    raw = WORK / f"Part{n}_raw.wav"
    sf.write(raw, np.concatenate(clips), SR)
    polish(str(raw), str(out))
    wc = sum(len(b["text"].split()) for b in beats)
    (WORK / f"Part{n}_beats.json").write_text(json.dumps({"beats": timing, "duration": t, "wpm": round(wc / t * 60)}))
    print(f"part {n}: {t:.1f}s, {wc / t * 60:.0f} wpm")

(WORK / "voice_report.json").write_text(json.dumps({"engine": engine, "problems": problems}, indent=1))
