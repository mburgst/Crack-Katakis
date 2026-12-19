# Original bootstrap and hidden resource review

Date: 2026-10-26. All addresses and bytes below come from this project's acquired original image and its verified logical sector view. No external crack code or patch was used.

## DOS extraction coverage

The standard directory is only the entry point. Side 1 has the 733-byte autostart PRG (`$0326-$0600`) and 243-byte `HI` PRG (`$670f-$67ff`). Side 2 has no normal DOS files. Extracting these two files alone does not extract the game.

The bootstrap copies `$03e8-$05e7` to `$6500-$66ff`, including a loader identified by the embedded `HEUREKA-SPRINT` text. Its upload command at relocated `$66e2` uses `M-E $0205` with inline drive code. This reads track 17, sector 17 into drive `$0300` and enters `$0303`. That sector's `$03a1` routine reads T17/S2, S8, S14 and S20 into drive `$0400`, `$0500`, `$0600`, `$0700`. The drive code then reads custom file chains directly, independent of the normal directory.

The host wrappers hardcode device 8 at `$0363`, `$03c8`, and relocated `$6587`. The game core also uses 8 in the three-call load wrapper at `$0b60`. A complete replacement must cover initial loading, per-level main/companion loads, drive reset, ending and high-score saving.

## Decoder and validation

`tools/extract_resources.py` executes the original drive's pure GCR decode fragment with py65, using original sectors for its code and tables. It reconstructs the actual two-line serial protocol mathematically and follows the original decoder's resulting track/sector links and end-of-file status. Inputs remain unchanged.

Each transfer puts 224 bytes on the C64 stack: two metadata bytes, then the first block's two-byte destination and up to 220 bytes of data; subsequent blocks hold up to 222 data bytes. End-of-file status selects the final byte count. This is not the DOS 254-byte linked-sector format.

Two original initializations are essential: the drive stack pointer is `$10`, and `$0280` contains 9. Omitting the stack initialization in an emulator overwrites `$01ff`, which is also the drive's transfer buffer. This was corrected before delivering the extracted streams.

The extracted intro at T4/S2 loads `$a28c-$b938` and contains 5,805 payload bytes. Every byte agrees with the independent native VICE RAM capture `analysis/native/original-trace-01/pc-038d-ram.bin`, with zero differing bytes. Other resources have valid original-decoder chain/checksum/status evidence; their complete native runtime loading still requires qualification.

## Complete independent custom-chain inventory

Discovery checks all 683 standard sectors per side. Side 1 has 592 accepted custom blocks in 13 disjoint chains; side 2 has 648 accepted custom blocks in 15 disjoint chains. Every accepted block belongs to one extracted chain, with zero uncovered accepted blocks. The other 126 standard sectors include DOS metadata, loader sectors and non-file/filler sectors; rejection records are retained in the manifests. GCR protection-track data outside the logical 35-track views remains in the untouched original images and is not represented as a game resource.

Outputs:

- `analysis/resource-extraction/side1-all/`: 13 PRGs and exact sector-chain/hash manifest.
- `analysis/resource-extraction/side2-all/`: 15 PRGs and exact sector-chain/hash manifest.
- `analysis/resource-extraction/catalog.json`: role/level mapping, destination addresses, sizes, paths and hashes.
- `analysis/resource-extraction/side1-bootstrap/`: the intro and two game-core streams for convenient examination.

The three side-1 bootstrap streams are:

| Role | Start track/sector, decimal | Load address | End, exclusive | Payload bytes |
| --- | --- | --- | --- | ---: |
| Intro | 4/2 | `$a28c` | `$b939` | 5,805 |
| Game core high | 9/17 | `$6c00` | `$bf89` | 21,385 |
| Game core low | 28/6 | `$0899` | `$6500` | 23,655 |

The original game core supplies the 12-entry main track table at `$0bc0`, sector table at `$0bcc`, companion track table at `$0bd8`, and companion sector table at `$0be4`. Its level index 5 disk-change check at `$0a95` establishes the side boundary. The original ending branch at `$0aa6` requests T17/S12 and then jumps to `$73f9`.

| Level | Side | Main T/S | Main destination | Main bytes | Companion T/S | Companion destination | Companion bytes |
| ---: | ---: | --- | --- | ---: | --- | --- | ---: |
| 1 | 1 | 19/0 | `$6800` | 11,220 | 12/1 | `$e8c0` | 3,392 |
| 2 | 1 | 17/0 | `$6800` | 12,028 | 11/0 | `$e8c0` | 5,056 |
| 3 | 1 | 21/6 | `$6800` | 11,766 | 10/1 | `$e8c0` | 3,392 |
| 4 | 1 | 14/0 | `$6800` | 12,150 | 9/0 | `$e8c0` | 3,008 |
| 5 | 1 | 24/1 | `$6800` | 11,547 | 27/0 | `$e8c0` | 5,312 |
| 6 | 2 | 19/0 | `$6800` | 12,800 | 28/0 | `$e8c0` | 5,312 |
| 7 | 2 | 17/0 | `$6800` | 12,456 | 29/4 | `$e8c0` | 4,608 |
| 8 | 2 | 22/0 | `$6800` | 12,510 | 6/0 | `$e8c0` | 3,776 |
| 9 | 2 | 14/0 | `$6800` | 12,033 | 30/1 | `$e8c0` | 5,951 |
| 10 | 2 | 12/6 | `$6800` | 12,485 | 5/0 | `$e8c0` | 5,824 |
| 11 | 2 | 25/0 | `$6800` | 12,792 | 4/1 | `$e8c0` | 3,072 |
| 12 | 2 | 9/0 | `$6800` | 12,664 | 32/0 | `$e500` | 6,911 |

The ending is side 2 T17/S12, loads `$73f9-$bcec`, and contains 18,676 bytes. Thus all 28 streams are explained by 3 bootstrap streams, 12 main/companion pairs and 1 ending stream.

## Size consequence

All 28 streams contain 271,586 payload bytes, or 271,642 bytes with individual PRG load addresses. Storing these files unchanged through normal DOS allocation takes 1,084 blocks, before a new boot program, menu, save allocation or documents. A standard single side offers 664 normal file blocks, so compression and possibly removal of proven duplicate data are necessary. No one-side fit is established by these uncompressed totals alone.

Do not discard apparently repetitive level code or unused-looking bytes before runtime references, reuse and complete playback are checked. No bytes have been removed from the acquired originals or from these extraction outputs.
