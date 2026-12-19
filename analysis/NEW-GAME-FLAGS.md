# Confirmed stale completion flags across new games

This is a reproduced original-game defect. It is narrower than a general claim
that one player inherits another player's checkpoint.

The original completion/dead-player flags at **$40D3/$40D4** survive game over.
Original title initialization resets lives/current player, and original $2ADF
resets paired inventory/checkpoint records, but neither clears these flags.
The normal $08B8 startup clears $0334-$07FF, not the $40xx state. The original
level-change path clears the flags later at $0A63/$0A66, after they may already
have caused an incorrect turn decision.

## Causal original history

The fixture executes original death dispatch and game-over branches; it does
not merely inject a guessed stale byte:

1. In alternating mode, player 1 loses the last ship before player 2. Original
   $36BB writes 1 to $40D4. Player 2 then loses the last ship and reaches the
   original $63F8 game-over entry, leaving flags **[0,1]**.
2. The next original title initialization, score eligibility, F3 selection and
   low-core startup leave **[0,1]** intact, despite new lives **[3,3]** and
   current player 0.
3. Player 1 completes level 1 without a death. Original $5F0B advances the
   shared level. Main-loop $09FE increments $40D3, then $0A01 reads stale
   $40D4=1. The $0A04 branch jumps to $0A37, skipping player 2's first turn and
   advancing player 1 to level 2.

The reverse exhaustion history also leaves stale state, **[1,0]**. The fixture
executes that reachable history too. Its state should likewise be cleared
before a new game, even though its immediate first-completion branch differs.

This explains an incorrect next-game alternating sequence. In fresh games
whose flags start zero, the separate literal checkpoint-inheritance claim was
not reproduced: the original swap restores the incoming player's saved $0202
class, and original $0959/$158F reconstructs the corresponding start/checkpoint.

## Minimal independent repair

The modern loader has retired seven track/sector/third-command bytes
**$0BB9-$0BBF**. Install:

```asm
    stx $40d3
    stx $40d4
    rts
```

Original $2ADF returns X=0. The qualified mode dispatcher has four NOPs after
its call to $2ADF; replace three with `JSR $0BB9`. This clears both flags for
every newly selected F1/F3/F5 game, independently of trainer master/options.
It adds no per-field work and changes no allocation outside the retired data.

| Resource/address | Expected current | Replacement |
|---|---|---|
| Low $0BB9 | `00414180004141` | `8ED3408ED44060` |
| Low $0AAD | `8DB90B` | `EAEAEA` |
| Low $64EF | `8EB90B` | `EAEAEA` |
| High $6F56, after qualified dispatcher | `EAEAEA` | `20B90B` |

Both obsolete ending/reload-sector stores must be removed before using that
space. The other original stores at $091D/$0B24 are already removed by the
modern consecutive-file pair setup. They are asserted NOPs in the compiled
fixture. A raw apparent reference at $2852 spans `PHA` and the operand of
`LDA $290B,Y`, not an access to $0BB9. No decoded high-core access to the retired
fields remains. Original filename/sector use is replaced by the modern loader;
the original low/high routines alone would not authorize this allocation.

`src/fixes/new_game_flags.py` records original and expected-qualified bytes.
The frozen v02 source matches all four records, including the two removed
sector stores. Existing live $0BF0-$0BFC flag/checkpoints remain intact.

## Qualification

`python tests/new_game_flags.py --compiled-manifest build/frozen-v02/manifest-auto.json`
passes four original-versus-repaired causal history cases and **216 fresh
completion/checkpoint cases** across all twelve levels, both finishing players,
and distinct outgoing/incoming checkpoint classes. Fresh zero-flag ownership
and reconstructed position match the original. The actual compiled ending and
reload setup paths also leave the new helper intact.

Compiled resource bindings:

- Low SHA-256 `fbfca399c70415d3601132b9831732924d26179b2c449af54f1ca38662555ff6`.
- High SHA-256 `df9d8fe458c4b8aa1dafad10047ab5e87702896577c7aea29e55804d76d83718`.

`tools/probe_new_game_flags.py` additionally executes all four causal cases in
native PAL VICE 3.10 using the acquired original cores and frozen v02 cores.
Both original histories retain stale flags; both repaired histories clear them.
The [0,1] original case skips player 2, while repaired v02 routes player 2 back
to the same level and its own initial $9A checkpoint class.

Native evidence is `new-game-flags/native-v02-01/proof.json` with RAM captures
and snapshots. This is an **injected valid-state/routine fixture**: it executes
original state boundaries but skips bitmap/music waits and disk I/O. It never
attaches a disk. It is distinct from the natural v02 F3/P2 HUD and F5 gameplay
observations recorded in `NATIVE-MULTIPLAYER.md`.

No external crack implementation or patch was read or reused. Original source
files and the frozen D64 remain unchanged by the fixtures.
