# Original-derived satellite start and one-hit boss options

The implementations in `src/trainers/missing_options.py` use only the accepted
original low core (`ef77bf0b4d14a34a310fe4654d23cf3ede58459b205cb9f8cbab2edb8c14a99f`)
and original level resources. Outside releases supplied menu labels only. No
outside trainer instruction, game asset or fix implementation was inspected or
reused.

Both options are static patches applied by the disposable frontend. The caller
must check trainer master plus the corresponding option bit. Suggested allocation
is bit 0 of `$65FB` for satellite start and bit 1 for one-hit bosses. No extra
resident instruction or state byte is required after applying them. Master off
returns an empty patch set and changes no RAM byte in the gate fixture.

## Independent base satellite at spawn

Original pickup code `$1C40` increments an absent satellite's type `$33` from 0
to **1**, sets its presence `$32=$80`, and calls the original cache builder
`$3561`. This is the base original satellite; Maximum Gear's type 4 is a different
choice. The new option does not change any weapon, missile, shield or speed cap.

The original `$1524` gate restores an existing satellite only during a turn swap
or a level transition. Own-player death clears its presence and reaches `$1566`,
which otherwise clears all satellite state. This option replaces the first 17
bytes at that fallback:

| Address | Original bytes | Replacement |
|---|---|---|
| `$1566` | `A9008529852A8D00D08531853285338534` | `A90085318534A90185332061354C3D15EA` |

The replacement clears the same direction scratch `$31` and pod-flight latch
`$34`, selects type 1, calls original `$3561`, and jumps to original attached-pod
setup `$153D`. Original setup computes the new position/sprite and performs its
normal tail. The old inactive-pod clearing code after the jump is unreachable
on that path. Existing legitimate restored pods retain their original route.

Composition is intentional:

- With Keep off, death grants a new base pod instead of retaining an advanced
  stale type that happened to remain in `$33`.
- With Keep on, its existing gate preserves collected pod types. This fallback
  supplies type 1 only when that gate has no pod to restore.
- Maximum Gear's explicit type-4 setup bypasses the fallback, so it remains
  dominant without overlapping patch bytes.

## One actual accepted hit defeats a boss

Original common boss collision scan `$5C0E` recognizes player projectile screen
characters `$C4-$E5`, then checks the original damage row (`$5B96` against
`$5B9C`). Normal shots, power shots and missiles have distinct damage paths.
Each eventually increments the same original defeat request `$0249` when HP
underflows. The option redirects only the already-approved damage entries:

| Address | Original bytes | Replacement | Original request target |
|---|---|---|---|
| `$5CB2` | `38 AD 98` | `4C C3 5C` | `$5CC3` |
| `$5D0B` | `AD 79 49` | `4C 28 5D` | `$5D28` |
| `$5D3B` | `38 AD 98` | `4C 4B 5D` | `$5D4B` |

This requires a real projectile contact accepted by the original collision and
weak-row logic. Empty space, non-projectile scenery, the wrong row and an
invulnerable phase do not request defeat. Existing power-shot/missile impact
effects before the damage entry remain. The original explosion initialization
at `$5E47` and the subsequent defeat/completion machinery remain unchanged.

The trainer preserves original phase/weakpoint rules. For example, level 6 has
an invulnerable descriptor with weak-row sentinel `$D3`; shooting its ordinary
body does not bypass that phase. The option makes one accepted hit lethal to
the current damageable boss health pool. F3's immediate defeat is a separate
hotkey and does not require a hit.

## Qualification

`python tests/trainer_missing_options.py` produces
`analysis/trainers/missing-options-proof.json`:

- 8 master/option gate combinations; master off is byte-exact unchanged RAM.
- Original first satellite pickup executed, confirming base type 1 and its
  exact original cache.
- **3,360 satellite setup cases** over all 12 levels, the original modes and
  alternating-player ownership, new game/death/level/swap paths, and Keep/Max
  combinations. The equivalent legitimate original-pod oracle matches all RAM
  except unused stack-byte residue from different JSR return locations. Other
  upgrade values remain unchanged; restored/max paths remain exact.
- **816 boss cases** across all 12 levels and 17 nonempty source descriptors,
  both player identifiers, three projectile classes, enabled/disabled and
  weak-row/wrong-row/miss/scenery contacts. All 96 accepted trainer hits enter
  the original defeat initialization; 720 other cases do not request a kill.
  Descriptor HP/row values are read by executing the original initializer at
  `$59B5`, not guessed constants.

`python tests/native_missing_options.py` produced
`analysis/trainers/native-missing-options-01/proof.json`:

- **153 native 6510 boss cases** cover every source descriptor and all three
  projectile damage classes, plus miss/wrong-row/scenery guards.
- **36 native satellite cases** cover all 12 levels, base fallback, P2 Keep
  restoration and P2 Maximum Gear precedence.
- Original sources remained unchanged. No disk was attached. The owned VICE
  process quit normally.

These are explicitly stopped state/routine fixtures with declared RAM/register
setup, not natural gameplay or physical hardware certification. The parent
build still must verify menu/master gating, actual new-game/respawn display,
native real-fire boss defeat and the complete loading/ending matrix on its
final frozen image. These proofs do not claim that the new frontend has already
been integrated or that all possible hardware configurations are certified.
