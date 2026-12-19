# Frozen v02 natural multiplayer observations

Image: `build/frozen-v02/katakis-auto.d64`.
SHA-256: `298e9b5c440727fd2f107c5ae57fee22d9d6e5efa4d99ab7dad151df74af8831`.

Both runs use fresh private D64 copies, actual BASIC LOAD/RUN, RETURN in the
default frontend, the original intro and its port-1 fire input, then the original
title's F3 or F5 key. No game RAM or CPU register is written by the harness.
Keyboard input changes only VICE's KEYBOARD snapshot module. All thirteen
$65F2-$65FE trainer/option bytes are zero in every captured sample.

| Mode | Observed result |
|---|---|
| F3 alternating | Player 1 naturally loses a ship; lives become P1=2/P2=3 and current player becomes 1. At native $291E, the selector returns A=3, exactly P2's $2905 counter. After the real $0CD5 renderer, $CF76/$CF77 are $2F/$32, displaying 03. The subsequent screen visibly announces PLAYER 2. |
| F5 teamwork | The original title selects mode $80 with current player 0. Exact level-1 resources load and the first stage runs with three lives. The gameplay screenshot was reviewed. |

The high core matches the built resource before its first title instruction.
Both level-1 main and companion payloads match the acquired original exactly.
Both owned VICE processes exit cleanly without a forced kill. Source and working
D64 hashes remain exactly the frozen hash above.

Evidence:

- `native/frozen-v02-f3-natural-01/probe.json`, `player2-life-selector-result.bin`,
  `player2-hud-rendered.png`, and `free-play-05.png`.
- `native/frozen-v02-f5-natural-01/probe.json` and `free-play-05.png`.
- Both folders retain RAM, screenshots, snapshots, input records and the build
  metadata used by the harness.

Reproduce with `tools/probe_multiplayer.py --image <frozen D64> --frontend
--mode F3|F5 --folder <new evidence folder>`. Sampling switches to normal
100-percent emulation speed after the first resource load.

This proves a natural first-stage alternating handoff and P2 lives display,
plus teamwork startup. It does not establish a complete P2 stage, ending,
both-player highscore entry, collected-gear transition, NTSC behavior or physical
hardware compatibility. Those remain separate qualification scopes.

Equivalent earlier v01 observations remain preserved under
`native/frozen-v01-f3-natural-01` and `native/frozen-v01-f5-natural-01`. The v02
run resolves its expected high-core bytes and boot/frontend metadata from the
adjacent frozen manifest; it does not compare against old v01 build artifacts.
