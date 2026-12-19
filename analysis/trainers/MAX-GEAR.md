# Maximum gear option, derived from the original

The disposable frontend can implement maximum upgrade levels without adding a
resident helper or taking another RAM region. Apply the following only when both
master `$65F2` and option `$65F8` are nonzero. With either flag zero, no code,
default data or game state is changed by this option.

The effect is maximum main weapon, pod, missiles, shield upgrade level and speed
at new game and every spawn. Slowdown pickups keep speed at 4. Blue-shield
activation and its timer retain original pickup behavior; this option grants no
automatic timed shield and does not freeze its duration.

## Original state and caps

| State | Maximum | Original evidence |
| --- | --- | --- |
| Main weapon level `$4277` | `$12` (18) | Pickup cap `$1D26`; death exemption `$34A6/$34A8` |
| Main sprite `$4273`, previous sprite `$4274` | `$D3/$D3` | Original `$4279,Y` table at level 18 |
| Main colour `$4275` | 1 | Original `$428C,Y` table at level 18 |
| Main damage `$4276` | `$28` (40) | Original `$429F,Y` table; subtracted from enemy HP at `$1AEA`, boss HP at `$5CB6` |
| Pod type `$33` | 4 | Pickup cap `$1C56`; cache routine `$3561` |
| Speed `$24` | 4 | Speed-up cap `$1C37`; normal respawn reset `$1507` |
| Shield upgrade `$2D0F` | 3 | Pickup cap `$1DA4`; death exemption `$34DA/$34DC` |
| Missile level `$221A` | 2 | Pickup cap `$1E0E`; death exemption `$34EE/$34F0` |
| Missile control `$221F` | 1 | Original `$221C,Y` at missile level 2 |

The original death routine already preserves capped main weapons, missiles and
shield upgrade levels. The maximum pod needs recreation because original death
clears its presence and ordinary respawn then discards it. Speed needs an explicit
maximum respawn default and suppression of the original slowdown pickup.

## Frontend state writes and startup patches

Before the original low-core new-game startup, the frontend must write:

```text
$221A = $02
$2D0F = $03
```

Perform these writes before the first startup after loading original LowCore
data. Reapply them if that data is reloaded. With the parent's retained LowCore,
the caps survive later game starts: `trainer_gear_gates.py` verifies 18 repeated
new-game/death cycles after only one frontend state-write application. The
following startup substitutions retain those values while keeping both original
progress-counter clears. Original X is zero when these instructions run.

| Address | Original/current expected | Replacement |
| --- | --- | --- |
| `$08CD` | `8D 1A 22` (`STA $221A`) | `AD 1A 22` (`LDA $221A`) |
| `$08D0` | `8D 15 2D` (`STA $2D15`) | `8E 15 2D` (`STX $2D15`) |
| `$08D3` | `8D 0F 2D` (`STA $2D0F`) | `AD 0F 2D` (`LDA $2D0F`) |
| `$08D7` | `D3` | `01` (operand of `LDA #...`, then original `STA $221F`) |

Original `$08CA STA $221B` still writes A=0, clearing missile progress. Shield
progress is cleared by X=0, independently of A now loaded from `$221A`. The old
backup area `$08DB..$08E2` is untouched; the modern compact-cache seed can remain
there. No new helper call or residency is needed.

## Maximum spawn and pickup patches

| Address | Original expected | Accepted current variant | Replacement |
| --- | --- | --- | --- |
| `$1507` | `A9 02 85 24` | Also qualified speed/Keep `20 B9 64 EA` | `A9 04 85 24` |
| `$1524` | `A5 32 F0 3E AD D5 40 D0 05 AD` | Also Keep prefix `AD D5 40 0D 10 03 F0 3A A5 33` | `A9 04 85 33 20 61 35 4C 3D 15` |
| `$1C30` | `C6 24` | Same | `A5 24` |

The pod replacement executes `LDA #4 / STA $33 / JSR $3561 / JMP $153D`.
The original cache builder populates all six graphics/geometry values at
`$361E..$3623`. Original `$153D` then sets `$022A=1`, pod presence `$32=1` and
the original attachment offsets. The following original common tail clears
`$0310/$40D5` as before.

Maximum gear must be composed **after Keep Gear**. Replace the whole four-byte
speed site; changing only the original immediate at `$1508` would corrupt an
already installed JSR operand. The ten-byte maximum-pod replacement supersedes
the first ten bytes of Keep's 14-byte gate, and its JMP skips the remaining four.
Keep's death-policy patch at `$34A3` can coexist unchanged.

The independently qualified pod-cache branch fix at `$1536` is untouched. With
maximum gear enabled it is bypassed by the explicit `$3561` call. It remains
available for ordinary behavior when maximum gear is disabled.

## Original default tables

Patch the six-byte main-weapon initializer `$42B2..$42B7`:

```text
Original: C4 C4 07 01 00 00
Maximum:  D3 D3 01 28 12 00
```

Original `$08A1..$08B3` copies this table to `$4273..$4278`.

Patch the 34-byte two-player default table `$4059..$407A`, which original `$2ADF`
copies to `$2AFD..$2B1E`:

```text
Original:
00000000020200000000c4c4c4c4070701010000000000000000d3d39a9a4c4c3a3a
Maximum:
01010404040412120000d3d3d3d301012828030300000202000001019a9a4c4c3a3a
```

The paired fields, in order, are pod presence, pod type, speed, main level,
main progress, main sprite, previous sprite, main colour, main damage,
shield level, shield progress, missile level, missile progress, missile control,
checkpoint and the two-byte original pod callback. The last six bytes are
unchanged. In particular `$2B09/$2B0A` remain appearance bytes; no level index is
written there.

## Verification

Run `python tests/trainer_max_gear.py`. The expected-byte manifest, phase/current
variants, direct state writes and case results are saved in `max-gear-proof.json`.

- **9 gate cases:** master/option 0, 1 and `$80`; either flag off changes nothing.
- **88 spawn/death/swap cases:** single, alternating and team modes; C/V input
  seeds; qualified cache fix on/off; Keep Gear on/off; initial entry, own death,
  same-player level change and both alternating transition types. All maximum
  levels, pod cache and ordinary death/level flags are correct.
- **36 pickup cases:** speed-up, slowdown, pod, main weapon, shield and missile.
  Original caps do not overflow. Final A/X/Y/P/SP and every other memory byte
  match original pickup execution; the sole intended difference is retained
  speed 4 after slowdown. Pod colour selection and blue-shield activation still
  execute normally.

Source is the original `game-stage2.prg`, SHA-256
`ef77bf0b4d14a34a310fe4654d23cf3ede58459b205cb9f8cbab2edb8c14a99f`.
Only stopped fixture memory changes. Original captures, extracted resources and
production runtime sources remain unchanged. Native integrated frontend,
gameplay and raster qualification is still required.
