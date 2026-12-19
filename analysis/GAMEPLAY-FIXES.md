# Original-derived gameplay fixes

`src/fixes/gameplay_fixes.py` returns six expected-original-byte patches for the
parent build. Original images and extracted resources remain unchanged. The
changes below come from the acquired original, with independent CPU fixtures;
no external release code or patch was inspected or copied.

## Alternating-player lives display

Original lives counters are $40D6 for player 1 and $2905 for player 2. The
current alternating player is $40D2, 0 or 1. At both $291B and $370E the original
uses `LDA $40D6,X`, after loading X from $40D2. Player 2 consequently reads
**$40D7, the completion/game-over flag**, instead of its lives counter.

The parent build explicitly reserves $0B69-$0B73 for this selector:

```asm
LDA $40d6
CPX #$00
BEQ done
LDA $2905
done: RTS
```

Its eleven bytes are `AD D6 40 E0 00 F0 03 AD 05 29 60`. Both defective loads
become `JSR $0B69` (`20 69 0B`). The helper preserves X/Y and stack depth. The
immediately following original $0CD5 renderer compares A with 10, so its flags
replace the selector's arithmetic flags before those flags matter.

`analysis/bugfix-hud/verify_lives_selector.py` executes the actual original
prefixes and original renderer for both sites, both players, lives 0..19 and
completion flags 0/1. All **160 patched cases pass**, including exact A/X/Y/P/SP
agreement with the correct-count original oracle. The original displays the
wrong number in 76 of those cases. The helper adds 17 cycles for P1 or 20 for
P2 at these calls. These sites are alternating-player transition/death paths;
the ordinary single-player death display at $372D is unchanged.

The helper's production placement is $0B69. The fixture's $0700 placement is
test-only and must never be copied into a production memory map.

## Player 2 highscore eligibility

The original title initialization clears both the current player and game mode:

```asm
6C3B STA $40d2
6C3E STA $2ea3
```

The title then evaluates highscore eligibility at $7083. Its player-2 path is
conditional on mode $2EA3==1. Thus the just-played alternating mode has already
been erased before eligibility checks can consider player 2.

The patch changes `$6C3E: 8D A3 2E` into three NOPs. It preserves the old mode
until the original eligibility and name-entry code has considered both players.
It keeps the $6C3B current-player reset, so evaluation starts with player 1.

Preserving mode requires fixing the next game selection too. The old F1 path
skips the mode store entirely because it assumes initialization set mode 0.
Leaving that path would make F1 retain the previous mode. Moreover eligibility
can leave $40D2 pointing to player 2. The replacement **25-byte in-place key
dispatcher at $6F41-$6F59** therefore:

1. Accepts exactly the original key codes 4, 5 and 6 for F1, F3 and F5.
2. Stores modes 0, 1 and $80 explicitly.
3. Calls the original $2ADF new-player-state initializer for every accepted
   mode, resetting the current player to 0 and restoring default saved-player
   records before a new game starts.
4. Continues at the original raster-synchronized exit $6F5A.

The dispatcher bytes are:

`A5 CB 38 E9 04 C9 03 B0 F2 C9 02 90 02 A9 80 8D A3 2E 20 DF 2A EA EA EA EA`.

This adds initialization of inactive saved-player records to the F1 selection;
ordinary single-player movement, rendering, score arithmetic and death code
are unchanged. New-game initialization must be checked in the integrated
native build, including returning from a player-2 highscore entry to F1.

`analysis/gameplay-fixes/verify_highscores.py` demonstrates the concrete failure:
alternating mode, player 1 score 0, player 2 score 100 and the original zero-score
table. Original title initialization causes no score to qualify. The patched
initialization preserves alternating mode and accepts **player 2's 100-point
score** for the table. Single-player and teamwork cases retain their original
one-score eligibility behavior.

The fixture also validates **768 key/prior-mode combinations**, explicit mode
selection, and current-player reset for every accepted key. All 256 cold-mode
key acceptance/mode outcomes agree with the original. Detailed input hashes
and results are in `analysis/gameplay-fixes/highscore-fixtures.json`.

## Restored satellite graphics and offset cache

The alternating-player routine saves and restores the satellite type at $33,
but its derived graphics/position cache $361E-$3623 belongs to the outgoing
player. The original respawn path only rebuilds that cache when type $33==3.
Incoming types 1, 2 and 4 can consequently select the outgoing player's sprite
frame and offsets even though the saved inventory type itself was restored.

At **$1536**, change `D0 05` to `D0 02`. A non-3 type now branches to the existing
`JSR $3561` at $153A, rather than bypassing it at $153D. Type 3 still executes
the original `DEC $33`, normalizing the detached/attached orientation to type 2,
then rebuilds the cache. Type 3 is not the maximum upgrade; the original cap is
type 4. No upgrade-level policy is altered by this fix.

`analysis/bugfix-inventory/verify_satellite_cache.py` exercises the actual original player swap and
respawn instructions. The resulting `satellite-cache-proof.json` records 160
cases, 72 original cache failures and zero patched failures. Shield level and
progress at $2D0F/$2D15 persist in all those cases. This remains an isolated CPU
fixture, with native integrated qualification pending.

