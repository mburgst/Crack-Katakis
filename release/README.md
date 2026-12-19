# Katakis Ultimate - original Katakis build

Work is contained in `C:\C64\Source\Crack_Katakis`, inside the existing C64 Source project. No separate Codex project was created.

## Current state

The build contains the original Katakis presentation, all twelve Katakis levels, both two-player modes and the original ending on one conventional 35-track D64 side. No Denaris levels, graphics or code are substituted. The current image occupies 611 file blocks, with 53 free. The PAL preview, D81, source archive and qualification receipts are in `release/`.

The preferred source is the pair marked `(!)` in the [C64 Preservation Project 10th Anniversary Collection](https://archive.org/details/C64_Preservation_Project_10th_Anniversary_Collection). Original compressed raw captures remain in `original/c64pp`. `original/c64pp-provenance.json` records download URLs, lengths and hashes. Both alternate captures are retained for comparison; they differ in game-data sectors and must not be silently merged into the preferred pair.

The preferred side 1 contains the default high-score dedication to Chris Huelsbeck and zero scores. All 683 standard sectors on each preferred side match the separate original-image attachment from [VICE bug 408](https://sourceforge.net/p/vice-emu/bugs/408/). The attachment's G64 representation fails the physical protection check with current VICE, so it is a comparison source rather than the native baseline.

An unpatched native baseline was obtained by converting the losslessly expanded preferred NIB with official nibconv using `-r`, which **disables automatic sync reduction**. VICE's drive idle optimization must also be disabled for the original Heureka handshake. Unmodified source boots through the presentation, title, Area 01 and game over on true 1541/1541-II emulation. See `research/NATIVE-SOURCE-STATUS.md`. All test writes use private copies.

All 28 hidden original resource streams were extracted: 271,586 payload bytes in 1,240 custom blocks. Every accepted block belongs to a verified chain. The original DOS bootstrap, default high scores, original drive-loader sectors and all raw track samples are retained. A fresh reconstruction from the NBZ captures reproduces every resource hash; no alternate capture is silently merged.

## Loading and controls

Use `LOAD"*",8,1` and `RUN`, replacing 8 with the actual drive number. The loader retains that device. The native menu offers AUTO detection or standard KERNAL loading, and an option to skip the original presentation. AUTO uses Covert Bitops v3.06 with a matching Dali 0.3.5 streaming depacker. Its SD2IEC path uses ELoad; a standard KERNAL fallback remains available. Physical SD2IEC and other hardware have not been tested here.

All trainers default off. Key 1 enables the master; keys 2-7 then select unlimited lives, collision immunity, unlimited active shield, keep upgrades after death, maximum gear, and start level 1-12. Unlimited shield requires collecting a shield first. Maximum gear is restored on respawn; Keep retains upgrade progress, pod and speed, but does not carry a temporary active shield through death. Key 8 selects the loader, 9 selects the presentation, Return starts, and H shows controls.

With master enabled, F1 skips through the original level-completion path, F3 requests the current boss's original defeat sequence, and F5 explodes current ordinary enemies while preserving pickups. F7 retains the original pause. Master off leaves the original IRQ instruction and all trainer opcodes unchanged; bug fixes remain enabled.

High scores use the preallocated file `1F` on the actual boot device. Writes are read back and compared. Failed writes have bounded retries and show `SAVE FAILED PRESS FIRE`; release and press joystick-port-2 fire to continue. Normal name entry keeps its original animated cursor. The failure-only UI is our own small overlay, file `1E`.

## Independently derived fixes

- Player 2's lives renderer now reads the actual P2 counter.
- Both alternating players retain high-score eligibility, and mode selection resets the current player correctly.
- Restored pod types rebuild their derived graphics cache; incoming player speed is retained during turn swaps.
- Restart clears all fifteen active-object slots, eliminating the reproduced level-4 homing-chip ghost state.
- New-game initialization clears both previous-game completion flags, preventing a reproduced second-game P2 turn skip.
- The original destructive disk check and two in-game sabotage checks are removed from generated builds.
- Original hardcoded drive-8 loading/saving and disk-flip prompts are replaced. Stable NMI handling protects ROM-off transfers.
- Saving stays with the selected backend. Native Action Replay 6 tests retain its installed LOAD/SAVE hooks; no automatic cartridge disable is used.

See `analysis/PROTECTION-AUDIT.md`, `analysis/LEVEL4-FIX.md`, `analysis/gameplay-fixes/`, `analysis/trainers/` and `research/AR-COMPATIBILITY.md` for original bytes, causes and bounded evidence. The reported level-2 walker-bullet problem was investigated but not reproduced in the available fixture; no speculative patch is applied (`analysis/LEVEL2-BULLETS.md`). Reported checkpoint inheritance and NTSC timing remain qualification targets. This is a PAL build; no NTSC conversion or physical-hardware certification is claimed.

## Rebuilding

Run `Build.cmd`, or run `python tools/rebuild_sources.py --out build/source-rebuild-local`, followed by `python tools/build_game.py --catalog build/source-rebuild-local/catalog.json --out build/local`. The result is `build/local/katakis-auto.d64`. Python 3.9+, py65, the pinned DASM toolchain, Dali 0.3.5 at `C:\C64\Tools\dali035-win_x64\dali035.exe`, and VICE 3.10's c1541 are required. Original payloads are hash checked, every generated patch records before/after bytes, and the source NBZ files stay unchanged.

Qualification is separate from building. `release/QUALIFICATION.json` records the frozen image hash and the actual passing evidence. `BUILD-MANIFEST.json` preserves the earlier build-only receipt, before those tests ran. Trainer-driven all-level loading is distinct from a natural untrained playthrough. Stopped CPU/native save fixtures are labelled separately from gameplay driven only by input.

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

Loader research: [research/LOADER-ASSESSMENT.md](research/LOADER-ASSESSMENT.md). Covert Bitops v3.06 is the implemented compatibility-first backend. Krill r194's older integrated Dali decoder is not used with Dali 0.3.5 data. Upstream sources, licenses, revisions and explicit work-copy modifications are retained under `tools/vendor/` and in the build manifest.
