# Original Katakis NTSC audit

The v0.2 integration is now frozen at `build/frozen-v05/katakis-auto.d64`,
SHA256 `73e66fc8ca537d3cc98558fd7368160fe0d6f7ff6082a5dc39d5baebf2196442`.
`tests/levels/v02-mode-final-ntsc8-01/qualification.json` passes all12 native
level pairs, original completion transitions and the visible ending on this image.
`analysis/menu-features-v08-summary.json` includes a fresh NTSC BASIC boot,
direct ending preview, original final-fire wait, menu reload, retained options
and untrained restart. Those integrated runs write no game RAM or CPU registers.

Integration also exposed the ending's use of ZP05, which Covert's NTSC transfer
delay requires to contain03. The post-ending adapter restores that constant
before loading menu1D. Reinitialization resets loaderMode before detecting the
backend, preventing repeated starts from decrementing FF toFE and beyond. PAL
and NTSC native menu tests, writable/protected reset on8 and9, and the complete
PAL loading matrix pass. The historical baseline/candidate audit below explains
the independently derived raster fix; its earlier frozen-v02 image stays intact.

The audit found a reproducible original ending deadlock on standard NTSC and
proved a conditional ending adapter through the original animation and visible
ending text on both PAL and NTSC. Ordinary starts in all three original title
modes work in the bounded sample. Original display-field game timing is retained:
sampled scrolling advances identically per field, so it advances about 19.36%
faster per emulated second on standard NTSC.

The new pure patch recipe is `src/fixes/ntsc_ending.py`. Its native fixtures do
not edit a disk image; the frozen v02 image still has the original fault. The
aggregate, reproducible receipt is `ntsc-audit/comparison.json`.

## Source and native test boundary

- Frozen original-derived v02 disk: `build/frozen-v02/katakis-auto.d64`, SHA-256
  `298e9b5c440727fd2f107c5ae57fee22d9d6e5efa4d99ab7dad151df74af8831`.
- Original low PRG: `resource-extraction/side1-bootstrap/game-stage2.prg`, SHA-256
  `ef77bf0b4d14a34a310fe4654d23cf3ede58459b205cb9f8cbab2edb8c14a99f`.
- Original ending PRG: `resource-extraction/side2-all/resource-t17-s12.prg`, SHA-256
  `0654daea98459a8d7b580dc094004e26ae7251eb603e1de194ed6153f687f3ec`.
- VICE 3.10 `x64sc`, native `-ntsc`, true 1541 on drive 8. PAL `-pal` is the control.
  This is the standard 263-line / 65-cycle NTSC model. Early NTSC variants and
  physical NTSC machines are outside this evidence.
- Starts use actual BASIC `LOAD`/`RUN`, frontend Return, original intro fire and
  original title F1/F3/F5 through emulated keyboard/joystick input. These runs
  write no game RAM or CPU registers. All thirteen frontend flag bytes remain
  zero in the ordinary gameplay samples. Sources and private media remain exact.
- The all-level run enables only the original-derived trainer controller and
  uses actual F1 level skips, observing the original completion commit. It proves
  loading/transitions, not twelve natural boss victories.
- No outside crack code, patches, assets or NTSC implementation were used.

## Required correction: unreachable ending IRQ

All twelve level main/companion pairs load exactly and reach live gameplay on
NTSC. The original ending then loads exactly and enters `$73F9`, but never reaches
its text stage. The preserved failing qualification is
`ntsc-audit/ntsc-all-levels-01/qualification.json`.

Original ending setup at `$7B7D` loads `$1B` into raster low `$D012`. Setup at
`$7B82` loads `$9B` into `$D011`, setting raster-compare bit 8. The requested line
is therefore **283**, above standard NTSC's last line 262. IRQ `$7B93` never runs,
animation counter `$7C9A` remains zero, and the main program waits at
`$7AB8/$7ABB/$7ABD` for that counter to reach 16.

`ntsc-audit/ntsc-ending-candidate-01/proof.json` replays the retained native
level-12 keyboard snapshot. Its unmodified baseline executes another **648,791
buscycles** (more than 37 NTSC fields); the wait loop and zero animation counter
persist, with byte-identical whole RAM. This confirms the code-derived fault
without treating a host-time timeout as an emulated timing measurement.

The tested correction moves this animation IRQ to line 250 **on NTSC only**:

