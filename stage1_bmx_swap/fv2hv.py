"""LarsHa Funkyverb 1.2 values -> Pedal Hallverb 2.7.1 values.
Rules: claude/ReBuzz_scumerous_26_Gate_Hallverb_3Band_in_BMX_2026-12-04.md"""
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
    if bm < 0.5:
        notes.append('bass decay %.1fx raised to 0.5x' % bm)
    if bm > 2.0:
        notes.append('bass decay %.1fx lowered to 2.0x' % bm)
    o['Bass Mult'] = up((max(0.5, min(2.0, bm)) - 0.5) / 0.05)
    o['Crossover'] = 85
    # damping
    if damp >= 201:
        o['Damping'] = 0
        o['Damp Freq'] = 72
    else:
        lnG = math.log(10) * (-3 * 0.77765 * (room + 15) / 115 / T)
        fc = damp * 100.0
        lnH = math.log(1 / math.sqrt(1 + (16000 / fc) ** 2))
        m = lnG / (lnG + 2 * lnH)
        if m < 0.20:
            notes.append('damping %.2fx floored at 0.20x' % m)
            m = 0.20
        o['Damping'] = up((1 - m) / 0.008)
        t = 2 / (1 + 1 / m)
        lnHf = lnG * (1 - t) / (2 * t)
        r2 = math.exp(-2 * lnHf) - 1
        f = fc * math.sqrt(max(r2, 1e-30))
        o['Damp Freq'] = max(0, min(100, up(100 * math.log(f / 1000) / math.log(12))))
    # low cut
    o['Wet Low Cut'] = 0
    if lowcut <= 19:
        o['Low Cut'] = 0
    else:
        v = 100 * math.log(lowcut / 20) / math.log(40)
        if lowcut > 800:
            o['Wet Low Cut'] = 100
            notes.append('low cut %d Hz: 800 Hz input plus 1 kHz wet' % lowcut)
        o['Low Cut'] = max(0, min(100, up(v)))
    if highcut >= 201:
        o['Wet High Cut'] = 100
    else:
        v = 100 * math.log(highcut * 0.1) / math.log(20)
        if v < 0:
            notes.append('high cut %.1f kHz below 1 kHz' % (highcut * 0.1))
        o['Wet High Cut'] = max(0, min(100, up(v)))
    # levels
    drydb = (dry - 361) * 0.1 if dry > 0 else None
    wetdb = (rev - 361) * 0.1 if rev > 0 else None
    o['extra_db'] = 0.0
    if drydb is not None and drydb > 0:
        if drydb <= 0.5001:
            notes.append('dry +%.1f dB -> 0 dB' % drydb)
        else:
            o['extra_db'] = drydb
            if wetdb is not None:
                wetdb -= drydb
        drydb = 0.0
    o['Dry Level'] = 0 if drydb is None else min(100, up(100 * 10 ** (drydb / 20)))
    o['Wet Level'] = 0 if wetdb is None else min(100, up(100 * 10 ** (wetdb / 20)))
    o['wetdb'] = wetdb
    if wetdb is not None and wetdb > 0:
        notes.append('wet %+.1f dB above 0 dB' % wetdb)
    # early reflections
    last = 3.0588 * (room + 3)
    for nm in ('Hall', 'Stage', 'Chamber'):
        idx, tap = LAST[nm]
        es = 100 * math.log(last / (tap * 0.5)) / math.log(4)
        if es >= 0 or nm == 'Chamber':
            break
    if es > 100.5:
        notes.append('early taps %.0f ms wanted, %s gives %.0f ms at most' % (last, nm, tap * 2))
    o['ER Pattern'] = idx
    o['er_name'] = nm
    o['ER Size'] = max(0, min(100, up(es)))
    o['Mod Rate'] = 0
    o['Mod Depth'] = 0
    o['Early Mix'] = 25
    o['Width'] = 100
    o['Freeze'] = 0
    o['notes'] = notes
    return o


