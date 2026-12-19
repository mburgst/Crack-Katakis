# Original-derived trainer runtime

`src/trainers/runtime.s` assembles with the pinned DASM through
`python tools/build_trainers.py`. The two output PRGs and exact hashes are in
`build/trainers/manifest.json`. Original source resources are never modified
by this builder or its tests. No external crack code was used.

## Allocation and integration contract

| Component | Start | End inclusive | Bytes |
|---|---|---|---|
| Compact ZP-cache seed | $0819 | $0826 | 14 |
| Once-per-field IRQ controller | $0827 | $0898 | 114 |
| Controlled original level-completion call | $0BFD | $0C0D | 17 |

The parent build owns allocation and installs both PRG payloads. It replaces
the eight original bytes at $08DB with `JSR $0819 / NOP*5`, then changes
$08E5 from `8E 00 02` (`STX $0200`) to `8C 00 02` (`STY $0200`). The seed
returns X=0 and Y=GameStartLevel; original $08E3/$08E8 retain their zero X.
The seed reads zero-page $90-$FF then $00-$0F, using wrapped `$10,X` with
X=$80..$FF, and writes $0799-$0818. It leaves $10-$8F unchanged.

The enabled frontend changes only **$0F61-$0F63** from `8D 21 D0`
(`STA $D021`) to `20 27 08` (`JSR $0827`). Scrolling enters the original IRQ at
$0F41; bosses enter it at $0F5F. Both reach this shared instruction. The original
scrolling/boss vector fields $12A4/$12A9/$5A89/$5A8E stay unchanged. Master-off
builds retain the original STA. The compact runtime relies on that build
decision rather than checking the master byte again every field.

The original KERNAL IRQ entry has already stacked interrupted A/X/Y plus the
hardware P/PC frame. The controller leaves that frame and stack depth intact,
then returns to original $0F64. Its first instruction performs the displaced
`STA $D021` with the incoming A=0. It can use working A/X/Y/P because the original
continuation defines those live inputs before consuming them on the qualified
paths. `irq-input-liveness-proof.json` contains **4,320 original native-RAM
traces**, varying scrolling/boss/shared entry, music, pause, phase, C/V, X and Y.
No incoming X/Y/C/V value was
consumed; all traces reached the original $10B6 epilogue and restored the saved
frame exactly. After the call site, first A/X definitions are $0F64/$0FDC;
first C definition is $0FDD, before the $0FDF carry branch. Music paths define
Y before using it. The controller's RTS restores original stack depth before
the original $0FDC TSX.
This bounded CPU proof does not simulate nested IRQ or VIC/CIA timing.

## Keyboard and actions

The controller saves CIA port A, reads PB with PA=$FF, reads PB with PA=$FE,
XORs those readings, masks $70, and restores port A. It updates LastKey at
$65F9 on every field and handles only newly pressed bits. Joystick-1 fire
pulls PB4 low in both reads and does not create a false F1 press. F1 itself
cannot be distinguished while that line is already grounded by joystick fire.
F7 is outside the mask and remains with the original pause handler.

Fresh keys use priority F5, F3, F1 when several arrive in the same field:

- F1 runs original $5F0B cleanup and level advancement. The 17-byte adapter
  saves P, disables IRQs, temporarily changes the $5F54 JMP opcode to RTS,
  calls the original commit, restores JMP, and restores P. Both original
  operand bytes remain unchanged. It retains alternating-player ending logic.
- F3 sets boss defeat request $0249=1 only while boss-active $024C is nonzero
  and $0249 is still zero. The original boss dispatcher performs the defeat.
- F5 checks all fifteen entity slots. Positive active enemies become the
  original explosion state: kind $80, colour 7, sprite $5E, timer 2. Inactive
  and already-exploding slots, pickups $6F/$70/$71, and boss flags remain intact.

Each fresh masked key stores a nonzero value in SessionCheated at $65FA.
This includes a boss request made outside an active boss context. The runtime
does not invoke the original pickup dispatch's stack pops or IRQ tail.

## Verification

`python tests/trainer_runtime.py` passes **1,148 cases**: all key-edge masks,
several original PA values, all joystick-1 PB combinations, F7, boss contexts,
pickup-safe entity mutations, 144 completion combinations and all twelve
cache-seed level values, plus the actual seed-call/STY startup integration.
Every IRQ case restores PA and the saved IRQ frame;
the original $5F54 JMP is restored after level skip.

| CPU path | Cycles added versus original $0F61 STA |
|---|---:|
| No fresh key | 65 |
| Level skip | 510 |
| Boss request | 100 |
| Fifteen-enemy clear | 841 |

These are py65 instruction-cycle measurements without VIC badline/sprite DMA
or external interrupts. Native integrated raster and input qualification is
still required. `runtime-cpu-proof.json` records exact counts and source hash.

Static lives, immunity and shield options remain parent-build patches;
`PATCH-FIXTURES.md` and `tests/trainer_original_patches.py` verify their effects.
Starting level uses shared original $0200. $2B09/$2B0A hold ship-appearance
cache $4274, so those saved values retain their original $C4/$C4 defaults.
