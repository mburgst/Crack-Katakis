# Katakis loader assessment

Research date: 2026-10-26. This is an integration assessment, not a completed loader replacement or compatibility certification.

## Provisional choice

Covert Bitops Loadersystem v3.06 is the leading candidate for the requested combination of normal DOS files, native SD2IEC fastloading and a small game-oriented resident runtime. Krill r194 remains a strong alternative, especially if Katakis needs more flexible stream loading or decompression choices. Select only after the authenticated original's load destinations, zero-page use, IRQs, disk accesses and high-score save path are mapped.

Upstream Covert Bitops documents native fastloading on 1541, 1571, 1581, CMD FD/HD, SD2IEC through ELoad, and detection of IDE64/nonserial loading. It also exposes forced KERNAL safe mode. Its source uses the KERNAL current-device variable `$BA` (`fa`) for ordinary and ELoad communication. This permits preserving a boot device such as 9; it is an integration requirement, not proof that an unmodified Katakis already supports it.

Sources:

- <https://github.com/cadaver/c64loader>
- <https://cadaver.github.io/tools.html>
- <https://github.com/cadaver/c64loader/blob/v3/loader.txt>
- <https://raw.githubusercontent.com/cadaver/c64loader/v3/loaderinit.s>

## Memory and timing constraints

Covert Bitops v3.06 has only a 2-bit fast protocol and two-character hexadecimal filenames. Its runtime assumes `$01=$35`; initialization disables timer IRQ and RESTORE NMI sources. The default sector buffer / ELoad helper occupies `$0200-$02ff`. The default configuration uses twelve zero-page bytes starting at `$02`; the configuration must be relocated if Katakis owns them. Built-in high-level routines do not load beneath I/O, and saves require preallocated files. Sprite-range configuration can allow sprites while fastloading at a speed cost. For real serial KERNAL fallback the integration must stop raster effects, audio and sprites during disk access.

The upstream claim that the resident core is less than a page does not include all optional decompression, file-loading, initialization and buffer storage. Account for the complete selected implementation in the memory map.

Sources:

- <https://raw.githubusercontent.com/cadaver/c64loader/v3/config.s>
- <https://github.com/cadaver/c64loader/blob/v3/loader.txt>

## Krill and SD2IEC

Krill r194 (24 November 2022) is the most recent public standalone release confirmed during this research. The author's December 2025 forum post still points users to r194; this does not rule out later unpublished or production-specific revisions. Use an acquired, hashed release rather than assuming a repository version.

Krill's author recommends Thierer's SD2IEC firmware for proper fastloader support. That repository explicitly identifies itself as unofficial firmware. Older SD2IEC firmware cannot be assumed to implement Krill; a working KERNAL fallback remains necessary for broad compatibility.

Krill's ATN-based protocol requires attention to other active bus devices. Its SD2IEC implementation documents an ATN responder which silences secondary devices; passive SD2IEC devices can enter sleep mode. Support for arbitrary printers, devices or firmware combinations is not established by loader selection. Avoid custom drive-code plugins unless every required device supports them. The official overwrite-existing-file save plugin is emulated, whereas arbitrary custom drive code is not.

Sources:

- <https://csdb.dk/release/?id=226124>
- <https://csdb.dk/forums/?firstpost=17&roomid=11&topicid=174465>
- <https://github.com/thierer/sd2iec>
- <https://raw.githubusercontent.com/thierer/sd2iec/master/README>
- <https://raw.githubusercontent.com/thierer/sd2iec/master/doc/krills-loader.txt>

## Dali version compatibility

Do not feed current Dali 0.3.5 output into Krill r194's integrated Dali decoder. The r194 release page records that its decoder does not support Dali 0.3.2; Krill acknowledges changed destination-pointer endianness and bitstream bit order. Use the packer bundled with r194 when using its integrated decoder, or integrate and qualify a matching newer decoder.

A separate load-then-depack path is available from Dali upstream. `packer/dali/example.asm` includes `dzx0_dali.asm` and calls its `depack` entry. In the current source that entry receives source low byte in X and source high byte in A; the decoder uses six zero-page bytes starting at the configurable default `$f0`. Dali has in-place and relocated output modes, and can generate a relocated SFX executable. Thus Krill can load packed bytes through its raw path, followed by a separate matching Dali decoder, without using the old integrated decoder. This is a design option; no Katakis memory placement or byte-roundtrip validation has been completed.

