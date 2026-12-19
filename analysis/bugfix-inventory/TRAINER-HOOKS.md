# Independent original-code trainer entry mapping

This map uses the acquired original core and recovered level streams only.
It supplies entrypoints and state contracts, not a trainer implementation or
native qualification. No external crack code or trainer was read.

The original core file is `resource-extraction/side1-bootstrap/game-stage2.prg`,
SHA-256 `ef77bf0b4d14a34a310fe4654d23cf3ede58459b205cb9f8cbab2edb8c14a99f`.
The instruction addresses below are load addresses, not file offsets.

## Lives

Three decrement paths must be accounted for:

| Address | Original bytes | Role |
|---|---|---|
| $36AF | `CE D6 40` | Player-1 death in alternating mode |
| $36D7 | `CE 05 29` | Player-2 death in alternating mode |
| $3717 | `CE D6 40` | Single/team-mode player-1 death |

Player-1 lives live at $40D6; player-2 lives at $2905. Altering only one
decrement is incomplete. The downstream code checks zero to end a player or
the game, so unlimited-lives handling must retain a valid positive count and
still let the original death animation, player alternation, HUD and checkpoint
path run. Bypassing all death handling is a different feature, collision immunity.
The separate original life-count guard at $2897-$28A3 must also be handled by
the crack before raising life counts; see `../PROTECTION-AUDIT.md`.

## Collision immunity

All direct collision-death transfers found in the original core converge on
the common death commit at **$3499** (`A9 00`, `LDA #0`):

- Background tile probes at $2BC8, $2BD8 and $2BF0 jump to $348B. The tile's
  attribute comes from the level lookup at $8D87. $348B applies the original
  shield exception for tile codes $E6-$ED, then falls through to $3499 for death.
- Ordinary entity contact reaches $1C04. It handles pickup sprite IDs $6F,
  $70 and $71 first. Other contacts check shield-active $2D16 at $1C16, return
  if protected, or jump from $1C1C to $3499.
- Boss-body overlap tests in $5D94-$5E46 jump from $5E43 directly to $3499.

A conditional early return at $3499 is therefore the strongest shared hook
for full collision immunity within the mapped original paths. A background-only
hook at $348B does not cover entity or boss-body contact. Conversely, bypassing
only $1C1C misses scenery and boss bodies. The original paths enter through JMP
inside an existing subroutine context; the handler's final tail normally returns
through the original sound routine, so that stack context must be respected.

The commit path clears/changes weapon and HUD progress, clears pod presence,
changes the player's sprites, and starts the original explosion state at $3554
(`INC $0236`). An immunity hook should act before those mutations, not restore
life counters after the inventory has already been destroyed. It should not
block pickup dispatch at $1C04. This map does not prove there are no computed
or level-specific death transfers outside the direct cases searched.

## Real shield duration versus global immunity

The blue-ball pickup case at $1D98 manages shield level $2D0F, progress $2D15,
remaining duration $2D13, active flag $2D16, and animation index $2D0E.
The update at $2CCF decrements the divider $2D14; $2CD9 decrements duration
$2D13; expiry at $2CDE clears $2D16/$2D0E, restores the normal player sprite
pointers from $2D0C/$2D0D, restores immediate byte $2CBD=$11 and returns to
normal ship animation at $2C08.

An unlimited-shield feature must retain that animation and ownership behavior,
and must not blindly leave the outgoing player's active shield on the incoming
player. A full collision-immunity hook is not the same feature. The green-ball
missile fields are instead $221A/$221B/$221F.

## Defeat the current boss

The normal common boss dispatcher at **$5BCD** checks $0249: zero means live
boss processing; nonzero jumps to $5E47. Natural weapon damage sets this byte
by `INC $0249` at $5CC3, $5D28 or $5D4B after the two-byte HP value
$5B98/$5B99 underflows. These paths include weak-point/weapon tests.

A trainer request can be consumed in the valid live-boss context by changing
$0249 from 0 to 1 and letting the original dispatcher run. Boss-active $024C
must already be set and the boss tables must be initialized; setting this byte
during ordinary scrolling is not a valid boss context. Do not overwrite $0249
once the original defeat animation is already active.

At $5E47 the original first-entry path changes $0249 to $80, initializes the
$C8 countdown at $024D, clears the animation counter $0240, prepares sound state,
and calls the level music/effect entry $6809 with A=3. It then runs the original
multi-stage explosion and visual cleanup. The isolated fixture verifies those
initial state changes without executing the music call.

Using that natural flag path is preferable to erasing boss sprites, zeroing HP
without dispatch, or jumping straight to the next level. Per-level extra score
and scripted effects still require native checks across all twelve levels.

## Common completion and level skip

The common boss-completion commit at **$5F0B-$5F51** performs material cleanup:

- Clears $0249, $0242, $024C and $0220.
- Clears the 32 bytes at $C770-$C78F.
- Sets $0234=$41 and $0233=0, increments transition latch $0232 and the
  level-change preservation flag $0310.
- Advances zero-based level $0200. After level 12 it chooses the ending marker
  $D3, except that alternating mode can retain transient $0C while the other
  player still has to finish the last level.

The fixture validates this original commit over 144 combinations of level,
single/alternating/team mode and both per-player completion flags. It does not
prove a universally callable level-skip routine.

**$5F0B is not an ordinary stand-alone subroutine.** Its tail at $5F54 jumps
back to the boss animation loop $5E85 and ultimately into the original IRQ
context. Calling it with an arbitrary JSR from a hotkey handler can corrupt
the stack or access uninitialized boss tables. Likewise, merely incrementing
$0200 skips the cleanup, alternating-player sequencing and ending logic.
For a general scrolling-phase level skip, the integration must reuse the
commit through a controlled trampoline/return contract or reproduce the
verified state commit at a qualified engine boundary, then allow the original
transition scheduler to complete. This map does not certify that integration.

## Clear current on-screen enemies

The original screen-clear pickup is dispatched by colour/type 7 at $1CDF.
The relevant state loop is **$1CE8-$1CF2**, with live-target mutation at $1D06:

```asm
LDX #$0E
loop: LDA $056E,X
BEQ next
BPL mark_for_explosion
next: DEX
BPL loop
```

For each positive active slot it writes:

```asm
LDA #$80 : STA $056E,X
LDA #$07 : STA $BE,X
LDA #$5E : STA $AF,X
LDA #$02 : STA $066D,X
```

This asks the existing entity update to run its normal explosion/removal
process. It preserves inactive slots and already-negative explosion states.
The original loop does not erase the independent boss state $024C/$0249.
The fixture validates all fifteen slots and proves the boss flags remain intact.

The original item also clears other positive pickup slots, because it does
not filter their sprite IDs. A trainer action advertised as enemy-only should
explicitly preserve pickup sprite IDs $6F/$70/$71 or use a better qualified
entity-type predicate; this needs tests against all level companions.

The surrounding original code awards a pickup score, flashes $0220 bit 0,
plays effect $0E and manipulates the original call stack (`PLA / PLA`, then
`JMP $10B6`). **Do not JSR the whole $1CDF routine from a hotkey handler.** Reuse
the state-loop semantics and return through the trainer's own valid context.
Define score and pickup policy explicitly. Erasing $056E alone would skip the
original death-animation state and associated cleanup.

## Evidence and limits

`verify_trainer_path_primitives.py` reads only the original core and emits
`trainer-path-primitives-proof.json`: fifteen-slot screen-clear, boss defeat
initialization, and 144 common-completion cases. The original source is hashed
before/after and remains unchanged. These are CPU fixtures with bounded entry
and exit points; they are not native all-level trainer, input or cadence tests.
