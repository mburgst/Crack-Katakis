# Katakis loader comparison and Krill integration

Evidence date: 2026-10-26. Original Katakis only. No reference crack's code, assets, patches or trainers are implementation inputs. The archived Covert v0.2 image remains intact while the Krill v0.3 successor is qualified.

## Production successor and present gate

The successor uses **Krill r194 plus Dali bundled with that release**, with the author's documented drive-code fixes and the official transient save/custom-drive-code plugin. Loader by Krill. Dali035 is a different stream format; it remains a historical benchmark dependency and is never used to pack the new integrated decoder.

Final image `8ce3b285e201ea5192dba586a81a0a9e2c538239f8e005f6761951ef1b1f5d2f` occupies 656 blocks with 8 free on a conventional 35-track D64. It passes all twelve level pairs and visible ending on native 1541 device8, 1541 device9 with passive8, 1571, valid-D81 1581, explicit KERNAL8, KERNAL9/passive8 and standard NTSC8. Receipt: `tests/krill-v04-levels-01/SUMMARY.json`. The merged `tests/krill-final-01/SUMMARY.json` binds all29 final loading, menu/history, save/reload, gameplay and CPU-option cases to this image and manifest.

The new save matrix exposed a real KERNAL save defect: the original game's STOP vector `$0328` points at `$f6e1` inside RDTIM, so ROM SAVE's per-byte STOP call overwrites Y with `$78` and shifts the source by 120 bytes. The fix substitutes the real STOP entry `$f6ed` only when that exact invalid original vector is present, retains cartridge-provided hooks, and restores page-3 state after saving. The final KERNAL9 full-game save/readback and declared component causal proof pass. Its three fresh timing campaigns also passed and supply the current values below. Failed ordinary game saves retain wanted pending scores in RAM; menu reset failures restore the previous table.

## Actual integrated level-pair timing

`tools/measure_game_loads.py` uses fresh BASIC boots, the native options menu, original intro/title controls and actual F1 plus original completion commits through all twelve levels. It never injects game RAM, CPU registers or synthetic calls. The master is enabled, immunity is off. Both images load the same 24 decoded level resources, verified byte for byte in each campaign.

Timing starts at actual request `$0b60` and ends after both resources return at `$0923` for level1 or `$0b2a` subsequently. It includes disk seek/rotation, serial transfer, integrated decompression and normal loader wrappers under the actual game display/IRQ environment. Cold installer/SFX/boot/menu/intro/high-core, between-level play, ending and saving are outside this interval. VICE 3.10 MAINCPU v1.4 CLOCK64 supplies emulated bus cycles, calibrated against a 1,284-cycle fixture; host warp elapsed time is unused.

| Production image, PAL 1541 device8 | Fresh campaigns | Twelve-pair median cycles | Median/worst PAL seconds |
| --- | ---: | ---: | ---: |
| Released Covert v0.2, `73e66fc8...6442` | 3 | 65,310,958 | 66.288851 / 66.288851 |
| Final Krill v0.3 `8ce3b285...1f5d2f` | 3 | 23,121,683 | 23.467881 / 23.467881 |

The complete integrated solution is **2.824663 times as fast in this interval**, or **64.597544% less loading time**. These figures include codec and disk-layout differences. They are not an isolated raw-loader throughput comparison or a universal fastest/reliability claim. All three deterministic emulator campaigns per image produced identical pair timings, all 24 resources matched, the exact ending was loaded outside timing, and source files stayed unchanged. Every owned emulator closed normally.

The raw per-pair cycles, median/worst CSV, CLOCK64 and snapshot digests are retained in `analysis/game-load-measurement/covert-v02-02/` and `krill-v04-01/`. The independent report is `analysis/game-load-measurement/PRODUCTION-COMPARISON.json`. The three campaigns were rerun after the saver fix; all pair timings remained identical to the intermediate image. Invalid initial instrumentation and inconclusive snapshot-replay diagnostics are excluded from rankings. A future changed image requires new receipts because layout changes can affect seek/rotation.

## Native protocol, memory and restart handling

Krill requires the upper six CIA2 port-A output-latch bits to be zero while preserving VIC-bank bits. The original core's two bank-selection masks were independently patched at operands `$1469` and `$6c45` from `$fc` to `$00`. All 28 original streams were audited for direct DD00/DD02 write candidates. CPU guards covered 131,072 input/status combinations and native routine fixtures preserved the following CPU/raster state with equal cycle cost. Static direct-access auditing is not a blanket guarantee about every indirect write. See `analysis/krill-bus-audit-01/` and `src/fixes/krill_bus.py`.

The resident loader, matching split Dali decoder and helpers occupy explicitly recorded memory lifetimes. The dead disk-flip font area hosts decoder code; low-core restoration checks pristine game bytes before restoring the active decoder font state, then applies selected options. No live actor or `$0bf0-$0bfc` checkpoint table is silently used as scratch. The official saver is transient, backs up its borrowed drive/game RAM, preserves installed cartridge LOAD/SAVE hooks, and verifies complete readback.