For load-then-depack, measure both disk time and decompression time. Check packed-data placement, output destinations, code/stack/IRQ overlap, initialization of decoder state, handling beneath I/O, and correct termination. Pin packer and decoder from the same upstream revision. Do not assume a current raw bitstream has the same end-marker conventions as an older integrated streaming decoder.

Sources:

- <https://csdb.dk/release/?id=226124>
- <https://csdb.dk/release/?id=247483>
- <https://raw.githubusercontent.com/bboxy/bitfire/master/packer/dali/dali.c>
- <https://raw.githubusercontent.com/bboxy/bitfire/master/packer/dali/dzx0_dali.asm>
- <https://raw.githubusercontent.com/bboxy/bitfire/master/packer/dali/example.asm>

## One-side D64 budget

A conventional 35-track D64 has 683 sectors and 174,848 bytes. Reserving all 19 sectors of track 18 leaves 664 normal file blocks. At 254 file payload bytes per sector this is 168,656 bytes before individual-file last-sector slack. The budget must include the boot program, packed game and level files, any two-byte load addresses, optional documents/menu/trainer code and preallocated save file. Each file consumes `ceil(file_bytes / 254)` blocks. Directory track space is separate under this conservative normal-DOS layout.

This is a capacity calculation, not a Katakis size result. Account for every loaded/custom-sector payload and complete ending before deciding what is redundant. Existing one-sided Katakis release metadata is feasibility precedent only; their packed bytes, fixes and trainer code must not be reused as project material.

Sources for the 254-byte file payload and existing one-sided release metadata:

- <https://github.com/bboxy/bitfire#disk-layout>
- <https://csdb.dk/release/?id=244464>

## Required device matrix

All entries below are untested for the Katakis rebuild. Upstream support is a starting point, not a successful local result.

| Configuration | Covert Bitops v3.06 path | Krill r194 path | Katakis acceptance evidence needed |
| --- | --- | --- | --- |
| PAL C64 + stock 1541/1541-II, device 8 | Native fastloader | Native fastloader | Boot, all 12 levels, deaths/checkpoints, ending, restart, save/reload |
| Same drive, device 9 or 10 | Preserve `$BA` before initialization and subsequent calls | Configure install/device handling and preserve boot-device choice | Boot from chosen device with no device 8; all later loads and saves stay on it |
| 1541-compatible full drive emulation / Ultimate | Native-drive path where emulated accurately | Native-drive path | True-drive emulation, device selection, complete game cycle |
| 1571 | Upstream native path | Upstream native path | D64 file access and complete game cycle |
| 1581 / CMD FD / CMD HD | Upstream native path | Upstream family support; verify exact r194 CMD-HD behavior | Files copied to native media, no hardcoded track/sector dependence, save/reload |
| SD2IEC with ordinary ELoad support | Native ELoad path after device detection | KERNAL fallback unless Krill firmware support present | D64 and, where supported, loose files; device 8/9; complete game cycle |
| SD2IEC with compatible Thierer firmware | Native ELoad path | Emulated Krill protocol | Pin firmware and loader revision, test load/save and recovery |
| Unknown serial DOS device | Forced/detected KERNAL safe mode | KERNAL fallback configured | Effects stopped appropriately; correct error handling and complete game cycle |
| IDE64 / nonserial virtual device | Detect nonserial KERNAL path | Configured KERNAL fallback | IRQ and ROM-range compatibility, files copied to directory, save/reload |
| Two active drives, including boot from 9 while 8 exists | Verify addressed upload and bus behavior | Verify secondary-device ATN responder behavior | All combinations actually tested; no claim from one successful boot |
| JiffyDOS / cartridge attached | Verify fast and forced-safe paths | Verify fast and fallback paths | Boot, complete game cycle, high-score write and error handling |
| NTSC C64 | Loader has upstream NTSC/Drean timing support | Upstream platform configuration | Separate game timing qualification; loader compatibility does not fix the game |

Use a standard 35-track DOS image for the broad-compatibility release. A faster specialized layout or firmware-specific build can be evaluated separately after the standard build is complete. No present evidence establishes operation in every configuration.
# Historical first-pass assessment

The current review is `LOADER-CURRENT-COMPARISON.md`. It supersedes early speed and firmware assumptions here, including SD2IEC support details. This historical assessment is not a fastest-loader ranking.

