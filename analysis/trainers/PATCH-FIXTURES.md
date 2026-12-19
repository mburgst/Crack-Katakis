# Original trainer patch fixtures

`python tests/trainer_original_patches.py` validates private stopped py65 memory
loaded from the original low core. No game resource or production runtime source
is changed. The source is
`analysis/resource-extraction/side1-bootstrap/game-stage2.prg`, SHA-256
`ef77bf0b4d14a34a310fe4654d23cf3ede58459b205cb9f8cbab2edb8c14a99f`.
Machine-readable results are in `trainer-original-patches-proof.json`.

| Option | Address | Expected original | Replacement | Result |
| --- | --- | --- | --- | --- |
| Infinite lives, alternating P1 | $36AF | `CE D6 40` | `AD D6 40` | Retain $40D6 |
| Infinite lives, alternating P2 | $36D7 | `CE 05 29` | `AD 05 29` | Retain $2905 |
| Infinite lives, single/team | $3717 | `CE D6 40` | `AD D6 40` | Retain $40D6 |
| Collision immunity | $3499 | `A9` | `60` | Return before common death commitment |
| Unlimited active shield | $2CD9 | `CE 13 2D` | `AD 13 2D` | Retain positive shield duration |

## Infinite lives

Replacing `DEC abs` with `LDA abs` gives the following original `BNE` the retained
life count. It deliberately changes A; the original continuation consumes N/Z
and then overwrites A before any other observable use. This is not an A-preserving
instruction substitution, but the complete original continuations are equivalent
to an original-code oracle whose `DEC` produces the retained count.

The fixture executes original $3697 through the mode/player dispatch, HUD update
and any player swap, stopping at common respawn tail $373B or game-over entry
$63F8. All 256 life-byte values, both alternating players, single/team modes,
other-player lives 0/3 and C/V status seeds give **4,096 passing path cases**.
Final A/X/Y/P/SP, branch target and memory match the retained-count oracle exactly.
Another **768 instruction cases** verify the intentional A result, N/Z and retained
C/V/I/D status at each patch site. A zero life count is not resurrected. Every
positive life count reaches respawn rather than game over.

The trainer retains original player alternation and death penalties. It does not
provide collision immunity or preserve upgrades by itself.

## Collision immunity

Original $3499 starts `LDA #0 / STA $2D16`, then commits the death animation and
upgrade loss. Replacing only its first opcode with `RTS` bypasses that commitment
and preserves entry A/X/Y/P. The following original byte `$00` is unreachable
through this entry. The original mapped incoming paths all tail-jump here and
have a valid caller return frame.

The fixture exercises direct entry, scenery detection from $2BB9, an ordinary
enemy/projectile collision dispatch from $1C05, and overlapping boss-body geometry
from $5D94. Three entry status seeds produce **12 passing cases**. Each patched
path returns with a balanced stack and unchanged death/upgrade state. Each
unpatched positive control enters $3499 and reaches $355C with $0239=3,
$0236=1, pod presence $32=0 and death counter $38AA=$0C. The fixture stops before
the external sound-code tail; it does not replace sound code with a stub.

Scratch geometry state written before the common entry still changes as in the
original. This option does not freeze unrelated timers or grant a shield.

## Unlimited active shield

Original $2CCF decrements a two-tick divider. On expiry, $2CD9 decrements the shield
duration and $2CDC branches to its display/warning logic while duration is nonzero.
`LDA $2D13` keeps that duration and supplies the existing branch with its value.
The following $2CFB reloads duration before `CMP #$1A`, so the temporary A change
does not leak. Existing animation and threshold behavior remains intact.

All positive duration values 1..255, four animation positions and two C/V status
seeds yield **2,040 passing ticking cases**, with exact final registers and memory
against the original retained-timer oracle. **15 non-tick cases** match completely
unchanged original execution. A positive control confirms original duration 1
expires, while the patch retains it. Duration 0 still clears the active shield.

This patch requires an already active shield with positive duration. It does not
grant one before pickup and does not prevent the original death path clearing
$2D16. Enabling it while duration equals $1A preserves the original warning phase.

## Starting level: original state and safe frontend hook

The original shared level index is **$0200**, range 0..11. Original $08E5
`STX $0200` initializes it to zero after the title has returned. $08E8 must still
store X=0 to $0310; $08E3 also stores X=0 to $9D. Changing X globally would disturb
those initializers.

