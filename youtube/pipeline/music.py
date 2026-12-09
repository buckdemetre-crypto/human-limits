"""The approved music bed: a soft flute-like 'do do doo do do' figure over a low drone and pad."""
import numpy as np
from scipy.signal import butter, sosfilt

SR = 24000


def lp(x, f, order=4):
    return sosfilt(butter(order, f, "low", fs=SR, output="sos"), x)


def bp(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)


def smooth(x, ms):
    k = max(1, int(SR * ms / 1000))
    return np.convolve(x, np.ones(k) / k, "same")


def make(total_s, seed=1):
    rng = np.random.default_rng(seed)
    n = int(total_s * SR)
    t = np.arange(n) / SR
    root, third = 146.83, 174.61
    fig = [(root, .7), (root, .7), (third, 1.5), (root, .7), (root, .9)]
    freq = np.full(n, root)
    amp = np.full(n, 0.30)
    start = 1.0
    while start < total_s:
        s = start
        for f, d in fig:
            i0 = int(s * SR)
            if i0 >= n: break
            g = int(0.28 * SR)
            prev = freq[i0 - 1] if i0 else f
            seg = np.arange(min(n - i0, int((d + 0.5) * SR)))
            ramp = np.clip(seg / g, 0, 1)
            fr = prev + (f - prev) * ramp
            i1 = min(n, i0 + int(d * SR))
            freq[i0:n] = f
            freq[i0:i0 + len(seg)] = fr
            a = 0.30 + 0.70 * np.sin(np.pi * (seg / SR) / (d + 0.5)) ** 1.5
            amp[i0:i0 + len(seg)] = np.maximum(amp[i0:i0 + len(seg)], a)
            s += d
        start += 4.6
    freq = smooth(freq, 90); amp = smooth(amp, 90)
    vib = 1 + 0.006 * np.sin(2 * np.pi * 4.5 * t) * np.clip(t / 1.5, 0, 1)
    ph = 2 * np.pi * np.cumsum(freq * vib) / SR
    fl = np.sin(ph) + .45 * np.sin(2 * ph) + .3 * np.sin(3 * ph) + .12 * np.sin(4 * ph)
    fl = lp(fl * amp, 1200) + 0.015 * bp(rng.standard_normal(n), 1200, 3500)
    out = fl.copy()
    for d, g in [(.21, .38), (.43, .30), (.71, .24), (1.10, .18), (1.60, .12)]:
        k = int(d * SR); out[k:] += g * fl[:-k]
    fl = lp(out, 3000)
    fl /= np.abs(fl).max() + 1e-9
    drone = (np.sin(2 * np.pi * 55 * t) + .8 * np.sin(2 * np.pi * 55.4 * t) + .25 * np.sin(2 * np.pi * 82.4 * t)) / 2.1
    pad = lp(sum(np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) for f in (110, 110.4, 164.8, 165.2)), 400) / 4
    mix = .8 * fl + .12 * drone + .10 * pad
    fade = np.minimum(1, np.minimum(t / 3, (total_s - t) / 3)).clip(0, 1)
    mix *= fade
    return (mix / (np.abs(mix).max() + 1e-9) * 0.9).astype(np.float32)


if __name__ == "__main__":
    import sys, soundfile as sf
    sf.write(sys.argv[2], make(float(sys.argv[1])), SR)
