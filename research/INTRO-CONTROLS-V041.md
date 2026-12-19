# Rainbow Arts presentation exit controls

The v0.4.1 patch supports **Space**, **joystick-port-1 fire**, and
**joystick-port-2 fire** in the original presentation. Select SHOW in the
trainer and press Return to play it. The trainer's Return control and the
original title's mode-selection keys are unchanged.

Space already worked through the original keyboard matrix. The new helper
adds port-2 fire while retaining that Space/port-1 path. It reads CIA1 PA4 and
PB4 without writing any CIA register, interrupt control, VIC register or SID
register. This avoids changing output latches when a joystick button is held.

The original poll at source `$B2C9` / runtime `$C77A` now calls a nine-byte
helper in the already removed original loader at `$A2E2`. Its original branch
and raster-aligned cleanup remain at `$C77F` and `$C781`. X, Y, stack balance,
CPU port and C/I/D/V flags are preserved. There is no extra allocated RAM.
The helper adds 20 CPU cycles to the busy poll; it does not mask interrupts.

`src/fixes/intro_controls.py` derives the change from authenticated original
bytes, checks the copy mapping and old-loader-removal preconditions, and emits
an ordered patch recipe. No outside Katakis crack supplies implementation.

## Validation and scope

`analysis/intro-controls-cpu/proof.json` records 65,699 emitted-code cases:
every pair of port pin values, CPU flag combinations, individual keys,
joystick directions and all fire combinations. The reproducer is
`analysis/intro-controls-cpu.py`. This CPU fixture is separate from native
input testing and requires the Python `py65` package. The portable native test
uses the supplied Python standard library and an external VICE installation.

`tools/qualify_intro_controls.py` uses real BASIC loading, trainer input,
emulated keyboard-matrix/joystick input and the original title's F1 path.
Its seven-case matrix covers PAL Space/P1/P2, NTSC Space/P2, KERNAL device 9
with passive device 8, and a freshly derived 1581 D81. Each case rejects
neutral, unrelated-key and direction-only input, observes original IRQ/VIC
activity, then checks an exact first-level pair and continued gameplay.
SID writes are observed rather than required: the presentation IRQ updates
sprites and scrolling, and has no continuous SID-player call.

`analysis/intro-controls-v041-final-diff.json` compares the new media with the
qualified v0.4 image. Twenty-six other resource streams are byte-identical.
The low core and bootstrap update only the intro's packed-source pointer;
their executable code is unchanged. Frontend, loader, trainers, saver, ending
bundle, all auxiliary payloads and every DOS file's sector chain are unchanged.
The D64 still uses 653 file blocks and leaves 11 free.

The full 29-case v0.4 qualification and its timing reports remain tied to
their original image digest. They are inherited evidence, not relabeled as
fresh v0.4.1 runs. Fresh targeted results are in
`tests/intro-controls-v041-final/SUMMARY.json`; the release qualification lists
their exact digest and report hashes. Physical hardware remains unverified.
