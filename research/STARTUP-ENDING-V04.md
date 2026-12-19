# Katakis startup and ending streamlining

This successor keeps the original Katakis content, independently derived fixes,
trainers, Krill r194 with matching Dali, selected boot device, KERNAL fallback
and verified high-score saving. No other Katakis crack supplies implementation
bytes. The released v0.3 disk and buddy ZIP remain unchanged as rollback.

## Why v0.3 waited on a blue screen

The reported dark-blue screen and light-blue border were reproduced. The cold
frontend called the ROM screen initializer, then waited for two additional stock
KERNAL file loads before configuring and drawing its own trainer screen. This
was not the original presentation running with incorrect VIC registers.

On PAL 1541 device 8, v0.3's `RUN`/SFX entry to the input-ready trainer took
25.054371 emulated seconds. The initial BASIC bootstrap load was a separate
10.751952 seconds. The main post-`RUN` costs were:

| Phase | PAL seconds |
|---|---:|
| SFX unpacking to frontend entry | 1.061109 |
| Stock KERNAL `1F` high-score read | 3.116250 |
| Stock KERNAL `1C` installer read | 18.721122 |
| Matching memory decompression of that installer | 0.519820 |
| Native drive installation | about 1.334 |
| Trainer screen construction | about 0.224 |

The cold `ReleaseBus` readiness check took only 35 CPU cycles. Shortening its
bounded warm-reset allowance would not fix the observed cold delay and could
break repeated loader-policy changes.

The original presentation is a separate original game resource selected after
the trainer. It is not already available to display during the old installer
read. The new flow displays the correctly initialized trainer promptly instead
of starting the presentation at an unsafe or misleading point.

## New startup flow

The first DOS file, `1C`, is now the combined bootstrap. Its SFX restores the
menu, resident loader/decompressor fragments and transient installer. There is
one physical bootstrap copy rather than a second cold installer file read.
The trainer can be rendered before installing a drive program.

The mutable high-score file `1F` remains separate. V, R and actual game start
read its current contents once when needed, through the actual resident raw
backend. The cold menu's embedded factory table is explicitly marked as not
having read persistent scores. E does not read scores; the ending has no CPU
reads, writes or execution in `$670D..$67FF`. After an ending-first return, V
must still read and display the real on-disk records rather than the factory
seed. Native tests use a distinct valid score-file fixture to check that edge.

The boot resident dispatch starts on the standard KERNAL path; actual native
installation later selects the real fast dispatch. This also permits an on-
demand score read after a native ending has already installed Krill. The
selected device and cartridge hooks remain active.

## One-file ending and cached menu return

The E-preview used to read and decompress low core `02`, then read ending `1B`.
Returning after the original final-fire wait loaded the separate `1D` menu.
The revised preview uses the small resident wrapper directly, without `02`.

File `1B` now contains the original ending plus a packed copy of the current
menu in the ending's unused prefix below its `$73F9` entry. The actual ending
was observed from entry through its original `$83AB` final-fire wait: CPU read,
write and execute watchpoints on `$6800..$73F8` all reported zero hits, and the
bytes remained unchanged. Source inspection separately confirms that the VIC
uses bank `$0000` before ending setup and bank `$C000` afterward, not the cache
range. The bulk copy through I/O addresses has I/O banked out and writes RAM.

After fresh port-2 fire, the local return helper masks ending interrupts and
sprites, blanks DEN and selects a black border/background while the resident
memory decoder restores the cached menu. The menu then sets its VIC layout and
renders before normal input resumes. There is no disk request on this return;
KERNAL LOAD and both backend disk entries have zero execute-watchpoint hits.
Scores, selected options and the boot device remain exact.

Warm policy changes retain their separate bootstrap-reload path. Their saved
state is held in RAM under I/O, outside both the SFX compressed relocation and
its output, so it does not overwrite the visible trainer screen. The score
reset preservation buffer likewise avoids visible screen RAM.

