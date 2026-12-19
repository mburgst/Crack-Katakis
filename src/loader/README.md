# Isolated Covert Bitops backend

This folder implements a device-preserving API and standalone qualification probe. It does not patch or run Katakis. The upstream loader is pinned at `a844829c0154dd6ba753ff9ab117ea2ae18cd5e9` under `tools/vendor/covert-bitops-v3` and is assembled unchanged with DASM v2.20.17. Only a generated copy of `config.s` changes `INCLUDESAVE` (default 0).

API:

- `BackendInit`: A is boot device 8 through 11; carry clear enables normal detection, carry set forces KERNAL safe mode. Other device values default to 8. Initializes `$BA` and stores the chosen device.
- `BackendLoadPrg`: A is the numerical file ID; its two hexadecimal digits name the file. Loads to the two-byte address in the file header. Carry clear means success, carry set means file not found.
- `BackendLoadRaw`: A is file ID, X/Y are destination low/high. Every file byte is data. Same carry result.

The adapter restores `$BA` to the captured boot device before every load. Upstream register, zero-page, buffer and banking clobbers still apply. Game-state preservation is the caller's responsibility. This probe uses no saving and does not test SD2IEC firmware, physical drives, NTSC game behavior or Katakis integration.

With `INCLUDESAVE=0`, exact assembled sizes are 179 bytes for the low-level core, 194 including sprite helpers and mode variables, 52 for raw/PRG high-level loading and 41 for this adapter. Thus core plus high-level routines total 246 bytes. Buffer/helper storage is another 256 bytes at `$0200` by default; reserve all twelve configured zero-page bytes. The disposable initialization is separate from these totals.

Run from the project directory:

```powershell
python tools/build_loader_probe.py
python tools/build_loader_probe.py --test --run-id my-unique-run
```

Optional `--include-save 1` measures the upstream save-capable build. `--case` can select one or more named cases. The build checks pinned tool and upstream hashes, emits reproducible PRGs/D64s, and records symbols and file hashes under `tests/probe-loader/build`. The original upstream license is in its README and source files.

Each native test actually issues BASIC `LOAD"PROBE",device,1` followed by `RUN`, with true-drive 1541 emulation. The probe loads a 4,099-byte PRG payload and 321-byte raw payload, checks that an absent file returns an error, and exposes its chosen mode. The monitor compares every loaded byte and both captured/current device variables. Native RAM, screenshot, emulator state, command-line/lifecycle journal and result JSON are retained for each case. The owned hidden VICE process is closed on success or failure.

The seven cases cover device 8; device 9 with passive drive 8; device 8 with passive drive 9; devices 10 and 11; forced KERNAL on 8; and forced KERNAL on 9 with passive drive 8. These observations establish only those tested emulator configurations.
