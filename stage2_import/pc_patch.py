"""Replace whole Pedal Peer Control tracks in a saved .bmxml, keeping each track's existing MIDI channel/CC/flags.
usage: python3 -I pc_patch.py in.bmxml out.bmxml patch.json
patch.json: {"machine": "PControl_main", "tracks": {"25": {"label": "...", "asg": [[machine, flatParamIndex, targetTrack, [[x,y],...]], ...]}}}
Track numbers are as the window shows them (list index + 1). Points are window-space (Y' = 0 bottom)."""
import sys, re, base64, struct, json
IN, OUT, CFG = sys.argv[1:4]
cfg = json.load(open(CFG))
raw = open(IN, 'rb').read(); bom = raw.startswith(b'\xef\xbb\xbf')
txt = (raw[3:] if bom else raw).decode('utf-8')
m = re.search(r'^    <Machine>\r\n      <Library>[^<]*</Library>\r\n(?:(?!^    </Machine>).)*?^      <Name>%s</Name>.*?^    </Machine>\r\n'
              % re.escape(cfg['machine']), txt, re.M | re.S)
blk = m.group(0)
dm = re.search(r'(<Data>)([A-Za-z0-9+/=]+)(</Data>)', blk)
st = base64.b64decode(dm.group(2)); assert st[0] == 2 and struct.unpack_from('<I', st, 1)[0] == len(st) - 5
xb = st[5:]; xbom = xb.startswith(b'\xef\xbb\xbf')
x = (xb[3:] if xbom else xb).decode('utf-8'); crlf = '\r\n' in x; x = x.replace('\r\n', '\n')
a0 = x.index('  <TrackAssignments>\n') + len('  <TrackAssignments>\n'); a1 = x.index('  </TrackAssignments>\n')
L = re.findall(r'    <ArrayOfTrackAssignment />\n|    <ArrayOfTrackAssignment>\n.*?    </ArrayOfTrackAssignment>\n', x[a0:a1], re.S)
assert ''.join(L) == x[a0:a1]
g = lambda tag, s: re.search(r'<%s>(.*?)</%s>' % (tag, tag), s).group(1)
def asg(mn, pi, tt, src, pts):
    pt = ''.join('            <EnvPoint>\n              <X>%d</X>\n              <Y>%d</Y>\n            </EnvPoint>\n' % (a, b) for a, b in pts)
    return ('      <TrackAssignment>\n        <MachineName>%s</MachineName>\n        <ParamIndex>%d</ParamIndex>\n        <TargetTrack>%d</TargetTrack>\n'
            '        <MidiChannel>%s</MidiChannel>\n        <MidiController>%s</MidiController>\n        <MidiFeedback>%s</MidiFeedback>\n'
            '        <MidiIncDec>%s</MidiIncDec>\n        <MidiIncDecWrap>%s</MidiIncDecWrap>\n        <Mapping>\n          <Points>\n%s          </Points>\n'
            '        </Mapping>\n      </TrackAssignment>\n') % (mn, pi, tt, *[g(k, src) for k in ('MidiChannel', 'MidiController', 'MidiFeedback', 'MidiIncDec', 'MidiIncDecWrap')], pt)
labels = {}
for k, spec in cfg['tracks'].items():
    i = int(k) - 1; old = L[i]; assert '<MidiController>' in old, k
    print('track %s was: %s' % (k, re.findall(r'<MachineName ?/?>(.*?)(?:</MachineName>|)\s*<ParamIndex>(-?\d+)</ParamIndex>.*?<MidiController>(-?\d+)', old, re.S)))
    L[i] = '    <ArrayOfTrackAssignment>\n' + ''.join(asg(mn, pi, tt, old, pts) for mn, pi, tt, pts in spec['asg']) + '    </ArrayOfTrackAssignment>\n'
    labels[i] = spec['label']
x = x[:a0] + ''.join(L) + x[a1:]
a = x.index('  <TrackLabels>\n'); b = x.index('  </TrackLabels>\n')
items = re.findall(r'    <string[^\n]*\n', x[a:b])
for i, v in labels.items(): items[i] = '    <string>%s</string>\n' % v
x = x[:a] + '  <TrackLabels>\n' + ''.join(items) + x[b:]
if crlf: x = x.replace('\n', '\r\n')
nx = (b'\xef\xbb\xbf' if xbom else b'') + x.encode('utf-8')
blk2 = blk[:dm.start(2)] + base64.b64encode(b'\x02' + struct.pack('<I', len(nx)) + nx).decode() + blk[dm.end(2):]
txt = txt[:m.start()] + blk2 + txt[m.end():]
name = OUT.rsplit('/', 1)[-1].rsplit('.', 1)[0]
txt = re.sub(r'(<ReBuzzSong [^>]*? Name=")[^"]*(")', lambda mm: mm.group(1) + name + mm.group(2), txt, count=1)
open(OUT, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + txt.encode('utf-8'))
