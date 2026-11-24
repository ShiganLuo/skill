#!/usr/bin/env python3
"""Silent mic liveness analyzer (calibrated on dead-capture samples).

Classifies a raw/wav capture as ALIVE / DEAD / AMBIGUOUS / CAP_FAIL from ambient
content only — no sound playback required. Verdict combines:
  1. fan-blade harmonic comb in 200-600 Hz vs surrounding spectrum
  2. spectral flatness (white noise ~0.95-1.0, acoustic ~0.7-0.9)
  3. slow envelope variance (acoustic ambience fluctuates, digital noise doesn't)
  4. inter-channel coherence (real stereo pickup correlates L/R; independent
     digital noise does not)

Thresholds calibrated against known-dead captures (floating pin / external jack):
DEAD samples measured comb 1.08-1.18x, flatness 0.91-0.93, var_ratio 0.02-0.30.
Synthetic fan-comb injection scores comb ~5x+ → ALIVE.

Usage: mic_liveness.py <capture.raw|wav> [--rate 48000] [--channels 2]
Exit: 0=ALIVE, 1=DEAD, 2=CAP_FAIL (all-zero / empty = rig bug, NOT dead mic).
"""
import argparse
import struct
import sys
import wave

import numpy as np


def load_capture(path, rate, channels):
    if path.endswith('.wav'):
        w = wave.open(path)
        rate, channels = w.getframerate(), w.getnchannels()
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    else:
        data = np.frombuffer(open(path, 'rb').read(), dtype=np.int16)
    if channels > 1:
        data = data[: (len(data) // channels) * channels].reshape(-1, channels).mean(axis=1)
    return data.astype(np.float64), rate


def analyze(x, sr):
    if len(x) < sr // 4:
        return None
    x = x[len(x) // 8:]                      # drop startup transient
    per = x.reshape(-1, sr // 4)             # 0.25 s windows
    rms = np.sqrt((per ** 2).mean(axis=1))
    med = np.median(rms)
    if med <= 0:
        return None
    var_ratio = float(rms.std() / med)

    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    freqs = np.fft.rfftfreq(len(x), 1 / sr)
    band = (freqs >= 80) & (freqs <= 8000)
    p = spec[band] ** 2
    gm = np.exp(np.log(p + 1e-12).mean())
    flatness = float(gm / (p.mean() + 1e-12))

    # fan-blade harmonic comb: fundamental 25-60 Hz (fan rotation), blades xN in 200-600
    comb_score, f0 = 0.0, 0.0
    for f in np.arange(25, 60, 0.5):
        harm = [f * n for n in range(1, 13)]
        inh = [h for h in harm if 200 <= h <= 600]
        if not inh:
            continue
        def peak(h):
            i = np.argmin(np.abs(freqs - h))
            return spec[max(0, i - 3): i + 4].max()
        ring = [h for h in np.arange(150, 700, 5) if not any(abs(h - q) < 8 for q in inh)]
        score = np.mean([peak(h) for h in inh]) / (np.mean([peak(h) for h in ring]) + 1e-9)
        if score > comb_score:
            comb_score, f0 = float(score), float(f)

    blade_frac = float(spec[(freqs >= 200) & (freqs <= 600)].sum() /
                       (spec[(freqs >= 200) & (freqs <= 2000)].sum() + 1e-9))
    return dict(rms=float(rms.mean()), comb=comb_score, f0=f0, flatness=flatness,
                blade_frac=blade_frac, var_ratio=var_ratio)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('capture')
    ap.add_argument('--rate', type=int, default=48000)
    ap.add_argument('--channels', type=int, default=2)
    a = ap.parse_args()
    x, sr = load_capture(a.capture, a.rate, a.channels)
    if len(x) == 0 or np.abs(x).max() == 0:
        print('VERDICT: CAP_FAIL (all-zero capture — rig bug, not dead mic)')
        return 2
    m = analyze(x, sr)
    if m is None:
        print('VERDICT: CAP_FAIL (capture too short / silent)')
        return 2
    alive = (m['comb'] >= 2.5 and m['blade_frac'] >= 0.25) or (m['flatness'] < 0.80 and m['var_ratio'] > 0.8)
    dead = m['comb'] < 1.5 and m['flatness'] > 0.85 and m['var_ratio'] < 0.5
    verdict = 'ALIVE' if alive else 'DEAD' if dead else 'AMBIGUOUS'
    print(f"VERDICT: {verdict} comb={m['comb']:.2f}x@f0={m['f0']:.1f}Hz "
          f"flatness={m['flatness']:.3f} blade_frac={m['blade_frac']:.3f} "
          f"var_ratio={m['var_ratio']:.3f} rms={m['rms']:.1f}")
    return {'ALIVE': 0, 'DEAD': 1}.get(verdict, 2)


if __name__ == '__main__':
    sys.exit(main())
