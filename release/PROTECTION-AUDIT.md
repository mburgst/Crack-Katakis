# Katakis original protection audit

Date: 2026-10-26. Scope: independent analysis of acquired ORIGINAL disk data and native captures. No external crack implementation was used. No game or disk patch has been applied by this audit.

## Evidence and confidence

| Finding | Evidence level |
| --- | --- |
| Track-36 physical sync timing check and successful return | Static original code plus an unpatched native PAL / true-1541 execution capture. |
| Destructive disk-failure path | Original C64 and uploaded drive instructions, including the installed 1541 ROM's write routine. An earlier failed disposable-image run changed the working image; the successful run did not. |
| C64 RAM wipe extent | Original instructions plus an isolated CPU fixture; no live disk access. |
| Engine opcode-integrity trap | Original extracted engine plus isolated CPU fixtures for ordinary and altered-opcode inputs. Native trap execution has not been tested. |
| First-level life-count guard | Original engine control flow plus isolated CPU fixtures. Its eventual full-game outcome has not been reproduced natively. |
| No further comparable direct guards found | A bounded byte-pattern scan of all 28 original custom streams. This is not complete reachable-code or packed-code coverage. |

Reproduce the derivation with `python analysis/protection/derive_protection.py` from this project. It reads retained originals/captures and writes only analysis output. `analysis/protection/derivation.json` binds the input hashes, CPU fixture results and all 28 scanned stream hashes. The matching original listings are beside it.

The central native evidence is `analysis/native/working-original-trace-01/trace.json`, with the snapshots immediately before `$A2C6` and at its return `$A2C9`. These snapshots have SHA-256:

- `$A2C6`: `1986ed722099cd029c78a3a6e459fbd817c59c480bf157241e0617e1a1ad9d9e`
- `$A2C9`: `a9ad8cb97b57e771ffb19914f19d1458b8040c330bdce766cbf26f7183fabb7b`

The successful native input is the diagnostic G64 generated without sync reduction, SHA-256 `078795dcad878d0ef56d6c5221b958d0306b593fdfd5cc97b654258be654bdab`. It is a conversion of the preserved raw source, not a replacement preservation master. The native trace reports that the source and disposable working image remained unchanged.

## Physical disk check

The relocated bootstrap executes `JSR $9270` at `$A2C6`. `$9270` calls `$92E3`; on failure it calls `$9333` for another measurement. If either returns carry clear, the wrapper returns through `$928B`. Two failures call `$92DE` and then the destructive C64 reset path.

`$92E3` selects byte `$38` (SEC) at `$93B3`. The upload code sends the original `$93B3-$94B2` program to drive RAM `$0400-$04FF` through M-W commands on device 8, command channel 15. The chunk header declares 34 bytes; the final upload terminates after the 256th source byte, so its final payload is shorter. Native drive RAM `$0400-$04FF` matches the selected source program exactly. `$9333` sends M-E `$0444`.

The uploaded drive routine performs jobs using the track parameter at drive `$08` and job byte `$01`:

1. Seek track 18 using job `$B0`.
2. Select track 36 and execute buffer 1 with job `$E0`.
3. Seek track 18 again.

With SEC selected, buffer-1 entry `$0400` branches to `$040E`. It finds the sync transitions through VIA port `$1C00` bit 7, then measures the interval while sync is asserted. The two acquisition loops have bounded wraparound exits. It writes the measurement's high and low counts to drive `$0600` and `$0601`, then returns to the disk-controller job loop through ROM `$F969`.

The C64 uses M-R to read those two bytes. Success requires:

- drive `$0600 == $01`;
- drive `$0601 >= $22` and `< $2D`.

The unpatched native success returned `$01,$23`. The original raw track-36 audit records one 1,027-bit sync run. This explains why preserving the long sync matters: ordinary logical D64 sectors do not encode this physical condition. The audit does not assign an unverified protection-brand name.