Repeated installation first releases the previous drive program and waits for reset readiness. Component tests cover repeated AUTO, native-to-KERNAL-to-native histories and boot devices8/9; full menu histories must also pass on the final game image. A UI mode flag alone does not establish loader selection: `tools/backend_contract.py` checks the actual raw/packed dispatch vectors and the retained boot device.

Cold file `1C` uses the standard installed KERNAL hook to avoid duplicating the larger multi-drive installer on the one-side disk. Faster level loads should not be confused with cold boot time. The default game build remains ordinary DOS files, allowing exact-file conversion to D81 and standard file copying.

## SD2IEC, device 9 and cartridge scope

For generic SD2IEC compatibility, the new game offers an explicit standard KERNAL loading/saving path with matching memory decompression. Selecting boot device9 is retained by both modes. Successful device9 tests include a passive1541 at8; this is one tested multiple-device configuration, not simultaneous loading from several drives.

Martin Thierer's unofficial SD2IEC firmware implements Krill protocol revisions, including r194 through the r190 protocol, and supports the official save plugin introduced at r186. It does not generally emulate arbitrary uploaded custom drive code. Native support depends on firmware/configuration; real SD2IEC testing remains pending. [Pinned protocol notes](https://github.com/thierer/sd2iec/blob/069555f1c5644baeff56cbcc6c85dd0255c3567d/doc/krills-loader.txt), [firmware README](https://github.com/thierer/sd2iec/blob/069555f1c5644baeff56cbcc6c85dd0255c3567d/README).

Native Action Replay6 tests install its original F7 fastloader hooks and retain them for loading/saving; they do not disable the cartridge automatically. Emulator loading/saving evidence does not certify physical cartridge freeze/resume. Naturally earned score/name entry, natural untrained twelve-boss campaigns and 1581 saving remain separate tests.

## Retained historical loader fixtures

The immutable 648-file selection in `benchmarks/PACKAGE-FILES.json` uses **preview v0.1**, disk `298e9b5c440727fd2f107c5ae57fee22d9d6e5efa4d99ab7dad151df74af8831`. It loads 27 external streams three times per case, with identical Dali035 streams and the declared memory decoder for buffered cases. Its blank-screen/sprites-off fixtures and default/tuned disk layouts are separate from the actual game measurements above.

| Historical native1541 strategy | Cold init s | 27-file median s | Worst s |
| --- | ---: | ---: | ---: |
| Bitfire buffered, custom format / interleave4/3 | 1.303 | 34.425 | 34.430 |
| Krill buffered, default DOS allocation | 1.270 | 52.164 | 52.647 |
| Covert buffered, default DOS allocation | 1.338 | 82.734 | 84.770 |
| Krill buffered, cc1541 modulo4 | 1.270 | 35.461 | 35.852 |
| Covert streaming, default DOS allocation | 1.338 | 71.737 | 73.818 |
| Covert streaming, best measured modulo10 | 1.348 | 66.272 | 69.906 |

Native Bitfire streaming and Krill's integrated matching older codec were not measured in that historical comparison. Bitfire's custom sector format would need a separately integrated DOS/KERNAL/save/1581 path; its fixture does not qualify it as a replacement game backend. Covert v3.06 supplies its own ELoad path plus KERNAL compatibility, and remains the preserved v0.2 rollback. Krill's true-drive KERNAL fixture passed; its old virtual-trap EOF `$c0` finding remains a historical fixture limitation, not a diagnosis of physical SD2IEC behavior. See [full fixture scope and compatibility matrix](../benchmarks/COMPARISON.md).

Primary loader references: [Krill r194 author release/README](https://csdb.dk/release/?id=226124&show=notes), [author update thread](https://csdb.dk/forums/?roomid=12&topicid=167963), [Covert v3 source](https://github.com/cadaver/c64loader/tree/v3), [Bitfire source/design](https://github.com/bboxy/bitfire/blob/5a3964b533656332c12cc0904f2ce92f44499c6f/README.md). Source receipts, licenses and explicit generated-work-copy changes are retained. No claim about unpublished or later private loader versions is inferred from the bounded public-source survey.

## Buddy handoff

The v0.3 pack requires a final digest-bound 29-case aggregate, original-capture reconstruction, byte-identical clean build and three final actual timing campaigns before staging. It includes original inputs, the complete authenticated Krill source tree, matching Dali/Salvador source and static packer, cc65/DASM/ACME/cc1541 tools, source archive, native receipts and portable rebuild/test helpers. It includes **no VICE executable, ROM/data distribution, binary archive or VICE source archive**. The buddy supplies their own complete installation.
