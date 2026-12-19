# Trainer-menu start controls, v0.4.3

The main trainer menu accepts Return, Space, joystick-port-1 fire and joystick-port-2 fire. The version label and start instructions are updated in the isolated `src/frontend-v043.s`; the accepted v0.4.2 frontend/release remain unchanged.

`ReadMenuKey` maps Space and either fire to the existing Return action only in the main menu. The normal keyboard reader still handles trainer settings, help, score viewing and reset confirmation. Help/scores retain Return; resetting scores retains the explicit Y/N choice.

The menu uses its existing CIA1 keyboard-scan configuration. After ROM SCNKEY selects keyboard row7, reading PA4 and PB4 detects port2 fire and Space/port1 fire respectively. The added reader writes no CIA register. Checking fire after SCNKEY and before the option dispatcher also prevents a held port1 fire button's phantom F1 from reaching the menu dispatcher.

The shared release wait now requires all keyboard keys and both fire buttons to be released. It runs after drawing/reentering the menu and after accepting start, before any game load. A fire button or Space held while exiting the ending cannot automatically start a new game. A button held to start cannot immediately dismiss the original Rainbow Arts presentation. Release, then make a new press when the presentation or ending is ready. Return continues to start through the same path.

The small helpers occupy the existing $CE87-$CEA1 gap between the runtime-font backup and the decoder at $CEB0. Main code/text end at $CBF8, below the unchanged ApplyOptions entry at $CC00. The fixed cold/reentry/warm entry ABI remains $C000/$C003/$C006. Original title, all twelve levels, intro/ending exit patches, trainer hooks, saving and loader implementation remain separately guarded by static media comparison and current transition tests.

CPU proof: `analysis/frontend-v043-cpu/proof.json` and reproducible script `analysis/frontend-v043-cpu/verify.py`. Its ROM SCAN/GETIN inputs are explicit fixtures, so actual matrix scanning, native transitions, device selection and media loads are tested independently by `tools/qualify_menu_start_controls.py`.

The CPU reproducer reads its frozen `inputs/frontend.bin` and `inputs/manifest.json` beside the proof. These inputs remain separate from the mutable `build/frontend-v043` output used during an offline game rebuild, so rebuilding does not rewrite supplied qualification payloads.

All nine targeted native cases pass, totaling 119 checks. Current native summary: `tests/menu-start-v043-final/SUMMARY.json`. The targeted cases cover Return/Space/both fire ports on PAL; Space/port2 on NTSC; KERNAL drive9; KERNAL-to-AUTO drive9 history with an actual ending return; and a freshly generated, exact-file 1581 D81. Each starts with SHOW selected, waits for release before I/O, retains the original presentation until a fresh exit, and checks exact title/first-level loading. Additional negative/control checks and their actual scope are listed per case. Test input changes keyboard/joystick state only; no synthetic game RAM/register writes or calls are used. Score-file fixtures, where used, are private and declared.

Cache CPU proof: `analysis/menu-start-v043-cache-cpu.json`. Fresh BASIC boot and E-preview/cache return: `analysis/menu-start-v043-transition/result.json`. Static byte/resource comparison with v0.4.2: `analysis/menu-start-v043-final-diff.json`. Fresh original capture and clean rebuilds are under `build/source-rebuild-v043` and `build/clean-menu-start-v043-final`.

The older v0.4 full29, v0.4.1 intro7 and v0.4.2 ending7 native matrices retain their own disk hashes and are inherited evidence. They are not counted as fresh v0.4.3 runs. Physical C64/drives/SD2IEC and naturally earned name-entry/full-game completion retain the earlier limits. Generic SD2IEC uses the explicit KERNAL path. The portable buddy pack supplies rebuild/test tools and receipts while using an external VICE installation; VICE and its ROMs are not bundled.
