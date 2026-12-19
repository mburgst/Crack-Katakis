# Ending and menu-return streamlining

This successor uses only the authenticated original Katakis ending and our own
menu/loader adapters. The v0.3 release is unchanged.

## What the previous loads were

In v0.3, menu key E first loaded the full low core (`02`, 15,056 packed bytes,
60 blocks), then the ending (`1B`, 7,756 bytes, 31 blocks). Normal level-12
completion already loaded the ending directly as one `1B` file. The ending
file spanned tracks 31 and 32; its final track was part of the same file.
The one-block file `1E` at track 32 was the save-error overlay and was not
requested by a normal ending. After the original final-fire wait, v0.3 loaded
the menu again as `1D` (2,232 bytes, 9 blocks).

The old E-preview measurement is recorded in
`analysis/startup-v03-ending-01/result.json`: 6.469695 PAL seconds from accepted
E to the original ending entry, including `02` raw loading and `1B` loading.
These intervals are separate from the earlier twelve level-pair benchmark.

## Combined ending and cached menu

The physical `1B` resource now has destination `$6800`. It contains a matching
Dali no-inplace menu stream at `$6800`, padding, and the patched original ending
at its unchanged logical address `$73F9`. The logical ending resource and its
original-byte patch provenance remain separately available for exact checks.
The space `$6800..$73F8` holds 3,065 bytes; the build must assert that the packed
menu fits. The stream excludes its two-byte PRG placement header, leaving the
big-endian destination header at `$6800` for the resident memory decoder.

The ending overwrites the menu's normal `$C000..$CFFF` RAM, so retaining the raw
menu there would not work. The cache is below the ending and survives. The
native v0.3 ending watch recorded zero CPU reads, writes and instruction fetches
over the cache range from original entry to final-fire wait; the bytes were
also unchanged. This watch is a CPU observation, not a VIC DMA trace. Source
inspection finds only one direct or indexed store capable of selecting the
CIA2 VIC bank: `$7402` writes zero and selects bank `$C000`. The initial bulk
copy through address `$DD00` uses CPU port `$34`, with I/O hidden, and therefore
writes RAM rather than changing the VIC bank. Neither the initial menu bank
`$0000` nor the ending bank `$C000` includes the cache.

`src/fixes/ending_v04.py` replaces the post-fire jump at `$83B2` and adds a local
return helper in the now-dead disk-restart continuation `$83B5`. The existing
PAL/NTSC raster adapter at `$8407` remains intact. The helper masks CIA/raster
interrupts and sprites, blanks DEN with a black border/background, then calls
the actual resident `MemoryOnlyDecomp` with source `$6800`. It restores the menu
at `$C000`, enables KERNAL visibility and jumps to the fixed `$C003` reentry.
There is no disk request on final fire. The restored menu owns subsequent
display setup and invalidates the overwritten installer cache as needed.
Options `$65F2..$65FE` and score RAM `$670F..$67FF` are preserved.

The frontend can load this ending bundle directly, without first restoring
the entire low core. It must seed the stable NMI return at `$0B74` and select
that vector before entering the original ending. Mutable high-score storage
remains a separate file rather than being frozen into a content bundle.

## Component evidence and release gates

The v0.3-menu prototype bundle packs to 9,985 bytes / 40 blocks, equal to the
previous ending's 31 plus menu's 9 blocks. This is a sizing experiment, not the
final v0.4 allocation. `analysis/ending-bundle-proposal/actual-decoder-proof.json`
proves that the actual resident Krill decoder restores all 4,028 menu bytes from
the 2,232-byte no-inplace cache, with cache, option and score guards unchanged.
It takes 208,598 CPU-model cycles (about 0.212 PAL seconds) for decoding alone;
this is not a measurement of the complete fire-to-visible-menu transition.

`tools/probe_ending_cache_v04.py` repeats this CPU proof against the final
backend, raw menu PRG and cache PRG. Native PAL/NTSC preview, ordinary level-12
completion, final fire, retained settings, menu actions and game restart remain
independent release gates for the final bundled image. Game/loader/device and
save qualification is required separately; these component checks do not
certify physical drives or SD2IEC hardware.

## Final v0.4 measurements

The frozen image `639c3a85faa9851c24215460fc3853818d1ce4d399dc9ad1eca694abd5bc6b36`
stores a 2,400-byte menu stream in the ending prefix. Physical file `1B` is
10,142 bytes / 40 DOS blocks, including the original-derived ending and return
menu. The logical ending remains at `$73F9` and has its own ordered patch proof.
The whole D64 uses 653 file blocks, leaving 11 free; separate menu file `1D`
is absent.

`analysis/startup-v04-final/result.json` records the first E preview from a
fresh menu, including deferred native installation: 4.665146 PAL seconds to
original ending entry, with exactly one packed request (`1B`) and no score-file
read. Returning after final fire takes at most 0.483514 PAL seconds through a
complete menu scanout, with zero KERNAL/raw/packed disk calls. Options, scores,
boot device and the complete rendered menu PNG remain exact.

`analysis/ending-v04-final-full-cpu.json` independently executes the actual
resident decoder on the physical bundle, then the real `$83B2` return helper.
All container, logical-ending and menu bytes match; the cache and live state
remain intact. Decoding the cached menu alone takes 224,629 CPU-model cycles.
That component interval excludes menu drawing and native display scanout.

The larger ending file costs more transfer time than the former ending alone.
Its benefit is removal of the separate menu read and the preview's low-core
preload. Actual first-preview, return and ordinary game-loading intervals are
reported separately rather than describing all of them as faster.