| PRG RAM address | Expected original byte | NTSC replacement | Meaning |
|---|---|---|---|
| `$7B7E` | `$1B` | `$FA` | Raster low immediate: 250 |
| `$7B83` | `$9B` | `$1B` | Clear raster-compare bit 8 |

Line 250 is already used by the original earlier ending phase at `$759A/$759F`
and by its original text phase at `$7E4C`. The candidate fixture changes exactly
these two RAM bytes at ending entry, after checking the loaded ending resource.
Native execution then enters original IRQ `$7B93` at raster 250, reaches animation
step 16, enters the original text scroller and visibly presents both
`THANKS TO YOUR BRAVE FIGHTING` and `THE END`. The actual capture is
`ntsc-audit/ntsc-ending-candidate-01/candidate-ending-visible.png`.

Integration must condition the change on machine standard and preserve PAL's
original 283 setup. The tested ending-local adapter implements that condition
without adding a state byte:

```python
from ntsc_ending import build_patches
recipe = build_patches(backend_symbols['ntscFlag'], original_ending_prg)
```

It replaces original entry `$73F9` bytes `78 A9 00` with `JSR $8407`, and places
a 19-byte helper in obsolete disk-restart code `$8407..$8419`. The helper performs
`SEI`, tests the existing Covert `ntscFlag`, makes the two raster changes only
when nonzero, then performs `LDA #0 / RTS`. The backend manifest currently locates
this flag at `$65EA`; the recipe takes its address from that manifest instead of
hard-coding it. Native PAL detection produces 0; native NTSC produces 6.

The final companion is the separately implemented post-fire `$83B2`
`LDA #3 / STA $05 / JMP $0917` return-to-menu patch. It restores Covert's NTSC
`fastLoadEor` value after the ending's original pointer use of zero page, then
reloads the menu. It makes the obsolete restart relocation at
`$83FB` unreachable, freeing its `$8407` source span. No direct original
`JSR/JMP $8407` exists. Do not install the adapter while retaining the old disk
restart path.

`tests/ntsc_ending_adapter.py` proves all 256 input status bytes, seven stack
boundaries, and zero/nonzero flag values: **5,376 cases**. A is zero, X/Y/SP are
unchanged; I/Z are set, N is clear and C/V/D are preserved. The one-time entry
cost is 23 PAL or 34 NTSC CPU cycles, versus four original cycles. No resident
state or resource growth is added.

`ntsc-audit/conditional-ending-native-01/proof.json` independently executes both
machine branches from retained native level-12 snapshots, reading the real
surviving backend flag. No machine flag, game state or CPU register is set by the
fixture. Only the documented ending code patches are installed in RAM. PAL
enters the original animation IRQ at line 283 with both original constants
unchanged; NTSC enters at line 250. Both present the original ending text.
Before continuing, both also restore the original entry register/status
semantics, with runtime RAM mutations restricted to the JSR return stack and,
on NTSC, the two immediate bytes.

The component fixtures above prove original animation/text continuation and
correct real flag selection, but do not exercise final fire. The subsequent
integrated v06 receipt, `analysis/native/v06-menu-view-ending-ntsc-device8-01/result.json`,
now passes the actual score-view/cancel/ending/fresh-fire menu-return sequence,
retained options and master-OFF untrained restart. Its source disk SHA-256 is
`6032f8aa3e85ef64d374baf609929e80d10bfd6faccde1e088e98031468d7ba8`.
This completes that bounded standard-NTSC menu/ending path; natural all-level
victories, physical hardware and PAL-equivalent real-time speed remain separate.
The earlier `*-01` component receipts retain their original v02 fixture scope.

## Measured startup, rendering and cadence

Each ordinary sample retains 121 stopped native observations at original IRQ
entry `$0F41`, giving 120 intervals. Timing uses snapshot `MAINCPU` v1.4 CLOCK64
through `benchmarks/timing.py`; it includes VIC DMA. The method was independently
calibrated against an exact 1,284-cycle native loop in
`benchmarks/timing-validation-02/proof.json`. Warp/host wall time is not used for
speed claims.

| Machine / title key | Original mode byte `$2EA3` | Median buscycles / IRQ interval | Range | Sample result |
|---|---|---|---|---|
| PAL / F1 | `$00` | 19,656 | 19,654–19,658 | One field per interval |
| NTSC / F1 | `$00` | 17,095 | 17,091–17,099 | One field per interval |
| NTSC / F3 | `$01` | 17,095 | 17,091–17,099 | One field per interval |
| NTSC / F5 | `$80` | 17,095 | 17,091–17,099 | One field per interval |

