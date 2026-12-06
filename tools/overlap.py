"""Find imported template machines that sit on top of the song's own machines, and the nearest clear spot for each.

usage: python3 -I tools/overlap.py song.bmxml imported.bmxml [moves.json]
song.bmxml     the song before the template was imported (its machines are the ones to keep clear of)
imported.bmxml the output of build_import.py
moves.json     if given, write {name: [x, y]} for the machines to move; copy it into the song's wire.json 'positions'
Overlap = |dx| < 0.21 and |dy| < 0.10 (one machine box on the ReBuzz canvas); search on a 0.02 grid, within +-2.
"""
import sys, json, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'stage2_import'))
import lib
from xml.etree.ElementTree import parse

DX, DY = 0.21, 0.10


def find_moves(song_path, imported_path):
    song = {m['name'] for m in lib.machines(parse(song_path).getroot())}
    ms = [m for m in lib.machines(parse(imported_path).getroot()) if m['lib'] != 'Modern Pattern Editor']
    pos = {m['name']: (float(m['x']), float(m['y'])) for m in ms}
    T = [n for n in pos if n not in song]
    hit = lambda a, b: abs(a[0] - b[0]) < DX and abs(a[1] - b[1]) < DY
    bad = [t for t in T if any(hit(pos[t], pos[s]) for s in pos if s in song)]
    moves = {}
    for t in bad:
        x0, y0 = pos[t]; best = None
        for i in range(-40, 41):
            for j in range(-40, 41):
                p = (x0 + i * 0.02, y0 + j * 0.02)
                if abs(p[0]) > 2 or abs(p[1]) > 2: continue
                if any(hit(p, pos[o]) for o in pos if o != t): continue
                d = i * i + j * j
                if best is None or d < best[0]: best = (d, p)
        moves[t] = [round(best[1][0], 4), round(best[1][1], 4)]; pos[t] = best[1]
    return bad, moves


if __name__ == '__main__':
    bad, moves = find_moves(sys.argv[1], sys.argv[2])
    print('overlapping song:', bad)
    if moves: print(moves)
    if len(sys.argv) > 3: json.dump(moves, open(sys.argv[3], 'w'))
