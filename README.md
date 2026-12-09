# rebuzz-song-import

Converts a Buzz 1503 song to ReBuzz with Pedal machines, the control template, one naming scheme and the
MixerCtrl CCs moved into Pedal Peer Control. Everything works on the song files as text/bytes: anything a step does
not touch stays byte-identical.

```
python3 -I song.py importer <song>_NNN.bmx <song> out_dir/                     # stage 0, only if no importer yet
python3 -I song.py swap   <song>_importer.bmx out_dir/                         # stage 1
        -> open out_dir/<song>_importer_pedal.bmx in ReBuzz, check it loads, save as .bmxml
python3 -I song.py graph  saved.bmxml                                           # read the song
        -> write songs/<song>/{wire,map,pc}.json (copy the nearest song's and edit)
python3 -I song.py layout <song> saved.bmxml --write                            # template machines off the song's
python3 -I song.py finish <song> saved.bmxml <song>_original.bmx out/<song>_26_NNN.bmxml
```

Python 3.10+, standard library only. Always run with `-I`.

## The stages

| # | Where | Script (folder) | Config | Result |
|---|---|---|---|---|
| 0 | original `.bmx` | `make_importer.py` (`stage1_bmx_swap/`) | `delete.json` | importer: circled machines (and their editors) deleted as Buzz deletes them |
| 1 | importer `.bmx` | `convert.py` + `verify.py` (`stage1_bmx_swap/`) | none | native machines swapped for Pedal ones inside the .bmx |
| — | ReBuzz | the user opens stage 1 and saves `.bmxml` | | Pattern XP becomes Modern Pattern Editor data |
| 2 | `.bmxml` | `sg2dg.py` + `verify_sg2dg.py` | `sg.json` (only if SampleGrids) | SampleGrid 3 → Pedal DrumGrid |
| 3 | `.bmxml` | `build_import.py` | `wire.json` | control template imported (as Import Song does) and wired |
| 4 | `.bmxml` | `rename.py` | `map.json` | machines renamed to the scheme |
| 5 | `.bmxml` + original `.bmx` | `peerctrl_to_pcontrol.py` | `pc.json` | MixerCtrl tracks 10–25 → PControl_main tracks 21–36 |
| 5b | `.bmxml` | `pc_patch.py` | `pcpatch.json` (optional) | extra PControl_main track edits (e.g. an analogue for an empty CC) |
| check | | `verify_full.py` | | references, untouched originals, CC simulation |

`song.py finish` runs 2–5b and the check. Stage 2 has to come after the ReBuzz save: in the `.bmx` the SampleGrids'
own patterns are empty and their notes live in Pattern XP, which ReBuzz converts on load.

The output's song `Name` is the out file's stem. Name the output as the next version after the file the user sent.

## Per song: what to do

0. **Importer, if the user has not made one:** the user circles the machines to delete on a screenshot of the
   machine view. `python3 -I tools/circled.py original.bmx shot.png Master X Y <far machine> X Y
   songs/<song>/delete.json` (pixel centres of two name labels), check the list against the picture, then
   `song.py importer`. Read `importer_report.txt`: kept machines whose output is now unconnected are the chain ends
   the template gets wired to. A Peer LFO track whose target is deleted is cleared (as Buzz does); a PeerChord or
   other machine still naming a deleted machine stops the script.
1. **Stage 1** with `song.py swap`. Read `swap_report.txt` for connection gain moves and converter notes worth
   hearing. Send the `_pedal.bmx`; the user opens it in ReBuzz and saves `.bmxml`.
2. **Read the song:** `song.py graph saved.bmxml` (chains as ReBuzz saved them) and
   `python3 -I tools/inspect_original.py original.bmx` (synth mixer slot order, Funkyverbs, MixerCtrl tracks 10–25).
3. **Write `songs/<song>/`**, starting from the most similar song:
   - `wire.json` `wiring`: `[source, destination, destination channel, amp]`. Drum mixers, synth chain ends into
     PGain_syn_01/02, bass ends into PComp_bass_01/02, vox end into Matrix_vox (see Conventions).
   - `map.json` `renames` {old: new} (XmlConvert-encoded names: a leading digit is `_x003N_`), `side` {old: left|right}
     for drums (asserted against canvas X).
   - `pc.json` `machines` {name in the original .bmx: new name}, 16 `labels`.
   - `sg.json` `machines` {SampleGrid: DrumGrid name} if there are SampleGrids.
   - `pcpatch.json` if a CC track needs an analogue (see Conventions).
4. **Layout:** `song.py layout <song> saved.bmxml --write` puts clear spots for overlapping template machines into
   `wire.json` `positions`.
5. **Finish:** `song.py finish ...`; read the CC report and the verify lines; send the file.
6. Add the song to `tests/expected.json` (input and output md5s) and commit `songs/<song>/` with a `NOTES.md`.

## Conventions (agreed with the user)

**Drums** `<role>_<kind>_<set>`: role `k_` kick, `s_` snare, `h_` hats, `t_` toms, `c_` cymbals; set `_01a` = the
left-hand set (canvas X < 0), `_01b` = the right. With four kits (four DrumGrids) the sets are the kits: `_01a`,
`_02a` left, `_01b`, `_02b` right; DrumGrids are `DrumGrid_<set>`.

**Synths** `<kind>_<voice>`: voice = PGain_syn slot: `01a/01b/01c` → PGain_syn_01 ch 0/1/2, `02a/02b/02c/02d` →
PGain_syn_02 ch 0/1/2/3, in the order the original's jzComps fed mixIO_synth_01/02 (PComp3, 4, 43 → syn_01;
PComp5, 2, 42, 52 → syn_02 in every song so far). Hallverb → `Hverb`. Bass, vox, mixers and template machines keep
their names.

