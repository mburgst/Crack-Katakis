# Changelog

Newest first. Each version is a new release folder; older folders are in the Git history.

## v0.4.9 (2026-12-25): one key scheme for all cracks

- Menu: T is the master switch (was 1), the trainers are 1-8 (were 2-7, S and B), L picks
  the loader (was 8), I the original intro (was 9), F1 starts the game (new).
- In the game the border now flashes green for on and red for off while F1, F3 or F5 is
  held (was light green and grey), as in the other cracks.
- Build: `python tools/build_game_v049.py`. Tests: `KATAKIS_VERSION=v049`, then
  `tests/ingame_keys.py start pal|ntsc`, `tests/run_ingame_keys.py` (30 parts) and
  `TrainerMenu/test_guide.py pal|ntsc`.
- **1581 version** `Katakis_Ultimate_v0.4.9.d81`: the same files as the D64, made by
  `tools/d64_to_d81.py`. The loader already supports the 1581. An earlier test that
  stopped at the second level was wrong: VICE snapshots do not restore a true-drive 1581
  in a usable state, so the snapshot-based tests cannot run on it. `tests/drive_1581.py`
  boots the D81 and plays straight through instead: all 12 levels by level skip, the
  ending, a new game, a high score saved and read back after a cold start, PAL and NTSC,
  all passed.

## v0.4.8: easier trainer keys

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


## v0.4.7: high scores only without trainers, PLAYER prompt fixed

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

## v0.4.6: game guide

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

## v0.4.5: trainer keys in the game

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

## v0.4.4-newmenu: new menu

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
