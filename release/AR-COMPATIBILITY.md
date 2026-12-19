# Action Replay compatibility investigation

Date: 2026-10-26. This investigation reads public release discussion and tests the original-derived candidate with a locally available cartridge ROM. No outside Katakis executable, patch or trainer implementation is an input.

Current frozen candidate: **v02**, SHA256 `298e9b5c440727fd2f107c5ae57fee22d9d6e5efa4d99ab7dad151df74af8831`. The v02 save, cartridge, failure-UI and cold-reload matrix passes; see the final section and `analysis/native/frozen-v02-save-matrix.json`. Earlier observations below retain their original image hashes.

## Primary release evidence

The exact discussion is [CSDb topic 166542](https://csdb.dk/forums/?roomid=12&topicid=166542), attached to the [2017 Hokuto Force release](https://csdb.dk/release/?id=155627).

On 27 June 2024, LightSide reported a crash in that release's high-score saver with Action Replay active and described a startup cartridge-disable change. Fungus recommended investigating the actual loader, banking and workspace interaction instead. On 29 June, Comos explained that an Action Replay hook can upload its own drive code when a program later calls ordinary KERNAL LOAD/SAVE, destroying an already resident custom fastloader. LightSide reported that the OFF command did not resolve the observed problem; resetting did.

The [22 July 2024 release](https://csdb.dk/release/?id=244464) is identified as the Action Replay fix, and the older release's comments point to it. The discussion explains the motivation and proposed cartridge-disable workaround. It does not provide an execution trace proving that every original Katakis version has the same fault. The drive-code-overwrite explanation is a participant's technical diagnosis, to be tested independently here.

## Relevant original and new paths

Our extracted original high-score saver calls KERNAL IEC/open/channel/byte-output routines at `$7271-$72d1`, using device 8 and scratching/recreating `HI`. Its loader is resident custom drive code. This matches the general type of interaction discussed above, but does not independently establish an Action Replay failure in the original capture.

The candidate first reads its high-score file through the KERNAL before installing Covert Bitops. After initialization, level loading and high-score writes use the active Covert implementation. In native fast mode this avoids a later KERNAL save hook replacing custom drive code. KERNAL fallback is a separate mode and must be tested with the cartridge. Cartridge presence, its fastloader hook and the hardware freeze button are distinct features; passing startup/loading does not establish freeze/resume compatibility.

## Local cartridge fixture

- Path: `C:\C64\Tools\Action_Replay\Action_Replay_V6.0_6.0_1989_PAL.crt`.
- Length: 32,896 bytes; CRT cartridge type 1, internal title `ACTION REPLAY 6 PAL`.
- SHA256: `dffd3d3eea4f91e054671953fcc5bbb42cf9480b8b67fbf28221368db33e6618`.
- Native startup screenshot: `analysis/native/ar6-startup-01/cartridge-startup.png`.

The actual cartridge menu offers F7 to install its fastloader. The independent harness selects this through the emulated keyboard matrix before issuing BASIC LOAD; it does not disable the cartridge. Native state, RAM, screenshots and lifecycle reports remain in each test folder.

## Bounded save failures

Unmodified upstream Covert drive code retries failed disk jobs forever. Its save protocol also consumes/discards bytes if the preallocated file is missing, without returning a host error. The generated project copy now limits write `$90` and flush `$a2` jobs to three attempts; read retries are unchanged. The vendor tree is untouched and the exact generated-source edits are recorded in the backend manifest. Drive code and its new counter end at `$06ec`, below `$0700`.

The game wrapper rereads file `1F`, checks the stream remains open before every byte, compares all 243 bytes and records a nonzero result at `$65fc` on failure. Returning from `SaveFile` alone is not considered proof of persistence. On the tested intermediate candidate a protected disk returned in 1.30 seconds, retained its complete disk hash, set `$65fc=$0a` and displayed a red border. The frozen final build instead displays `SAVE FAILED PRESS FIRE` on the original high-score panel and waits for a released-then-fresh joystick-port-2 fire before returning normally.

## Completed native observations

The intermediate image SHA256 was `3e6ea2bd826be2a67ea1e6fe251fa58d0f0758a4172aa1e9af174ec1d845c503`. These checks must be associated with that image and their exact source hashes; they do not automatically certify later builds.

- `analysis/native/ar6-game-03/result.json`: real AR6 F7 installation, BASIC LOAD, original Katakis intro, frontend default Return and title F1. Both original first-level resources were byte exact and gameplay ran. No game memory or CPU-register writes were used.
- `analysis/native/ar6-game-save-01/result.json`: actual game boot followed by an explicitly declared high-score-data and PC fixture invoking the game's real `$7271` save wrapper. It returned at `$72d2` in 1.11 seconds, set `$65fc=0`, preserved its source data, saved the exact 243-byte file and changed no other file. After an explicitly declared restart at `$0899`, native title F1 loaded both original first-level resources exactly.
- That AR run retains LOAD/SAVE vectors `$df6d/$df6f` at BASIC, frontend, game entry, after saving and after first-level loading. The tested path does not reset them to stock `$f4a5/$f5ed` or kill the cartridge.
- `analysis/native/game-save-protected-01/result.json`: actual wrapper rejects the protected write, returns, and can still load the first level after the declared restart.
- `analysis/native/game-save-kernal9passive8-01/result.json`: actual boot from 9 with passive 8, frontend KERNAL selection, exact save/readback result and successful first-level loading after the declared restart.
- `tests/save-backend/`: separate declared backend fixtures cover AR6 with native fast and KERNAL modes, and protected writes on devices 8 and 9. Writable saves persist exactly; protected writes return old data and leave every disk byte unchanged.

The declared save fixtures prove the actual saver and verifier paths, not a naturally earned high score or the high-score-entry UI. Cartridge freeze/resume, physical AR hardware and SD2IEC remain separate qualification work. No outside Katakis patch or executable was used.

## Earlier frozen v01 build qualification

All cases below use the exact read-only input `build/frozen-v01/katakis-auto.d64`, SHA256 `b1b88e10e07a52a79407ebf46589b1498d5f757788e49d086aa74a15b989f4cf`. Each owns a private working disk and a hidden native VICE 3.10 process. All input images remained unchanged and all owned processes quit normally.

The harness performs real BASIC LOAD, frontend keyboard selection, original Katakis intro/joystick exit and title startup. To exercise saving without claiming a naturally earned score, it explicitly enters the original high-score panel, substitutes a valid high-score body containing the distinct name `CODEX SAVE`, recreates the original `$6f3b` JSR return frame, and enters the actual game wrapper at `$7271`. After the wrapper reaches `$72d2`, there are **no further PC changes**: the original continuation returns to the title, and native F1 loads both original level-1 resources byte exactly before gameplay is sampled.

| Native case | Result | Evidence folder |
| --- | --- | --- |
| AR6 F7 fastloader installed; native Covert fast mode; device 8 writable | `$65fc=0`; exact 243-byte `1F` persisted; every other file unchanged; natural title/F1 continuation passed | `analysis/native/frozen-v01-ar6-save-01/` |
| AR6 F7 fastloader installed; frontend KERNAL mode; device 8 writable | `$65fc=0`; exact `1F` persisted; every other file unchanged; natural title/F1 continuation passed | `analysis/native/frozen-v01-ar6-kernal-save-01/` |
| Frontend KERNAL mode; boot device 9 with passive 1541 at 8 | Actual boot device remained 9; `$65fc=0`; exact `1F` persisted; every other file unchanged; natural title/F1 continuation passed | `analysis/native/frozen-v01-kernal9-save-01/` |
| Native Covert fast mode; device 8 write protected | `$65fc=$0a`; the complete disk hash remained identical; exact error message screen codes; fresh port-2 fire acknowledged it; natural title/F1 continuation passed | `analysis/native/frozen-v01-save-protected-01/` |

Both final AR6 cases retain cartridge LOAD/SAVE vectors `$df6d/$df6f` at every checkpoint after F7 installation, including after saving, returning to the title, and loading level 1. No cartridge-disable operation or stock-vector reset is part of the tested path.

A fresh cold boot from the private disk saved by the first AR6 case also passes: `analysis/native/frozen-v01-ar6-reload-01/result.json`. This saved-media image has SHA256 `311a15742a1ac31b32b88afe3a4b75d97e077f63dba58239bc83d1692421b7e7`; the difference from the frozen image is the independently verified saved score file. After native AR6 F7 installation, BASIC LOAD, default frontend and the original intro, the actual game-entry RAM `$670d-$67ff` exactly matches the persisted file, SHA256 `7ee93744ae86529d8db79dbe8fff28ec1a8d5bbd7cbb6886078793d9c4d40776`. Native F1 then loads both first-level resources exactly. This reload run makes no game-memory or CPU-register writes, preserves the saved input disk and closes its owned emulator normally.

The first protected-write screenshot stops immediately after screen stores and precedes VIC scanout. A separate follow-up restores that complete snapshot, executes the existing wait loop, and records the visibly rendered text at `analysis/native/frozen-v01-save-error-scanout-01/error-after-scanout.png`. It performs no game-memory or CPU-register writes. The message is clearly visible above the original score list; port-2 fire returns to `$72d2` and the title naturally. Its `result.json` records the snapshot hash, native wait-loop state, screen codes, colors and clean lifecycle.

These results establish compatibility of this cartridge ROM with the tested startup, load, save, verification, failure-message and continuation paths. They do not establish physical-cartridge behavior, freeze/resume, every Action Replay revision, or a naturally played high-score-entry sequence.

## Frozen v02 qualification after completion-state reset fix

The final matrix was repeated against `build/frozen-v02/katakis-auto.d64`, SHA256 `298e9b5c440727fd2f107c5ae57fee22d9d6e5efa4d99ab7dad151df74af8831`. This image contains the separately qualified original-game completion-state reset fix; the saver and error overlay are unchanged. The disk occupies 611 DOS file blocks and retains 53 free blocks.

Before any emulator launches, the independent harness validates the input image against its adjacent frozen manifest, resolves the expected high-core resource from that manifest, and verifies its hash. Every v02 test therefore compares against `build/game-v02/resources/01-game-core-high.prg`, SHA256 `df9d8fe458c4b8aa1dafad10047ab5e87702896577c7aea29e55804d76d83718`, rather than an earlier build. The manifest hash is retained in each report. The cold-reload test additionally verifies that the saved private input has exactly the frozen file set and that only file `1F` differs, matching the expected score file.

| v02 native case | Result | Evidence folder |
| --- | --- | --- |
| AR6 F7 installed; native fast mode; writable device 8 | Exact save persisted; `$65fc=0`; all other files unchanged; natural title return and F1 level-1 byte checks pass | `analysis/native/frozen-v02-ar6-save-01/` |
| AR6 F7 installed; KERNAL mode; writable device 8 | Exact save persisted; `$65fc=0`; all other files unchanged; natural title return and F1 level-1 byte checks pass | `analysis/native/frozen-v02-ar6-kernal-save-01/` |
| KERNAL mode; writable device 9 with passive 1541 at 8 | Boot device remains 9; exact save persisted; `$65fc=0`; all other files unchanged; natural title/F1 continuation passes | `analysis/native/frozen-v02-kernal9-save-01/` |
| Native fast mode; write-protected device 8 | Returns with `$65fc=$0a`; full disk remains identical; visible failure message; fresh port-2 fire; natural title/F1 continuation passes | `analysis/native/frozen-v02-save-protected-01/` |
| Fresh AR6 cold boot from the saved private fast-mode disk | Actual startup reloads every score byte exactly; F1 level-1 byte checks pass; no game-memory or CPU-register writes | `analysis/native/frozen-v02-ar6-reload-01/` |

All three v02 AR6 runs retain `$df6d/$df6f` cartridge LOAD/SAVE vectors at every checkpoint after F7 installation. All five tests compare both original level-1 resources byte exactly, sample gameplay, preserve their input disk, and close their owned VICE process normally without force-killing it.

The protected-write capture executes **65,535 native instructions after entering the error wait loop** before taking the screenshot. Even at the minimum two cycles per instruction, this is 131,070 cycles, exceeding six PAL fields; the error text therefore has actual VIC scanout evidence. `analysis/native/frozen-v02-save-protected-01/save-error-message.png` visibly shows `SAVE FAILED PRESS FIRE` above the original score list. Its screen codes are exact, and the fixture releases joystick port 2 before supplying a fresh fire press. The original `$72d2` continuation then runs without further PC changes.

The private saved disk used for fresh cold reload has SHA256 `f715c80591476b5469abcbe38cd87bf850b4a4300be2fe275f0b164762eb1b4c`; its complete score file has SHA256 `7ee93744ae86529d8db79dbe8fff28ec1a8d5bbd7cbb6886078793d9c4d40776`. Actual startup RAM `$670d-$67ff` matches that file exactly. The reload run leaves its saved input disk unchanged.

`analysis/native/frozen-v02-save-matrix.json` records the five passing report hashes, retained cartridge hooks, expected save statuses, failure screenshot hash and declared fixture scope. These are native-emulator results with the specific AR6 PAL ROM above. Physical devices, other cartridge revisions, freeze/resume and naturally earned high-score entry remain outside this matrix.
