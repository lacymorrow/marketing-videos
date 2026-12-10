#!/usr/bin/env python3
"""Original funk bed for the Juno commercial. No samples, no licence: every sound is synthesised here.

120 BPM so one bar is exactly 2 s and one beat is 15 frames at 30 fps; the edit cuts on bars.
Usage: python3 scripts/juno-commercial-music.py out.wav [bars]
Form (16 bars): 1 pickup (hats + bass fill), 2-13 groove (clav in at 2, keys at 6, break at bar 9 beat 4),
14-16 outro: groove thins, last hit lands on bar 16 beat 1 and rings.
"""
import sys
import wave

import numpy as np

SR = 44100
BPM = 120
BEAT = 60 / BPM
S16 = BEAT / 4
BARS = int(sys.argv[2]) if len(sys.argv) > 2 else 16
N = int(SR * (BARS * 4 * BEAT + 1.5))
rng = np.random.default_rng(7)
SWING = 0.16  # late off-16ths, as a fraction of a 16th


def t_of(bar, step):
    """Seconds for a 16th step (0-15) in a bar (0-based), with swing on the odd 16ths."""
    return (bar * 16 + step) * S16 + (SWING * S16 if step % 2 else 0)


def put(buf, at, sig, gain=1.0):
    i = int(at * SR)
    if i >= len(buf):
        return
    sig = sig[: len(buf) - i]
    buf[i : i + len(sig)] += sig * gain


def env(n, a, d, curve=4.0):
    t = np.arange(n) / SR
    return np.minimum(t / max(a, 1e-4), 1.0) * np.exp(-curve * np.maximum(t - a, 0) / max(d, 1e-4))


def onepole_lp(x, cutoff):
    """One-pole low-pass with a per-sample cutoff (Hz)."""
    cutoff = np.broadcast_to(cutoff, x.shape)
    a = 1 - np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    z = 0.0
    for i in range(len(x)):
        z += a[i] * (x[i] - z)
        y[i] = z
    return y


def svf_bp(x, cutoff, q=4.0):
    """State-variable band-pass with a moving cutoff: the wah on the clav and the quack on the bass."""
    cutoff = np.broadcast_to(cutoff, x.shape)
    f = 2 * np.sin(np.pi * np.minimum(cutoff, SR / 6) / SR)
    low = band = 0.0
    out = np.empty_like(x)
    lo = np.empty_like(x)
    for i in range(len(x)):
        low += f[i] * band
        high = x[i] - low - band / q
        band += f[i] * high
        out[i] = band
        lo[i] = low
    return out, lo


def kick():
    n = int(0.32 * SR)
    t = np.arange(n) / SR
    f = 48 + 110 * np.exp(-t * 38)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)
    click = rng.standard_normal(n) * np.exp(-t * 900) * 0.25
    return np.tanh((body + click) * 1.8)


def snare():
    n = int(0.24 * SR)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    noise = noise - onepole_lp(noise, 1800.0)
    tone = np.sin(2 * np.pi * 196 * t) * np.exp(-t * 28) + 0.5 * np.sin(2 * np.pi * 330 * t) * np.exp(-t * 34)
    return np.tanh(noise * np.exp(-t * 22) * 0.8 + tone * 0.7)


def hat(open_=False):
    n = int((0.26 if open_ else 0.05) * SR)
    t = np.arange(n) / SR
    x = sum(np.sign(np.sin(2 * np.pi * f * t)) for f in (3113, 4201, 5437, 6703, 8111, 9377)) / 6
    x = onepole_lp(x - onepole_lp(x, 6500.0), 10500.0)
    return x * np.exp(-t * (14 if open_ else 95))


def clap():
    n = int(0.2 * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n)
    bp, _ = svf_bp(x, 1500.0, q=2.5)
    e = sum(np.exp(-np.maximum(t - d, 0) * 60) * (t >= d) for d in (0, 0.011, 0.023)) * np.exp(-t * 9)
    return bp * e * 0.6


