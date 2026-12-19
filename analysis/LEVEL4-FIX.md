# Original homing-chip restart defect

The independently derived candidate is one byte in the original low core:

| Instruction address | Expected original | Replacement |
| --- | --- | --- |
| `$15B8` | `9D 18 05` — `STA $0518,X` | `9D 25 05` — `STA $0525,X` |

Only operand byte `$15B9` changes, from `$18` to `$25`. It changes the target
window of an existing restart clear; it adds no instructions, cycles, storage
or changes to live enemy movement. `src/fixes/level4_fix.py` exposes this patch
with expected-byte checks and returns a copy of the raw payload. It writes no
file and is not integrated into production by this investigation.

## Cause in the acquired original

The common restart initializer at `$158F` sets A to zero. Its second loop uses
X from `$57` down through zero and clears four windows:

```asm
$15AE  LDX #$57
$15B0  STA $020C,X
$15B3  STA $02A8,X
$15B6  STA $7A,X
$15B8  STA $0518,X
$15BB  DEX
$15BC  BPL $15B0
```

The last original window ends at `$056F`. Entity-active flags are fifteen
bytes at `$056E-$057C`, so only slots 0 and 1 become inactive. Slots 2–14
survive. At the same time, clearing `$7A-$D1` zeros every entity's position,
sprite pointer and color cache, including `$82-$90`, `$91-$9F`, `$A0-$AE`
and `$AF-$BD`. The per-slot movement scripts in `$065E` and `$06C7` are
left intact. This produces an active object whose display caches have just
been reset to the top-left origin.

Most ordinary objects eventually leave the screen through their existing
movement scripts. Level 4's homing chips can follow the ship indefinitely:
their second X and Y script blocks use command `$D5`, dispatched at `$5592`
and `$57CB`. The acquired level-4 main has actual homing-chip spawn events at
`$81C6` (type `$0C`), `$81C8` (type `$0B`) and `$821E` (type `$0A`), among
others. The fixture uses these original table entries and original script
data, without substituting a new actor implementation.

For the event at `$81C6`, the original spawn and 120 ordinary updates produce
a homing chip in slot 9 at X=224, Y=164, sprite `$AA`. After restart the same
slot remains active with both `$D5` commands but X=Y=sprite=0. It then moves
toward the new ship position from above the visible play area. After 200
updates it is at X=62, Y=67. A second restart repeats the stale-object cycle.
The CPU and native 6510 fixtures both show this sequence. Keeping the slot
occupied also explains why later scripted spawns can lose their allocated
slots, though the full reported missing-container chain is not qualified here.

This mechanism matches the [C64-Wiki level-4 report](https://www.c64-wiki.com/wiki/Denaris):
after repeated deaths, homing chips can return at the upper-left edge partly
invisible and interfere with the restart. That player report guided the test
case; the diagnosis and patch come from the acquired original bytes. The
report also mentions level-10 rhombuses. This investigation does not claim a
level-10 fix without testing that original level separately.

## Why this target window

The replacement window `$0525-$057C` retains the same 88 stores, preserves the
overlap `$0525-$056F`, and includes all fifteen active flags. It stops clearing
the thirteen bytes `$0518-$0524`. In the mapped original engine these are a
gap immediately above the boss-color data, whose final occupied byte is
`$0517`:

- The boss-color initializer `$5A26-$5A35` copies `$23` bytes to `$04F5-$0517`.
- The boss IRQ reads the last group via `$0511,X`; its boss-row index is at
  most 6, again ending at `$0517`.
- No decoded direct engine read of `$0518-$0524` was found. A raw scan of
  every byte offset finds the reset store and two non-code/alignment matches:
  a cross-instruction match at original high-core `$6D04` and color lookup data
  at level-4 `$8CEA`. They are not references from executed instructions.

The original cold-start loop at `$08B8-$08C8` clears the full `$0500` page,
so this gap starts at zero independently of the changed restart window.

Computed-address accesses cannot be ruled out merely by scanning operands.
The bounded fixtures verify that retaining this gap changes no observed actor
behavior or return state. Full integrated all-level native tests remain the
release gate for this shared restart routine.

This is preferable to enlarging X for the entire loop: enlarging X would also
clear extra bytes in three other state windows. No sprite data is erased, and
the normal enemy update/removal rules are untouched during play. On restart,
all actor slots become inactive before new original spawn scripts run.

## Qualification evidence

`tests/level4/verify_fix.py` reads only the original low core, high core and
level-4 main/companion from the extraction catalog. Their catalog hashes are
checked before use and after execution. `tests/level4/proof.json` records:

- 24 reset-state cases: positive, negative and `$FF` active-slot values, with
  all eight C/V/I entry-flag combinations and decimal mode clear.
- Original clears slots 0–1 only; fixed clears slots 0–14 in every case.
- Exact equal return A/X/Y/P/SP, instruction count and flat CPU cycles:
  764 instructions and 2,966 cycles per reset. Native raster cycle timing
  is not represented by that flat count.
- Full-memory original-versus-fixed comparison after reset: differences are
  exactly `$0518-$0524` and `$0570-$057C`, plus the one intentional code byte.
- Fifteen chip scenarios: three actual original spawn types, five bounded
  post-activation delays, and three repeated restarts each. Original and fixed
  spawn/activation state is identical before the first restart. The original
  retains the ghost; the fixed version has no stale active actor afterward.
- Native PAL VICE 3.10 executes original spawn, script activation, two common
  restart-tail sequences and subsequent updates in both variants. The original
  ghost repeats; the fixed variant remains clear. The harness uses actual
  6510 stores to set CPU mapping, masks interrupt sources, and closes only its
  own emulator process.

These are bounded routine and state fixtures. They call the original common
death tail at `$373B`, restart initialization at `$158F`, level configuration
at `$1677` and respawn caller `$1310`. They do not execute the full death
animation, level redraw, IRQ schedule, real player collision, container chain
or boss playthrough. They establish the causal state defect and a minimal
repair, rather than claiming a completed native game scenario.

Reproduce from `Crack_Katakis`:

```powershell
python tests/level4/verify_fix.py
```

No external crack code, assets or patch bytes were inspected. Original files
remain unchanged; the pure-copy patch helper is provided for parent integration.