VIA bit meanings and active-low sync handling are corroborated by the reconstructed original [Commodore disk I/O definitions](https://github.com/mist64/dos1541/blob/bfaf45a/lcc.i_o.s) and [format timing source](https://github.com/mist64/dos1541/blob/bfaf45a/lcc.fmt1.s). Actual game conclusions above come from the acquired original instructions and native capture.

## Failure erases the disk and resets the C64

`$92DE` selects `$18` (CLC) at `$93B3`, reuploads the drive program and executes it. With that mode, drive entry `$0400` falls through to ROM `$FE0E`, which enables writing, drives `$55` data through `$1C01` and waits for the programmed byte intervals. ROM `$FE00` subsequently restores read mode. This identification was checked against installed ROM `dos1541-325302-01+901229-05.bin`.

The erase-mode controller begins with track 18, then visits 17 down to 1, wraps to 35, and visits 34 down to 19. Thus all 35 standard tracks are targeted; track 36 is not in that sequence. The host does not wait for the whole erase sequence before beginning its own reset path. Removing only a visible error message would leave destructive code reachable.

On the C64, `$927D-$9288` copies 128 bytes from `$928C` to `$0100` and jumps there. The relocated routine disables IRQs, sets DDR `$00=$2F`, selects all RAM with `$01=$34`, and overwrites `$0200-$FDFF` with zero using self-modifying store operands. It restores `$01=$37` and jumps through the reset vector at `$FFFC`.

The isolated execution proves 64,512 game-RAM bytes are written, using 97,719 instructions / 405,735 flat-CPU cycles before the indirect reset jump. Although an apparent `$FE00/$FF00` clear block exists at relocated `$0135`, the preceding complementary branches make it unreachable in this path; those last two pages are not written by this routine. Do not describe this as a literal wipe of all 64 KiB.

## Normal return effects

The successful native return at `$A2C9` has A=`$23`, X=`$11`, Y=`$FF`, SP=`$F1`, carry clear and IRQ-disable clear. The actual 6510 DDR and port remain `$2F/$36`, matching entry. RAM-bank shadow byte `$0001` changes in the dump; it is not the actual CPU port and must not be interpreted as a banking change.

Other observed RAM changes comprise KERNAL serial/jiffy state, stack bytes, source pointer `$AE/$AF=$94B3`, upload destination scratch `$92D4/$92D5=$05/$00`, and selected mode `$93B3=$38`. No success token was found that the next instruction explicitly tests: `$A2C9` directly calls the intro at `$C219`, which begins with SEI and reads the raster. Dependencies beyond that direct continuation still need native rebuild qualification.

Copies of the protection wrapper also remain at `$B752` and `$CC03` in the bootstrap snapshot. Their presence is not evidence of additional calls: relocation and retained source bytes can leave dormant copies. The intro explicitly clears the `$CC00` area. Do not patch arbitrary matching bytes or count them as separately executed protection checks without reachability evidence.

## Original engine anti-tamper trap

In `game-stage1.prg` (load `$6C00`), the following original block executes during initialisation:

```asm
6CB6  LDA $2BBE
6CB9  CMP #$A0
6CBB  BEQ $6CC6
6CBD  LDA $3396
6CC0  STA $4F54
6CC3  STA $3327
```

The ordinary instruction at `$2BBE` is `LDY #$03`, opcode `$A0`. Address `$3396` contains `$32`, the operand of `LDA $32` at `$3395`. When the tested opcode is altered, the trap therefore writes opcode `$32` into both `$4F54` (originally `JSR $5023`) and `$3327` (originally `CMP $CFF9`). `$32` is a JAM/KIL opcode on the 6510. This establishes a delayed instruction-integrity trap independently of third-party release claims.

Isolated fixtures prove the unmodified `$A0` input preserves `$20/$CD` at those targets, while an altered `$60` input writes `$32` to both. This fixture does not claim that a particular external trainer modifies `$2BBE`, nor that it has observed a native game freeze.

## First-level life-count guard

`game-stage2.prg` contains:

```asm
2897  LDA $0200
289A  BNE $28A6
289C  LDA $40D6
289F  CMP #$05
28A1  BCC $28A6
28A3  JMP $4F83
```

The original initialiser sets `$40D6` and `$2905` to 3. The death paths decrement `$40D6` at `$36AF/$3717` and `$2905` at `$36D7`, with separate alternating-player state. Under state `$0200==0`, a player-1 life counter of 5 or more diverts to `$4F83`, inside another routine that writes through `$65/$67`, instead of continuing the normal spawn/movement path at `$28A6`. This is a strong anti-cheat guard candidate and a concrete explanation to test for large-life-poke failures.

Isolated fixtures verify that state 0 with counters 3/4 continues at `$28A6`, state 0 with 5/99 diverts to `$4F83`, and state 1 with 99 continues normally. The eventual crash or visible damage has not been tested natively. Do not attribute every trainer-related timing failure to this guard.

The bounded scan found this sole direct life-counter/immediate-comparison pattern across all 28 streams. Its only other opcode-shaped candidate outside `$6CB6` reads VIC sprite coordinates and compares `$A0`, which is ordinary movement logic. A reset-vector byte pattern in a side-2 stream sits in apparent data and is not classified as executable protection.

## Proposed independent removal, not yet applied

| Location | Proposed change | Required follow-up |
| --- | --- | --- |
| Relocated disk-check entry `$9270` | Replace its first three bytes with `CLI / CLC / RTS` (`58 18 60`) for a bounded original-bootstrap experiment, or omit the entire obsolete bootstrap protection in the final extracted-source build. | Verify handoff, A/X/Y and scratch dependencies, device independence, intro and game entry. Do not assume this resident address is a direct disk-file offset. |
| Engine `$6CB6` | Replace `AD BE 2B` with `A9 A0 EA` (`LDA #$A0 / NOP`). | The ordinary load's four cycles become two plus two; compare/branch timing stays the same. Verify the original visible result and that changed trainer code no longer plants JAM opcodes. The original stage-1 PRG offset is `$00B8`, including its two-byte load header. |
| Engine `$28A3` | Redirect the existing `JMP $4F83` to the ordinary continuation `$28A6`, preserving its three-byte size and three cycles. | Reproduce the guard on a disposable native original first, confirm life/state semantics, then qualify large life counts and normal play. Ordinary below-threshold execution skips these bytes. |

These proposals remove the identified mechanisms without importing another release's patches. They are not a claim of a completed crack, bug-fixed game, safe high-score saver, PAL/NTSC support or full device compatibility. Retain the originals and qualify the eventual new loader and every transition independently.