A safe frontend insertion is to replace exactly `$08E5: 8E 00 02` with a
three-byte `JSR` to an allocated six-byte helper:

```asm
    lda #selected_level   ; 0..11
    sta $0200
    rts
```

It preserves X=0. The next original `LDA #$32` at $08EB overwrites helper A/N/Z
before they are used. C/V are unaffected. The fixture uses $0700 only as private
temporary memory; it is **not** a production residency suggestion. The parent
must allocate the real helper and patch its JSR operand.

All twelve levels in single, alternating and team modes give **36 passing setup
cases**. The original $1677 then selects matching level tables $13EE/$13FA/$1406.
Alternating-mode fixtures perform both original $2915 swap directions and confirm
that $0200 stays at the selected level.

The production compact-cache layout additionally offers the allocated $0819
seed helper described in `RUNTIME.md`: it returns selected level in Y and X=0.
For that layout the parent uses `STY $0200` at $08E5 instead of the separate
six-byte helper above. `tests/trainer_runtime.py` validates all twelve levels
through the actual eight-byte seed call at $08DB and the $08E5 STY patch,
including preserving zero initialization of $9D and $0310.

**$2B09/$2B0A are not saved level bytes.** They save $4274, ship/weapon appearance
state, in the two alternating-player banks. Original $2969/$2A45 read $4274;
$2972/$2A4E restore it. Original $2ADF copies the 34-byte default table
$4059..$407A into $2AFD..$2B1E. Source $4065/$4066 therefore initializes this pair
to `$C4/$C4`. It also initializes other inventory and checkpoints, and sets
current player $40D2=0. Title mode selection calls it at $6D37 and $6F57 for
alternating/team modes. Keep these appearance bytes and initializer intact.

Original alternation uses the shared level and completion flags $40D3/$40D4;
$2915 swaps inventory and checkpoint state, not $0200. A separate later extension
for independent saved levels would require its own allocation and qualification.

## IRQ trampoline input proof

`python analysis/trainers/verify_irq_input_liveness.py` traces the original IRQ
from $0F41, $0F5F and $0F61 to $10B6, then executes its original KERNAL-frame restore at
$10B7..$10BC. Results are in `irq-input-liveness-proof.json`.

The KERNAL $FF48 entry has already pushed interrupted A/X/Y after the hardware
PC/P frame. With initial SP=$FF this gives SP=$F9 and stack $01FA..$01FF:
`Y X A P PClo PChi`. Original `PLA/TAY, PLA/TAX, PLA/RTI` restores that frame.
An additional trampoline copy of interrupted A/X/Y/P is unnecessary if its
temporary changes are dead on entry to the original handler.

- At the shared $0F61 call site, incoming A is 0 from original $0F5F. The
  controller performs displaced `STA $D021`, then A is redefined at $0F64.
- X is first defined at $0F5A for scrolling, or $0FDC (`TSX`) after the boss
  and shared entry, before use. The controller RTS restores original stack
  depth before that TSX.
- C is first overwritten unconditionally at $0FDD (`CPX #$C0`), before the first
  C read at $0FDF (`BCS`).
- Observed first Y definitions are $6ED2 (`LDY $68AC,X`), $6A3D (`LDY #0`),
  $6C58 (`TAY`) or $38B8 (`LDY #5`), each before its path's first Y read.
- V has no reads on the tested paths. Arithmetic overwrites it where needed;
  observed first definitions are $6A9A, $6DA7 or $38F6. Hardware P is restored
  from the unchanged original stack frame at `RTI`.

Five original native gameplay RAM captures, music enabled/disabled, pause 0/1,
two music phases, four C/V input combinations, three incoming X/Y values and
three entry addresses give **4,320 passing traces**. All entry-X/Y/C/V changes
produce identical memory outside
dead temporary stack bytes. Every trace leaves the KERNAL frame intact, reaches
the original IRQ exit, and restores interrupted A/X/Y/P/PC and SP. py65's virtual
B status bit is ignored when checking the restored P; all hardware status bits
are compared.

These fixtures do not simulate VIC/CIA timing, nested hardware IRQs or native
frontend controls. Integrated native gameplay and raster qualification remain
required; no physical-hardware claim follows from these CPU fixtures.
