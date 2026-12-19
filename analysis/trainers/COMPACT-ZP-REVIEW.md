# Independent compact-ZP and helper overlap review

`tests/trainer_compact_zp.py` compares the exact proposed compact routine with
the original $0BA2 routine in 64 logical CPU cases. Optional `--low-core` and
`--boot-prg` bind the checks to emitted integration artifacts. The latest bound
hashes are recorded in `compact-zp-review-proof.json`; rerun against a new build
to refresh that binding.

## Exact seed and swap semantics

The original routine starts X=0, exchanges wrapped zero-page `$02,X` with
$0799,X, and returns when X wraps to zero. Thus it exchanges all 256 bytes in
order $02-$FF,$00-$01, with cache $0799-$0898.

The compact routine starts X=$80 and exchanges wrapped `$10,X` with $0719,X.
Its 128 addresses are **$90-$FF,$00-$0F**, and its cache is **$0799-$0818**.
It deliberately leaves $10-$8F live. The $0819 seed uses the same exact address
order and returns X=0 and Y=selected start level. Its final write is $0818;
resident code begins at $0819, so the two ranges do not overlap.

The fixture seeds both caches, applies changed gameplay values, exchanges into
loader state, changes only the cached half as an I/O model, and exchanges back.
Original and compact routines restore **all 256 zero-page bytes identically**.
Both return identical X=0, unchanged Y, balanced stack and flags. The CPU model
does not emulate DDR/banking: $00/$01 are controlled values in this logical
proof, not a claim about raw-RAM-bank aliases of hardware processor registers.

Their A returns differ: original returns the outgoing $01 value; compact
returns outgoing $0F. This difference is dead at each original caller:

- $0A8F is followed by level tests and an A load before A is consumed.
- $0B57 immediately calls $158F, which begins `LDA #0`.
- $64C4 is followed by `SEI / LDX #$FF / TXS / LDA #0`.

The seed's changed A/N/Z are also dead before original $08EB `LDA #$32`.
Original $08E3/$08E8 still write X=0; changed $08E5 writes selected Y to $0200.

Separate native evidence in `tests/compact-zp/compact-01/summary.json` uses four
Covert/Dali modes, 27 actual payload loads and one SaveFile per mode. Distinct
$10-$8F guards remain exact, all payloads are exact, and saves/device identities
pass. That supports this specific backend/configuration, rather than arbitrary
future changes to zero-page use. Guard preservation alone is not a universal
proof that no instruction ever reads that range.

## Current helper boundaries

| Region | End exclusive | Role |
|---|---|---|
| $0799-$0818 | $0819 | Compact cache |
| $0819-$0898 | $0899 | Seed plus 114-byte universal controller |
| $0ABC-$0B03 | $0B04 | Dali tail |
| $0B04-$0B09 | $0B0A | Six-byte speed-swap marker |
| $0B69-$0B73 | $0B74 | Lives selector |
| $0B74 | $0B75 | Stable NMI RTI |
| $0BA2-$0BB3 | $0BB4 | Compact swap |
| $0BCC-$0BEF | $0BF0 | Save verifier allocation |
| $0BF0-$0BFC | $0BFD | Original live flag/checkpoints |
| $0BFD-$0C0D | $0C0E | Controlled level-completion adapter |
| $64B9-$64C2 | $64C3 | Ten-byte speed setter |

The loader must end by $64B9 before installing the speed setter. Speed helper
installation follows clearing/installing the reclaimed prompt areas and Dali
segments. The universal controller changes only the optional $0F61 STA to JSR;
the scrolling and boss IRQ-vector fields remain original.

Keep Gear edits the existing setter in place without increasing its length.
Max Gear overwrites the complete $1507 JSR site with `LDA #4 / STA $24`, making
that setter unused, and overrides the first ten bytes of Keep's pod gate with
an explicit cache-builder call and jump to $153D. The combined gate fixtures
validate both orders' intended final composition: Keep first, Max last.

The review does not certify physical DDR/CIA/VIC behavior or every game path.
Native frozen-candidate gameplay and hardware qualification remain separate.
