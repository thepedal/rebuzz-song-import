"""LarsHa Funkyverb 1.2 values -> Pedal Hallverb 2.7.1 values (convert() of claude/bmx_swap/fv2hv.py, verbatim)."""
import math

TL = 32385 / 29761
LAST = {'Hall': (0, 79.0), 'Stage': (2, 57.0), 'Chamber': (3, 24.0)}


def up(x):
    return int(math.floor(x + 0.5))


def rt60(decay, size, diff, mult=1.0):
    g = decay / 100 * 0.95
    td = 0.7 * (0.5 + 0.5 * diff / 100)
    a = 3 * TL * size / 100 / (-4 * math.log10(g)) * mult
    b = 1.72 * size / 100 * math.log(1 / 0.7) / math.log(1 / td)
    return math.hypot(a, b)


def convert(fv):
    lowcut, highcut, pre, room, diff, bass, decay, damp, dry, rev = fv
    notes = []
    o = {}
    o['Pre Delay'] = pre
    size = up(100 * (room + 15) / 115 * (4453 / 20000) / (6680 / 29761))
    size = max(10, min(200, size))
    o['Size'] = size
    T = decay * 0.1
    target = math.hypot(T * (15553 + 6036) / 15553, 0.7826 * diff / 100)
    o['Decay'] = min(range(1, 101), key=lambda d: abs(rt60(d, size, diff) - target))
    o['Diffusion'] = diff
    bm = bass / 10
    o['Bass Mult'] = up((max(0.5, min(2.0, bm)) - 0.5) / 0.05)
    o['Crossover'] = 85
    if damp >= 201:
        o['Damping'] = 0
        o['Damp Freq'] = 72
    else:
        lnG = math.log(10) * (-3 * 0.77765 * (room + 15) / 115 / T)
        fc = damp * 100.0
        lnH = math.log(1 / math.sqrt(1 + (16000 / fc) ** 2))
        m = lnG / (lnG + 2 * lnH)
        if m < 0.20:
            m = 0.20
        o['Damping'] = up((1 - m) / 0.008)
        t = 2 / (1 + 1 / m)
        lnHf = lnG * (1 - t) / (2 * t)
        r2 = math.exp(-2 * lnHf) - 1
        f = fc * math.sqrt(max(r2, 1e-30))
        o['Damp Freq'] = max(0, min(100, up(100 * math.log(f / 1000) / math.log(12))))
    drydb = (dry - 361) * 0.1 if dry > 0 else None
    wetdb = (rev - 361) * 0.1 if rev > 0 else None
    o['extra_db'] = 0.0
    if drydb is not None and drydb > 0:
        if drydb > 0.5001:
            o['extra_db'] = drydb
            if wetdb is not None:
                wetdb -= drydb
        drydb = 0.0
    o['Dry Level'] = 0 if drydb is None else min(100, up(100 * 10 ** (drydb / 20)))
    o['Wet Level'] = 0 if wetdb is None else min(100, up(100 * 10 ** (wetdb / 20)))
    o['notes'] = notes
    return o
