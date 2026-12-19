# Krill high-score saving adapter

The successor uses Krill's own transient save plugin for native mode and the
installed KERNAL SAVE vector for KERNAL mode. No Covert runtime is used here.
Only the existing `1F` score file is written. Its two-byte load address is
`$670F`, followed by 241 score bytes; the complete DOS file is 243 bytes.

`src/loader/krill-save.s` provides entry `$8000`, with A=`$1F`. Mode `$65E9=$FF`
calls the generic Krill plugin; mode zero calls `$FFD8` after normal SETNAM and
SETLFS on the actual boot device at `$65EB`. Cartridge/KERNAL SAVE vectors are
kept active. The fixed filename bytes are explicit PETSCII `$31,$46`, because
ca65's C64 target maps an unqualified uppercase string literal differently.

The overlay saves and restores all ZP `$02..$FF`, RAM `$0200..$03FF`, and the
CPU memory bank. This includes live Katakis object bytes, KERNAL file tables,
and the installed vectors. It does not overwrite the game ZP cache at
`$0799..$0818`, trainer flags, loader mode, or boot device. `$65FC` is the
deliberate save-result byte. The game caller masks VIC IRQs and sprites and uses
the original CIA2 timer latch to hold NMI dispatch. The adapter does not alter
that CIA2 arrangement.

The original title path changes STOP vector `$0328` from `$F6ED` to `$F6E1`:
authenticated original high core at `$6C01` contains `LDA #$E1 / STA $0328`.
With the stock C64 KERNAL this enters the middle of RDTIM; its decoded stream
executes `LDY #$78`. ROM SAVE polls STOP for each payload byte and subsequently
reads `($AC),Y`, so the actual game fixture wrote data shifted by 120 bytes.
Keeping or masking CIA2 produced the same failure. Changing only STOP to
`$F6ED` made the same snapshot save and verify exactly. Mode-zero saving now
temporarily repairs only the known `$F6E1` vector; every other STOP hook is kept,
and restoring page `$03` reinstates the exact pre-save game state. The native
Krill path does not make this change. The fix adds 19 bytes: the current overlay
is 3514 bytes, SHA256
`ad372e1b37e50591bc740ac14ac3b4ad7a00ad8474d5163b9232ddcbb1eaa5d2`.

After native drive-code restoration finishes, the `$9000..$97FF` drive backup
is disposable. The adapter copies the pending 241 score bytes to its beginning,
poisons the score RAM, requests a fresh raw `1F` load through `$65E3`, compares
every byte, and restores the wanted score RAM on both success and failure.
A=0, C clear, Z set and `$65FC=0` mean successful exact readback. Any save/read
error or mismatch returns a nonzero result and C set. In the stock KERNAL
fixture a protected SAVE returned carry clear: exact readback detected the
unchanged disk and correctly changed the public result to failure.

The game caller loads overlay file `20`, calls `$8000`, and reloads patched
high core `01` afterward, since the transient saver occupies high-core RAM.
Reloading is safe while execution is in the permanent low loader; the same
compiled `$7271` caller bytes have been restored before its return address is
used. Menu score reset does not need a high-core reload: its UI is at `$C000`.

`tools/build_krill_save.py` links the plugin against the exact production
backend objects/configuration and emits addresses, sizes, tool hashes and
literal work-copy edit receipts. The generic r194 saver has fixed drive-overlay
origins; the builder binds these to the actual exported `loadfile41/71/81`
addresses. This configuration's 1581 entry is `$0596` rather than the source's
`$0594`. Pristine upstream sources are never edited. The production overlay,
including preservation buffers and exact verification, fits below `$9000`.

The [firmware protocol notes](https://github.com/thierer/sd2iec/blob/069555f1c5644baeff56cbcc6c85dd0255c3567d/doc/krills-loader.txt)
identify r194 with the r190 protocol and describe emulation of the official
save plugin. This is firmware-specific source evidence. Standard KERNAL
fallback remains available for devices without that fast implementation;
physical SD2IEC saving was not tested here.

`tools/qualify_krill_save.py` is an explicitly injected native routine fixture,
not game play or naturally earned name entry. It boots BASIC from the selected
device, uses private formatted media, writes two distinct valid score tables,
checks poisoned readback and the media bytes, and verifies full ZP/page/flag
preservation. Canonical production receipts are under `analysis/krill-save/`.
The earlier eight-case aggregate is `analysis/krill-save/production-final-summary.json`:
native 1541 devices 8/9, native 1571/1581, native NTSC, KERNAL device 9,
and protected native/KERNAL device 9. Every case performs two distinct saves
with the same 3495-byte overlay before the STOP-vector fix, and asserts A/C/Z
consistency. These older component receipts do not qualify the new 3514-byte
overlay. Declared paired snapshot traces are under
`analysis/krill-save/game-kernal9-debug-{unmasked2,masked2,correct-stop}/`;
they isolate the STOP fault and are separate from complete game qualification.
`analysis/krill-save/stop-vector-causality.json` asserts the three-way result.
The focused current-plugin regression is
`analysis/krill-save/v04-final-kernal-badstop9/proof.json`: two exact mode-zero
saves from device 9, with deliberately installed `$F6E1` STOP, A/C/Z checks,
and restoration of the complete original ZP and `$0200..$03FF` (including that
STOP vector). Its emitted saver hash is the current 3514-byte plugin above.

Complete v04 game/caller/cartridge save qualification is recorded in
`tests/krill-v04-saves-01/SUMMARY.json`, bound to disk SHA256
`8ce3b285e201ea5192dba586a81a0a9e2c538239f8e005f6761951ef1b1f5d2f`.
All seven cases pass: native devices 8/9, KERNAL device 9, AR6 native/KERNAL,
protected native media with visible failure/acknowledgment, and a fresh AR6
coldboot loading the actual newly saved score file. Each SAVE fixture invokes
the real game caller with an explicitly injected valid name/body and caller
frame; it is not a naturally earned score. SAVE cases continue through the
original return, restart the first level with exact resources and sample play.
All owned emulator processes close normally and the supplied image is unchanged.
Menu/reset qualification remains a separate release gate.

The supplied-Python portable AR6 save/cold-reload case also passed. A portable
plain KERNAL device-9 observation initially exceeded the harness's 35-second
host deadline after successful SAVE and exact readback, while reloading high
core `01`. Replaying that captured state without changing CPU/RAM/STOP completed
in another 9.984 host seconds, with exact high core and retained score bytes:
`analysis/krill-save/portable-kernal9-failure-unchanged-replay/report.json`.
The harness now allows 120 host seconds for that complete caller observation;
its byte, disk, error-UI and continuation assertions are unchanged. This is a
test-host timing allowance, not a game change or loader speed measurement.
Ordinary write-protected-media failure is tested; unplugged drives, damaged
media and arbitrary missing preallocated files are not certified as bounded.

The earlier failed prototype folders remain diagnostic history. Wrong-character
filename prototypes were adapter engineering failures and are excluded from
compatibility results. No other Katakis crack, trainer or game patch was used.
