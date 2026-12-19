# Ending exit controls

Version 0.4.2 lets **Space, joystick-port-1 fire, or joystick-port-2 fire**
leave the original ending's final screen and return to the trainer menu.
The presentation already supports the same three controls from v0.4.1.
Ending artwork, credits, animation, timing helpers and the cached-menu return
remain unchanged. The original level-triggered behavior is retained: a held
button can finish the ending when its final input wait is reached.

The patch changes the five-byte poll at `$83AB` to call a nine-byte helper in
dead restart code at `$83E7`. It reads CIA1 PA4/PB4 and writes no CIA, VIC, SID
or zero-page register. The original final SEI at `$7E7A`, incoming jump,
branch at `$83B0`, cached return at `$83B2/$83B5` and NTSC helper at `$8407`
remain unchanged. No release guard is added. The final screen intentionally
has interrupts disabled, as in the original.

The helper adds 20 CPU cycles per busy poll. It preserves X, Y, stack balance
and C/I/D/V flags and uses no additional allocated RAM. The code derives from
authenticated original ending bytes and our existing original-derived return
patches; no outside Katakis crack supplies implementation.

## Evidence

- `analysis/ending-controls-cpu/proof.json`: 65,700 emitted-code fixture cases,
  including every pair of port-pin values and the original held-input entry.
  Reproducer `analysis/ending-controls-cpu.py` uses `py65`; its exact baseline
  snapshot is also supplied.
- `analysis/ending-controls-v042-final-diff.json`: only the ending input bytes
  and the necessary packed-source pointer in low core/bootstrap change.
  Twenty-six other resources, all runtime components, intro controls and the
  packed menu cache stay byte-identical. Every DOS file keeps its sector chain.
- `analysis/ending-controls-v042-cache-cpu.json`: the actual resident decoder
  restores the new ending container and cached menu exactly, with state guards.
- `tests/ending-controls-v042-final-02/SUMMARY.json`: fresh native keyboard and
  joystick cases, including return to the cached trainer, unchanged settings,
  scores/device, and no return disk requests. This is separate from the older
  v0.4 full matrix and v0.4.1 intro matrix; their original hashes remain explicit.

The actual level-12 route legitimately sets the existing SessionCheated flag
at `$65FA` when trainer F1 completes the level. Its full ending-entry value
must survive the return. CIA1 PRB can also differ from a fresh preview while
DDRB is zero; the tests compare each route's own saved latches, rather than
assuming the menu-preview latch value applies to a completed game.

The disk still has 32 DOS files, using 653 blocks with 11 free. The portable
`RUN_ENDING_CONTROL_TEST.cmd` repeats the native ending tests using an external
VICE installation. VICE is not included. Physical hardware remains unverified.
