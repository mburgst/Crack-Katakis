# Katakis loader choice: speed and reliability

Checked 2026-10-26. This updates the early, provisional `LOADER-ASSESSMENT.md`.

**The default release remains Covert Bitops + Dali with ELoad, KERNAL fallback and the preallocated save path.** A reproducible three-loader benchmark now exists: Bitfire is fastest among the tested common buffered configurations on the frozen preview workload. This does not establish universal speed or reliability, and no physical SD2IEC device was tested. The [full comparison](../benchmarks/COMPARISON.md), [machine JSON](../benchmarks/comparison.json) and [CSV](../benchmarks/comparison.csv) distinguish codec strategy, layout and compatibility.

## Current upstream state

| Candidate | Current primary evidence | Relevant trade-off for this game |
| --- | --- | --- |
| Covert Bitops v3.06 + this matching Dali 0.3.5 stream decoder | The author's tools page still lists v3.06. The v3 branch head is `a844829c0154dd6ba753ff9ab117ea2ae18cd5e9`, the exact pinned source used here. | Small resident core, normal DOS files, native drive paths, separate SD2IEC ELoad path, KERNAL fallback, and preallocated saving suit the requested compatibility. Only a 2-bit fast protocol is offered. Its design does not establish a speed record. |
| Krill r194 + a matching compressor/decompressor | Live CSDb search returns r194 (2022-11-24) as the newest public standalone release found. The author discussed a newer beta in 2025; that is not proof of a newer general release. | A strong speed candidate: standard DOS files, speculative/out-of-order sector loading, optimized seeking, flexible IRQ operation, error APIs and a replace-existing-file saver. It requires a fresh Katakis memory/IRQ/save integration and complete qualification. |
| Bitfire 1.2 / current development source + Dali | Latest tagged release is 1.2 (2024-11-05). Current master is `5a3964b533656332c12cc0904f2ce92f44499c6f` (2026-09-10), also the source revision used to pin our matching Dali codec. | Designed around fixed interleave, custom file-directory/layout and full-sector payloads. It is a legitimate throughput candidate, but ordinary file copying, KERNAL fallback, 1581/D81 and high-score saving would need a separately designed and tested path. It is not a drop-in replacement for these DOS files. |

