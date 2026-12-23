"""Temporary: makes emotional narrator samples for Demetre to compare. Not part of the nightly pipeline."""
import pathlib, subprocess, time, traceback
import numpy as np, soundfile as sf, torch

D = pathlib.Path(__file__).parent
OUT = D / "out"; OUT.mkdir(exist_ok=True)
REF = D.parents[1] / "assets"
TEXT = ("The rock above them comes down. Tonnes of it. Then, silence. "
        "Brant Webb calls out into the dark. Nobody answers. "
        "And then, a cough. Todd is alive.")
TURBO_TEXT = ("The rock above them comes down. Tonnes of it. Then, silence. [sigh] "
              "Brant Webb calls out into the dark. Nobody answers. "
              "And then, [cough] a cough. Todd is alive.")
log = []


def save(name, wav, sr):
    w = str(OUT / f"{name}.wav"); sf.write(w, wav, sr)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", w, "-af", "loudnorm=I=-16:TP=-1.5",
                    "-ar", "24000", "-b:a", "128k", str(OUT / f"{name}.mp3")], check=True)
    pathlib.Path(w).unlink()


def run(name, fn):
    t = time.time()
    try:
        wav, sr = fn(); save(name, wav, sr)
        log.append(f"{name}: ok, {len(wav)/sr:.1f}s audio in {time.time()-t:.0f}s")
    except Exception as e:  # noqa: BLE001
        traceback.print_exc(); log.append(f"{name}: FAILED {type(e).__name__}: {e}")
    print(log[-1], flush=True)


try:
    from chatterbox.tts import ChatterboxTTS
    cb = ChatterboxTTS.from_pretrained(device="cpu")

    def chat(ref, ex, cfg=0.3, temp=0.9, seed=7):
        def f():
            torch.manual_seed(seed)
            w = cb.generate(TEXT, audio_prompt_path=str(ref) if ref else None, exaggeration=ex, cfg_weight=cfg, temperature=temp)
            return w.squeeze(0).numpy(), cb.sr
        return f

    run("1-chatterbox-default-dramatic", chat(None, 0.8))
    run("2-chatterbox-michael-dramatic", chat(REF / "ref_michael.wav", 0.85))
    run("3-chatterbox-british-george-dramatic", chat(D / "refs" / "george.wav", 0.8))
    run("4-chatterbox-fenrir-intense", chat(D / "refs" / "fenrir.wav", 1.0, cfg=0.25))
except Exception as e:  # noqa: BLE001
    traceback.print_exc(); log.append(f"chatterbox: FAILED {e}")

try:
    from chatterbox.tts_turbo import ChatterboxTurboTTS
    tb = ChatterboxTurboTTS.from_pretrained(device="cpu")

    def turbo():
        torch.manual_seed(7)
        w = tb.generate(TURBO_TEXT, audio_prompt_path=str(D / "refs" / "george.wav"))
        return w.squeeze(0).numpy(), tb.sr
    run("5-chatterbox-turbo-british-sighs", turbo)
except Exception as e:  # noqa: BLE001
    traceback.print_exc(); log.append(f"turbo: FAILED {e}")

try:
    from pocket_tts import TTSModel
    pm = TTSModel.load_model()
    for v in ("javert", "jean"):
        def pk(v=v):
            st = pm.get_state_for_audio_prompt(v)
            return np.asarray(pm.generate_audio(st, TEXT), dtype=np.float32).squeeze(), pm.sample_rate
        run(f"6-pocket-{v}", pk)
except Exception as e:  # noqa: BLE001
    traceback.print_exc(); log.append(f"pocket: FAILED {e}")

(OUT / "log.txt").write_text("\n".join(log) + "\n")
