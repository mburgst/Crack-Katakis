"""Observe the frozen save-error snapshot after actual VIC scanout.

The original fixture stopped at ErrorPress immediately after writing the screen.
This restores that complete VICE snapshot, executes the existing wait loop,
captures the screen after scanout, then acknowledges it with native joystick
input. No game RAM/registers are injected by this follow-up.
"""
import hashlib
import json
from pathlib import Path
import time

from hidden_vice import HiddenViceBinary


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'analysis/native/frozen-v01-save-protected-01'
OUTPUT = ROOT / 'analysis/native/frozen-v01-save-error-scanout-01'
VICE = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')


def main():
    OUTPUT.mkdir(parents=True, exist_ok=False)
    report = {'source_snapshot': str(SOURCE / 'save-error-message.vsf'),
              'source_snapshot_sha256': hashlib.sha256((SOURCE / 'save-error-message.vsf').read_bytes()).hexdigest(),
              'game_memory_writes': False, 'game_register_writes': False,
              'scope': 'Restored actual frozen-disk save-error wait snapshot; native scanout and joystick acknowledgement'}
    vice = HiddenViceBinary(VICE, OUTPUT / 'vice.log')
    try:
        vice.__enter__()
        vice.restore(SOURCE / 'save-error-message.vsf')
        vice.joystick(1, 255)
        vice.request(0xaa)
        time.sleep(.2)
        report['loop_registers'] = vice.registers()
        ram = vice.memory(0, 65535, 'ram')
        (OUTPUT / 'error-after-scanout.bin').write_bytes(ram)
        vice.snapshot(OUTPUT / 'error-after-scanout.vsf')
        vice.screenshot(OUTPUT / 'error-after-scanout.png')
        report['screen_codes'] = list(ram[0xcca9:0xccbf])
        report['color_values'] = list(vice.memory(0xd8a9, 0xd8be, 'io'))
        vice.joystick(1, 239)
        vice.resume_until(0x72d2, 10)
        vice.joystick(1, 255)
        report['acknowledgement_returned_72d2'] = True
        vice.resume_until(0x6d1d, 15)
        report['natural_title_continuation'] = True
        vice.screenshot(OUTPUT / 'title-after-ack.png')
        report['status'] = 'passed'
    finally:
        report['closure'] = vice.close()
        (OUTPUT / 'result.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
