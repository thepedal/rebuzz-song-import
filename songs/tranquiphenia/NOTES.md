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
