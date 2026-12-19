# Keep Gear and Always Max Gear

Both frontend options are derived from the acquired original low core. They
require **zero additional resident bytes**. `src/trainers/gear_options.py`
validates original expected bytes and emits `gear-options.json` with the two
ordered patch sets. The disposable frontend owns the flag checks and writes.

Use `select_options(master, keep, maximum)` for a selected configuration. A
false master returns no patches or state writes even if either option flag is
nonzero. Apply Keep first and Max second. The frontend runs this phase after
the ordinary gameplay fixes and loader/streaming code have been installed.

## Keep gear after death

Three existing-code edits retain collected main-weapon state, partial upgrade
progress, missile level/progress, pod and speed through death while retaining
the original death animation, life decrement, player turn and transition state.

| Address | Expected current bytes | Replacement |
|---|---|---|
| $34A3 | `AD7742` | `4C0235` |
| $1524 | `A532F03EADD540D005AD1003F034` | `ADD5400D1003F03AA533F036EAEA` |
| $64B9 | Qualified helper `2CD5403004A902852460` | `ADD540D004A902852460` |

The first jump bypasses only the original weapon/progress penalties at
$34A3-$3501. Original $3499 still clears the active timed shield; $34A0 stores
death state 3; $3502 onward installs the original death handler and explosion.
Pod presence at $32 is still cleared during death, avoiding a live satellite
during the explosion.

The new respawn gate checks the original death/swap or level-preservation flags
`$40D5 | $0310`, then requires a nonzero collected pod type at $33. It rebuilds
the retained pod through the existing qualified cache fix. An initial new game
with both flags zero still clears stale pod state from the previous game.
Original type-3 orientation normalization to type 2 remains intact.

The existing qualified speed helper at $64B9 uses `LDA $40D5 / BNE`, retaining
speed on ordinary deaths as well as player swaps. Initial setup with flag zero
still selects speed 2. A same-player level setup with zero $40D5 retains the
original speed-2 reset; this option's speed guarantee is specifically **after
death**. It does not freeze slowdown pickups or activate a shield automatically.

`python tests/trainer_keep_gear.py` passes **675 cases**:

- 570 own-death cases cover main levels 0-18, speed 2-4, all pod types and
  single/team mode. The entire death-commit memory and CPU registers match an
  original retained-gear oracle; the oracle follows the original capped-gear
  branches with its three test cap inputs restored afterward.
- 15 new-game cases clear stale pod types and restore speed 2.
- 15 same-player level cases preserve the pod while retaining original speed
  setup behavior.
- 75 actual alternating-player two-death roundtrips restore each player's
  separate collected inventory and consume one life from each player.

The trainer-off qualified original loses some collected state in 566 of the
570 own-death comparisons. Both input resources and source hashes stay intact.

## Always maximum gear

`MAX-GEAR.md` supplies the original instruction evidence, full expected-byte
table and independent fixtures. The frontend writes missile level 2 at $221A
and shield upgrade 3 at $2D0F before new-game startup, then patches the startup
stores to preserve those values while clearing both progress counters.
With the parent's retained LowCore, those capped values survive later game
starts. The combined fixture runs 18 new-game/death cycles after just one
frontend state-write application. Reapply the two writes if original LowCore
data is loaded again.

Maximum defaults grant main level 18 with original damage 40, pod 4, speed 4,
missile level 2/control 1 and shield upgrade level 3. The original paired-player
default table is patched too. Every respawn explicitly recreates pod 4 through
the original graphics cache builder and selects speed 4. The original slowdown
pickup is suppressed. Shield activation and its duration remain original
pickup effects, so maximum upgrade level does not grant timed immunity.

Max replaces the complete four-byte speed site at $1507, including an installed
qualified JSR, and the first ten bytes of Keep's pod gate. Its jump to $153D
skips the remaining four Keep bytes. Keep's death-policy jump can coexist.
The $08DB compact-cache seed and resident controller remain unchanged.

The independent Max proof passes **133 cases**: 9 gates, 88 spawn/death/swap
setups and 36 original pickup paths. Original caps do not overflow. The current
byte variants in the manifest accept both qualified speed and Keep composition.

## Combined gates and limits

`python tests/trainer_gear_gates.py` checks all 27 combinations of master/Keep/
Max values 0, 1 and $80. It validates the expected current bytes at every write,
including both options together. In all 11 master-off or all-options-off cases,
the **entire qualified RAM image remains byte-for-byte unchanged**.
It additionally passes 18 repeated new-game/death cycles in all modes, with
Keep enabled/disabled, after only one initial frontend state-write application.

These are stopped CPU fixtures. Native death animation, repeated new games,
both-player HUD, level transitions and raster timing still need integrated
qualification. No external crack or trainer code was read or reused.