The small spread reflects instruction/IRQ-entry timing around the same raster
position. No interval approaches two fields. High core at game entry and the
first level pair before execution match the pinned expected bytes. The native
screenshots show coherent playfield, ship, status panel and enemies; they are
visual inspection evidence, not pixel-equivalence or dense-scene certification.

At all 121 equal-field F1 observations, PAL and NTSC match level index, scroll
pointer, fine-scroll byte, game phase, death flag, transition flag and lives.
Both advance the scroll pointer by 15 during the 120 measured intervals. No
equality claim is made for actor positions, RNG state or screenshot pixels.

Clock constants are verified from the locally retained primary VICE source,
`handoff/authoring/dependencies/vice-3.10.tar.gz`, member
`vice-3.10/src/c64/c64.h` lines 35–46. They yield:

| Standard | Buscycles / field | CPU buscycles / second | Fields / second |
|---|---|---|---|
| PAL | 312 × 63 = 19,656 | 985,248 | 50.124542 |
| NTSC | 263 × 65 = 17,095 | 1,022,730 | 59.826265 |

Thus the sampled equal-field scrolling runs **1.193552 times** as fast per
emulated second on NTSC. This is the retained original field-timing compatibility
behavior, separate from the corrected ending deadlock. No speculative game-speed
or music compensation has been added.

## Remaining NTSC qualification scope

The original scheduler installs `$0F41` at raster 217 (`$129E..$12AA`), invokes
original level music `$6800` through `$0FE4..$0FEA`, then schedules the next raster
IRQ at 66 (`$0FF2..$1001`). Gameplay work follows at `$1007` through `$40D8`, with
additional field-driven actor work reached through `$0DB8..$0DC0`. The original
code bytes are checked directly in `ntsc-audit/comparison.json`.

The raster-217-to-next-66 span is 10,143 PAL buscycles versus 7,280 NTSC buscycles.
These are scheduling boundaries, **not** a measured free-CPU budget or proof that
every path fits. The first-level samples found no overrun; dense object scenes,
all boss phases, death/turn swaps, pause and simultaneous player input still need
native timing observations at their actual worst cases.

This audit preserves the original update cadence for scrolling, actors, weapons,
collisions, animations, death/completion delays and music. SID tempo and
oscillator pitch need their own comparison: the audit identified music calls in
original code but did not record/analyze audio. Title and ending timing retain
their original field counters apart from the reachable IRQ correction.

There is no basis here for copying a later crack's NTSC patch or claiming that
the ending correction alone makes PAL and NTSC behavior equivalent.

## Reproduction

Run from `Crack_Katakis` with the configured local VICE 3.10 installation. Use
new output folders because the scripts intentionally refuse to overwrite evidence:

```powershell
python tools/audit_video_standards.py --machine pal --mode F1 --folder analysis/ntsc-audit/pal-f1-NEW
python tools/audit_video_standards.py --machine ntsc --mode F1 --folder analysis/ntsc-audit/ntsc-f1-NEW
python tools/audit_video_standards.py --machine ntsc --mode F3 --folder analysis/ntsc-audit/ntsc-f3-NEW
python tools/audit_video_standards.py --machine ntsc --mode F5 --folder analysis/ntsc-audit/ntsc-f5-NEW
python tools/audit_ntsc_progression.py --image build/frozen-v02/katakis-auto.d64 --folder analysis/ntsc-audit/ntsc-all-levels-NEW --ending-seconds 1
python tests/ntsc_ending_adapter.py
python tools/summarize_video_audit.py
```

The unpatched frozen v02 all-level run is expected to fail in the original ending
wait. `tools/audit_ntsc_ending.py` is the explicit two-byte candidate replay;
`tools/audit_native_ending_adapter.py` proves both branches of the conditional
adapter. Their retained receipts distinguish baseline zero writes from candidate
code writes. Each candidate replay has a fixed `*-01` output folder and refuses
to overwrite it; copy the script and change the output folder for a fresh run.
The summary command rebuilds the aggregate receipt from the named retained
`*-01` evidence, including that expected original failure and the successful
candidate fixture. VICE is a local authoring/test prerequisite, not a payload to
ship in the buddy ZIP.