The warm entry deliberately does not repeat ROM IOINIT/CINT (`$FF84`/`$FF81`).
After an ending those routines could enable interrupts while the old ending
IRQ vector still pointed into replaced RAM. The final warm path keeps the
masked sources from `MenuLock` and restores text registers through `MenuScreen`.
Actual ending-to-menu KERNAL-to-AUTO history on device 8 and AUTO-to-KERNAL on
device 9 both pass on the final image. Cold entry still performs its normal ROM
initialization, when the original BASIC vectors are valid.

## Measured comparison and boundaries

All figures below are PAL CPU clocks divided by 985,248, not host warp timing.
Both versions use actual BASIC LOAD/RUN and native controls. Visible-menu
figures are conservative upper bounds after two observed raster wraps in the
unmodified input loop, ensuring one complete post-draw scanout. They are not
claims about the first changed pixel.

| Observation | Released v0.3 | Final v0.4 image |
|---|---:|---:|
| Cold DOS loads before trainer | `*`, `1F`, `1C` | `*` only |
| RUN to input-ready trainer | 25.054371 s | 1.766859 s |
| RUN to fully scanned trainer upper bound | 25.092114 s | 1.802636 s |
| Initial bootstrap LOAD entry to scanned trainer upper bound | 35.863936 s | 27.564640 s |
| First E acceptance to original ending entry | 6.469695 s | 4.665146 s |
| First E resource reads | `02`, `1B` | `1B` only |
| Final-fire to scanned menu upper bound | separate `1D` disk read | 0.483514 s, no disk I/O |

The larger single bootstrap moves more bytes into the initial LOAD. The
LOAD-inclusive result is therefore the useful overall cold-start comparison:
23.14% less time, while the long post-`RUN` pause falls by 92.82%. The first E
comparison includes v0.4's deferred native installation; it still falls by
27.89%. An already initialized preview avoids paying that installation again.
The returned default menu also matches the cold menu's complete PNG byte for
byte in the final native scanout fixture.

The final image's three actual twelve-level-pair campaigns all measured
23,486,483 cycles: median and worst 23.838143 seconds. This is 0.370262 seconds
(1.58%) more than
the released v0.3 layout's 23.467881 seconds. This small filesystem-layout tradeoff
must not be hidden by the startup improvement. All 24 decoded level resources
were exact in every campaign, with the original ending checked outside the
timed interval. The prior Covert v0.2 reference remains 66.288851 seconds for
that same level-pair interval. Cold startup, menu, inter-level play, ending and
saving are outside those level-pair totals.

## Evidence and release gate

The following are measurement receipts, not physical-hardware certification:

- `analysis/startup-v03-visible-01/result.json`: released v0.3 cold boot and full
  scanout, with snapshots, RAM and screenshots.
- `analysis/startup-v03-ending-01/result.json`: original preview resource reads
  and the ending-prefix CPU-access proof.
- `analysis/startup-v04-final/result.json`: final cold one-file boot, first E,
  cached return, actual disk-call counters and preservation checks.
- `analysis/ending-scores-v04-01/result.json`: direct score-RAM inactivity proof
  during the actual ending, using the earlier combined-ending candidate.
- `analysis/game-load-measurement/streamline-v04-final-03/result.json`: three
  final actual level-pair campaigns, all 24 outputs exact in every campaign.
- `tests/streamline-v04-03-critical-history8/result.json` and
  `tests/streamline-v04-03-critical-auto-kernal9/result.json`: the final native
  KERNAL-to-AUTO and AUTO-to-KERNAL warm histories after the original ending.

The final image SHA-256 is
`639c3a85faa9851c24215460fc3853818d1ce4d399dc9ad1eca694abd5bc6b36`.
The full digest-bound game, menu/history and saving aggregate under
`tests/streamline-v04-final/`, plus the release qualification receipt, is the
packaging gate; these timing fixtures alone do not establish a release pass.
Earlier candidate-02 timing under `streamline-v04-final/` in the game-load-
measurement directory is retained as intermediate engineering evidence and
does not qualify this digest. Physical drives/SD2IEC, cartridge freeze/resume,
natural all-level victories and naturally earned name entry remain separate
from the declared emulator/control and score-file fixtures.
