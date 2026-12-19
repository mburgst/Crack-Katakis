# v0.4.3 cold trainer Return to original intro

> Update from the supplied recording: Retro Replay3.8Q was active. A matching cartridge test subsequently reproduced an extra14.654086-second timeout in our bus-readiness guard, while AUTO successfully selected native Krill. This is fixed in v0.4.4; see `research/LOADER-INIT-V044.md`. The no-cartridge measurements below remain valid for their declared setup, but do not describe the recorded cartridge path.

Measured the unchanged released D64 `2237f9534664e8c1e36a9040fd58f74c78189d067aedf7ab2fe26642adce8479` in external VICE 3.10, stock PAL C64, true-drive 1541-II (type1542), device8. Every test starts with BASIC LOAD/RUN, SHOW selected and factory trainer settings. No V score-view or reset action precedes Return. Return uses actual keyboard-matrix input and is released before loading. All times are emulated PAL seconds, excluding monitor/host pauses and warp timing. All private and source disk images remain unchanged; owned processes closed normally.

The earlier release RUN-to-trainer measurement stops at the menu and does not cover this post-Return interval. Prior input-qualification cases visited V before starting, so those cases had already loaded the score file; they were not a timing measurement of a direct cold Return.

| Cold AUTO phase | PAL seconds |
|---|---:|
| Read score file 1F | 2.756119 |
| Install/select native loader (includes bus/video setup) | 1.485869 |
| Load low-core 02 | 2.987373 |
| Decompress low-core | 1.438232 |
| Load/decompress intro 00 | 0.748851 |

The small first read at track35/sector11 is mutable score file1F (243 bytes), through the ROM loader before native installation. The intervening track18 seek is ordinary DOS directory access. Afterward the integration initializes the loader, restores the untrained low core02 (15,052 packed bytes), applies selected trainer options, loads intro00 (2,803 packed bytes), and jumps to the original intro at $A28C. This order is in `src/frontend-v043.s` EnsureHighscores/EnsureLoader/LoadBaselineLow/StartGameAction. No original presentation code executes before that jump.

AUTO reaches original intro entry after **9.433486 s**; KERNAL reaches it after **52.014466 s**. KERNAL low-core transfer takes **39.070314 s** and its intro transfer/decompression takes **8.699297 s**. Installer selection at SetMode has A=$FF for AUTO/native and A=$00 for forced KERNAL.

Our bus-readiness safeguard returns in **0.000035524 s** in both exact-model tests. It does not explain this gap. A source audit bounds its fully exhausted polling at roughly14 PAL CPU seconds, but that timeout was not taken.

The original intro then relocates, sets the display up, performs a deliberate delay and draws/animates the presentation. The screenshot at display setup is still black. Its original pure delay is 1,115,145 CPU cycles before VIC stalls; native C64 timing includes badlines. Later waits pace actual drawing and movement, rather than an additional minute-long empty loop.

| Original intro phase | AUTO PAL seconds |
|---|---:|
| Relocation | 0.241007 |
| Display/data setup | 0.092186 |
| Original fixed hold | 1.196965 |
| Frame entrance | 0.679951 |
| Rainbow Arts glyph drawing | 1.516206 |
| IRQ install + first movement | 2.177443 |
| Follow-on movement | 3.830423 |

The Rainbow Arts logo has finished drawing at **13.159800 s** after start; the original intro reaches its exit-input wait at **19.167673 s**. Forced KERNAL reaches that input wait at **61.767251 s**. These are distinct milestones; intro entry is not a first-visible-pixel measurement. The glyph-drawing screenshot shows the original Rainbow Arts logo.

Thus the many-second cold gap is mostly our preparation order and data transfer/decompression. A minute-scale result is reproducible with KERNAL, but was not reproduced in AUTO on the stated drive model. The user's actual selected/runtime backend remains unconfirmed. A fallback can select KERNAL while AUTO is requested; no such fallback occurred here. Removing arbitrary original waits cannot account for a minute: the one measured fixed hold is about1.2 seconds with VIC stalls. Optimization should target integration work while preserving the original presentation choreography.

Reproduce with `python tools/trace_start_to_intro_v043.py --drive-type 1542 --out analysis/new-auto-trace` and add `--kernal` for the fallback comparison. Use a fresh output directory. Current authoritative detailed receipts are `analysis/start-delay-v043-auto-1542-detailed/result.json` and `analysis/start-delay-v043-kernal-1542-detailed/result.json`; each records the tool hash and CPU clocks, with phase snapshots and PNGs beside it. Earlier development traces include one mislabeled C237 capture; C237 is display-setup entry, not the end of an initial delay. The detailed final traces use the correct coordinator return points.

No game source, released disk or buddy ZIP was changed during this investigation.
