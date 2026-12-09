# tormalescent_26
## Importer (2026-12-10)
From `tormalescent_009.bmx` (130 machines) and the user's screenshot with machines circled in red.
`tools/circled.py ... Master 72 1036 SGrid3_1_B 1490 410` -> 47 machines (`delete.json`), matching a visual read:
drum mixers mixIO_01_a/01_b/02_a/02_b, the centre column (jzComp_gates, Patch 2x2, genre_main, jzComp, pfilter,
jzComp6, mixIO2, FlasBox_main, X-Delay_main, DT BlkFx, Ninja, mixIO_B), Funkyverb3, the send block (Reverb, Philta,
Ninja2/3, FlasBox, Venus, Uranus a/b, Patch 8x8, Comp_drm_FX, pfilter3), MixerCtrl, PeerState, jzComp_bass01/02, the
master chain (Tool, Hyperion2, jzComp7, Limiter, Blue Cat's FreqAnalyzer), jzComp_syn_01/02, mixIO_synth_01/02,
mixIO_main, jzComp_samps. Editors pe2, pe3, pe7 went with them.
Result `tormalescent_009_importer.bmx`: 80 machines, 67 connections, 18 sequences. PeerLFO tracks on Uranus,
Uranus2 and Ninja cleared. `pfilter222` (after jzComp5) was not circled and is kept (traumient's importer dropped
it); its output is now a chain end like the jzComps. Stage 1 runs clean on it.

## Conversion
### tormalescent_26_002
Inputs: tormalescent_009.bmx (original, 130 machines), tormalescent_009_importer.bmx (73), user save
tormalescent_26_001.bmxml. BPM 134, TPB 12, drum patterns 48 rows.

- Four SampleGrids -> DrumGrid_01a/01b/02a/02b as traumient; kit chains and names as traumient apart from
  02a snare 3Band6 and toms 3Band62 (t_3Band_02a), 01a snare 3Band2 straight from the grid.
- New in sg2dg: Shuffle Size 128 at Step 12 (Step 16 on 2_B), about 0.25 tick (9 ms) on one row in 12/16, dropped
  with `"shuffle": "drop"` in sg.json (larger than the old 32 limit; the shuffle model is inferred). Global Human Vel
  8 in every SGrid3_1_A pattern -> Humanize Vel 6 on every kit lane (no track Human Vel anywhere).
- Snr_gate_02 -> PGain_01_b at 65534, as the original fed mixIO_01_b (+12 dB); every other wire 16384.
- Synths in the usual slot order. Voice 02a ends in pfilter222 after PComp5 (as in the original), so pfilter_02a
  feeds PGain_syn_02 ch 0. Bass: Bass_MX7 -> PComp_bass_01, Mars -> PComp_bass_02 (the original fed both jzComps).
  Vox: MTrk4 -> Ninja_voc_02 -> retrig_voc -> Matrix_vox.
- CCs: every MixerCtrl target is in the importer, no analogues. New: CC 96 drives Funkyverb2 Dry -> Hverb_02b Dry
  Level through fv2hv. Damp Freq differs up to 9 at CC 2-7: the original sends whole Damping steps (3, 6, 7, 10)
  where Damp Freq is steep, the curve follows the unrounded value.
- Template machines moved: PGain_02_a, PGain_02_b. MX7_01b is a stale template PControl_main name, renamed after
  the CC step by song.py.

## 004: kits instead of wavetable lanes
`python3 -I tools/dg_kits.py tormalescent_26_003.bmxml kits/ tormalescent_26_004.bmxml` (003 = the user's save of
002). Every DrumGrid lane (10 per machine) is now an embedded lane holding the wave as a WAV in its own format
(all Int16; 44.1 or 48 kHz, mono or stereo as stored), sample-exact; routing unchanged. Kits written as
DrumGrid_01a/01b/02a/02b.pdrumgrid.xml (defaults velocity 127, pitch 0, out = bus). The 40 drum waves are still in
the wavetable (003 28 MB -> 004 43 MB); wave 54 (50s60s90s) is the only other wave.
