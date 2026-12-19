# Original inventory restoration investigation

The two-byte pod-cache correction at **$1536** is independently supported:

`D0 05` -> `D0 02`.

This changes the non-type-3 branch target from $153D to the existing
`JSR $3561` at $153A. Every retained pod type therefore rebuilds its graphics
and attachment-offset cache after the per-player inventory is restored.
The existing type-3 to type-2 normalization remains intact.

## Why the cache needs rebuilding

The original $2915 routine restores pod presence $32 and type $33, but does not
restore cached $361E-$3623. Those six values contain sprite start/end IDs,
animation timing, and geometry offsets populated by $3561 from original tables
$3600/$3605/$360A/$360F/$3614/$3619.

After another player's pod has set that cache, the original $14D2 respawn
routine calls $3561 only if the restored type equals 3. Types 1, 2 and 4 instead
use the outgoing player's sprite and offsets. The patch makes the cache agree
with the restored inventory before `LDA $361E` at $1544 selects the sprite.

Type 3 is not the maximum upgrade. The original pickup logic caps the largest
pod at 4. Attachment code $2F0E changes 3 to 2; the complementary positioning
code $2F55 changes 2 to 3. The $1538 decrement is the same attachment
normalization and should remain.

The fixture executes original $2915, original common death tail $373B, then
original $14D2. Distinct outgoing and incoming pod types, both player flags,
and speeds 1..4 yield 160 cases. The original cache is wrong in 72; the branch
correction has zero cache failures and matches an original-code oracle whose
incoming cache was correct. The original core is unchanged.

Evidence: `verify_satellite_cache.py` and `satellite-cache-proof.json`.

The paired save slots are intentionally asymmetric in their labels: the first
P1-to-P2 switch stores P1 in odd-parity slots and restores P2 from even slots.
Incoming bank parity is `1-current_player_flag`. This is consistent with the
reverse switch and is not itself diagnosed as a direction bug.

The new $3561 call can set Y to the restored pod type on additional paths.
$14D2 already has a conditional $3561 call, so it does not promise Y preservation.
Its only direct caller at $1310 immediately executes `LDA #0 / STA $0236 / RTS`.
Native full-game/raster qualification of the integrated fix remains required.

## Speed reset: confirmed loss, allocated conditional fix

$2915 correctly restores the incoming player's speed $24; $1507 then
unconditionally executes `LDA #2 / STA $24`. The fixture demonstrates this loss
in 120 cases with incoming speed 1, 3 or 4.

The existing $40D5 flag alone is insufficient to distinguish all cases:

- An ordinary own-death common tail at $373B increments it to 1.
- A death-driven alternating swap increments at $2915 and $373B, yielding 2.
- A level-completion player switch through $0A25 calls $2915 without $373B,
  yielding 1 as well.

$14D2 clears this flag at $1588. A proposed `>=2` speed-preservation test would
miss the level-completion switch. Removing the speed reset globally would
change additional behavior.

A 16-byte marker/setter pair is independently fixture-validated at the addresses
allocated by the parent task. This fixture changes stopped CPU memory only:

- Replace original `$2915: EE D5 40` with `JSR $0B04` (`20 04 0B`). The six-byte
  marker at $0B04 is `A9 80 8D D5 40 60`: set $40D5 to $80.
- Replace original `$1507: A9 02 85 24` with `JSR speedsetter / NOP`. The 10-byte
  setter at $64B9 is `2C D5 40 30 04 A9 02 85 24 60`; the replacement site is
  `20 B9 64 EA`. Preserve speed only when the high-bit swap marker is present;
  otherwise perform the original reset to 2.

Existing nonzero flag tests remain true for swap flags $80/$81. No mapped
original consumer depends on the old increment's precise value. The original
$1588 clears the entire byte, so subsequent ordinary deaths use flag 1 and
reset speed normally. `verify_swap_speed_marker.py` verifies 400 cases across
initial entry, own death, same-player level transition, death-driven swap and
completion-driven swap; both players, speeds 1..4, pod types 0..4 and preexisting
$40D5 values 0/1. It finds zero failures, exact A/X/Y/P/SP after the swap routine
and final respawn return, preserved incoming speed, exact non-swap behavior,
and normal default speed on the next own-death. Complete results are in
`swap-speed-marker-proof.json`.

The setter's `BIT $40D5` changes V, unlike the original `LDA #2 / STA $24`.
That difference is dead before return: every $14D2 path calls $3420 at $158B,
whose unconditional `SEC / SBC #$32` at $343E/$343F replaces V. Subsequent
arithmetic, finally `ADC $2D` at $3464, determines the returned V. The actual
caller $1310 then executes `LDA #0 / STA $0236 / RTS`. Initial N/Z are already
overwritten by the first `LDA #$FF` at $14D2. The marker's A/N/Z are overwritten
by the original instructions after $2915 before any consumer uses them.

An additional 6,400-case status matrix explicitly seeds all eight C/V/I
combinations at entry, including V=1, and compares both the direct $14D2 return
and actual caller $1310. It has zero failures and exact final A/X/Y/P/SP in
every case. Decimal mode is clear, as in the original game. These are isolated CPU fixtures; native
all-mode gameplay and raster qualification of the integrated fix remain open.

## Shield fields and missile distinction

The fixture verifies that $2D0F (shield level) and $2D15 (blue-ball progress) are
restored by $2915 and survive $14D2 unchanged in all 160 cases. This rules out
the same simple unconditional-reset diagnosis for these two fields in that
specific sequence. The pickup case at $1D98 for colour 6 also sets shield
duration $2D13, active flag $2D16 and animation index $2D0E. $2D14 and the
self-modified $2CBD are shield animation/expiry state, not missile caches.

The green-ball missile pickup case at $1E02 uses $221A (level, maximum 2),
$221B (progress), and rate/control byte $221F derived from $221C,Y. Those three
values are also in the original per-player swap, at paired slots
$2B13/$2B14, $2B15/$2B16 and $2B17/$2B18. Other transition paths still need
separate investigation; no speculative missile patch is proposed.

No external crack code or production source was used or changed.
