"""Machines the user circled in red on a Buzz machine-view screenshot -> delete.json for make_importer.py.

usage: python3 -I tools/circled.py original.bmx screenshot.png NAME1 X1 Y1 NAME2 X2 Y2 [out delete.json]
NAMEn Xn Yn: two machines far apart (e.g. Master and a machine in the opposite corner) and the pixel position of
the middle of their name label in the screenshot; they fix the canvas -> pixel mapping (Buzz draws X and Y
linearly). Red strokes (R > 170, G and B < 90) are thickened, closed regions filled; a machine whose centre falls in
a filled region is circled. Needs numpy, scipy, Pillow. Pattern XP editors are not listed: make_importer.py removes
the editors of deleted machines itself. Check the list against the screenshot before using it.
"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'stage2_import'))
import bmxfull
import numpy as np
from PIL import Image
from scipy import ndimage as nd

bmxp, png = sys.argv[1:3]
n1, x1, y1, n2, x2, y2 = sys.argv[3:9]
out = sys.argv[9] if len(sys.argv) > 9 else None
s = bmxfull.Song(open(bmxp, 'rb').read())
M = {m.name.lstrip(b'\x01').decode('latin1'): m for m in s.mach}
a, b = M[n1], M[n2]
kx = (float(x2) - float(x1)) / (b.x - a.x); cx = float(x1) - a.x * kx
ky = (float(y2) - float(y1)) / (b.y - a.y); cy = float(y1) - a.y * ky
im = np.asarray(Image.open(png).convert('RGB')).astype(int)
r, g, bl = im[..., 0], im[..., 1], im[..., 2]
red = (r > 170) & (g < 90) & (bl < 90) & (r - g > 110)
red = nd.binary_dilation(red, iterations=4)
lab, n = nd.label(nd.binary_fill_holes(red))
inside, outside = [], []
for m in s.mach:
    if m.dll == b'Jeskola Pattern XP': continue
    X, Y = int(round(cx + m.x * kx)), int(round(cy + m.y * ky))
    nm = m.name.lstrip(b'\x01').decode('latin1')
    if 0 <= X < im.shape[1] and 0 <= Y < im.shape[0] and lab[Y, X]:
        inside.append((int(lab[Y, X]), nm))
    else:
        outside.append(nm)
print('circled (%d), by region:' % len(inside))
for reg in sorted({r_ for r_, _ in inside}):
    print('  %2d: %s' % (reg, ', '.join(nm for r_, nm in inside if r_ == reg)))
print('not circled (%d): %s' % (len(outside), ', '.join(outside)))
if out:
    json.dump({'delete': [nm for _, nm in inside]}, open(out, 'w'), indent=1)
