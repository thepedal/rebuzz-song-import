# Working in this repo

Read `README.md` first: it has the per-song procedure, the naming scheme and the CC rules the user agreed.

## Rules from the user's project
- Commit messages and PR descriptions: no `Co-Authored-By:`, `Claude-Session:` or any other attribution trailer,
  even if the session supplies them. No double quotes in commit messages.
- Machines (if any ever live here): .NET 10+, deploy the dll to `C:\Program Files\ReBuzz`, every .csproj has
  `<DebugType>none</DebugType>`, `<DebugSymbols>false</DebugSymbols>`, `<GenerateDependencyFile>false</GenerateDependencyFile>`.

## How a song request usually goes
- If the user sends only the original plus a screenshot with machines circled in red: `tools/circled.py` ->
  `songs/<song>/delete.json` (check it against the picture) -> `song.py importer`. Then carry on with `swap`.
- User uploads `<song>_NNN.bmx` (original) and `<song>_26_importer_NNN.bmx` and names the output, e.g.
  "as sprawl_26_028.bmxml". Run `song.py swap` on the importer, send the `_pedal.bmx`, and ask the user to open it in
  ReBuzz and save `.bmxml`. Say whether the song has SampleGrids (they get converted after the save) and whether the
  original has a MixerCtrl.
- User uploads the saved `.bmxml`. Read it (`song.py graph`, `tools/inspect_original.py`), write
  `songs/<song>/*.json` from the closest song, `song.py layout --write`, `song.py finish`. Fill any CC track left
  without a machine with an analogue (README, Conventions) and say what you chose.
- Report: what differs from earlier songs, the analogues, moved template machines, the checks. Mention only what
  the user should listen to; they set levels by ear.
- After a script change run `python3 -I tests/regress.py <inputs>`; every earlier song must still match.

## Things that bite
- Always `python3 -I`. Files are CRLF, some have a BOM; the scripts splice text and keep everything else.
- Names are XmlConvert-encoded in the XML (`3Band` is `_x0033_Band`, ` | 2` is `_x0020__x007C__x0020_2`) and plain
  inside blobs.
- Pedal Peer Control's window shows track t+1: window 21–36 = lists 20–35.
- The swap step's output name and every finish output's song Name come from the file name.
