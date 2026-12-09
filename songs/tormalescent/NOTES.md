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
