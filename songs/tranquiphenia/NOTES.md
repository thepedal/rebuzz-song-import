# tranquiphenia_26
## Importer (2026-12-10)
From `tranquiphenia25_019.bmx` (345 machines, 268 without editors). No screenshot: `delete.json` (67 machines) was
chosen by analogy with the circled importers of slain, traumient and tormalescent: everything the control template
replaces. Master chain (Hyperion_MASTER, Tool, jzComp2, Limiter, Blue Cat's FreqAnalyzer), mixIO_main, synth
mixers and their jzComps, jzComp_samps, jzComp_bass01/02, the send block (mixIO_pre_fx, six gate_*, Philta_a,
Ninja_a, FlasBox_a, Venus_a, Neptune_a, Panz_tethys, Limiter2, six nothing_*, Patch 8x8, six SVerb_b*,
mixIO_post_fx, pfilter_drm_fx, Comp_drm_FX), the centre column (mixIO_B, DT BlkFx, pdly, mixIO2, jzComp6,
Hyperion6, genre_main, jzComp), drum mixers mixIO_01_a/01_b/02_a/02_b, mixIO_12_ab, mixIO_fx, and new for this
song the four FX drum busses mixIO_1_A_FX ... mixIO_2_B_FX with their jzComp_X_FX (the template's PGain_xx_fx ->
Matrix_xx_FX -> PComp_xx_FX). MixerCtrl, PeerState. 15 editors went with them.
Result: 263 machines, 235 connections, 56 sequences. Kept: every Matilde Tracker drum lane with its gate chain and
its fgate -> Zephod filter chain, the four amen/break chains, the sample chains (slice3/slice32 -> ... -> LR X-over),
all synth chains, bass (left only, Mars2), PeerChords, PeerEnv chain, PeerLFO_rect.

Song shape, different from the earlier songs: drums are Matilde Tracker3 (no SampleGrid, so no stage 2), four
kits, each lane split into a dry chain (gate/Hverb/3Band/30-band -> old mixIO_0x_x) and an FX chain (fgate ->
Zephod filter -> old mixIO_x_X_FX), plus a break per kit (MTrk_Amen.. -> amen_gate -> amen_30-band -> FX bus).
The r_ lanes (r_gate_xx, r_fgate_xx) have no input in the original.

## Stage 1 (2026-12-10)
Converter changes (paths that used to stop the script; earlier songs never reach them):
- FSM Philta with patterns: allowed when every PATT row is a no-value row; rewritten with no tracks and the ten
  Bass Filterer globals, PAT2 column records group 2 -> 1. Its Pattern XP columns (pe38) need no change: flat
  index = globals + index, Philta has no globals, so 0-7 track 0 = Bass Filterer globals 0-7 (same names/ranges).
- Joachims Hyperion with empty patterns: rewritten in the 30-band sizes (as Enceladus); names with `Hyper`/`hyper`
  but not `Hyperion` become `30-band` (k_30-band_01a, amen_30-band_01a ...).
- verify.py: those two cases; PAT2 now checked (unchanged except the Bass Filterer groups).
Swapped: 45 gates, 12 Funkyverb -> Hallverb, 12 Hyperion -> 30-band, 8 jzComp -> PComp, 6 Enceladus -> 3Band,
1 Qsamo -> K-samoid, 1 Philta -> Bass Filterer. Connection gains: Uranus_02b1 -> PComp_02b1 17170 -> 22078,
Uranus_02b2 -> PComp_02b2 16384 -> 7985, Uranus_02b3 -> PComp_02b3 14920 -> 12002, Hallverb32 -> slice_02a2
13587 -> 16524, Hverb_cym_01 -> c_gate_01a 16384 -> 20390.

## Finish: tranquiphenia_26_002 (2026-12-10)
From the user's save `tranquiphenia_26_001.bmxml`. No SampleGrids (Matilde Tracker drums), so no stage 2.

**Lost on the ReBuzz load (in the user's save already):**
- `left only` (kibibu Left) is gone; the save has MX7_bass -> Mars2 directly at 6733.
- `EP_01_c`, `EP_01_a` (Bigyo Earth Plate) are placeholders: no attributes, no data, track count 0 (the .bmx had
  16 and 13 tracks). main_PeerChord's targets for them are empty. Voices 01c and 02a have no source until Earth
  Plate loads in ReBuzz (or is replaced).

**Wiring (`wire.json`)**, four kits, each split as the original: dry chain ends -> PGain_<kit> ch 0-4 (k s h t c);
FX chain ends (Zephod filters) + the break -> PGain_<kit>_fx ch 0-5 (k s h t c amen), so the template's
Matrix_xx_FX -> PComp_xx_FX stands where mixIO_x_X_FX -> jzComp_X_FX was. Dry chain ends do not also go to the _fx
mixer (the original kept them apart). Kicks keep the original's amps into the old mixer (01a 15635, 01b 12966).
The r_ lanes (no input) are left unwired.
Synths by the user's voice names (not the connection order, which had 01b first): PComp_01a/01b/01c -> syn_01
ch 0/1/2; Limiter_02a, Limiter_02b, PComp_02c -> syn_02 ch 0/1/2.
Bass: MX7_bass -> PComp_bass_01 at 3039 (= 6733 x 7395 / 16384, the old left only -> jzComp_bass01 path; now
stereo, it was left channel only), Mars2 -> PComp_bass_02 at 10755.
Samples (new role): LR X-over -> Matrix_vox (no vox chain in this song; Matrix_vox -> PComp_vox stands for
jzComp_samps). PGain_main has 7 tracks, all used.
25 template machines moved (`song.py layout`).

**Names (`map.json`, 98):** trackers `MTrk_bass_01a` -> `k_MTrk_01a` etc.; FX filters `BFilter_k_01a` ->
`k_BFilter_01a`; breaks `amen_MTrk_01a/01b/02a/02b`, `cold_MTrk_01a` + `cold_gate_01a`, the think2 vocal chain
`voc_MTrk_02b`, `voc_Fractal_02b`, `voc_Hverb_02b`. Synth chains `<kind>_<voice>`; the 02a synth's 30-band is
`30-band_02a1` (rename.py checks names in one pass and the kick gives up `30-band_02a` in the same step).

**CCs (`pc.json`, `pcpatch.json`):** all 12 assigned tracks copied (Philta_02b Cutoff/Resonance -> Filterer_02b
globals, TargetTrack -1: `peerctrl_to_pcontrol.py` and `verify_full.py` now handle a native track parameter that
is a global on the new machine). Analogues: 25 MX7_01b M1 amount, 26 MX7_01b M2 amount (as strap), 30 Hverb_02a2
and Hverb_02a3 Wet Level (0-85, as strap). CC sim max diff 1.

## 004 (2026-12-10)
From the user's `tranquiphenia_26_003.bmxml`: the 28 `<Library>Matilde Tracker3</Library>` lines -> `Matilde Tracker`
(song Name aside, nothing else changed).

## 005: drum kits -> Pedal DrumGrid (2026-12-10, `stage2_import/pc2dg.py`, `kits.json`)
The kit drums were four BTDSys PeerChords (`drm_PCd_<kit>`), each driving five Matilde Trackers (k s h t c,
targets: note param 0, velocity param 2). The trackers' patterns only set Wave; every hit came from the PeerChord
(arpeggiator with shuffle, chord types used as rests, pitched roots, strum/simple delay, note cut). The user chose:
one DrumGrid per kit, break/sample trackers left as Matilde Tracker.

PeerChord rules: read from `BTDSys PeerChord.x64.dll` (v1.1b, wasteddesign/ReBuzz `RunTime/Gear/Generators`):
parameter strings in the dll; Tick 0x1800076d0 (track block -> state), Work step 0x180005b80, arp note-on
0x1800047b0, arp step 0x180005050, chord play 0x180005610, note queue 0x180007bf0, send 0x180007d60, walk
0x180007cb0, chord table at .data 0x180010000. Key facts: chord/arp note i -> target track (First Track + i), so
on the 1-track trackers only note 0 sounds (the kicks have 4 tracks: notes 0-3 sound); chord mode first sends
note-offs to tracks n..5; Step Len 80-FF = whole ticks, the first step fires on the note-on tick; shuffle counts
fired steps; velocity -> target Volume = int(254 x Vel / 65534).

Simulated from tick 0 with the PeerChords' saved values applied as a first Tick (Buzz loads state that way).
Result (`pc2dg_report.txt`): DrumGrid_01a 445 hits / 8 lanes, 01b 458 / 8, 02a 455 / 7, 02b 473 / 7 (lane =
role x tracker track x wave, bus = role, choke group per tracker track). Delays in 1/12 tick (rounded from
tick/128), 05 Pitch for roots other than C-4, 06 Cut for note-offs within 254 subticks (3 dropped on 02b where
both slots were taken), Master Gain from the loudest hit (186 / 149 / 186 / 149).

Not carried over: Rand Vel (0.8-6 % random); volume-only changes on ringing notes (cymbal swells: 44, 53, 12, 13);
the stray hits after the drum patterns end at tick 1024 (arps with Step Len 128 ticks keep firing every 128 ticks to
the song end at 7168 in the original: kick and hats on every kit, plus toms on 02b, alternating C-4/C-5; 480 hits);
the kick tracker's one `01 05` effect (k_MTrk_01a/01b).
Removed: the 4 PeerChords, 20 trackers, their 20 editors and sequences; the PeerChord editors now hold the
DrumGrid patterns; tracker outputs moved onto the DrumGrid's buses (same destinations, amps, order).
`verify_pc2dg.py`: 300 other machines byte-identical, connections/sequences/tail as expected, states and editor
blobs parse.

## 006: Slice n Dice -> Pedal C-fader (2026-12-10, `stage2_import/slice2cf.py`, `cfader.json`)
Input: the user's `tranquiphenia_26_004.bmxml` (all Slice n Dice muted for overload). First `pc2dg.py` again (same
hits as 005), then the eight slices -> C-fader v1.0.0 from a real saved block (`reference/cfader_ref.bmxml`, user's
ReBuzz 1852 save). Fade x 1.25 at Channels 3 (exact bus gains), Inertia copied, Curve Linear, all unmuted.
Each slice input's Input<k> bus became that connection's destination pin (14 pins moved; slice3/slice32 had C, B, A).
Names: C-fader_01a, _02a1, _02a2, _02b1, _02b2, C-fader_samps_01 (slice3), _samps_02 (slice32), C-fader_samps (slice).
PControl_main tracks 21, 29, 32, 35, 36 retargeted (labels now C-fader); CC sim within 1 of 240.
No slice had pattern data or a sequence; 4 had editors (rewritten with the 4 C-fader columns).