Primary sources: [Covert author's tools page](https://cadaver.github.io/tools.html), [Covert v3 source](https://github.com/cadaver/c64loader/tree/v3), [Krill r194 author-submitted release/readme](https://csdb.dk/release/?id=226124&show=notes), [Krill author update thread](https://csdb.dk/forums/?roomid=12&topicid=167963), [Bitfire releases](https://github.com/bboxy/bitfire/releases), [Bitfire design](https://github.com/bboxy/bitfire/blob/5a3964b533656332c12cc0904f2ce92f44499c6f/README.md).

The checked GitHub API responses and bounded live CSDb search are retained in `research/loader-current/`. A negative search is not a claim that no private, beta or production-specific loader exists.

## Speed figures need their scope

Krill's r194 README advertises **7.7 kB/s maximum and about 7 kB/s typical raw loading on a 1541**. These are upstream figures, not measurements of Katakis, not compressed-output throughput, and not evidence that our integration reaches the same rate. The README also describes a benchmark sample and layout/interleave recommendations. [Primary r194 release/readme](https://csdb.dk/release/?id=226124&show=notes).

The benchmark uses the frozen **build-v02 / public preview v0.1** resources, image SHA256 `298e9b5c440727fd2f107c5ae57fee22d9d6e5efa4d99ab7dad151df74af8831`. The newer v0.2 release adds files and features; its complete campaign is not represented by these timings. Each standalone fixture loads the same 27 external streams three times: intro, high core, all 12 main+companion pairs, and ending. Embedded low core02 is excluded equally. All decoded output bytes and cross-loader input/output hashes are verified, giving 21 complete passing cases and 1,701 exact outputs.

| Tested 1541 configuration | Cold init s | 27-file median s | Worst s |
| --- | ---: | ---: | ---: |
| Bitfire buffered, custom d64write layout / variable interleave4/3 | 1.303 | 34.425 | 34.430 |
| Krill buffered, default DOS allocation | 1.270 | 52.164 | 52.647 |
| Covert buffered, default DOS allocation | 1.338 | 82.734 | 84.770 |
| Krill buffered, cc1541 modulo interleave4 | 1.270 | 35.461 | 35.852 |
| Covert production streaming, default DOS allocation | 1.338 | 71.737 | 73.818 |
| Covert production streaming, best measured modulo10 layout | 1.348 | 66.272 | 69.906 |

The common buffered cases use the identical frozen Dali035 streams and matching 262-byte memory decoder. Bitfire retains its required custom sector format; Covert's buffered case uses a GetByte copy loop. Production Covert streaming is listed separately. Native Bitfire streaming and Krill's integrated ZX0 decoder were not measured. Layout tuning is material: an interleave that helps Krill can hurt Covert.

Times come from VICE3.10's emulated 64-bit CPU clock, calibrated against a 1284-cycle loop, with blank screen and sprites disabled. Cold initialization is separate; host warp elapsed time is unused. These are declared injected loader/codec fixtures, not full-game timings or a proof that a replacement fits the live game memory map. Per-file and all 12 level-pair median/worst cycles are retained in the machine reports.

For Katakis the useful interval is **load request to completely depacked, usable level state**. Initial installation, drive spin-up, seek/rotation, sector reads, serial transfer, decompression and destination placement can all contribute. The current implementation streams Dali decompression through the backend. Its two level files, return paths and high RAM destinations matter more than a benchmark consisting of one easily compressed linear file.

## SD2IEC, drive 9 and multiple devices

Covert's supported route is its dedicated ELoad implementation, with a standard KERNAL fallback. That is why it is a sensible candidate for ordinary SD2IEC use; a specific firmware and real device still need testing. The current game explicitly preserves the boot device instead of assuming 8. [Covert source and documentation](https://github.com/cadaver/c64loader/tree/v3).

It would be outdated to say that Krill or Bitfire cannot run fast on SD2IEC. Martin Thierer's current firmware explicitly implements both. It identifies itself as **unofficial firmware**, and documents revision/configuration-specific limits. Krill and later Bitfire also use an ATN responder to accommodate additional bus devices; this is not a promise for every printer, drive or firmware combination. Krill's documented SD2IEC extension supports its official save plugin, not arbitrary custom drive code. Bitfire's custom-code request is likewise not generally implemented by that firmware. [Firmware README](https://github.com/thierer/sd2iec/blob/master/README), [Krill protocol/implementation notes](https://github.com/thierer/sd2iec/blob/master/doc/krills-loader.txt), [Bitfire protocol/implementation notes](https://github.com/thierer/sd2iec/blob/master/doc/bitfire.txt).

Krill's public loader normally selects one active drive at installation and keeps other drives inert. That supports selecting a boot device such as 9; it does not mean simultaneous multi-drive loading. Similar care is needed when interpreting our successful device-9-with-device-8-present test.

All three native fixtures pass81/81 exact outputs on1541 device8, device9 with passive8, and1571 using D64. Krill and Covert also pass81/81 on a native emulated1581 with a valid D81. Bitfire's1581 DOS boot succeeds, then its installation times out while polling at $1048; no KERNAL fallback was implemented in that fixture. Krill's forced KERNAL serial path passes81/81 on emulated1541 devices8 and9+passive8; Covert's forced KERNAL8 path passes81/81. A separate Krill VICE virtual-trap EOF status remains unresolved: bytes arrive exactly but return status is carry set/A=$C0. Its true-drive KERNAL reads succeed, so the virtual result does not establish SD2IEC hardware incompatibility. The [compatibility matrix](../benchmarks/COMPARISON.md#native-compatibility) gives the precise scope.

## The actual Katakis integration

The frozen preview `298e9b5c440727fd2f107c5ae57fee22d9d6e5efa4d99ab7dad151df74af8831` has a 242-byte Covert resident backend, 247 bytes of stream decoder, a 256-byte sector/ELoad helper buffer, and a 1,764-byte disposable initializer. Those counts are separate; “less than one page” is not the whole integration footprint. Katakis uses the usual low-memory areas for live actors, and the high end of RAM for map/sprite data. Moving any replacement into apparently unused RAM without proving its lifetime would be unsafe.

Our changes also address specific integration failures: banked-out IRQ/NMI handling, the active device, preallocated saves, bounded write/flush retries and exact save readback. Those changes have their own source receipts. They do not make Covert universally more reliable than another loader.

What has passed on this exact image:

- Five native-emulator loading cases: 1541 fast on 8, fast on 9 with passive 8, KERNAL on 8, KERNAL on 9 with passive 8, and 1581 with exact-file D81. Every case reaches all 12 original level pairs and the visible ending.
- Active Action Replay 6 fast and KERNAL save/readback, device-9 saving, protected-write message/recovery, and a fresh boot reloading the saved score.
- The stated source/byte/guard checks and original-derived trainer/bugfix cases in `release/QUALIFICATION.json`.

The integration cases above are compatibility and correctness evidence. The separate throughput fixtures do not extend those gameplay/save claims to Krill or Bitfire. Physical SD2IEC, actual drive electronics, mixed peripheral wiring, cartridge freeze/resume and broader firmware combinations remain unqualified.

## What would justify changing the default

Keep Covert as the release baseline while using the measured alternatives for a separate integration experiment. Krill and Bitfire now have reproducible fixtures built from the same frozen original-derived payloads. Their buffered comparisons deliberately use the matching Dali035 decoder; Krill r194's bundled integrated codec is not assumed compatible with the present streams.

A fair comparison should:

1. Measure all 12 real level pairs, high-core reload and ending. Report cold initialization separately from warm loads; include compression/decompression and equivalent complete game state.
2. Use emulated C64 cycles or PAL frames for reproducible emulator timings, not host wall time under warp. Then repeat on the same physical C64/drive/media and SD2IEC firmware. Include median, worst case and failures across repeated runs.
3. Separate codec/disk-layout effects: first compare the same packed bytes where possible, then permit an optimized complete solution and report its exact size/RAM/layout. Preserve ordinary file portability if it remains a release requirement.
4. Rerun active-device, multiple-device, save/reload, read-only failure, IRQ/NMI, all-level and ending guards. A faster option that breaks one of the required paths should not silently replace the broad-compatibility build.

The cycle, repetition, layout and byte-correctness portions now have measured evidence. Replacing the release default still requires the full memory/IRQ/save/cartridge integration and physical-device work listed above. The accurate description remains **a tested compatibility-first release loader, with faster measured standalone alternatives that need their own game integration**.

## Buddy ZIP

Per the user's request, the handoff supplies **no VICE distribution or VICE source archive**. Emulator tests use the buddy's own installation; the tested reference version is documented externally. This packaging change does not alter the game image or any loader byte.