def row(o):
    return '%d | %d | %d | %d | %d | %d / %d | %d | %d | %d / %d | %s %d' % (
        o['Pre Delay'], o['Size'], o['Decay'], o['Diffusion'], o['Bass Mult'], o['Damping'], o['Damp Freq'],
        o['Low Cut'], o['Wet High Cut'], o['Wet Level'], o['Dry Level'], o['er_name'], o['ER Size'])


# rows of the scarp_26, scumerous_26 and sprawl_26 tables (sprawl rows written before the Stage/Chamber rule
# and the +0.5 dB / output-side rules are left out where those rules change them)
T = '''50 159 0 42 76 7 35 86 145 285 | 0 | 49 | 87 | 76 | 4 | 83 / 89 | 25 | 92 | 42 / 8 | Hall 90
50 37 0 23 100 10 28 1 362 0 | 0 | 33 | 90 | 100 | 10 | 100 / 0 | 25 | 44 | 0 / 100 | Hall 50
50 37 130 30 100 5 56 196 156 175 | 130 | 39 | 96 | 100 | 0 | 72 / 95 | 25 | 44 | 12 / 9 | Hall 68
46 35 2 9 100 18 7 46 199 130 | 2 | 21 | 76 | 100 | 26 | 77 / 81 | 23 | 42 | 7 / 15 | Stage 18
46 37 2 10 100 18 26 46 277 199 | 2 | 22 | 94 | 100 | 26 | 100 / 69 | 23 | 44 | 15 / 38 | Hall 0
46 148 15 32 100 18 3 153 194 158 | 15 | 41 | 25 | 100 | 26 | 11 / 94 | 23 | 90 | 10 / 15 | Hall 72
46 37 2 48 100 18 14 139 361 311 | 2 | 54 | 61 | 100 | 26 | 36 / 93 | 23 | 44 | 56 / 100 | Hall 99
46 60 2 39 0 2 14 46 284 265 | 2 | 47 | 67 | 0 | 0 | 74 / 81 | 23 | 60 | 33 / 41 | Hall 85
46 35 2 9 100 18 7 46 236 119 | 2 | 21 | 76 | 100 | 26 | 77 / 81 | 23 | 42 | 6 / 24 | Stage 18
46 30 2 10 30 6 35 46 240 201 | 2 | 22 | 97 | 30 | 2 | 100 / 60 | 23 | 37 | 16 / 25 | Hall 0
46 175 0 9 52 1 11 201 160 108 | 0 | 21 | 82 | 52 | 0 | 0 / 72 | 23 | 96 | 5 / 10 | Stage 18
46 37 2 10 33 1 14 46 256 224 | 2 | 22 | 85 | 33 | 0 | 94 / 81 | 23 | 44 | 21 / 30 | Hall 0
46 60 2 26 100 18 22 46 361 240 | 2 | 35 | 85 | 100 | 26 | 93 / 81 | 23 | 60 | 25 / 100 | Hall 58
50 159 0 42 76 7 35 86 361 118 | 0 | 49 | 87 | 76 | 4 | 83 / 89 | 25 | 92 | 6 / 100 | Hall 90
50 37 0 23 100 10 28 121 362 144 | 0 | 33 | 90 | 100 | 10 | 77 / 92 | 25 | 44 | 8 / 100 | Hall 50
50 37 130 32 19 5 45 196 329 202 | 130 | 41 | 93 | 19 | 0 | 64 / 95 | 25 | 44 | 16 / 69 | Hall 72
50 37 34 84 100 10 31 194 259 75 | 34 | 85 | 71 | 100 | 10 | 32 / 95 | 25 | 44 | 4 / 31 | Hall 100
50 37 34 8 100 10 10 71 235 156 | 34 | 20 | 83 | 100 | 10 | 78 / 87 | 25 | 44 | 9 / 23 | Stage 12
46 35 2 9 8 4 7 46 271 205 | 2 | 21 | 70 | 8 | 0 | 77 / 81 | 23 | 42 | 17 / 35 | Stage 18
46 37 2 10 100 18 26 46 307 212 | 2 | 22 | 94 | 100 | 26 | 100 / 69 | 23 | 44 | 18 / 54 | Hall 0
46 148 15 32 100 18 3 153 353 282 | 15 | 41 | 25 | 100 | 26 | 11 / 94 | 23 | 90 | 40 / 91 | Hall 72
46 37 2 11 100 18 51 77 380 323 | 2 | 22 | 99 | 100 | 26 | 100 / 72 | 23 | 44 | 52 / 100 | Hall 6
46 60 2 39 100 18 22 46 361 297 | 2 | 47 | 79 | 100 | 26 | 86 / 81 | 23 | 60 | 48 / 100 | Hall 85
19 1 2 4 5 4 7 46 198 71 | 2 | 16 | 77 | 5 | 0 | 84 / 81 | 0 | 0 | 4 / 15 | Chamber 42
46 30 2 10 30 6 35 46 209 168 | 2 | 22 | 97 | 30 | 2 | 100 / 60 | 23 | 37 | 11 / 17 | Hall 0
46 175 15 32 100 18 3 201 243 200 | 15 | 41 | 25 | 100 | 26 | 0 / 72 | 23 | 96 | 16 / 26 | Hall 72
46 37 2 10 100 18 14 46 250 205 | 2 | 22 | 86 | 100 | 26 | 94 / 81 | 23 | 44 | 17 / 28 | Hall 0
50 159 0 66 55 7 22 177 278 272 | 0 | 70 | 68 | 55 | 4 | 32 / 94 | 25 | 92 | 36 / 38 | Hall 100
50 37 0 23 100 10 28 103 362 122 | 0 | 33 | 90 | 100 | 10 | 82 / 91 | 25 | 44 | 6 / 100 | Hall 50
46 37 2 10 100 18 11 46 361 277 | 2 | 22 | 82 | 100 | 26 | 88 / 81 | 23 | 44 | 38 / 100 | Hall 0
46 60 2 39 14 5 22 46 361 144 | 2 | 47 | 79 | 14 | 0 | 86 / 81 | 23 | 60 | 8 / 100 | Hall 85
46 35 2 18 12 2 7 46 215 130 | 2 | 28 | 61 | 12 | 0 | 67 / 81 | 23 | 42 | 7 / 19 | Hall 35
46 30 2 10 30 6 35 46 266 130 | 2 | 22 | 97 | 30 | 2 | 100 / 60 | 23 | 37 | 7 / 33 | Hall 0
46 175 15 32 100 18 3 201 125 82 | 15 | 41 | 25 | 100 | 26 | 0 / 72 | 23 | 96 | 4 / 7 | Hall 72
46 37 2 10 100 18 14 46 264 193 | 2 | 22 | 86 | 100 | 26 | 94 / 81 | 23 | 44 | 14 / 33 | Hall 0
46 35 2 18 2 1 7 154 207 137 | 2 | 28 | 61 | 2 | 0 | 31 / 94 | 23 | 42 | 8 / 17 | Hall 35
46 60 2 26 100 18 22 46 421 303 | 2 | 35 | 85 | 100 | 26 | 93 / 81 | 23 | 60 | 26 / 100 | Hall 58'''

if __name__ == '__main__':
    bad = 0
    lines = T.split('\n')
    for l in lines:
        p = [x.strip() for x in l.split('|')]
        o = convert([int(x) for x in p[0].split()])
        exp = ' | '.join(p[1:])
        if row(o) != exp:
            bad += 1
            print('DIFF', p[0], '\n  exp', exp, '\n  got', row(o), o['notes'])
    print(len(lines), 'rows,', bad, 'mismatches')
