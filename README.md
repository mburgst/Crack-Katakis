# Katakis Ultimate (C64 crack)

A from-scratch crack of **Katakis** (Rainbow Arts, 1988) for the Commodore 64, built
only from preservation captures of the original disk. The Heureka protection, the
destructive disk check and two in-game sabotage checks are removed, the whole game
fits on one standard 35-track D64 side, and a trainer menu, high-score saving and a
set of independently derived bug fixes are added.

No other group's crack, patch, trainer or asset was used as build input. Other
releases were only researched as comparison targets (`release/RELEASE-NOTES-AND-TRAINERS.md`).

![Trainer menu of the Katakis crack with some trainers switched on](docs/trainer-menu.png)

## Release

Current version: **v0.4.8** in `release/v0.4.8/`: `Katakis_Ultimate_v0.4.8.d64` (one-side
1541 disk, 664 blocks used, 0 free) and `SHA256SUMS.txt`. Older release folders were
removed from the repository on 2026-12-24; they are in the Git history.

**Start:** `LOAD"*",8,1` and `RUN` (any device number). Joystick in port 2.

### Trainer menu

All options default off. Key 1 enables the master switch, keys 2–7 select unlimited
lives, collision immunity, unlimited shield, keep upgrades after death, maximum gear
and start level 1–12. S grants the base satellite at each spawn, B makes a valid boss
weak-point hit fatal. Key 8 selects the loader (AUTO = Krill native, KERNAL = ROM
loading for SD2IEC and cartridges), 9 toggles the original presentation, V shows the
high scores, E previews the ending.

In game (master on, since v0.4.8):

| Key | Effect |
|-----|--------|
| F1 | Unlimited lives on/off |
| F3 | Collision immunity on/off |
| F5 | Unlimited shield on/off |
| C= | Defeat the boss |
| RETURN | Destroy ordinary enemies |
| Left arrow (top left) | Skip the level |

F7 stays the original pause and SPACE the satellite key. While F1, F3 or F5 is held the
border is light green (now on) or grey (now off).

### Easier trainer keys (v0.4.8)

The in-game keys follow the rule of all these cracks: the switchable trainers sit on F1, F3
and F5 (up to v0.4.7 on 2, 3 and 4), the two one-shot trainers on C= and RETURN (before F3
and F5), the level skip stays on the left arrow key. The one-shot code no longer reads the
keyboard itself: the in-game key scan reads rows 0 and 7 once per frame, only when no
joystick line is low, and hands the two rows over. The guide page "Trainer keys" lists the
new keys. Build: `python tools/build_game_v048.py`. Tests: `KATAKIS_VERSION=v048`, then
`python tests/ingame_keys.py start pal|ntsc` and `python tests/run_ingame_keys.py`; all 30
parts passed in hidden VICE on PAL and NTSC with a 1541 (player modes, every key, joystick
cross-talk, crashes, pause, shield, all 12 levels, the ending, four game-over cases with and
without trainers). Not tested: real hardware.


### New menu (v0.4.4-newmenu)