**Drum mixers:** two kits: gates → PGain_01_a and PGain_01_a_fx (left), PGain_01_b and _fx (right); raw sources →
PGain_02_a / PGain_02_b; PGain_02_x → PGain_02_x_fx; PGain_01_a amps 3390/4802/8474 (k/s/h, from scarap_26_029).
Four kits: each kit's chain ends → its own mixer and `_fx`, ch 0–4 = buses 1–5.

**Chains whose continuation is missing** in the importer song (no jzComp, no vox FX) go straight to the template's
input for that role; say so to the user.

**CCs:** MixerCtrl tracks 10–25 (ch 1, CC 81–96) → PControl_main window tracks 21–36 (lists 20–35). CC numbers,
channels and curves are kept (Y inverted: Y' = 65535 − Y). Same machine: copied (name and range asserted).
Funkyverb2 → Hallverb via fv2hv: Damping → Damping + Damp Freq, Reverb → Wet Level, Dry → Dry Level (tormalescent),
curves resampled from the unrounded formulas (within 1 step; Damp Freq up to 4 at the bottom, 9 in tormalescent). Blank assignments are kept. **A CC track left
with no machine gets an analogue on the same voice** (the user wants every track 21–36 doing something): the
original role in the other songs, or the nearest control the voice has (stare: MX7 M1/M2 amount + M1 Decay for
K-samoid Cutoff/Resonance/EnvMod; strap: Hverb Wet Level for an effect's Dry/Wet). Put it in `pcpatch.json` and
tell the user.

**Levels:** the user sets levels by ear; report gain moves, do not fix them.

## Known cases

- **Template PControl_main stale targets.** The template's PControl_main tracks 21–36 hold assignments from the
  song it was made in (C-fader_01a, PanzDelay_01a, MX7_01a/01b, HDist, Uranus_01b, C-fader_02a1, MX7_02a,
  Saturn_02a, Filterer_02b, C-fader_02b1/2). A song machine with one of those names (strap: `HDist`) makes
  `rename.py` stop; `song.py` renames such machines after the CC step, which replaces those tracks.
- **Editor name clashes** get ` | N` (first free N from 2; pe10/pe18 → ` | 5` because the template holds ` | 2..4`).
- **PatternCore columns:** some saves keep column records naming their machine; `rename.py` renames them.
- **Track-parameter CC targets** (traumient: guitar string tuning): flat index = globals + index, TargetTrack =
  native track.
- **SampleGrid shuffle above Size 32** stops sg2dg; `"shuffle": "drop"` in `sg.json` drops it and reports it
  (tormalescent: Size 128, Step 12/16). Global Human Vel in patterns goes to every kit lane's Humanize Vel.
- **Peer LFO targets** on swapped machines: stage 1 renames them and moves Funkyverb indices to Hallverb's; track
  Min/Max are not rescaled (strap: `Hverb_snr_01` Wet High Cut sweep is darker at the bottom).

## Folders

| Folder | What |
|---|---|
| `stage1_bmx_swap/` | `bmx.py` (sections, PARA, MACH), `patt.py` (CONN, PATT), `fv2hv.py` (Funkyverb → Hallverb 2.7.1; run alone: 37 rows, 0 mismatches), `jz2pc.py` (Joachims Compressor → Pedal Comp 1.5), `convert.py`, `verify.py`. Swaps: Qsamo → K-samoid, ld gate → Gate, Funkyverb → Hallverb, Doof → MegaKick, Enceladus → 3Band, dt_blockfx → BlockFX, Hyperion → 30-band, Joachims Compressor → Pedal Comp, Genre → ReTrig, FSM Philta → Bass Filterer. It asserts its assumptions, so an unusual song stops it rather than converting wrongly. |
| `stage2_import/` | `build_import.py`, `rename.py`, `peerctrl_to_pcontrol.py`, `pc_patch.py`, `sg2dg.py`, `verify_full.py`, `verify_sg2dg.py`; helpers `lib.py`, `mpe.py` (Modern Pattern Editor blob codec), `bmxfull.py` (bmx reader), `peerctl_native.py`, `fv2hv_stage2.py` (the fv2hv copy every finished song used). |
| `tools/` | `circled.py` (red circles on a screenshot -> delete list), `graph.py` (machine graph), `inspect_original.py` (original's mixer slots, Funkyverbs, MixerCtrl), `overlap.py` (template machines on top of song machines), `dg_kits.py` (DrumGrid wavetable lanes → `.pdrumgrid.xml` kits and, optionally, embedded lanes in the song; tormalescent_26_004). |
| `reference/` | control template 043, `template_layout.json` (the user's template layout from scarap_26_029), `drums_singer_ref.bmxml` (DrumGrid v1.8.1 block), `pedal_src/` (the four Pedal sources stage 1 reads parameter lists from; commits in its README). |
| `songs/<song>/` | configs and notes per finished song. |
| `tests/` | `regress.py <dir>` re-runs every song whose inputs are in `<dir>` (found by md5) against `expected.json`. |

## Tests

```
python3 -I tests/regress.py /path/to/song/files
```
Song files are too big to commit; keep the inputs somewhere (the importer .bmx, the user's saved .bmxml, the
original .bmx). Re-run after every script change; a difference you meant goes into `expected.json` with a note in the
commit. Currently: importer for slain and traumient (the structural sections must equal the importers the user made in
Buzz); stage 1 for slain, sprawl, stare, strap, traumient, tormalescent; finish for scarp, scumerous, traumient,
slain, sprawl, stare, strap, tormalescent.

scarce_26 (024–027) and scarap_26 (030) were made in several steps before `song.py` existed; their configs are in
`songs/scarce` and `songs/scarap` for reference and are not in the regression set.
