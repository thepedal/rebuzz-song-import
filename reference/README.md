# reference

| File | What | Source |
|---|---|---|
| `buzz_new_control_template_20261204_043.bmxml` | the control template every song imports | the user, 2026-12-04 |
| `template_layout.json` | X/Y of the 89 imported template machines, as the user laid them out | read from `scarap_26_029.bmxml` (template 043 imported into scarap and wired by hand) |
| `drums_singer_ref.bmxml` | a Pedal DrumGrid v1.8.1 machine block (29 globals + 6 track params x 16) that `sg2dg.py` copies | `thepedal/pedal-robosing` a6532d7 `examples/drums_singer_ref.bmxml` (DrumGrid 713cdfb) |
| `pedal_src/PedalGate.cs` | parameter list for stage 1 | `thepedal/pedal-gate` abf6268 |
| `pedal_src/PedalHallverb.cs` | parameter list for stage 1 (v2.7.1) | `thepedal/pedal-hallverb` c0caaa4 |
| `pedal_src/Pedal30Band.cs` | parameter list for stage 1 (v1.0.0) | `thepedal/pedal-30band` 90c330a |
| `pedal_src/PedalComp.cs` | parameter list for stage 1 (v1.5) | `thepedal/pedal-comp` fc6cdd6 |

`stage1_bmx_swap/convert.py` reads `pedal_src/` (override with the `PEDAL_SRC` environment variable to point at
checkouts). If Hallverb's or Pedal Comp's parameters or DSP change, `fv2hv.py` / `jz2pc.py` need review and these
copies an update. Pedal Bass Filterer, 3Band, BlockFX, K-samoid, MegaKick and ReTrig lists are written into
`convert.py` (pedal-3band does not clone without credentials; Bass Filterer declares value descriptions that
`decls()` does not read).

The template's PControl_main tracks 21–36 hold stale assignments from the song it was made in; the CC step replaces
them (README, Known cases).
