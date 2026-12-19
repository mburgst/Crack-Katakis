# Katakis original source and native baseline

The preferred original is the C64 Preservation Project verified pair, acquired
from its [2015 anniversary collection](https://archive.org/details/C64_Preservation_Project_10th_Anniversary_Collection).
All acquired NBZ images remain unchanged. Lossless expansions, track hashes,
decoded-sector inventories, original DOS files, and exact variant differences
are in `analysis/raw-captures/`.

## Source choice

`side1-verified` and `side2-verified` each contain all 683 checksum-valid standard
35-track sectors. Those sectors match the corresponding VICE bug 408 original
G64 attachments byte for byte. This is cross-format agreement; the two online
sources are not assumed independent physical captures.

Verified side 1 retains the original default highscore dedication: THANKS TO /
CHRIS / HUELSBECK / FOR HIS / MAGIC / SOUND, with all ten scores `000000`.
Its lossless NIB CRC32 is `6fbedba4`, agreeing with the documented empty-score
capture. The alternate side 1 instead has played BECKER scores, and an invalid
first display row. The alternatives also differ beyond highscores: 82 standard
sectors / 19,115 bytes on side 1, and 92 sectors / 15,343 bytes on side 2.
Every differing byte range is retained in `analysis/raw-captures/comparison.json`.

The preferred pair is a defensible reference choice, not proof of an unopened
retail disk or complete original physical mastering. No newer publicly
accessible flux capture was found during this search.

## Native representation

Official NIBTools `nibconv.exe`, built 29 November 2024, converted the preferred
lossless NIB files. Full commands, logs, binary hash, input hashes and output
hashes are in `analysis/native-conversion/conversion.json`.

The `-r` option **disables automatic sync reduction**, as its help and conversion
log state. It does not modify game code. The resulting side 1 is:

`analysis/native-conversion/katakis-side1-no-sync-reduction.g64`

SHA256 `078795dcad878d0ef56d6c5221b958d0306b593fdfd5cc97b654258be654bdab`.

Both default and `-r` conversions preserve all 683 standard sector payloads
exactly. Their physical track representation differs. The default conversion
triggered the original disk-format/reset response; this also happened in a
matched explicit no-idle 1541 control. Only private working copies were changed.
The acquired originals and derived input images were unchanged.

## VICE 3.10 PAL observations

The unpatched `-r` image reaches the animated Rainbow Arts intro. The original
intro waits at `$c77a` for port-1 fire. Monitor I/O simulation input uses port
index 0 and active-low value 239 for fire, then 255 to release.

With VICE's default drive idle policy, the original custom loader can stall:
C64 `$659f/$65a2` waits on CIA `$dd00` while drive `$040e` waits on VIA `$1800`.
That is before disk-sector decoding. Setting `Drive8IdleMethod=0` resolves this
handshake in both tested drive models. The
[official VICE resources documentation](https://vice-emu.sourceforge.io/vice_6.html)
defines idle method 0 as none, and drive type 1542 as 1541-II.

| Observation | Evidence directory | Result |
|---|---|---|
| Default G64, 1541, idle 0 | `analysis/native/c64pp-default-1541-idle0-01` | Formats working copy and resets to BASIC |
| `-r` G64, 1541, idle 0 | `analysis/native/c64pp-r-1541-idle0-01` | Fresh boot passes intro and reaches native title/options |
| `-r` G64, 1541-II, idle 0 | `analysis/native/c64pp-r-1542-idle0-01` | Fresh boot passes intro and reaches native title/options |
| Original F1 one-player selection | `analysis/native/c64pp-r-original-oneplayer-01` | First level loads and runs; unattended player eventually reaches GAME OVER |

The fresh successful boots pass `$c77a` (intro wait), `$a2cc` (intro returned),
`$03a9` (start of the two remaining bootstrap loads), and `$0899` (game entry).
Both successful title runs and the one-player run leave their disk bytes
unchanged. Every run has source hashes, machine settings, RAM, screenshots,
snapshots, and owned-process closure evidence. All VICE children were closed.

Useful reviewed screenshots:

- `analysis/native/c64pp-r-1541-idle0-01/game-05.png`: native title/options.
- `analysis/native/c64pp-r-1542-idle0-01/game-05.png`: native title/options on 1541-II.
- `analysis/native/c64pp-r-original-oneplayer-01/one-player-01.png`: AREA 01 gameplay.
- `analysis/native/c64pp-r-original-oneplayer-01/one-player-03.png`: score/lives change during gameplay.
- `analysis/native/c64pp-r-original-oneplayer-01/one-player-09.png`: original GAME OVER.

F1 was exercised through the original CIA keyboard reads by changing only the
VICE `KEYBOARD` snapshot input module; strict assertions preserve every other
snapshot byte. This is an emulator input fixture, not physical keyboard proof.
No game RAM, game registers, protection branches or original disk files were
patched in these baseline observations.

The first failed retry and restored-intro timeout remain in their evidence
directories. They were superseded by the fresh explicit-idle-0 successes.
The old filename `bootstrap-load-return.*` in the restored-intro timeout means
the checkpoint `$03a9`; that address is a load start, not a return.

## Reproduce

From the project directory:

```powershell
python tools/unpack_nbz.py
python tools/probe_original_game.py --folder analysis/native/new-original-baseline --drive-type 1541 --idle 0 --start-one-player
```

The tool refuses an existing output directory. It boots a private working disk,
uses monitor breakpoints and emulated controls, records source immutability,
and closes its exact VICE process. The LZ decoder's Marcus Geelnard provenance
and complete NIBTools license are retained in `tools/vendor/nibtools/lz.c`.

This baseline establishes original boot, title and first-level execution in
the tested emulator configurations. It does not qualify later levels, ending,
highscore saves, alternate play modes, hardware, a replacement loader, or fixes.