`release/v0.4.4-newmenu/Katakis_Ultimate_v0.4.4-newmenu.d64` replaces the text menu
with the shared [TrainerMenuKit](https://github.com/mburgst/TrainerMenuKit) screen (`TrainerMenu/katakis_menu.json`). Same options,
same keys; cursor/joystick also work, trainers are greyed while the master is off.
V/R/E/H open the score, reset, ending and help screens, RETURN goes back to the menu.
After a completed game the ending's final fire restarts the game like the original
(which asked for side A and restarted), with the same options and no menu. Only the
menu's E preview returns to the menu: the boot file is reloaded once (the kit lives
at `$B000`, outside the ending's menu cache), all choices and scores are kept. Build:
`python tools/build_game_kit.py` (output `build/game-kit`), test:
`python TrainerMenu/test_kit_menu.py` (hidden VICE, PAL and NTSC: hotkeys, scores,
ending return to the menu and the original restart after a completed game, options in
`$65F2-$65FE`, game start). Disk 659 blocks, 5 free.

### High scores only without trainers, PLAYER prompt fixed (v0.4.7)

`release/v0.4.7/Katakis_Ultimate_v0.4.7.d64` changes two things against v0.4.6:

- A high score counts only in a game without trainers. If any trainer was set in the menu,
  or a trainer key (since v0.4.8 F1, F3, F5, C=, RETURN, left arrow) was pressed during the game, the game ends
  without name entry and the table on disk stays as it was. Menu key R still resets the table.
  The check sits in front of the game's own qualification routine (`src/fixes/score_gate.asm`).
- The "PLAYER 1/2" prompt in alternating two-player mode is readable again. Its sprite source
  lay under the Dali depacker; it is now rebuilt from a compact copy before the prompt is shown
  (`src/fixes/player_prompt.asm`), byte-identical to the original sprite.
- The guide page "Loading and saving" says so. The disk is still full (664 blocks, 0 free).
- Build: `python tools/build_game_v047.py`. Tests: as for v0.4.6 with `KATAKIS_VERSION=v047`;
  `tests/run_ingame_keys.py` now also plays four game-over cases per system (no trainers,
  menu trainer, trainer key in the game, menu flag) and checks name entry and the score file.
  Passed in hidden VICE on PAL and NTSC with a 1541. Not tested: real hardware.

### Game guide (v0.4.6)

`release/v0.4.6/Katakis_Ultimate_v0.4.6.d64` adds a six-page guide on menu key **D**: mission,
controls and player modes, pickups, satellite, trainer keys, loading and saving. It replaces the
short help page on H. Left/right (keys, SPACE/B or joystick port 2) turns the page, RETURN or fire
goes back to the menu with all choices kept. The guide is the file `1D` on the disk and is loaded on
first use. The game and its trainers are the same as in v0.4.5. The disk is now full: 664 blocks, 0 free
(the score file has its fixed place, saving was tested).

- Trainer code, menu frontend, option tables and guide are now KickAssembler sources
  (`src/frontend-v046.asm`, `src/docs-v046.asm`, `src/trainers/ingame_keys.asm`,
  `src/trainers/runtime_v046.asm`); before the guide was added they gave exactly the v0.4.5 disk.
- Build: `python tools/build_game_v046.py` (output `build/game-v046`; also needs Java and
  KickAssembler 5, set `KICKASS` to the path of `KickAss.jar` if needed).
- Test: `python tests/ingame_keys.py start pal` and `startoff pal` (also `ntsc`) once per disk, then
  `python tests/run_ingame_keys.py`; `python tests/ingame_keys_cpu.py`;
  `python TrainerMenu/test_kit_menu_v046.py pal|ntsc [completed]`; `python TrainerMenu/test_guide.py pal|ntsc`.
  Passed in hidden VICE on PAL and NTSC with a 1541: menu, every guide page, return to the menu, game start with
  the chosen trainers, all three player modes, all 12 levels by level skip, score save, ending.
- Not tested: real hardware, a 1581 version, a complete run without level skip.

### Trainer keys in the game (v0.4.5)

`release/v0.4.5/Katakis_Ultimate_v0.4.5.d64` is the new-menu version plus three keys
that switch menu trainers while you play, and the level skip moved from F1 to the left
arrow key. All of them work only when the master switch (menu key 1) is on:

| Key | Effect |
|-----|--------|
| 2 | Unlimited lives on/off |
| 3 | Collision immunity on/off |
| 4 | Unlimited shield on/off |
| Left arrow (top left) | Skip the level |
| F3 / F5 | Defeat the boss / destroy ordinary enemies, as before |

F1 does nothing in the game now. F7 is still the original pause.

While 2, 3 or 4 is held the border is light green (now on) or grey (now off). A held key
switches once, and joystick directions in either port cannot trigger a key.

- Fixed as well: with trainers on, the port 2 direction stuck after release in team mode (F5).
- Memory: the key code is resident at `$0799-$0826`. The zero-page backup that used
  to live there is gone; `$90-$FF` is parked at `$0110-$017F` only while files load.
- Known, not fixed here: in alternating two-player mode the "PLAYER 1/2" prompt shows
  garbage instead of "PL". The depacker overwrites that sprite (fixed in v0.4.7).
- Disk 661 blocks, 3 free. Its build script is in the Git history. Passed in hidden VICE on
  PAL and NTSC with a 1541: all three player modes, crashes with and without immunity,
  pause, all 12 levels by level skip, game over with score save, ending.
- Not tested: real hardware, a 1581 version, a complete run without level skip.

### Fixes

Player 2 lives display and high-score eligibility, pod graphics after restore, the
level-4 homing-chip ghost, the second-game P2 turn skip, hard-coded drive 8 and disk
flip prompts, VIC bank bits for Krill, a broken STOP vector during KERNAL save, and the
unreachable NTSC ending raster wait. Details below and in `analysis/`.

## Building

Requirements: Windows, Python 3.9+ with py65, VICE 3.10, the pinned DASM/ACME/cc65
and cc1541 tools (`tools/vendor/`) and the matching packer
`build/krill-dali-tool/dali-krill-r194.exe` (source and provenance included).

```bat
Build.cmd
```

This runs `tools/rebuild_sources.py` (extraction from the original captures) and
`tools/build_game_v044.py`, producing `build/local-loader-init-v044/katakis-auto.d64`.

**The original disk captures are not part of this repository.** Fetch them with
`tools/acquire_originals.py` or place your own copies in `original/c64pp/`; URLs,
sizes and hashes are listed in `original/c64pp-provenance.json` (C64 Preservation
Project 10th Anniversary Collection, entries marked `(!)`).

## Repository layout

| Path | Contents |
|------|----------|
| `src/` | Boot, frontend (all versions), loader adapter, trainers, fixes |
| `tools/` | Python extraction, build, audit, packaging and measurement tools |
| `tools/vendor/` | Pinned third-party tools |
| `tests/` | Test scripts (bulk test run output is kept locally only) |
| `research/` | Loader, startup, ending, compatibility and protection research |
| `analysis/` | Audits and proofs: protection, trainers, bug fixes, Krill bus audit |
| `release/` | Release documentation and the v0.4.4 release |
| `original/` | Provenance metadata of the original captures (images not included) |
| `SOURCE_STATUS.json` | Machine-readable source status |

## Credits

- Original game: Rainbow Arts, 1988 (Manfred Trenz, Andreas Escher, music by Chris Hülsbeck).
- Loader by Krill (r194, Gunnar Ruthenberg), with its official transient saver.
- Packer: Dali by Tobias Bindhammer, based on Salvador by Emmanuel Marty.

This repository contains no license grant for the original game. It is a
preservation and hobby project.

---

# Detailed project notes

Work is contained in `C:\C64\Source\Crack_Katakis`, inside the existing C64 Source project. No separate Codex project was created.

## Current state

The v0.4.4 patch fixes the long post-Return pause with an active **Retro Replay3.8Q** cartridge. The prior initializer waited **14.654086 seconds** for idle IEC lines after the cartridge's score-file load, then continued successfully anyway. The new initializer skips that inappropriate cold-start wait while retaining bus normalization and the required previous-native reset guard during a warm AUTO-to-KERNAL change. KERNAL-to-AUTO changes also avoid the inappropriate wait. Cartridge LOAD/SAVE hooks remain active; no cartridge-disable operation was added. See `research/LOADER-INIT-V044.md`.

With the user's matching VICE1541-II/true-drive/idle-None/no-traps setup and Retro Replay F7 fastload, cold Return now reaches original intro entry in **8.974192 seconds**, versus **23.689293 seconds** in v0.4.3. The readiness check itself drops from14.654086 seconds to31 microseconds. The original Rainbow Arts logo completes after **12.700937 seconds**, and its full entrance reaches the input wait after **18.708809 seconds**. These are emulated PAL-clock measurements; original presentation pacing is retained. This fresh RR path also reaches the original title and exact first-level resources. Earlier no-cartridge timing did not include this cartridge interaction.

The build retains **Krill r194 plus its matching bundled Dali** and official transient saver. Loader by Krill. Original Katakis presentation, all twelve Katakis levels, both two-player modes and ending remain on one conventional35-track D64 side: **655 file blocks used, 9 free, 32 DOS files**. No Denaris content is substituted. Frozen disk SHA-256: `759137a383a1f79eba743cc8404e345c3ed450bd603ac72f74f997ec426d3cea`.

The trainer starts with **Return, Space, joystick-port-1 fire or joystick-port-2 fire** after releasing the control. The original presentation and final ending screen accept Space or either fire. Entry/reentry release guards prevent held controls from skipping the intro or restarting after the ending. Help/scores retain Return, and reset retains Y/N. The frontend displays V0.4.4. All **23 fresh native cases pass**: nine menu/input/device cases, seven generic score/save/reload cases, and seven RR/init/save cases. The frontend CPU fixture also covers the atomic keyboard-scan guard. Current native qualification and its exact scope are in `tests/loader-init-v044-final-02/SUMMARY.json`, the RR regression receipts, `tests/loader-init-v044-final-02-saves/SUMMARY.json`, and `release/v0.4.4/QUALIFICATION.json`. Fresh original capture extraction and clean rebuilding reproduce this disk byte for byte. Static comparison guards unchanged resident loader/decoder, gameplay, trainers, saver, intro and ending while accounting for the initialization branch, frontend warm policy and current menu cache. Older matrices retain their own image hashes and are inherited evidence. Accepted earlier disks and ZIPs remain unchanged.

The first DOS file contains the complete bootstrap, menu and installer. There is **one file load before the trainer**, with no separate installer or menu load after RUN. On the measured v0.4 PAL 1541 path, RUN reaches menu input in **1.766859 seconds**, compared with **25.054371 seconds** in v0.3. Including the larger initial BASIC LOAD and a complete post-draw scanout, the menu is visible within **27.564640 seconds**, versus **35.863936 seconds** previously. Those comparison figures retain the v0.4 disk hash. The fresh v0.4.4 trace measures RUN-to-input at **1.773425 seconds**, with one initial file load; all timings use emulated CPU clocks, not host warp time. The original presentation runs after starting and releasing Return, Space or either fire when SHOW is selected; it is not used as a loading cover.

The ending preview E loads only the combined ending file `1B`, without the old full low-core preload. Its cached return menu restores from RAM after Space or either fire on the final screen, with **zero disk requests**. A fresh v0.4.4 trace verifies the one-file cold start, one ending request, zero return I/O and exactly matching cold/returned menu pixels in `analysis/loader-init-v044-final-02-transition/result.json`. The retained v0.4 measurement records a **0.483514-second** fire-to-complete-menu-scanout upper bound. Persistent scores remain a separate mutable file. See `research/STARTUP-ENDING-V04.md` and `research/ENDING-V04.md` for complete boundaries and tradeoffs.

The preferred source is the pair marked `(!)` in the [C64 Preservation Project 10th Anniversary Collection](https://archive.org/details/C64_Preservation_Project_10th_Anniversary_Collection). Original compressed raw captures remain in `original/c64pp`. `original/c64pp-provenance.json` records download URLs, lengths and hashes. Both alternate captures are retained for comparison; they differ in game-data sectors and must not be silently merged into the preferred pair.

The preferred side 1 contains the default high-score dedication to Chris Huelsbeck and zero scores. All 683 standard sectors on each preferred side match the separate original-image attachment from [VICE bug 408](https://sourceforge.net/p/vice-emu/bugs/408/). The attachment's G64 representation fails the physical protection check with current VICE, so it is a comparison source rather than the native baseline.

An unpatched native baseline was obtained by converting the losslessly expanded preferred NIB with official nibconv using `-r`, which **disables automatic sync reduction**. VICE's drive idle optimization must also be disabled for the original Heureka handshake. Unmodified source boots through the presentation, title, Area 01 and game over on true 1541/1541-II emulation. See `research/NATIVE-SOURCE-STATUS.md`. All test writes use private copies.

All 28 hidden original resource streams were extracted: 271,586 payload bytes in 1,240 custom blocks. Every accepted block belongs to a verified chain. The original DOS bootstrap, default high scores, original drive-loader sectors and all raw track samples are retained. A fresh reconstruction from the NBZ captures reproduces every resource hash; no alternate capture is silently merged.

## Loading and controls

Use `LOAD"*",8,1` and `RUN`, replacing 8 with the actual drive number. The loader retains that device. AUTO selects Krill's native loader for supported drives; KERNAL selects standard ROM loading/saving plus matching memory decompression. The native C64 adapter and official transient save plugin share the recorded backend ABI. For generic SD2IEC compatibility select KERNAL. Native Krill protocol support depends on SD2IEC firmware; physical SD2IEC and other hardware remain untested. DOS file `1C` is the complete first bootstrap. Loader activation and score-file reading are deferred until needed, allowing the trainer to appear first. The original presentation can be skipped from the menu.

All trainers default off. Key 1 enables the master; keys 2-7 then select unlimited lives, collision immunity, unlimited active shield, keep upgrades after death, maximum gear, and start level 1-12. S independently grants the original base satellite at each spawn. B makes an actual valid weak-point hit defeat a boss; misses and invulnerable phases remain unchanged. Unlimited shield requires collecting a shield first. Maximum gear is restored on respawn and takes priority over the base satellite; Keep retains upgrade progress, pod and speed, but does not carry a temporary active shield through death. Key 8 selects the loader, 9 selects the presentation, Return, Space or either joystick fire starts after release, and H shows controls. With presentation SHOW selected, Space or either joystick fire exits it and continues to the original title.

V shows the ten current high scores. R restores the original default table after Y confirmation, saves to the actual boot device and verifies readback; failure retains the old table. E previews the original ending. Space or fire in either joystick port after its final sequence returns to the options menu. Starting again reloads the untrained core before applying the selected aids, so turning the master off removes previous trainer changes.

Each game start restores an untrained low core before applying the selected aids. The installed backend is reused while the requested loader policy stays the same. If a later AUTO/KERNAL change needs the overwritten installer, the same bootstrap is reloaded with scores, settings and boot device preserved in RAM under I/O. The warm entry uses the menu's explicit display setup; it avoids ROM IOINIT/CINT calls that would re-enable an obsolete ending IRQ handler. Krill installation releases the previous drive program and waits for reset readiness before reinstallation. Native mode-history tests cover both directions, actual game endings and subsequent exact level loading.

With master enabled, left arrow (F1 up to v0.4.4) skips through the original level-completion path, F3 requests the current boss's original defeat sequence, and F5 explodes current ordinary enemies while preserving pickups. F7 retains the original pause. Master off leaves the original IRQ instruction and all trainer opcodes unchanged; bug fixes remain enabled.

High scores use preallocated file `1F` on the boot device. The native route uses Krill's official transient save plugin and restores the live game RAM it borrows. KERNAL uses the installed ROM save hook. Writes are read back and compared. A failed game save retains the wanted pending score table in RAM; a failed menu-R reset restores the previous table. Failure shows `SAVE FAILED PRESS FIRE`; release and press joystick-port-2 fire to continue. Normal name entry keeps its animated cursor. The failure-only UI is our own overlay, file `1E`. Native tests cover device9 KERNAL saving, active AR6 hooks, exact saved-file reload and protected-write recovery.

## Independently derived fixes

- Player 2's lives renderer now reads the actual P2 counter.
- Both alternating players retain high-score eligibility, and mode selection resets the current player correctly.
- Restored pod types rebuild their derived graphics cache; incoming player speed is retained during turn swaps.
- Restart clears all fifteen active-object slots, eliminating the reproduced level-4 homing-chip ghost state.
- New-game initialization clears both previous-game completion flags, preventing a reproduced second-game P2 turn skip.
- The original destructive disk check and two in-game sabotage checks are removed from generated builds.
- Original hardcoded drive-8 loading/saving and disk-flip prompts are replaced. Stable NMI handling protects ROM-off transfers.
- Original VIC-bank selection operands at `$1469` and `$6c45` now clear the unused upper CIA2 port bits required by Krill while preserving the selected bank and following CPU state/cycle cost. The independently derived byte recipes and native component guards are retained in `analysis/krill-bus-audit-01`.
- Saving stays with the selected backend. Native Action Replay 6 tests retain its installed LOAD/SAVE hooks; no automatic cartridge disable is used.
- KERNAL SAVE conditionally repairs the original invalid STOP vector only around the ROM operation, then restores the game's page-3 state. Cartridge-provided STOP hooks are retained. This prevents a reproduced 120-byte source shift from the original vector entering RDTIM and clobbering Y; the final KERNAL9 save/readback regression passes.
- The original NTSC ending's unreachable raster-283 wait now selects raster 250 only on NTSC; PAL retains its original constants. The ending returns to the menu after its original final-fire wait.

See `analysis/PROTECTION-AUDIT.md`, `analysis/LEVEL4-FIX.md`, `analysis/gameplay-fixes/`, `analysis/trainers/` and `research/AR-COMPATIBILITY.md` for original bytes, causes and bounded evidence. The reported level-2 walker-bullet problem was investigated but not reproduced in the available fixture; no speculative patch is applied (`analysis/LEVEL2-BULLETS.md`). Literal fresh-game checkpoint inheritance remains unconfirmed. NTSC retains the original field-driven game speed, about 19.36% faster in real time than PAL; no speed normalization or physical-hardware certification is claimed. See `analysis/NTSC-AUDIT.md`.

## Rebuilding

Run `Build.cmd`, or `python tools/rebuild_sources.py --out build/source-rebuild-local`, followed by `python tools/build_game_v044.py --catalog build/source-rebuild-local/catalog.json --out build/local-loader-init-v044`. Use Python 3.9+, the pinned DASM/ACME/cc65 and cc1541 tools, plus `build/krill-dali-tool/dali-krill-r194.exe`. The matching packer is statically linked and its full source/provenance is included. Dali035 produces different streams and must not feed the integrated r194 decoder. The buddy rebuild is fully offline using supplied tools, including the separate `cc1541`; no VICE installation is required to recreate the game. Native tests and D81 conversion use your external VICE installation, which is never bundled. Upstream's complete 571-file source tree is authenticated against its original archive before assembly. Original payloads and all generated patches are hash checked, and the NBZ captures stay unchanged.

Qualification is separate from building. `release/v0.4.4/QUALIFICATION.json` binds this image to fresh RR initialization, compatibility/save cases, CPU fixtures and static comparison; older native matrices retain their earlier hashes. Trainer-driven all-level loading is distinct from a natural untrained playthrough. CPU and private score-file fixtures retain their declared scope. Fresh 1581 trainer-start/intro/first-stage testing and inherited v0.4 all-level loading are separate; 1581 saving remains unqualified.

## Scope

- Preserve original gameplay, graphics, sound, all twelve levels, ending and both two-player modes as the all-trainers-off reference.
- Extract every loader resource and its source-sector provenance, including data absent from the DOS directory.
- Independently remove physical and in-game protection where found, and replace loading/saving with a documented, relocatable modern loader.
- Support the actual boot device, including drive 9, and provide a KERNAL fallback. SD2IEC, multiple-drive environments and high-score persistence require explicit testing.
- Reproduce reported defects against the original, implement fixes from original code and verify the triggering cases.
- Include useful trainers and in-game hotkeys, with explicit master gating and accurate documentation.
- Measure a conventional 35-track one-side D64 using the complete packed resource inventory and filesystem/save overhead.
- Remove only proven unused/dead material from generated builds. Keep acquired originals and extraction evidence.

Other crackers' releases are reference material for visible menus, documentation, bug reports and test ideas only. Their game code, fixes, trainer code, loader patches and assets are excluded from implementation and build inputs. Reference media lives under `research/references`, separately from original source.

## Tools and evidence

`tools/acquire_originals.py` downloads the four explicitly identified C64PP NBZ members and writes their receipt. `tools/unpack_nbz.py` expands and audits raw captures. `tools/audit_original.py` extracts checksum-verified DOS files and a diagnostic sector view; that D64 is not a playable conversion or a complete game extraction. Generic audit, disassembly and VICE lifecycle helpers were reused from our own earlier projects, without importing their game resources or patches. NBZ decompression derives from Geelnard's NIBTools LZ routine with its license retained under `tools/vendor/nibtools`.

`tools/probe_boot.py` and `tools/trace_original_boot.py` run hidden, owned VICE processes against disposable copies, recording snapshots, RAM, screens and input hashes. Original files are checked unchanged afterward. A writable disposable copy is necessary when studying the original protection's destructive failure path.

The [retained v0.4 actual game timing](analysis/game-load-measurement/streamline-v04-final-03/result.json) measures three fresh campaigns with all 24 decoded level outputs exact in every campaign. Current image `639c3a85...5bc6b36` totals **23.838143 PAL seconds**, compared with the [released Covert v0.2 reference](analysis/game-load-measurement/covert-v02-02/result.json) at **66.288851 seconds**, about **2.78 times faster**. Timing covers actual level-pair request `$0b60` through both decoded files returning at `$0923`/`$0b2a`; cold startup, intro, between-level play, ending and saving are excluded. The former [v0.3 Krill timing](analysis/game-load-measurement/krill-v04-01/result.json) remains 23.467881 seconds: the new single-bootstrap disk layout adds 0.370262 seconds (1.58%) across the twelve pairs, while improving the separately measured startup and ending experience. The [original v0.3 production comparison](analysis/game-load-measurement/PRODUCTION-COMPARISON.json) and its evidence remain unchanged.

[The retained 648-file standalone benchmark selection](benchmarks/COMPARISON.md) uses the historical v0.1 dataset and its own codec/layout/timing boundaries. It is separate from actual game performance and current correctness qualification. See [the current Krill integration notes](research/LOADER-KRILL-V03.md); the older hash-pinned research file remains historical. Emulated CPU cycles are measured with validated CLOCK64; host warp time is unused. No universally fastest loader or physical hardware certification is claimed.
