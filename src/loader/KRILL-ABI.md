# Krill/Dali production adapter

Loader by Krill (copyright2022 Gunnar Ruthenberg). Matching integrated Dali/ZX0
decoder by Tobias Bindhammer; the bundled compressor uses Salvador by Emmanuel
Marty. Pristine generic sources and licenses remain in the existing r194 vendor
tree. No outside Katakis crack, game patch, trainer or asset is an input.

`tools/build_krill_backend.py` creates `build/krill-game-backend/backend.json`.
Use every explicit segment PRG, never a diagnostic flat image across its gaps.
The build keeps upstream pristine and applies the author's two2024 drive fixes
only to generated work copies. Its second link is checked to leave every
runtime fragment byte-identical after embedding the reinstall templates.

| Entry or state | Address | Contract |
|---|---:|---|
| InitLoader |9000|C0 detects native support; C1 chooses standard KERNAL without uploading drive code. ReturnsC0, port35, IRQ disabled.|
| BackendLoadRaw |65E3|A=fileID00..20; ordinary PRG header supplies destination; C0 success/C1 error, AX/Y clobbered.|
| BackendLoadPacked |65E6|A=fileID00..20; matching old-Dali in-place PRG; C0 success/C1 error, AX/Y clobbered.|
| loaderMode / ntscFlag / boot device |65E9 /65EA /65EB|ModeFF native,00 KERNAL. Video flag0 PAL/nonzero NTSC. Actual boot device survives reinstall.|
| Packed payload address table |0ABC /0ADD|33 low bytes and33 high bytes; fill from each file's two-byte PRG loading address.|
| Filename / fileID scratch |66FF /6702|Two uppercase ASCII hex characters plus zero; descriptor state only.|
| GameLoaderFailure |65EC|Bounded caller policy decides whether to enter this border error loop.|

The real dispatch JMP operands at65E3 and65E6 distinguish installed native and
KERNAL paths; the manifest supplies exact signatures. Mode descriptors alone do
not prove selection. Do not call the file vectors before the first InitLoader.
The memory-only entry is usable before installation when the source is already
loaded and the table/font/native code have been seeded.

| Permanent fragment | Span | Bytes |
|---|---|---:|
| Native raw/streaming driver |6600..66FE|255|
| Memory entry |6500..6511|18|
| Dali Elias helper |6512..6536|37|
| Main integrated Dali |6188..626E|231|
| AID/KERNAL adapters and real vectors |6537..65E8|178|
| Metadata, flags and failure/IRQ stubs |65E9..65FF|23|

The decompressor uses the proved dead one-side prompt font. All other game data,
the original checkpoint table,65F2..65FE options and670D..67FF scores retain
their established allocation. Krill ownsE0..EF while active. The caller preserves
game ZP and suspends/guards IRQ/NMI. Standard KERNAL loads also clobber ordinary
KERNAL scratch, including0200..03FF; preserving that live state is a caller job.

Init restores all five code fragments from its disposable template image and
then selects both real vectors. It leaves metadata/options/drive untouched until
setting mode/video itself. Native installer9100..AC53 must execute with BASIC
off and KERNAL on (port36). Complete Init plus templates endsAFCF. Stock KERNAL
can load the packed initializer before the first install, then MemoryOnlyDecomp
at the exported symbol can unpack it with BASIC off. Init is disposable after
return and must be reloaded before reinstalling.

Before any reinstall or forced KERNAL selection, the initializer releases the
serial bus and waits for both clock and data to return high. A 1541 uninstall
also seeks track18 and resets the drive; the wait therefore allows16 bounded
counter rounds rather than the premature one-round timeout caught in the first
repeat fixture. The final initializer passes AUTO,KERNAL,AUTO,AUTO,KERNAL,AUTO
histories on drive8 and on drive9 with a passive drive8, with exact decoded intro
bytes after every selection. These are component fixtures, not whole-game gates.

The generic loader's large built-in bytewise KERNAL fallback is disabled for
RAM size. The compact adapter instead calls the installed standard KERNAL LOAD
hook, preserving cartridge/JiffyDOS routing. It loads an ordinary packed PRG at
its exact in-place address, then calls the matching memory decoder. During that
memory call only, pollblock's first two bytes becomeSEC/RTS and are restored to
their exact nativeA9/03 prefix afterward. This prevents polling the drive while
decoding bytes already loaded. No EOF status is reclassified as success.

Native requests stream directly into each file's original in-place allocation;
they do not stage a complete compressed level over live game RAM. Low02 is
special: raw-load its separately relocated non-in-place data at6800, back up the
current231-byte font code, decode the untrained core using the UI's separate
decoder, restore the exact font code, then load/reinstall1C. The remaining tail,
native driver and adapters lie above the low core's6500 exclusive end.

The old r194 Dali format differs from Dali035. Packed PRGs begin with their
loading address followed by the destination high byte, low byte and bitstream.
Use `build/krill-dali-tool/dali-krill-r194.exe`; do not feed035 streams to this
decoder. The root build owns final file packing and the33-entry address table.

The standalone fixture `tools/probe_krill_backend.py` explicitly injects/calls
these routines and verifies every resource byte. Its results are component
evidence, distinct from native input-driven game, saving and physical SD2IEC
qualification. Native and KERNAL cartridge savers are separate transient code.
