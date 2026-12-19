# Original level-2 walker projectile investigation

The reported defect is not yet reproduced. No level-2 patch is proposed.
The limited original-code probe below passes; it does not establish that the
original is free of the reported bug.

The [2017 contemporary release report](https://www.vintageisthenewold.com/hokuto-force-releases-katakis-6dhfi-for-the-commodore-64)
attributes an invincible-enemy problem to the walkers' bullets. It gives no
specific state, location, timing or reproduction sequence. “Invincible” should
not silently be changed into “invisible” when interpreting this claim. No
external crack implementation or patch bytes were inspected.

## Original paths mapped

Only the catalogued original low core and level-2 main/companion were used.

- Level-2 enemy types `$06/$07` use X-script `$8066`. Its `$06B8` field becomes
  2, causing the entity collision loop at `$18E6-$18EF` to call shooter `$2736`.
- `$2736` uses the original global firing divider `$024A`, finds a free one of
  ten character-projectile slots `$02E5-$02EE`, aims toward the player and
  initializes directions at `$0334/$033E`, positions at `$0348/$0352`, and the
  old-tile sentinel `$D3` at `$0366`. It activates the slot at `$27BA`.
- `$27BE` restores the previous character/color, determines the new tile,
  draws the projectile, moves it and removes it on collision or departure.
  Relevant removal paths are `$27EE`, `$2836` and `$28F0`.
- The ordinary restart clear at `$158F` already includes all ten projectile
  active slots because it clears `$02A8-$02FF`. This differs from the confirmed
  homing-chip entity-active omission at `$0570-$057C`.

The level-specific function `$9656`, reached through `$3A4D`, operates on
character-graphic masks and does not itself create these walker projectiles.
It should not be labelled a bullet routine from its level-specific address
alone.

## Bounded probe

`tests/level2/probe_bullets.py` reads and checks the three original resource
hashes directly from the extraction catalog. It calls the original shooter
and updater with a valid slot-4 high-X mask, real source tables, ordinary
single-player mode and an empty-tile screen. It varies four walker X values,
four walker Y values, three player X values and three player Y values:
144 combinations.

Every case creates a projectile. Within 300 ordinary updater calls every
projectile is inactive again and the entire 1,000-byte character and color
screen is restored exactly. The original files remain byte-identical.
Results: `tests/level2/projectile-cleanup-proof.json`.

This excludes neither collisions with real scenery, projectile/weapon overlap,
scroll-buffer transitions, multiple walkers, retained state after deaths nor
boss or alternating-player paths. It executes no native gameplay or raster
schedule. Those contexts require a specific reproduction before changing the
original game. The available report does not support a speculative global
projectile clear or a change to bullet shootability.

Reproduce from `Crack_Katakis`:

```powershell
python tests/level2/probe_bullets.py
```
