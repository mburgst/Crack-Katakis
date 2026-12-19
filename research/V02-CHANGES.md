# Katakis v0.2 changes and tester notes

This build continues exclusively from the acquired Rainbow Arts Katakis original.
No Denaris resources or another group's patches, trainers or game assets are used.
The earlier v0.1 archives remain rollback copies.

New independent trainer controls are S, start with the original base satellite at
each spawn, and B, defeat a boss after one accepted projectile hit at its original
weak point. Both require the trainer master. Maximum Gear takes priority over the
base satellite, Keep retains stronger collected gear, and an invulnerable boss
phase or a missed shot remains ineffective. Original explosions/completion still
run. F3's immediate boss defeat remains a separate hotkey.

The menu now shows all ten scores with V and offers a confirmed reset with R/Y.
Reset restores the original Chris Huelsbeck dedication/default table, writes file
1F to the actual boot device and verifies every byte. A failed write retains the
previous scores and reports failure; an already-default table avoids a needless
write. N cancels. These are independent controls, rather than copied reference
menu implementations.

E plays the original ending. After its final sequence, port-2 fire returns to the
options menu with selections retained. The complete untrained low core is reloaded
before each start, then only the selected aids are applied. This is necessary for
turning an aid or the master off after returning from the ending. Original intro,
all12 original levels, the ending and both original multiplayer modes remain.

The original ending waits for raster283, which an NTSC C64 never reaches. An
ending-local adapter keeps PAL's original constants and selects raster250 only
when the loader's existing NTSC flag is nonzero. No resident state is added and
the original game remains field-driven: NTSC runs about19.36% faster in real time.
The return adapter restores the NTSC loader's ZP transfer-delay constant after the
ending has used that byte. Repeated loader installation resets its mode counter
so AUTO and forced KERNAL retain their documented values.

Covert Bitops v3.06 with Dali035 remains the delivered game backend. AUTO retains
its SD2IEC ELoad path, explicit KERNAL loading is available, and loading/saving
preserve the actual boot device including9. See the measured three-loader report
`benchmarks/COMPARISON.md`. Its alternate loaders are native fixtures using the
same frozen dataset; they are not qualified replacements inside this game.

Every start restores235 pristine fast-runtime bytes from unused disposable menu
space before installing the selected mode. Covert's KERNAL installation replaces
that runtime in-place; merely choosing AUTO again previously changed the mode
flag while leaving slow routines installed. The reproduced old path still read a
file header, so it is a selection/performance defect rather than a demonstrated
hang. Real KERNAL play through level12, ending, menu return and AUTO restart now
selects actual FastOpen and loads exact level1 on PAL8, PAL9 and NTSC. The restore
excludes the boot-device byte and every trainer flag.

The full disk is631 file blocks with33 free on a conventional35-track D64. A
file-identical D81 is included. VICE binaries, ROM distribution and VICE source
archives are absent; portable tests use an external installation.

`QUALIFICATION.json` pins the disk and passing evidence. Trainer-driven level
progression is separate from natural untrained play. Score fixtures deliberately
provide a valid score/caller. Physical C64/drives/SD2IEC firmware, cartridge
freeze/resume and1581 saving need buddy tests. Walker-bullet and literal fresh-game
checkpoint-inheritance reports remain unconfirmed; no speculative patch is added.
