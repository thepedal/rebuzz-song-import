"""Print a song's machine graph: name, library, position, outputs and inputs (source[channel]@amp).
usage: python3 -I tools/graph.py song.bmxml
Read this first for every new song: it shows the chains, which differ a little from song to song."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'stage2_import'))
import lib
from xml.etree.ElementTree import parse
r = parse(sys.argv[1]).getroot()
ms = [m for m in lib.machines(r) if m['lib'] != 'Modern Pattern Editor']
cs = lib.conns(r)
for m in ms:
    ins = [f"{c['src']}[{c['dc']}]@{c['amp']}" for c in cs if c['dst'] == m['name']]
    outs = [c['dst'] for c in cs if c['src'] == m['name']]
    print(f"{m['name']:22} {m['lib'][:26]:26} x={float(m['x']):+.2f} y={float(m['y']):+.2f} -> {outs}  <- {ins if len(ins) < 7 else len(ins)}")