def midi(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def bass(m, dur, accent=1.0, pop=False):
    """Saw + sub through an envelope filter. `pop` is the slapped octave: shorter, brighter."""
    n = int((dur + 0.05) * SR)
    t = np.arange(n) / SR
    f = midi(m)
    saw = 2 * ((f * t) % 1) - 1
    sq = np.sign(np.sin(2 * np.pi * f * t * 1.003))
    sub = np.sin(2 * np.pi * f * t)
    amp = env(n, 0.004, dur, 3.2 if not pop else 7)
    sweep = (240 if not pop else 500) + (1500 if not pop else 2600) * accent * np.exp(-t * (18 if not pop else 26))
    bp, lo = svf_bp(saw * 0.7 + sq * 0.3, sweep, q=3.2)
    gate = np.minimum(1, np.maximum(0, (dur - t) / 0.012))
    return np.tanh((lo * 0.8 + bp * 0.9 + sub * 0.28) * amp * gate * 1.6)


def pluck(m, dur=0.16):
    """Karplus-Strong string: the clav / muted guitar."""
    f = midi(m)
    period = int(SR / f)
    n = int(dur * SR)
    buf = rng.uniform(-1, 1, period)
    buf = buf - buf.mean()
    out = np.empty(n)
    for i in range(n):
        j = i % period
        out[i] = buf[j]
        buf[j] = 0.497 * (buf[j] + buf[(j + 1) % period])
    return out * env(n, 0.001, dur, 5)


def clav(notes, dur, wah_from, wah_to, gain=1.0):
    n = int(dur * SR)
    x = np.zeros(n)
    for k, m in enumerate(notes):
        p = pluck(m, dur)
        off = int(k * 0.004 * SR)  # a strum, not a block
        x[off:] += p[: n - off]
    t = np.arange(n) / SR
    bp, lo = svf_bp(x, wah_from + (wah_to - wah_from) * np.minimum(t / dur, 1) ** 0.6, q=5)
    return np.tanh((bp * 1.3 + lo * 0.15) * gain)


def keys(notes, dur):
    """Soft electric-piano chord: sine + a bell partial, slow tremolo."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for m in notes:
        f = midi(m)
        x += np.sin(2 * np.pi * f * t + 1.6 * np.exp(-t * 6) * np.sin(2 * np.pi * f * 2 * t)) + 0.18 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 9)
    trem = 1 - 0.18 * (0.5 + 0.5 * np.sin(2 * np.pi * 5.2 * t))
    return x / len(notes) * env(n, 0.008, dur, 2.2) * trem * np.minimum(1, (dur - t) / 0.05).clip(0)


drums = np.zeros(N)
bassb = np.zeros(N)
clavL = np.zeros(N)
clavR = np.zeros(N)
keyb = np.zeros(N)
duck = np.ones(N)

K, S, H, OH, C = kick(), snare(), hat(), hat(True), clap()

# Two-bar bass riff in E minor: root on the one, ghosted 16ths, octave pops, a walk-up into the turnaround.
E1, G1, A1, B1, D2, E2, G2, A2, B2, D3, E3 = 28, 31, 33, 35, 38, 40, 43, 45, 47, 50, 52
RIFF_A = [(0, E2, 1.6, 1.0, 0), (3, E2, 0.7, 0.6, 0), (4, E3, 0.6, 1.0, 1), (6, D3, 0.8, 0.8, 0), (7, E2, 0.7, 0.5, 0), (10, G2, 1.0, 0.9, 0), (11, A2, 0.7, 0.7, 0), (13, B2, 0.6, 0.8, 0), (14, D3, 0.9, 1.0, 1)]
RIFF_B = [(0, E2, 1.6, 1.0, 0), (3, E2, 0.7, 0.6, 0), (4, E3, 0.6, 1.0, 1), (6, D3, 0.8, 0.8, 0), (8, A2, 1.4, 1.0, 0), (10, A2, 0.6, 0.5, 0), (11, B2, 0.7, 0.8, 0), (12, D3, 0.6, 0.9, 1), (14, B2, 0.5, 0.8, 0), (15, D3, 0.5, 0.9, 0)]
PICKUP = [(8, B1, 0.8, 0.8, 0), (10, D2, 0.8, 0.8, 0), (12, E2, 0.5, 0.7, 0), (13, G2, 0.5, 0.8, 0), (14, A2, 0.5, 0.9, 0), (15, B2, 0.5, 1.0, 1)]

# Clav: E9 then A13 stabs on the off-beats, hard left and right.
E9 = [64, 68, 71, 74, 78]
A13 = [61, 66, 67, 73]
D9 = [62, 66, 69, 72, 76]
STAB_A = [(2, E9, 0.5), (5, E9, 0.4), (7, E9, 0.9), (10, E9, 0.5), (13, E9, 0.45), (15, E9, 0.4)]
STAB_B = [(2, E9, 0.5), (5, E9, 0.4), (7, E9, 0.9), (10, A13, 0.6), (12, A13, 0.4), (15, D9, 0.5)]

OUTRO = BARS - 3
for bar in range(BARS):
    pickup = bar == 0
    last = bar == BARS - 1
    outro = bar >= OUTRO
    brk = bar == 8  # one-bar breath in the middle: drums drop on beat 4
    # drums
    if not last:
        for step in range(16):
            if pickup and step < 8:
                continue
            acc = 1.0 if step % 4 == 0 else (0.7 if step % 2 == 0 else 0.38 + 0.12 * rng.random())
            if brk and step >= 12:
                continue
            put(drums, t_of(bar, step), H, 0.11 * acc)
        if not pickup:
            for step in ((0, 7, 10) if bar % 2 == 0 else (0, 6, 10, 15)):
                if brk and step >= 12:
                    continue
                put(drums, t_of(bar, step), K, 0.72)
                i = int(t_of(bar, step) * SR)
                n = int(0.16 * SR)
                duck[i : i + n] = np.minimum(duck[i : i + n], 0.45 + 0.55 * np.linspace(0, 1, n)[: max(0, min(n, N - i))] ** 1.5)
            for step in (4, 12):
                if brk and step == 12:
                    continue
                put(drums, t_of(bar, step), S, 0.62)
                if bar >= 5 and not outro:
                    put(drums, t_of(bar, step), C, 0.5)
            if bar % 2 == 1 and not brk:
                put(drums, t_of(bar, 14), OH, 0.12)
            if bar % 4 == 3 and not outro:  # fill into the next four
                for step, g in ((13, 0.3), (14, 0.42), (15, 0.55)):
                    put(drums, t_of(bar, step), S, g)
    # bass
    riff = PICKUP if pickup else ([] if last else (RIFF_A if bar % 2 == 1 else RIFF_B))
    for step, m, d16, accent, pop in riff:
        if brk and step >= 12:
            continue
        put(bassb, t_of(bar, step), bass(m, d16 * S16, accent, bool(pop)), 0.4)
    # clav
    if 1 <= bar < BARS - 1:
        for step, chord, d16 in (STAB_A if bar % 2 == 1 else STAB_B):
            if brk and step >= 12:
                continue
            up = step % 4 != 2
            sig = clav(chord, max(0.07, d16 * S16), 700 if up else 2400, 2600 if up else 800, 0.9)
            pan = 0.72 if (step // 2) % 2 == 0 else 0.28
            put(clavL, t_of(bar, step), sig, 0.95 * (1 - pan) * (0.6 if outro else 1))
            put(clavR, t_of(bar, step), sig, 0.95 * pan * (0.6 if outro else 1))
    # keys: a held chord every bar once the groove has settled
    if 5 <= bar < BARS - 1 and not brk:
        chord = [52, 59, 62, 66, 68] if bar % 2 == 1 else [57, 61, 64, 66, 71]
        put(keyb, t_of(bar, 0), keys(chord, 1.9), 0.42)

# The button: everything hits the one of the last bar and rings out.
end = t_of(BARS - 1, 0)
put(drums, end, K, 1.0)
put(drums, end, C, 0.5)
put(drums, end, OH, 0.3)
put(bassb, end, bass(E1 + 12, 1.6, 1.0), 0.6)
ring = clav(E9, 1.2, 2600, 500, 1.0)
put(clavL, end, ring, 0.6)
put(clavR, end, ring, 0.6)
put(keyb, end, keys([52, 59, 62, 66, 68, 71], 2.4), 0.45)

mono = drums + bassb * duck + keyb * duck
L = mono + clavL * duck
R = mono + clavR * duck
# a short room so it does not sound like a test tone
for d, g in ((0.031, 0.10), (0.047, 0.07), (0.071, 0.05)):
    k = int(d * SR)
    L[k:] += (clavR[:-k] + drums[:-k] * 0.4) * g
    R[k:] += (clavL[:-k] + drums[:-k] * 0.4) * g
mix = np.stack([L, R], axis=1)
mix = np.stack([onepole_lp(mix[:, 0], 13000.0), onepole_lp(mix[:, 1], 13000.0)], axis=1)
mix = np.tanh(mix * 1.15)
mix /= np.abs(mix).max() / 0.89
fade = int(0.6 * SR)
mix[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 2

with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((mix * 32767).astype("<i2").tobytes())
print(f"wrote {sys.argv[1]}: {N / SR:.2f}s, {BARS} bars at {BPM} BPM")
