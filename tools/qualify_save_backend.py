"""Native backend save/readback fixture, explicitly distinct from gameplay.

Tests the current hash-bound backend with writable/read-only media and optional
active Action Replay. All injected test code and data are declared in evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import time

from qualify_combined_loader import build_fixture, read_disk, run, ACME, VICE
from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys

ROOT = Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, required=True)
    parser.add_argument('--device', type=int, choices=[8, 9], default=8)
    parser.add_argument('--passive', type=int, choices=[8, 9])
    parser.add_argument('--write-protect', action='store_true')
    parser.add_argument('--kernal', action='store_true')
    parser.add_argument('--cartridge', type=Path)
    args = parser.parse_args()
    folder = args.folder.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    built = build_fixture(folder)
    backend, names = built['backend_names'], built['symbols']
    source = f'''!cpu 6510
*=$2200
ReadBack
    sei
    lda #$35
    sta $01
    lda #$1f
    jsr ${backend['OpenFile']:04x}
    lda ${backend['fileOpen']:04x}
    beq Failed
    ldx #0
ReadLoop
    jsr ${backend['GetByte']:04x}
    sta $3000,x
    inx
    cpx #$f3
    bne ReadLoop
    lda #$42
    sta ${names['FixtureStatus']:04x}
Done
    jmp Done
Failed
    lda #$e1
    sta ${names['FixtureStatus']:04x}
FailureLoop
    jmp FailureLoop
'''
    build = built['folder']
    (build / 'readback.asm').write_text(source)
    run([ACME, '-f', 'plain', '-o', 'readback.bin', '-l', 'readback.lbl', 'readback.asm'], build)
    syms = {key: int(value, 16) for key, value in re.findall(
        r'^\s*(\w+)\s*=\s*\$([0-9a-fA-F]+)', (build / 'readback.lbl').read_text(), re.M)}
    media = folder / 'working.d64'
    shutil.copyfile(built['disk'], media)
    before = media.read_bytes()
    before_files = read_disk(before)
    save_bytes = b'\x0f\x67' + built['saved_hi']
    report = {'scope': 'Native backend save/readback fixture; test code and patterns are deliberately injected, no game executes',
              'device': args.device, 'passive_device': args.passive,
              'write_protected': args.write_protect, 'force_kernal': args.kernal,
              'backend_sha256': built['manifest']['backend']['backend_sha256'],
              'fixture_sha256': sha(built['fixture']),
              'readback_fixture_sha256': sha((build / 'readback.bin').read_bytes()),
              'disk_sha256_before': sha(before), 'status': 'running', 'events': [], 'inputs': []}
    cli = ['-drive8type', '0', '-drive9type', '0', f'-drive{args.device}type', '1541',
           f'-drive{args.device}truedrive']
    if args.passive:
        cli += [f'-drive{args.passive}type', '1541', f'-drive{args.passive}truedrive']
    if args.write_protect:
        cli += [f'-attach{args.device}ro']
    cli += [f'-{args.device}', str(media), '+autostart-handle-tde']
    if args.cartridge:
        cli += ['-cartcrt', str(args.cartridge.resolve())]
        report['cartridge'] = {'path': str(args.cartridge.resolve()), 'sha256': sha(args.cartridge.read_bytes())}
    vice = HiddenViceBinary(VICE, folder / 'vice.log', extra_cli=cli)

    def save():
        (folder / 'result.json').write_text(json.dumps(report, indent=2) + '\n')

    def capture(label):
        memory = vice.memory(0, 65535, 'ram')
        (folder / (label + '.bin')).write_bytes(memory)
        vice.snapshot(folder / (label + '.vsf'))
        vice.screenshot(folder / (label + '.png'))
        report['events'].append({'label': label, 'registers': vice.registers(), 'ram_sha256': sha(memory)})
        save()
        return memory

    try:
        with vice:
            if args.cartridge:
                vice.request(0xaa)
                time.sleep(1)
                capture('cartridge-menu')
                report['inputs'].append(set_keys(vice, folder, 'install-fastload', ['F7']))
                vice.request(0xaa)
                time.sleep(.5)
                capture('fastload-installed')
                report['inputs'].append(set_keys(vice, folder, 'release-fastload', []))
                vice.request(0xaa)
                time.sleep(.5)
                capture('cartridge-basic')
            else:
                vice.resume_until(0xa474, 30)
            vice.key_buffer(f'LOAD"DEVICE",{args.device},1\rRUN\r'.encode())
            vice.resume_until(0x2000, 45)
            assert vice.memory(0xba, 0xba)[0] == args.device
            vice.write(0x2000, built['fixture'])
            vice.write(0x2200, (build / 'readback.bin').read_bytes())
            vice.write(0x6500, built['resident'])
            vice.write(backend['InitLoader'], built['init'])
            vice.write(names['FixtureForceKernal'], bytes([int(args.kernal)]))
            vice.set_registers(PC=names['FixtureInit'])
            vice.resume_until(names['FixtureInitDone'], 30)
            initial = capture('backend-initialized')
            assert initial[names['FixtureMode']] == (0 if args.kernal else 255)
            vice.write(0x670d, save_bytes)
            vice.set_registers(PC=names['FixtureSave'])
            started = time.monotonic()
            vice.resume_until(names['FixtureSaveDone'], 25)
            capture('save-host-returned')
            vice.set_registers(PC=syms['ReadBack'])
            stopped = vice.resume_until_any([syms['Done'], syms['FailureLoop']], 25)
            final = capture('readback-complete')
            expected = before_files['1F'] if args.write_protect else save_bytes
            report['checks'] = {'save_host_returned': True,
                                'readback_completed': stopped == syms['Done'],
                                'readback_exact_expected': final[0x3000:0x30f3] == expected,
                                'write_result_matches_requested': final[0x3000:0x30f3] == save_bytes,
                                'boot_device_retained': final[backend['GameBootDevice']] == args.device}
            report['save_and_readback_seconds'] = time.monotonic() - started
            report['native_complete'] = True
    except BaseException as error:
        report['error'] = repr(error)
        report['status'] = 'fail'
        if vice.sock:
            try:
                capture('failure')
            except BaseException as secondary:
                report['capture_error'] = repr(secondary)
    finally:
        report['closure'] = vice.close()
        after = media.read_bytes()
        report['disk_sha256_after'] = sha(after)
        if report.get('native_complete'):
            after_files = read_disk(after)
            expected = before_files['1F'] if args.write_protect else save_bytes
            checks = report['checks']
            checks['disk_file_exact_expected'] = after_files['1F'] == expected
            checks['all_other_files_unchanged'] = all(after_files.get(key) == value for key, value in before_files.items() if key != '1F')
            checks['process_closed'] = report['closure']['process_closed']
            checks['disk_unchanged_when_write_protected'] = not args.write_protect or before == after
            tests = {key: value for key, value in checks.items() if key != 'write_result_matches_requested'}
            report['status'] = 'pass' if all(tests.values()) else 'fail'
        save()
        print(json.dumps(report, indent=2), flush=True)
    if report['status'] != 'pass':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
