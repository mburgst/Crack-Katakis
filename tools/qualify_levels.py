"""Native trainer-driven loading progression through all 12 levels and ending.

Actual BASIC LOAD, frontend input, original intro fire, title F1 and trainer F1
are used. No C64 memory/register injection or synthetic game calls are made.
This proves the integrated transition/loading path, not natural boss victories.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import time

from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys
from build_loader_probe import C1541, symbols

ROOT = Path(__file__).resolve().parents[1]
VICE = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def prepared_inputs(image, manifest_path):
    """Pin originals and reconstruct each candidate from its ordered patch log."""
    raw_manifest = manifest_path.read_bytes()
    manifest = json.loads(raw_manifest)
    assert sha(image.read_bytes()) == manifest['disk_sha256'], 'Image does not match build manifest'
    catalog = json.loads((ROOT / 'analysis/resource-extraction/catalog.json').read_text())
    originals = {r['role']: r for r in catalog['resources']}
    pinned = {}
    for entry in manifest['resources']:
        role = entry['role']
        row = originals[role]
        original_path = Path(row['output'])
        original = original_path.read_bytes()
        assert sha(original) == row['prg_sha256'] == entry['original_prg_sha256']
        address = int.from_bytes(original[:2], 'little')
        expected = bytearray(original[2:])
        patches = []
        for patch in manifest['patches']:
            if patch['role'] != role:
                continue
            at = int(patch['address'].replace('$', ''), 16) - address
            before = bytes.fromhex(patch['before_hex'])
            after = bytes.fromhex(patch['after_hex'])
            assert expected[at:at+len(before)] == before, (role, patch['address'])
            expected[at:at+len(after)] = after
            patches.append(patch)
        # Reconstruct independently from immutable originals and frozen patch
        # log; build/game may be concurrently cleaned for a reproducibility run.
        candidate = original[:2] + expected
        assert sha(candidate) == entry['patched_prg_sha256']
        assert candidate == original[:2] + expected, f'Candidate patch log is incomplete for {role}'
        pinned[role] = {'address': address, 'original': original[2:], 'expected': bytes(expected),
                        'catalog_path': str(original_path), 'catalog_prg_sha256': sha(original),
                        'candidate_prg_sha256': sha(candidate), 'patches': patches}
    low = pinned['game-core-low']
    at = 0xbf0 - low['address']
    assert low['expected'][at:at+13] == low['original'][at:at+13], (
        'Compiled payload overwrites live $0BF0 or the $0BF1-$0BFC checkpoint table')
    return manifest, raw_manifest, pinned


def comparison(role, ram, pinned):
    source = pinned[role]
    start = source['address']
    expected = source['expected']
    actual = ram[start:start+len(expected)]
    differences = [{'address': f'${start+n:04x}', 'expected': old, 'actual': new}
                   for n, (old, new) in enumerate(zip(expected, actual)) if old != new]
    return {'role': role, 'load_address': f'${start:04x}', 'payload_bytes': len(expected),
            'matches_catalog_original': actual == source['original'],
            'matches_candidate_expected': actual == expected,
            'catalog_prg_sha256': source['catalog_prg_sha256'],
            'expected_payload_sha256': sha(expected), 'actual_payload_sha256': sha(actual),
            'documented_resource_patches': source['patches'],
            'live_mutation_allowlist': [], 'different_bytes': len(differences),
            'first_differences': differences[:64]}


def prepare_media(image, folder, manifest, drive_type):
    """Use an isolated copy; derive a 1581 D81 from exact pinned DOS file bytes."""
    source = folder / ('working-copy.d64' if drive_type != 1581 else 'source-copy.d64')
    shutil.copyfile(image, source)
    assert sha(source.read_bytes()) == manifest['disk_sha256']
    if drive_type != 1581:
        return source, {'kind': 'exact D64 copy', 'sha256': sha(source.read_bytes())}
    disk_resources = manifest['resources'] + manifest.get('auxiliary_resources', [])
    names = [manifest.get('boot_filename', 'KATAKIS').lower()] + [f'{r["id"]:02x}' for r in disk_resources if not r.get('embedded')] + ['1f']
    extracted = folder / 'd81-input-files'
    checked = folder / 'd81-readback-files'
    extracted.mkdir()
    checked.mkdir()

    def run(arguments, log):
        result = subprocess.run([str(C1541), *map(str, arguments)], capture_output=True,
                                text=True, timeout=60)
        (folder / log).write_text(result.stdout + result.stderr)
        assert result.returncode == 0, result.stdout + result.stderr

    read = ['-attach', source]
    for name in names:
        read += ['-read', name, extracted / (name + '.prg')]
    run(read, 'd81-extract.log')
    media = folder / 'working-copy.d81'
    write = ['-format', 'katakis,ka', 'd81', media]
    for name in names:
        write += ['-write', extracted / (name + '.prg'), name]
    run(write, 'd81-build.log')
    read = ['-attach', media]
    for name in names:
        read += ['-read', name, checked / (name + '.prg')]
    run(read, 'd81-readback.log')
    files = []
    for name in names:
        before = (extracted / (name + '.prg')).read_bytes()
        assert (checked / (name + '.prg')).read_bytes() == before, name
        files.append({'name': name, 'bytes': len(before), 'sha256': sha(before), 'readback_exact': True})
    assert files[0]['sha256'] == manifest['boot_prg_sha256']
    for row in disk_resources:
        if not row.get('embedded'):
            assert sha((extracted / f'{row["id"]:02x}.prg').read_bytes()) == row['packed_sha256']
    return media, {'kind': 'D81 derived only from pinned D64 DOS files',
                   'source_d64_sha256': sha(source.read_bytes()), 'sha256': sha(media.read_bytes()),
                   'c1541_sha256': sha(C1541.read_bytes()), 'all_file_bytes_readback_exact': True, 'files': files}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, default=ROOT / 'build/game/katakis-auto.d64')
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--folder', type=Path, required=True)
    parser.add_argument('--device', type=int, choices=range(8, 12), default=8)
    parser.add_argument('--drive-type', type=int, choices=(1541, 1571, 1581), default=1541)
    parser.add_argument('--passive', type=int, choices=range(8, 12))
    parser.add_argument('--kernal', action='store_true', help='Select KERNAL through actual frontend key 8')
    parser.add_argument('--ntsc', action='store_true', help='Run native NTSC timing; original game speed remains field-driven')
    parser.add_argument('--ready-frames', type=int, default=1500)
    parser.add_argument('--ending-seconds', type=int, default=3)
    parser.add_argument('--snapshots', action='store_true', help='Also retain full snapshots at observations')
    args = parser.parse_args()
    assert args.passive != args.device, 'Passive and selected device must differ'
    assert 1 <= args.ending_seconds <= 30 and args.ready_frames > 0
    image = args.image.resolve()
    manifest_path = args.manifest or image.parent / ('manifest-kernal.json' if 'kernal' in image.stem else 'manifest-auto.json')
    manifest, manifest_bytes, pinned = prepared_inputs(image, manifest_path)
    frontend = manifest.get('frontend', {}).get('symbols') or symbols(ROOT / 'build/frontend/frontend.sym')
    trainer = manifest.get('trainer', {}).get('symbols') or symbols(ROOT / 'build/trainers/runtime.sym')
    # Resident handoff entered by BootAfterIntro. It remains present in the
    # frozen low core after the disposable control/intro code has been replaced.
    intro_return = 0x64c7
    boot_device = manifest['backend']['symbols']['GameBootDevice']
    folder = args.folder.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    media, media_receipt = prepare_media(image, folder, manifest, args.drive_type)
    (folder / 'build-manifest.json').write_bytes(manifest_bytes)
    report = {'scope': 'Native trainer-driven single-player progression: all twelve loads and ending; not a natural playthrough',
              'image': str(image), 'image_sha256': sha(image.read_bytes()), 'device': args.device,
              'drive_type': args.drive_type, 'media': media_receipt,'video_standard':'NTSC' if args.ntsc else 'PAL',
              'passive_device': args.passive, 'frontend_kernal_selected': args.kernal,
              'manifest_sha256': sha(manifest_bytes), 'verifier_sha256': sha(Path(__file__).read_bytes()),
              'game_memory_writes': False, 'game_register_writes': False,
              'synthetic_game_routine_calls': False,
              'input_method': 'KERNAL queued BASIC LOAD/RUN; snapshot KEYBOARD1.1 CIA matrix keys; intro joystick API',
              'events': [], 'inputs': [], 'levels': [], 'status': 'running'}
    cli = ['-drive8type', '0', '-drive9type', '0', '-drive10type', '0', '-drive11type', '0',
           f'-drive{args.device}type', str(args.drive_type), f'-drive{args.device}truedrive',
           f'-{args.device}', str(media), '+autostart-handle-tde']
    if args.passive:
        cli += [f'-drive{args.passive}type', '1541', f'-drive{args.passive}truedrive']
    if args.ntsc:cli += ['-ntsc']
    vice = HiddenViceBinary(VICE, folder / 'vice.log', extra_cli=cli)

    def save():
        (folder / 'qualification.json').write_text(json.dumps(report, indent=2) + '\n')

    def resource(name, value):
        key = name.encode()
        vice.request(0x52, bytes([1, len(key)]) + key + b'\4' + struct.pack('<I', value))

    def input_keys(tag, names=()):
        report['inputs'].append(set_keys(vice, folder, tag, names))

    def capture(label, ram=None):
        if ram is None:
            ram = vice.memory(0, 65535, 'ram')
        registers = vice.registers()
        (folder / (label + '.bin')).write_bytes(ram)
        if args.snapshots:
            vice.snapshot(folder / (label + '.vsf'))
        vice.screenshot(folder / (label + '.png'))
        event = {'label': label, 'registers': registers, 'ram_sha256': sha(ram),
                 'level_index': ram[0x200], 'transition': ram[0x232], 'dead': ram[0x236],
                 'master': ram[0x65f2], 'session_cheated': ram[0x65fa],
                 'boot_device': ram[boot_device]}
        report['events'].append(event)
        save()
        print(label, f'PC=${registers["PC"]:04X}', flush=True)
        return ram

    def until(address, label=None, timeout=120):
        vice.resume_until(address, timeout=timeout)
        return capture(label) if label else vice.memory(0, 65535, 'ram')

    def frontend_choice(digit, tag):
        input_keys(tag + '-down', [digit])
        vice.resume_until(frontend['FrontendRender'], timeout=20)
        input_keys(tag + '-up')
        # Let the original IRQ keyboard scanner observe the release; this also
        # prevents same-key repetition from the KERNAL debounce state.
        vice.request(0xaa)
        time.sleep(.04)
        vice.registers()
        vice.resume_until(frontend['FrontendWait'], timeout=20)

    def ready(level):
        for frame in range(args.ready_frames):
            vice.resume_until(0x0f41, timeout=30)
            ram = vice.memory(0, 65535, 'ram')
            assert ram[0x200] == level - 1, ('Unexpected level before input', level, ram[0x200])
            if ram[0x1319] == 0x80 and ram[0x236] == 0 and ram[0x232] == 0 and ram[0xbf0] == 0:
                assert ram[0x65f2] == 1 and ram[boot_device] == args.device
                return capture(f'level{level:02}-ready', ram), frame + 1
        raise TimeoutError(f'Level {level} never reached a live original gameplay frame')

    try:
        vice.__enter__()
        for name in ('JoyPort1Device', 'JoyPort2Device'):
            resource(name, 0)
        vice.resume_until(0xa474, timeout=30)
        vice.key_buffer(f'LOAD"*",{args.device},1\rRUN\r'.encode())
        report['inputs'].append({'method': 'KERNAL queue', 'text': f'LOAD"*",{args.device},1 / RUN'})
        until(frontend['FrontendWait'], 'frontend-defaults')
        assert vice.memory(0x65f2, 0x65fe, 'ram') == bytes(13)
        frontend_choice('1', 'frontend-master')
        if args.kernal:
            frontend_choice('8', 'frontend-kernal')
        options = list(vice.memory(0x65f2, 0x65fe, 'ram'))
        assert options[0] == 1 and options[5] == 0 and options[12] == 0
        assert options[11] == int(args.kernal)
        report['frontend_settings'] = options
        capture('frontend-selected')
        input_keys('frontend-return-down', ['RETURN'])
        vice.resume_until(frontend['FrontendStartGame'], timeout=20)
        input_keys('frontend-return-up')
        until(0xc77a, 'intro-wait')
        resource('JoyPort1Device', 37)
        vice.joystick(0, 239)
        report['inputs'].append({'method': 'joystick', 'port': 1, 'fire_value': 239})
        until(intro_return, 'intro-return')
        vice.joystick(0, 255)
        resource('JoyPort1Device', 0)
        report['inputs'].append({'method': 'joystick', 'port': 1, 'release_value': 255,
                                 'script_device_disabled_after_release': True})
        entry = until(0x899, 'game-entry')
        high = comparison('game-core-high', entry, pinned)
        report['high_core_before_first_instruction'] = high
        assert high['matches_candidate_expected'], 'High core mismatch before title'
        until(0x6d1d, 'title')
        input_keys('title-F1-down', ['F1'])
        until(0x8f0, 'single-player-selected')
        input_keys('title-F1-up')

        for level in range(1, 13):
            load_stop = 0x923 if level == 1 else 0xb2a
            ram = until(load_stop, f'level{level:02}-loaded')
            assert ram[0x200] == level - 1 and ram[boot_device] == args.device
            pair = [comparison(f'level{level:02}-{part}', ram, pinned) for part in ('main', 'companion')]
            row = {'level': level, 'load_stop': f'${load_stop:04x}', 'resources': pair,
                   'boot_device_preserved': True}
            report['levels'].append(row)
            save()
            assert all(item['matches_candidate_expected'] for item in pair), f'Level {level} resource mismatch'
            low = pinned['game-core-low']
            at = 0xbf1 - low['address']
            assert ram[0xbf1:0xbfd] == low['original'][at:at+12], 'Original checkpoint table was corrupted'
            row['original_checkpoint_table_intact'] = True
            gameplay, frames = ready(level)
            row['frames_until_live_gameplay'] = frames
            row['live_gameplay_observed'] = True
            input_keys(f'level{level:02}-F1-down', ['F1'])
            until(trainer['SkipLevel'], f'level{level:02}-skip-accepted', timeout=30)
            input_keys(f'level{level:02}-F1-up')
            row['skip_via_actual_keyboard_and_controller'] = True
            # The helper calls the original completion commit. Observe it before
            # the original scheduler performs the next load or ending load.
            until(0x5f0b, f'level{level:02}-original-completion')
            row['original_completion_commit_observed'] = True
            save()

        ending_ram = until(0xab9, 'ending-loaded')
        report['ending'] = comparison('ending', ending_ram, pinned)
        assert ending_ram[0x200] == 0xd3 and ending_ram[boot_device] == args.device
        assert report['ending']['matches_candidate_expected'], 'Ending resource mismatch'
        until(0x73f9, 'ending-entry')
        # Original ending scrolls text from a backing buffer, one character
        # row every 24 raster IRQs. Gate on native progress and visible screen
        # contents instead of assuming a fixed wall-clock delay is sufficient.
        until(0x7e73, 'ending-text-wait')
        d018 = vice.memory(0xd018, 0xd018, 'io')[0]
        dd00 = vice.memory(0xdd00, 0xdd00, 'io')[0]
        screen = (3 - (dd00 & 3)) * 0x4000 + ((d018 >> 4) & 15) * 0x400
        def screen_character(value):
            value &= 127
            return chr(value + 64) if value < 32 else chr(value) if value < 96 else '.'
        for text_step in range(93):
            vice.resume_until(0x7ef1, timeout=30)
            content = ''.join(screen_character(v) for v in vice.memory(screen, screen+999, 'ram'))
            if 'THANKS TO YOUR BRAVE FIGHTING' in content and 'THE END' in content:
                break
        else:
            raise AssertionError('Original ending did not present its expected text')
        for _ in range(3):
            vice.resume_until(0x7ef1, timeout=30)
        vice.resume_until(0x7e7e, timeout=15)
        vice.resume_until(0x7e7e, timeout=15)
        vice.resume_until(0x7e73, timeout=15)
        text_ram = capture('ending-visible')
        content = ''.join(screen_character(v) for v in text_ram[screen:screen+1000])
        assert 'THANKS TO YOUR BRAVE FIGHTING' in content and 'THE END' in content
        (folder / 'ending-visible.txt').write_text('\n'.join(content[n:n+40] for n in range(0,1000,40)) + '\n')
        report['ending_visible_text_verified'] = True
        report['ending_text_gate'] = {'screen_address': f'${screen:04x}',
            'native_scroll_events_until_expected_text': text_step+1,
            'additional_scroll_rows_before_capture': 3, 'original_irq_fields_after_copy': 2,
            'text_counter_7ce6_at_capture': text_ram[0x7ce6],
            'expected_text_present_in_actual_screen_ram': True}
        for second in range(args.ending_seconds):
            vice.request(0xaa)
            time.sleep(1)
            capture(f'ending-running-{second+1:02}')
        report['all_12_levels_and_ending_loaded_exactly'] = True
        report['all_12_transitions_used_keyboard_F1_and_original_commit'] = True
        report['ending_native_execution_sampled'] = True
        report['status'] = 'pass'
    except BaseException as error:
        report['status'] = 'fail'
        report['error'] = repr(error)
        if vice.sock:
            try:
                capture('failure')
            except BaseException as extra:
                report['failure_capture_error'] = repr(extra)
        raise
    finally:
        report['closure'] = vice.close()
        report['input_image_unchanged'] = sha(image.read_bytes()) == report['image_sha256']
        report['working_copy_sha256_after'] = sha(media.read_bytes())
        report['original_catalog_sources_unchanged'] = all(
            sha(Path(source['catalog_path']).read_bytes()) == source['catalog_prg_sha256']
            for source in pinned.values())
        save()
        (folder / 'qualify_levels-source.py').write_bytes(Path(__file__).read_bytes())
    print(json.dumps({'status': report['status'], 'levels': len(report['levels']),
                      'device': args.device, 'passive': args.passive,
                      'all_12_levels_and_ending_loaded_exactly': report.get('all_12_levels_and_ending_loaded_exactly', False)}, indent=2))


if __name__ == '__main__':
    main()