The only caller of the respawn routine is $1310. It immediately loads A=0,
stores $0236 and returns; the extra cache builder's permitted Y change is not
directly consumed by that continuation. The added work occurs in respawn/turn
setup, not the ordinary per-frame gameplay loop.

## Exact patch inventory

| Resource | Address | Original bytes | Replacement |
|---|---|---|---|
| game-core-high | $6C3E | `8DA32E` | `EAEAEA` |
| game-core-high | $6F41 | `A5CBC904F013C905F007C906D0EDA9802CA9018DA32E20DF2A` | Dispatcher above |
| game-core-low | $0B69 | `BAFFA901A2B4A00B20BDFF` | Eleven-byte selector above |
| game-core-low | $1536 | `D005` | `D002` |
| game-core-low | $291B | `BDD640` | `20690B` |
| game-core-low | $370E | `BDD640` | `20690B` |

The module rejects mismatching original bytes and does not choose unreserved
RAM automatically. Its $0B69 installation is authorized by the parent build's
revised loader layout; it leaves loader entrypoints $0B60/$0B77, loader body
$0B7D-$0BA1 and original $0BA2 swap routine alone.

## Optional alternating-player speed retention

The original player swap at $2915 restores the incoming player's saved speed
in $24. The subsequent respawn setup at $1507 unconditionally replaces it with
2, losing speed upgrades on either a death-driven turn or a completed-level
turn. An ordinary death without a player swap should still reset speed to 2.

The optional fix uses the existing transient $40D5 flag. The original known
consumers distinguish only zero/nonzero, and the respawn setup clears it at
$1588. A six-byte helper marks a player swap with bit 7, while the ordinary
own-player death path continues to increment a zero flag to 1. The ten-byte
setter keeps $24 for a marked swap and executes the original `LDA #2 / STA $24`
for an ordinary death or other setup. A death after a swap increments $80 to
$81, preserving the marker. The original flag clear remains unchanged.

This fix is **deferred by default**. The parent must call:

```python
build_patches(speed_marker_address=0x0b04, speed_setter_address=0x64b9)
```

Those addresses are the parent's explicit allocation in the removed disk
prompts, after the Dali tail and after the new loader API respectively. The
module rejects a partial allocation or overlap with another gameplay patch.
It adds the following four records to the six default records:

| Resource | Address | Original bytes | Replacement |
|---|---|---|---|
| game-core-low | $0B04 | `8D18D0AE0002` | `A9808DD54060` |
| game-core-low | $64B9 | `CEA213A9009D9ACDCA10` | `2CD5403004A902852460` |
| game-core-low | $2915 | `EED540` | `20040B` |
| game-core-low | $1507 | `A9028524` | `20B964EA` |

`analysis/bugfix-inventory/verify_swap_speed_marker.py` exercises those actual
helper addresses in stopped original CPU fixtures. The initial 200-case matrix,
extended with preexisting flag values 0/1, passes 400 cases. Both players,
speeds 1-4, pod types 0-4, initial setup, own death, same-player level transition,
death-driven swap and level-completion swap are covered. Final A/X/Y/P/SP and
the swap routine's return registers agree with the original. A subsequent
ordinary death again selects default speed 2. Speed 1 is a diagnostic input;
normal original movement upgrades use 2-4.

An additional 6,400 cases seed all eight C/V/I combinations immediately before
respawn, through both $14D2 and the actual caller $1310. All final A/X/Y/P/SP
values agree with the original, including entries with V set. The fixture
reports zero failures and confirms the original source hash is unchanged.

The setter's `BIT` changes V transiently, but every respawn calls $3420; its
unconditional `SBC #$32` at $343F and later `ADC` at $3464 overwrite V before
the caller returns. The flag marker is also cleared before return. Native
alternating-player transition and timing qualification remain required.

`analysis/gameplay-fixes/patch-manifest-with-speed.json` contains all ten
expected-original-byte records; the normal manifest retains six. Allocation
fixtures confirm the opt-in behavior and reject invalid placements.

## Other original issues and qualification limits

Broader inventory/checkpoint persistence and the level-4 homing-chip state
remain separate investigation targets. They are not claimed fixed by the
patches above, except the specific satellite-cache and optional speed issues
just described.
Native original F3 probing encountered a separate garbled
KERNAL state before first gameplay; that capture does not independently show
the P2 HUD symptom. The isolated fixtures are valid, but **integrated native
qualification is pending** for the described fixes.

Highscore saving and RESTORE safety belong to the loader/system integration;
the eligibility fix does not claim to repair those paths by itself. Later
levels, both-player endings, repeated new-game selection, timing and native
all-trainers-off behavior need the parent build's normal qualification.

## One-side prompt font audit

The original $6188 glyph bytes have two consumers, not one: the copy at $0ABE
inside the forward side-B prompt and the copy at $647C in game-over's return
to side A. Both loops copy a full page from $6188 to $C000. Reclaiming the font
requires bypassing both prompts. The parent build's current plan removes the
forward path and jumps to $64C4 at $6473, addressing both consumers. This module
does not patch those loader-owned paths.
