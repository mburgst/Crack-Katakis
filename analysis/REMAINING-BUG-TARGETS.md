# Remaining original-game bug targets and evidence limits

This report distinguishes reproduced defects from outside reports and remaining
test coverage. It uses original-derived code and this project's evidence;
outside crack implementation bytes are not inputs.

## Level-2 walkers

The outside report describes an **invincible-enemy** issue associated with
walker projectiles. A precise reproduction has not been supplied or obtained.
It must not silently become an "invisible bullet" diagnosis.

`LEVEL2-BULLETS.md` maps the actual original shooter $2736, ten projectile slots
$02E5-$02EE and updater $27BE. The ordinary $158F restart already clears these
active slots. The 144-case original probe varies shooter/player positions on an
empty-tile screen: every projectile deactivates and restores all 1,000 character
and colour cells within 300 updates. It does not reproduce the reported defect.
Consequently frozen v01 adds **no speculative walker patch**.

A useful next reproduction should record the precise level-2 position, number
of walkers, player shot/pod state and whether a death preceded it. Tests still
needed include real scenery contact, scrolling-buffer boundaries, overlapping
projectiles and weapons, multiple simultaneous shooters, restart and alternating
player contexts. Passing empty-screen cleanup is not proof those cases are safe.

## Alternating-player checkpoints after a completed level

An outside comment reports a checkpoint appearing to pass from player 1 to
player 2 when player 1 finishes without losing a ship. Original $2915 swaps
inventory and checkpoint records while $0200 is shared; $2B09/$2B0A are ship
appearance state, not independent level counters. The normal ready path later
reaches original level/checkpoint initialization, so skipping one apparent reset
is not a sufficient causal diagnosis.

Further original-only investigation confirmed a **stale previous-game
completion-flag defect**, repaired in frozen v02. Reachable game-over histories
leave $40D3/$40D4 set; neither original $2ADF nor title/startup clears them.
On the next game, stale flags can cause player 1's completion to skip player 2
and advance to the next level. The minimal new-game reset is described and
causally proved in `NEW-GAME-FLAGS.md`, including native original-versus-v02
routine fixtures.

That repair is not claimed as proof of literal checkpoint inheritance within a
fresh zero-flag game. All 216 tested fresh completion/checkpoint combinations
retain correct original per-player ownership. The remaining natural scenario is
two players with deliberately different checkpoints, natural player-1 completion,
then observation of player 2's actual load, ready state and first spawn. Trainer
level skip or boss defeat is useful routine evidence but does not replace that
ordinary completion scenario.

## Per-player gear and highscore coverage

The confirmed satellite-cache and incoming-speed fixes have original CPU-path
proofs; the P2 lives selector now also has a natural frozen-image handoff/HUD
capture (`NATIVE-MULTIPLAYER.md`). The highscore eligibility and mode dispatcher
have original CPU fixtures, including explicit P2 qualification.

These do not by themselves prove a complete natural two-player gameover,
separate name entries, persistence after reloading, or every collected-missile
transition. The original green-missile level/progress/control bytes
$221A/$221B/$221F are present in its paired save records. Their simple omission
from $2915 was not reproduced, so no guessed missile-state clear is added.

Keep Gear and Always Max Gear are optional trainers with separate CPU proofs.
They must not be presented as evidence of unchanged untrained inventory rules.
Keep preserves collected gear after death, while the active temporary shield
still ends; same-player level setup retains the original speed-2 reset.

## Level-4 repair scope

Unlike the targets above, the stale homing-chip defect has a causal original
reproduction and a minimal repair. `LEVEL4-FIX.md` documents the restart window
that originally cleared only two of fifteen active actor slots. Its original
and repaired native routine fixtures reproduce/clear the ghost over repeated
restart tails with exact return state and equal flat CPU cost.

That is a confirmed routine/state repair. It does not alone certify a full
ordinary level-4 death animation, redraw, container chain, boss and IRQ schedule.
The final native resource/loading matrix and real gameplay captures must retain
their own stated bounds.

## Release qualification still separate

PAL VICE observations do not certify NTSC raster behavior or physical C64,
SD2IEC firmware, real multi-drive wiring or cartridge hardware. Successful
backend/device tests, native game paths and injected state fixtures are separate
evidence types; none should be widened into "every configuration" certification.
