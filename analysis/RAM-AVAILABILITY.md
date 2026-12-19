# Original RAM availability audit

The strongest small reclaim candidate is **$0799-$0898 (256 bytes)**, conditional
on removing the original whole-zero-page swap mechanism and installing the new
contents after every original startup clear. Neither $0334-$0798 nor RAM under
I/O at $D300-$D7FF is available for a resident loader in the existing game.

This is an implementation assessment from the original core, all 28 recovered
custom streams, and native title/first-level observations. It is not an
all-level qualification or a code patch.

The parent build later chose to retain the original ZP swap and $0799 backup;
the conditional reclaim proposal below is historical analysis, not the current
loader memory map. A separate new candidate $BF89-$BFFF was investigated and
rejected below.

## Conditional $0799-$0898 reclaim

The original stage-2 core loads at $0899 and ends immediately below $6500.
None of the 28 recovered resource load spans intersects $0799-$0898. The
original enemy arrays stop immediately before it: their highest field is
$078A,X, with 15 slots X=0..14, ending at $0798. The main 15-slot update loop
explicitly starts X=$0E at $547D.

The three aligned absolute references to the backup base in the original core
are:

| Instruction | Purpose |
|---|---|
| $08DD `STA $0799,X` | Initial backup of the zero page / processor port |
| $0BA7 `LDA $0799,X` | Read backup during swap |
| $0BAD `STA $0799,X` | Store displaced values during swap |

The swap routine begins at **$0BA2**, not $0B99. Its loop uses `LDA $02,X` and
`STA $02,X` in **zero-page indexed** addressing for all 256 X values. This wraps:
it handles $02-$FF, then processor DDR $00 at X=$FE and processor port $01 at
X=$FF. Thus this backup also switches the memory configuration and DDR. A new
wrapper must preserve and restore the actual processor port/DDR where required;
raw RAM-bank bytes $0000/$0001 are not those processor registers.

All three direct core callers of the swap are $0A8F, $0B57 and $64C4. They cover
level transitions, the return after loading, and game-over/title reload paths.
Removing only the initial backup or only one caller is insufficient. No
intended indirect reference to this backup area was identified. That absence
is bounded by the static and native coverage here; arbitrary computed pointer
aliasing has not been mathematically excluded.

The original swap returns X=0, Y unchanged, A equal to the displaced processor
port value, with Z set by the final INX. At $0B57 the following $158F routine
immediately loads A=0 and later sets X, so it does not depend on that A/X result.
The other two callers immediately replace X or A. Mapping/DDR state is the
material side effect that the replacement must account for.

**Installation timing:** the original clear at $08B8-$08C8 includes all
$0700-$07FF. It erases the first 103 bytes of a preinstalled $0799-$0898 module.
Removing only the $08DB-$08E1 backup loop does not prevent this. Install the new
module after the clear, or change that clear's upper bound while still clearing
all original game state through $0798. The game-over path jumps back to $0899
at $64F5, so this needs to work repeatedly.

The snapshot range $0799-$0898 remains stable throughout all ten recorded
first-level / game-over samples. The bounded title/gameplay watches recorded
zero loads and zero stores in that region. Later transitions and full play
modes still need qualification after the replacement exists.

## Loader wrapper contract

The original $0B60 entry loads three resources, with mutable key structures
at $0BB4, $0BB8 and $0BBC. **$0B77 is a meaningful public subentry** that loads
the latter two resources. It is called directly by the ending path at $0AB6
and by game-over/title reload at $64F2. The complete three-resource entry is
called at $0920 and $0B27. $0B99 itself is an `LDY #$0B` inside the last load.

A replacement must preserve those entry contracts or redirect every caller and
every key-setting write. Reclaiming the key bytes as code without those changes
would corrupt the wrapper. The routine also sets $9D=0 and calls SETLFS/SETNAM
before the original loader at $6580; the replacement must establish its own
required I/O state and restore the game state before returning.

A coherent candidate layout is a compact backend in $6500-$65FF, its **relocated**
256-byte I/O buffer at $6600-$66FF, the small depacker at $0799-$0898, and original
highscores left at $670F. This is conditional on actual emitted byte counts,
module installation timing, ZP/port preservation and overlap-safe depacking.
Relocating the backend's buffer avoids overwriting original game state at
$0200-$02FF. If the chosen backend still uses $0200, that entire page needs
separate preservation; the game owns it.

## Rejected low-RAM alternatives

$0334-$0798 contains live game state. Native first-level samples change from a
cleared candidate range to hundreds of nonzero object-state bytes. A native
store watch stopped after real instructions modifying $06B5, $075A, $074B,
$0700, $06F1 and others; details are in
`native/ram-watch-firststores-01/watch.json`.

The smaller $0334-$056D proposal is also invalid. Examples of aligned original
code include:

- $0C18-$0C27 copies 256 bytes from $C700 to $0334-$0433 on a mode path.
- $2783-$28EA updates indexed fields based at $0334, $033E, $0348, $0352,
  $035C, $0366, $0370, $037A, $0384 and $038E.
