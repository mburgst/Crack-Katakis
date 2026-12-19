"""Independent native device/cartridge observations of a built Katakis disk.

Never rebuilds or patches the game. Uses a private disk copy, natural keyboard
and joystick input, and retained RAM/snapshot/screenshots for assertions.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import time

from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys
from build_loader_probe import symbols
from qualify_combined_loader import read_disk
from backend_contract import BackendContract

ROOT = Path(__file__).resolve().parents[1]
VICE = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')
# Stock serial SAVE, verification, and the complete high-core reload already
# take about 29 host seconds on this workstation. Allow slower/concurrent hosts;
# this is an observation deadline, never a loader performance measurement.
SAVE_CALLER_TIMEOUT = 120


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, default=ROOT / 'build/game/katakis-auto.d64')
    parser.add_argument('--manifest', type=Path,
                        help='Frozen build manifest; defaults to manifest-auto.json beside the input disk')
    parser.add_argument('--folder', type=Path, required=True)
    parser.add_argument('--device', type=int, choices=[8, 9, 10, 11], default=8)
    parser.add_argument('--passive', type=int, choices=[8, 9, 10, 11])
    parser.add_argument('--cartridge', type=Path)
    parser.add_argument('--startup-only', action='store_true')
    parser.add_argument('--expect-mode', choices=['fast', 'kernal'], default='fast')
    parser.add_argument('--settings', default='')
    parser.add_argument('--save-observe', action='store_true')
    parser.add_argument('--save-fixture', action='store_true',
                        help='Explicitly invoke actual game saver with a valid distinct name pattern, then restart game')
    parser.add_argument('--write-protect', action='store_true')
    parser.add_argument('--save-error-ui', action='store_true',
                        help='Capture failure overlay and acknowledge it with a fresh joystick-port-2 fire')
    parser.add_argument('--expected-highscore-file', type=Path,
                        help='Assert this complete address-tagged high-score file was loaded at actual game entry')
    parser.add_argument('--drive-type', choices=['1541', '1571'], default='1541')
    args = parser.parse_args()
    manifest_path = args.manifest or args.image.parent / 'manifest-auto.json'
    manifest = json.loads(manifest_path.read_text())
    high_resource = next(row for row in manifest['resources'] if row['role'] == 'game-core-high')
    high_source = ROOT / high_resource['source']
    assert sha(high_source) == high_resource['patched_prg_sha256'], 'Expected high-core source does not match frozen manifest'
    game_build = high_source.parent.parent
    image_hash = sha(args.image)
    if args.expected_highscore_file:
        frozen_disk = manifest_path.parent / Path(manifest['disk']).name
        assert sha(frozen_disk) == manifest['disk_sha256']
        frozen_files = read_disk(frozen_disk.read_bytes())
        saved_files = read_disk(args.image.read_bytes())
        assert frozen_files.keys() == saved_files.keys()
        assert all(saved_files[key] == value for key, value in frozen_files.items() if key != '1F')
        assert saved_files['1F'] == args.expected_highscore_file.read_bytes()
    else:
        assert image_hash == manifest['disk_sha256'], 'Input disk does not match frozen manifest'
    folder = args.folder.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    media = folder / 'working-copy.d64'
    shutil.copyfile(args.image, media)
    report = {'image': str(args.image.resolve()), 'image_sha256': image_hash,
              'build_manifest': str(manifest_path.resolve()),
              'build_manifest_sha256': sha(manifest_path),
              'frozen_image_sha256': manifest['disk_sha256'],
              'high_core_source': str(high_source.resolve()),
              'high_core_source_sha256': sha(high_source),
              'device': args.device, 'passive_device': args.passive,
              'drive_type': args.drive_type, 'expected_mode': args.expect_mode,
              'settings': args.settings, 'events': [], 'inputs': [],
              'status': 'running', 'game_memory_writes': False,
              'game_register_writes': False}
    cli = ['-drive8type', '0', '-drive9type', '0', '-drive10type', '0',
           '-drive11type', '0', f'-drive{args.device}type', args.drive_type,
           f'-drive{args.device}truedrive', f'-{args.device}', str(media),
           '+autostart-handle-tde']
    if args.passive:
        cli += [f'-drive{args.passive}type', '1541', f'-drive{args.passive}truedrive']
    if args.write_protect:
        cli += [f'-attach{args.device}ro']
    if args.cartridge:
        cli += ['-cartcrt', str(args.cartridge.resolve())]
        report['cartridge'] = {'path': str(args.cartridge.resolve()),
                               'sha256': sha(args.cartridge)}
    backend = manifest.get('backend', {}).get('symbols') or symbols(ROOT / 'build/game-backend/backend.sym')
    contract = BackendContract(manifest,backend)
    report['backend_contract'] = contract.describe()
    frontend = manifest.get('frontend', {}).get('symbols') or symbols(ROOT / 'build/frontend/frontend.sym')
    vice = HiddenViceBinary(VICE, folder / 'vice.log', extra_cli=cli)

    def save():
        (folder / 'result.json').write_text(json.dumps(report, indent=2) + '\n')

    def resource(name, value):
        key = name.encode()
        vice.request(0x52, bytes([1, len(key)]) + key + b'\4' + struct.pack('<I', value))

    def capture(label):
        ram = vice.memory(0, 65535, 'ram')
        registers = vice.registers()
        (folder / (label + '.bin')).write_bytes(ram)
        vice.snapshot(folder / (label + '.vsf'))
        vice.screenshot(folder / (label + '.png'))
        report['events'].append({'label': label, 'registers': registers,
                                  'ram_sha256': hashlib.sha256(ram).hexdigest(),
                                  'kernal_load_vector': f'${int.from_bytes(ram[0x330:0x332], "little"):04x}',
                                  'kernal_save_vector': f'${int.from_bytes(ram[0x332:0x334], "little"):04x}'})
        save()
        print(label, hex(registers['PC']), flush=True)
        return ram

    def until(address, label, timeout=90):
        vice.resume_until(address, timeout)
        return capture(label)

    def keys(tag, names):
        report['inputs'].append(set_keys(vice, folder, tag, names))

    try:
        vice.__enter__()
        if args.startup_only:
            vice.request(0xaa)
            time.sleep(2)
            capture('cartridge-startup')
            report['status'] = 'startup observation only'
            return
        if args.cartridge:
            vice.request(0xaa)
            time.sleep(2)
            capture('cartridge-menu')
            keys('install-cartridge-fastload', ['F7'])
            vice.request(0xaa)
            time.sleep(.5)
            capture('cartridge-fastload-installed')
            keys('release-cartridge-fastload', [])
            vice.request(0xaa)
            time.sleep(.5)
            capture('basic-ready')
        else:
            until(0xa474, 'basic-ready', 30)
        vice.key_buffer(f'LOAD"*",{args.device},1\rRUN\r'.encode())
        until(frontend['FrontendWait'], 'frontend')
        for index, key in enumerate(args.settings):
            keys(f'option-{index}', [key])
            until(frontend['FrontendRender'], f'option-{index}-changed')
            keys(f'option-{index}-release', [])
            until(frontend['FrontendWait'], f'option-{index}-ready')
        keys('frontend-start', ['RETURN'])
        until(frontend['FrontendStartGame'], 'frontend-accepted')
        keys('frontend-release', [])
        until(0xc77a, 'original-intro')
        resource('JoyPort1Device', 37)
        vice.joystick(0, 239)
        report['inputs'].append({'port': 1, 'action': 'fire'})
        # The disposable boot/menu code can move or be overwritten by the
        # intro. Observe the resident handoff that survives both architectures.
        until(0x64c7, 'original-intro-return')
        vice.joystick(0, 255)
        resource('JoyPort1Device', 0)
        entry = until(0x899, 'game-entry')
        expected = high_source.read_bytes()
        base = int.from_bytes(expected[:2], 'little')
        report['high_core_exact'] = entry[base:base + len(expected) - 2] == expected[2:]
        runtime_check = contract.check(entry,args.expect_mode,args.device)
        report['backend_mode'] = runtime_check['actual_mode']
        report['backend_runtime'] = runtime_check
        report['boot_device_retained'] = entry[backend['GameBootDevice']] == args.device
        assert report['high_core_exact']
        assert report['boot_device_retained']
        if args.expected_highscore_file:
            expected_highscore = args.expected_highscore_file.read_bytes()
            assert len(expected_highscore) == 243
            report['startup_highscore'] = {
                'expected_file': str(args.expected_highscore_file.resolve()),
                'expected_file_sha256': hashlib.sha256(expected_highscore).hexdigest(),
                'actual_loaded_exact': entry[0x670d:0x6800] == expected_highscore}
            assert report['startup_highscore']['actual_loaded_exact']
        if args.save_fixture:
            until(0x6d1d, 'title-before-save')
            vice.set_registers(PC=0x6ebb)
            until(0x6f34, 'original-highscore-panel', 30)
            report['game_memory_writes'] = True
            report['game_register_writes'] = True
            report['scope'] = 'Actual game boot/controls with explicitly declared high-score memory and PC fixture; not a naturally earned score'
            before_files = read_disk(media.read_bytes())
            pattern = bytearray(entry[0x670f:0x6800])
            pattern[4:14] = bytes([3, 15, 4, 5, 24, 32, 19, 1, 22, 5])  # screen codes: CODEX SAVE
            expected_save = b'\x0f\x67' + pattern
            vice.write(0x670f, pattern)
            caller_sp = vice.registers()['SP']
            assert caller_sp >= 2
            # Reproduce the original JSR $71c7 at $6f39. The original $72d2
            # intentionally discards that frame before returning to the title.
            vice.write(0x100 + caller_sp - 1, b'\x3b\x6f')
            vice.set_registers(SP=caller_sp - 2, PC=0x7271)
            started = time.monotonic()
            overlay = None
            if args.save_error_ui:
                overlay = symbols(game_build / 'save-error.sym')
                resource('JoyPort2Device', 37)
                vice.joystick(1, 255)
                stopped = vice.resume_until_any([0x72d2, overlay['ErrorPress']], SAVE_CALLER_TIMEOUT)
                assert stopped == overlay['ErrorPress'], 'Protected save did not display its error overlay'
                # Screen stores precede VIC scanout. Let the existing native
                # wait loop render before capturing visible UI evidence.
                # Every instruction takes at least two CPU cycles. Executing
                # 65535 native instructions therefore spans over six PAL
                # fields, including a complete VIC scanout of this message.
                vice.run_instructions(65535)
                shown = capture('save-error-message')
                text = bytes([19, 1, 22, 5, 32, 6, 1, 9, 12, 5, 4, 32,
                              16, 18, 5, 19, 19, 32, 6, 9, 18, 5])
                assert shown[0xcca9:0xcca9 + len(text)] == text
                report['save_error_ui'] = {'message_screen_codes_exact': True,
                                           'native_instructions_before_capture': 65535,
                                           'minimum_native_cpu_cycles': 131070,
                                           'minimum_pal_fields': 6,
                                           'released_before_fresh_fire': True}
                vice.joystick(1, 239)
                report['inputs'].append({'port': 2, 'action': 'fresh fire after release', 'value': 239})
                saved = until(0x72d2, 'actual-saver-returned', 15)
                vice.joystick(1, 255)
                resource('JoyPort2Device', 0)
            else:
                saved = until(0x72d2, 'actual-saver-returned', SAVE_CALLER_TIMEOUT)
            border = vice.memory(0xd020, 0xd020, 'io')[0] & 15
            status = saved[contract.save_result_address]
            report['save_fixture'] = {
                'injected_memory': '$670f-$67ff, valid high-score body with distinct top name',
                'explicit_entry_pc': '$7271', 'stop_before_original_stack_exit': '$72d2',
                'declared_caller_frame': '$6f3b, matching original JSR at $6f39',
                'caller_sp_before_fixture': caller_sp,
                'save_status_65fc': status, 'border': border,
                'result_matches_media': (status != 0) == args.write_protect,
                'failure_feedback_verified': not args.write_protect or args.save_error_ui or border == 2,
                'highscore_source_unchanged': saved[0x670d:0x6800] == expected_save,
                'elapsed_seconds': time.monotonic() - started,
                'expected_file_sha256': hashlib.sha256(expected_save).hexdigest()}
            assert report['save_fixture']['result_matches_media']
            assert report['save_fixture']['failure_feedback_verified']
            assert report['save_fixture']['highscore_source_unchanged']
            # The title's natural return frame remains on the stack. The
            # original $72d2 removes it and returns to the normal title path.
            report['save_fixture']['post_save_continuation'] = 'Natural original $72d2 continuation; no further PC changes'
        until(0x6d1d, 'title')
        keys('one-player', ['F1'])
        until(0x8f0, 'one-player-selected')
        keys('one-player-release', [])
        ram = until(0x923, 'level01-loaded')
        catalog = json.loads((ROOT / 'analysis/resource-extraction/catalog.json').read_text())['resources']
        checks = []
        for role in ('level01-main', 'level01-companion'):
            row = next(row for row in catalog if row['role'] == role)
            raw = Path(row['output']).read_bytes()
            base = int.from_bytes(raw[:2], 'little')
            checks.append({'role': role, 'exact': ram[base:base + len(raw) - 2] == raw[2:]})
        report['level01_resource_checks'] = checks
        assert all(row['exact'] for row in checks)
        for index in range(3):
            vice.request(0xaa)
            time.sleep(1)
            capture(f'gameplay-{index:02}')
        report['status'] = 'first level byte exact; native gameplay sampled'
        if args.save_observe:
            until(0x7261, 'highscore-save-prompt', 120)
            keys('save-highscore', ['F1'])
            until(0x7271, 'save-entered', 30)
            keys('save-release', [])
            until(0x72d2, 'save-returned', 45)
            report['save_returned'] = True
            report['status'] += '; high-score save returned'
    except BaseException as error:
        report['error'] = repr(error)
        report['status'] = 'failed or incomplete'
        if vice.sock:
            try:
                capture('failure')
            except BaseException as second:
                report['capture_error'] = repr(second)
        raise
    finally:
        report['closure'] = vice.close()
        report['input_image_unchanged'] = sha(args.image) == report['image_sha256']
        report['working_copy_sha256_after'] = sha(media)
        if report.get('save_fixture'):
            after_files = read_disk(media.read_bytes())
            expected_file = before_files['1F'] if args.write_protect else bytes(expected_save)
            report['save_fixture']['disk_file_exact'] = after_files.get('1F') == expected_file
            report['save_fixture']['all_other_files_unchanged'] = all(after_files.get(key) == value for key, value in before_files.items() if key != '1F')
            report['save_fixture']['disk_unchanged_when_protected'] = not args.write_protect or report['working_copy_sha256_after'] == report['image_sha256']
        save()
    if report.get('save_fixture'):
        checks = report['save_fixture']
        if not all(checks[key] for key in ('disk_file_exact', 'all_other_files_unchanged',
                                          'disk_unchanged_when_protected')):
            raise SystemExit('On-disk save fixture verification failed')


if __name__ == '__main__':
    main()
