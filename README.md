# Katakis Ultimate (C64 crack, v0.4.9)

A from-scratch crack of **Katakis** (Rainbow Arts, 1988) for the Commodore 64, built
only from preservation captures of the original disk. The Heureka protection, the
destructive disk check and two in-game sabotage checks are removed. The whole game,
both two-player modes and the ending fit on one 35-track D64 side, loaded by Krill's
loader. No other group's crack, patch, trainer or asset was used as build input.

![Trainer menu](docs/trainer-menu.png)

## Features

- **Trainer menu** with eight trainers, start level 1-12, loader choice (Krill or
  KERNAL for SD2IEC and cartridges), original intro on/off, high scores, ending preview.
- **Trainer keys during play**: three switches on F1/F3/F5, defeat the boss, clear the
  enemies, skip the level.
- **High scores are saved on the disk**, only for games without trainers, and can be reset.
- **Six-page guide** in the menu (key D).
- **Bug fixes** of the original: player 2 lives display and high-score eligibility, the
  PLAYER 1/2 prompt, pod graphics after restore, the level 4 homing-chip ghost, the
  second-game player 2 turn skip, the unreachable NTSC ending, fixed drive 8 and disk
  flip prompts. Details in `analysis/` and [docs/PROJECT-NOTES.md](docs/PROJECT-NOTES.md).
- Runs on PAL and NTSC, from any drive number.

## Disks

| File in `release/v0.4.9/` | Content |
|------|---------|
| `Katakis_Ultimate_v0.4.9.d64` | One side for a 1541 (664 blocks, disk full) |
| `Katakis_Ultimate_v0.4.9.d81` | The same for a 1581 |
| `SHA256SUMS.txt` | Checksums |

`LOAD"*",8,1` and `RUN`, joystick in port 2.

## Keys

| Trainer menu | |
|---|---|
| T | trainers on/off; off is the original game with the bug fixes |
| 1 to 5 | unlimited lives, collision immunity, unlimited shield, keep upgrades, maximum gear |
| 6 | start level 1-12 |
| 7, 8 | start with satellite, one-hit bosses |
| L, I | loader AUTO/KERNAL, original intro |
| V, R, E | show high scores, reset them (asks for Y), see the ending |
| D | guide: left/right, cursor keys or stick turn the page; RETURN or fire go back |
| F1 | start the game (RETURN or fire on the last line too) |

| During play (trainers on) | |
|---|---|
| F1 | unlimited lives on/off |
| F3 | collision immunity on/off |
| F5 | unlimited shield on/off |
| C= | defeat the boss |
| RETURN | destroy the ordinary enemies |
| ← (top left) | skip the level |

While F1, F3 or F5 is held the border is green (now on) or red (now off). F7 stays the
original pause, SPACE the satellite key. A trainer set in the menu or a trainer key
pressed during play means no high score entry for that game.

![The game](docs/game.png)

## Compared with other releases

Only release pages and documentation were compared
([release/RELEASE-NOTES-AND-TRAINERS.md](release/RELEASE-NOTES-AND-TRAINERS.md)); no
foreign code was read.

| | This version | Hokuto Force +6DFI 2017/2024 | CyberpunX +6 |
|---|---|---|---|
| Trainers | 8 + start level | 6 | 6 |
| Switch trainers during play | yes | not documented | not documented |
| Boss, enemies, level skip keys | yes | not documented | not documented |
| High scores saved | yes, only without trainers, reset | yes | not documented |
| Guide | 6 pages in the menu | docs | not documented |
| NTSC | yes, ending fixed | yes ("not 100 %" per its notes) | not documented |

## Tests

Hidden VICE 3.10, PAL and NTSC, 1541: menu, every guide page, all three
player modes, every trainer key with joystick cross-talk, crashes with and without
immunity, pause, shield, all 12 levels by level skip, the ending, four game-over cases
with and without trainers including the saved high score. Not tested: real hardware,
a complete playthrough without level skip. 1581 (`tests/drive_1581.py`, without
snapshots, which a true-drive 1581 does not survive): all 12 levels, the ending, a new
game, a high score saved and read back after a cold start, PAL and NTSC.

Also checked in VICE: loading from the bus-level file system device (an SD2IEC stand-in),
where loader AUTO falls back to KERNAL loading by itself, a second drive on the bus and
booting from drive 9.

A checklist for tests on real hardware (in German): [HARDWARE-TESTS.md](HARDWARE-TESTS.md).

## Building

```bat
python tools/build_game_v049.py
```

Needs Windows, Python 3.9+ with py65, Java with KickAssembler 5 (`KICKASS`), VICE 3.10,
the pinned DASM/ACME/cc65 and cc1541 tools in `tools/vendor/`, the matching packer
`build/krill-dali-tool/dali-krill-r194.exe` (source included) and
[TrainerMenuKit](https://github.com/mburgst/TrainerMenuKit) next to this folder.
The game files come from `tools/rebuild_sources.py` (see `Build.cmd`).

**The original disk captures are not part of this repository.** Fetch them with
`tools/acquire_originals.py` or put your own copies in `original/c64pp/`; URLs, sizes
and hashes are in `original/c64pp-provenance.json` (C64 Preservation Project 10th
Anniversary Collection).

Tests: `set KATAKIS_VERSION=v049`, then `python tests/ingame_keys.py start pal` (and
`ntsc`), `python tests/run_ingame_keys.py`, `python TrainerMenu/test_guide.py pal|ntsc`.

## Repository layout

| Path | Contents |
|------|----------|
| `release/` | Current disks, release research |
| `src/` | Boot, menu frontend, guide, loader adapter, trainers, fixes (KickAssembler, ACME, DASM) |
| `TrainerMenu/` | Menu definitions and menu tests |
| `tools/` | Extraction, build, audit and packaging tools; `tools/vendor/` pinned third-party tools |
| `tests/` | Test scripts |
| `research/`, `analysis/` | Loader, protection, fix and trainer research and audits |
| `original/` | Provenance of the original captures (images not included) |
| `docs/` | Pictures and the detailed project notes |
| `CHANGELOG.md` | All versions |

## Credits and license

- Original game: Rainbow Arts, 1988 (Manfred Trenz, Andreas Escher, music by Chris Hülsbeck).
- Loader by Krill (r194, Gunnar Ruthenberg), with its official saver.
- Packer: Dali by Tobias Bindhammer (Bitbreaker), based on Salvador by Emmanuel Marty.

Our own code (crack, loader glue, trainers, menu, guide, fixes, build and test tools) is under the MIT license, see [LICENSE](LICENSE). It does not cover the original game, its graphics, music and data, or the third-party tools, which keep their own rights. This is a preservation and hobby project.