- $5F66-$60B0 uses fields at $0398, $03B6, $03D4, $03F2, $0410, $042E,
  $044C, $046A, $0488 and $04A6.
- $15AE-$15BC clears $0518-$056F with X=$57..0.

Early snapshots with zero values in those fields do not make them free.

## Rejected RAM under I/O

The original title initialization at $6C4D copies only three sprite pages from
$B4A0-$B79F into $D000-$D2FF. That is not the complete game's sprite setup.

After the title returns, the original entry $089C calls **$184E**. This routine
sets the processor port to $34, sets source pointer $1D/$1E=$9BE0 and destination
$1F/$20=$D000, and copies **$19 pages** through the indirect loop at $1867-$1873.
It fills **$D000-$E8FF** from $9BE0-$B4DF, then restores port $36. Consequently
the proposed $D300-$D7FF cache is original graphics payload $9EE0-$A3DF.

The first-game physical RAM bytes $D000-$DFFF match the original stage-1
resource bytes $9BE0-$ABDF exactly. This is direct data provenance, not an
inference from nonzero RAM.

Native I/O observations in `native/ram-watch-underio-01/watch.json` show VIC
bank $C000, screen $CC00 and raster-switched charset bases $C000/$C800. The
candidate is not in those observed charsets, but an **enabled sprite fetch at
$D7C0** proves it is in live sprite storage. The short physical-RAM conditional
watch recorded no CPU reads/stores there during its sampled interval; VIC
fetches are sufficient to rule out destructive reuse.

Caching modules under I/O would therefore require backing up and restoring the
original graphics before they are fetched. It does not provide free resident
space by itself, and this audit does not recommend that approach.

## Rejected $BF89-$BFFF candidate

The packed/custom file load spans do not by themselves describe runtime RAM
ownership. Although the high core ends at $BF89 and level streams load below
$9A00, the original level-map compositor expands data into the upper range.

A native write watch restored the original title and pressed F1 through its
keyboard matrix. It stopped on the real original **`STA ($21),Y` at $17BB**,
after writes to $BF89 and $BF8A. At those events the destination pointer was
$BF80 and Y was 9/10. The compositor establishes a base of $9A00 at $1767 and
uses level-specific offsets to build the expanded map beyond it.

The entire 119-byte candidate changes between original title and first-game
states. It was quiet during separate short title/gameplay watches, but those
zero-hit intervals did not cover the initialization writes and do not make
the map storage free. Evidence:
`native/ram-watch-bf89-F1start-01/watch.json`, `start.bin`, `end.bin`, and the two
`native/ram-watch-bf89-*` bounded background watches.

Observed VIC bank was $C000 in both title and gameplay, so no sampled VIC fetch
used $BF89; the explicit CPU map writes already disqualify persistent reuse.
The original ending sets $DD00=0 at $7402, also selecting VIC bank $C000, but no
full ending execution was performed for this candidate audit.

## Rejected $0233-$0258 candidate and bounded file-table observations

The apparent gap after the frequently used $0200-$0232 state is live original
game state. Examples include fade/countdown fields $0233/$0234, weapon state
$0236, map state $023A-$023F, boss fields $0249/$024C, and satellite field $024F.
The original initialization loop at $15B0 writes `$020C,X` with X=$57..0,
clearing **$020C-$0263**, including the proposed helper residence. It cannot
hold a loader helper installed before normal game initialization.

The separate KERNAL file-table cells $0259/$0263/$026D had no observed CPU reads
in bounded original title and gameplay watches. The title watch had no accesses;
the gameplay watch counted one initialization write each to $0259 and $0263,
and none to $026D. The first two writes agree with the original initialization
loop above. Aligned fixed core code has no direct operands using those three
cells, although that observation does not exhaust all possible indirect aliases
or later-level paths. See `native/ram-watch-filetable-title-01/watch.json` and
`native/ram-watch-filetable-gameplay-01/watch.json`.

This is bounded evidence about the three file-table cells, not approval to
relocate code into the live $0233-$0258 range. The parent loader's preservation
of the three cells remains independent of these game-state ownership findings.

## Evidence and limits

`native/watch_low_ram.py` creates only monitor watches and natural port-2 fire
input when requested. It records RAM and explicit I/O-bank state, source
snapshot hashes, screenshots, snapshots and owned-process closure. It never
writes game RAM or game CPU registers. Its under-I/O watch conditions exclude
ordinary mapped-I/O accesses using the actual CPU-visible $0001 value.

Evidence folders are `native/ram-watch-title-01`, `ram-watch-gameplay-01`,
`ram-watch-firststores-01` and `ram-watch-underio-01`. Watch intervals are bounded
and may be slowed by monitor tracing; zero-hit counts alone are not a proof of
availability. The conclusions above combine original code, resource spans,
exact asset matches and observed native use.
