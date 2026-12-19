"""Portable native-emulator checks for the Katakis buddy handoff.

Uses the unchanged qualified harnesses from the delivered source ZIP. Expected
resources are reconstructed from the original PRGs and the frozen patch log in
a new private directory. Source media, the archive and archived reports are
never changed. Runtime tests require only Python's standard library and VICE.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import shutil
import struct
import sys
import traceback
import zlib
from zipfile import ZipFile

# Explicit insertion also works with an isolated embedded-Python ._pth file.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from vice_location import locate_vice

PACK = Path(__file__).resolve().parents[1]
CASES = ('quick', 'levels8', 'levels9', 'kernal8', 'kernal9', '1581',
         'hotkeys', 'multiplayer-f3', 'multiplayer-f5', 'save', 'protected-save', 'matrix',
         'ar6-save', 'ar6-kernal-save', 'ar6-reload', 'menu-features', 'menu-reset',
         'menu-reset-protected', 'menu-ntsc', 'menu-switch', 'menu-matrix')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def relative(value):
    name = str(value).replace('\\', '/')
    result = PurePosixPath(name)
    if result.is_absolute() or ':' in name or '..' in result.parts:
        raise ValueError('Expected a relative bundle path: ' + name)
    return Path(*result.parts)


def bundle_default(directory, suffix, fallback):
    """Resolve delivered artifact names from CONTENTS instead of a version pin."""
    contents_path = PACK / 'CONTENTS.json'
    if contents_path.is_file():
        contents = json.loads(contents_path.read_text())
        matches = [row['path'] for row in contents['files']
                   if PurePosixPath(str(row['path']).replace('\\', '/')).parent.as_posix() == directory
                   and row['path'].endswith(suffix)]
        if len(matches) != 1:
            raise ValueError(f'Expected one {directory} artifact ending {suffix} in CONTENTS.json')
        return PACK / relative(matches[0])
    return PACK / fallback


def verify_bundle_bindings(paths):
    """Validate selected bundled files; explicit external inputs use their manifest."""
    contents_path = PACK / 'CONTENTS.json'
    if not contents_path.is_file():
        return None
    contents = json.loads(contents_path.read_text())
    rows = {str(relative(row['path'])).replace('\\', '/'): row for row in contents['files']}
    image_digest = None
    for kind, path in paths.items():
        try:
            name = path.relative_to(PACK.resolve()).as_posix()
        except ValueError:
            continue
        row = rows.get(name)
        if row is None:
            raise ValueError('Selected bundle input is absent from CONTENTS.json: ' + name)
        digest = sha(path.read_bytes())
        if path.stat().st_size != row['bytes'] or digest != row['sha256']:
            raise ValueError('Selected bundle input differs from CONTENTS.json: ' + name)
        if kind == 'image':
            if digest != contents['disk_sha256']:
                raise ValueError('Selected D64 differs from CONTENTS.json disk_sha256')
            image_digest = digest
    return image_digest


def original_relative(value):
    name = str(value).replace('\\', '/')
    marker = 'analysis/resource-extraction/'
    if marker not in name:
        raise ValueError('Original resource is outside the captured source tree: ' + name)
    return relative(marker + name.split(marker, 1)[1])


def write_symbols(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(f'{name} {value:04x} \n' for name, value in sorted(values.items())), encoding='ascii')


def symbol_values(path):
    # Same accepted DASM symbol representation as the original harness helper.
    import re
    result = {}
    for line in path.read_text().splitlines():
        match = re.match(r'^(\w+)\s+([0-9a-fA-F]{4})\s*', line)
        if match:
            result[match[1]] = int(match[2], 16)
    return result


def screenshot_png_stdlib(self,path):
    """Encode the same VICE pixels/palette as the original Pillow helper."""
    body=self.request(0x84,b'\1\0',timeout=30)
    field_length=struct.unpack_from('<I',body)[0]
    dw,dh,xo,yo,iw,ih=struct.unpack_from('<HHHHHH',body,4)
    length=struct.unpack_from('<I',body,field_length)[0]
    pixels=body[field_length+4:field_length+4+length]
    if len(pixels)!=dw*dh:raise RuntimeError('VICE display size mismatch')
    palette=self.request(0x91,b'\1')
    count=struct.unpack_from('<H',palette)[0]
    offset=2;colors=[]
    for _ in range(count):
        size=palette[offset]
        colors.append(palette[offset+1:offset+4])
        offset+=size+1
    colors += [bytes(3)]*(256-len(colors))
    raw=b''.join(b'\0'+b''.join(colors[p] for p in pixels[y*dw:(y+1)*dw]) for y in range(dh))
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',dw,dh,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw,6))+chunk(b'IEND',b'')
    Path(path).write_bytes(png)
    return {'width':dw,'height':dh,'inner':[xo,yo,iw,ih]}


def prepare(source_zip, image, manifest_path, boot_symbols, workspace, expected_disk_sha256=None):
    """Stage verified expectations without following saved workstation paths."""
    source_bytes, image_bytes, manifest_bytes = source_zip.read_bytes(), image.read_bytes(), manifest_path.read_bytes()
    original_manifest = json.loads(manifest_bytes)
    image_digest = sha(image_bytes)
    if image_digest != original_manifest['disk_sha256']:
        raise ValueError('Input disk differs from its pinned build manifest')
    if expected_disk_sha256 is not None and image_digest != expected_disk_sha256:
        raise ValueError('Input disk differs from the supplied bundle receipt')
    manifest = copy.deepcopy(original_manifest)
    project = workspace / 'project'
    project.mkdir()
    with ZipFile(source_zip) as source:
        corrupt = source.testzip()
        if corrupt:
            raise ValueError('Source ZIP CRC failure: ' + corrupt)
        names = source.namelist()
        if any('research/references/' in n.replace('\\', '/') for n in names):
            raise ValueError('External reference media is not a test input')
        for name in names:
            rel = relative(name)
            if rel.parts[0] == 'tools' and rel.suffix == '.py':
                target = project / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read(name))
        catalog = json.loads(source.read('analysis/resource-extraction/catalog.json'))
        originals = {}
        for row in catalog['resources']:
            rel = original_relative(row['output'])
            raw = source.read(rel.as_posix())
            if sha(raw) != row['prg_sha256']:
                raise ValueError('Original PRG hash failed: ' + row['role'])
            target = project / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            row['output'] = str(target.resolve())
            originals[row['role']] = raw
        # The menu verifier compares real score rows against this authenticated
        # original score PRG, also used by the source build. Supply its historical
        # read-only alias without relying on the author's absolute capture paths.
        highscore_name = 'analysis/vice-original-side1/files/01-HI.prg'
        if highscore_name in names:
            highscore = source.read(highscore_name)
            if len(highscore) != 243 or highscore[:2] != b'\x0f\x67':
                raise ValueError('Original score PRG shape differs')
            for name in (highscore_name, 'analysis/raw-captures/side1-verified/files/01-HI.prg'):
                target = project / relative(name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(highscore)
    expected = []
    for row in manifest['resources']:
        raw = originals[row['role']]
        if sha(raw) != row['original_prg_sha256']:
            raise ValueError('Catalog/manifest source mismatch: ' + row['role'])
        base = int.from_bytes(raw[:2], 'little')
        payload = bytearray(raw[2:])
        for patch in manifest['patches']:
            if patch['role'] != row['role']:
                continue
            at = int(patch['address'].replace('$', ''), 16) - base
            before, after = bytes.fromhex(patch['before_hex']), bytes.fromhex(patch['after_hex'])
            if at < 0 or payload[at:at + len(before)] != before:
                raise ValueError('Ordered patch precondition failed: ' + str(patch))
            payload[at:at + len(after)] = after
        patched = raw[:2] + payload
        if sha(patched) != row['patched_prg_sha256']:
            raise ValueError('Reconstructed candidate hash failed: ' + row['role'])
        rel = relative(row['source'])
        target = project / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(patched)
        row['source'] = rel.as_posix()
        if 'packed' in row:
            row['packed'] = relative(row['packed']).as_posix()
        expected.append(dict(role=row['role'],original_prg_sha256=sha(raw),patched_prg_sha256=sha(patched)))
    (project / 'analysis/resource-extraction/catalog.json').write_text(json.dumps(catalog, indent=2) + '\n')
    high = next(row for row in manifest['resources'] if row['role'] == 'game-core-high')
    game_build = (project / high['source']).parent.parent
    symbols = symbol_values(boot_symbols)
    if symbols.get('BootStart') != 0x80d:
        raise ValueError('Boot symbol file lacks the fixed SYS2061 entry')
    if manifest.get('buffered_low_core_restore'):
        low = next(row for row in manifest['resources'] if row['role'] == 'game-core-low')
        auxiliaries = {row['role']: row for row in manifest['auxiliary_resources']}
        if (manifest.get('embedded_low_core') or low.get('embedded')
                or not 0x80d < symbols.get('BootCodeEnd', 0) <= 0x819
                or manifest['frontend']['symbols'].get('FrontendReenter') != 0xc003
                or auxiliaries.get('loader-init', {}).get('destination') != '$9000'
                or auxiliaries.get('menu-overlay', {}).get('destination') != '$c000'):
            raise ValueError('Boot/manifest does not describe the buffered low-core/menu-overlay architecture')
    shutil.copyfile(boot_symbols, game_build / 'boot-code.sym')
    # probe_game historically reads build/game; provide this metadata alias
    # without altering either its code or its expected high-core source.
    legacy = project / 'build/game'
    legacy.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(boot_symbols, legacy / 'boot-code.sym')
    write_symbols(project / 'build/frontend/frontend.sym', manifest['frontend']['symbols'])
    write_symbols(project / 'build/game-backend/backend.sym', manifest['backend']['symbols'])
    write_symbols(project / 'build/trainers/runtime.sym', manifest['trainer']['symbols'])
    overlay = next(row for row in manifest['auxiliary_resources'] if row['role'] == 'save-error-overlay')
    write_symbols(game_build / 'save-error.sym', overlay['symbols'])
    frozen = project / 'build/frozen'
    frozen.mkdir(parents=True)
    staged_image = frozen / 'katakis-auto.d64'
    staged_image.write_bytes(image_bytes)
    manifest['disk'] = 'build/frozen/katakis-auto.d64'
    staged_manifest = frozen / 'manifest-auto.json'
    staged_manifest.write_text(json.dumps(manifest, indent=2) + '\n')
    receipt = dict(image_sha256=sha(image_bytes),source_archive_sha256=sha(source_bytes),
                   original_manifest_sha256=sha(manifest_bytes),relocated_manifest_sha256=sha(staged_manifest.read_bytes()),
                   boot_symbols_sha256=sha(boot_symbols.read_bytes()),originals_and_patches=expected,
                   relocation='Only local metadata paths changed; expected PRGs reconstructed from original PRGs and frozen patch log',
                   game_image_modified=False)
    (workspace / 'INPUTS.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return project, staged_image, staged_manifest, receipt


def run_case(case, project, image, manifest, folder, vice, cartridge, device, passive, kernal,
             expected_highscore=None):
    if case in ('levels8', 'levels9', 'kernal8', 'kernal9', '1581'):
        name = 'qualify_levels'
        arguments = ['--image', str(image), '--manifest', str(manifest), '--folder', str(folder)]
        if case.endswith('9'):
            arguments += ['--device', '9', '--passive', '8']
        if case.startswith('kernal'):
            arguments += ['--kernal']
        if case == '1581':
            arguments += ['--drive-type', '1581']
    elif case.startswith('menu-'):
        name = 'qualify_menu_features'
        scenario = {'menu-features': 'view-cancel-ending', 'menu-ntsc': 'view-cancel-ending',
                    'menu-reset': 'reset', 'menu-reset-protected': 'reset-protected',
                    'menu-switch':'kernal-to-auto'}[case]
        arguments = ['--image', str(image), '--manifest', str(manifest), '--folder', str(folder),
                     '--scenario', scenario, '--device', str(device or 8),
                     '--machine', 'ntsc' if case == 'menu-ntsc' else 'pal','--vice',str(vice)]
        if passive:
            arguments += ['--passive', str(passive)]
    elif case.startswith('multiplayer-'):
        name = 'probe_multiplayer'
        arguments = ['--image', str(image), '--manifest', str(manifest), '--folder', str(folder), '--frontend',
                     '--mode', case.rsplit('-', 1)[1].upper(), '--timeout', '90']
    elif case in ('save', 'protected-save', 'reload') or cartridge:
        name = 'qualify_game_devices'
        arguments = ['--image', str(image), '--manifest', str(manifest), '--folder', str(folder),
                     '--device', str(device or 8), '--expect-mode', 'kernal' if kernal else 'fast']
        if kernal:
            arguments += ['--settings', '8']
        if passive:
            arguments += ['--passive', str(passive)]
        if case in ('save', 'protected-save'):
            arguments += ['--save-fixture']
        if case == 'protected-save':
            arguments += ['--write-protect', '--save-error-ui']
        if cartridge:
            arguments += ['--cartridge', str(cartridge)]
        if expected_highscore:
            arguments += ['--expected-highscore-file', str(expected_highscore)]
    else:
        name = 'probe_game'
        arguments = ['--image', str(image), '--folder', str(folder), '--device', str(device or 8)]
        if passive:
            arguments += ['--passive', str(passive)]
        if case == 'hotkeys':
            arguments += ['--settings', '123', '--hotkeys']
        elif kernal:
            arguments += ['--settings', '8']
    tools_dir = project / 'tools'
    sys.path.insert(0, str(tools_dir))  # Also works with embedded Python ._pth isolation.
    module_path = tools_dir / (name + '.py')
    spec = importlib.util.spec_from_file_location('buddy_' + name, module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # The original helper lazily imports Pillow only for PNG serialization.
    # Replace that serialization adapter, never emulator data or test gates.
    sys.modules['vice_binary'].ViceBinary.screenshot=screenshot_png_stdlib
    module.VICE = vice
    if hasattr(module, 'C1541'):
        module.C1541 = vice.with_name('c1541.exe' if vice.suffix.lower() == '.exe' else 'c1541')
    previous = sys.argv
    try:
        sys.argv = [str(module_path), *arguments]
        module.main()
    finally:
        sys.argv = previous
        sys.path.remove(str(tools_dir))
    reports = [folder / n for n in ('qualification.json', 'result.json', 'probe.json') if (folder / n).exists()]
    if len(reports) != 1:
        raise RuntimeError('Expected one harness report in ' + str(folder))
    report = json.loads(reports[0].read_text())
    closed = report.get('closure', {}).get('process_closed')
    unchanged = report.get('input_image_unchanged', report.get('source_image_unchanged'))
    if not closed or not unchanged or report.get('error'):
        raise RuntimeError('Harness did not finish cleanly: ' + str(reports[0]))
    if case in ('levels8', 'levels9', 'kernal8', 'kernal9', '1581'):
        if report['status'] != 'pass' or not report.get('ending_visible_text_verified'):
            raise RuntimeError('All-level/visible-ending gate did not pass')
    if case.startswith('menu-') and (report['status'] != 'pass' or not all(report['checks'].values())):
        raise RuntimeError('Menu/score/ending gates did not pass')
    return dict(case=case,status='pass',evidence=str(reports[0]),native_status=report['status'],
                owned_process_closed=True,source_image_unchanged=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', type=str.lower, choices=CASES, default='quick')
    parser.add_argument('--source-zip', type=Path, default=bundle_default('source', '-sources.zip', 'source/Katakis_Ultimate_v0.2-sources.zip'))
    parser.add_argument('--image', type=Path, default=bundle_default('media', '.d64', 'media/Katakis_Ultimate_v0.2-preview.d64'))
    parser.add_argument('--manifest', type=Path, default=PACK / 'docs/BUILD-MANIFEST.json')
    parser.add_argument('--boot-symbols', type=Path, default=PACK / 'test-support/boot-code.sym')
    parser.add_argument('--vice', type=Path, help='Installed VICE x64sc executable or VICE folder')
    parser.add_argument('--no-prompt', action='store_true', help='Do not open a file chooser when VICE is missing')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify-only', action='store_true', help='Check and stage inputs without launching VICE')
    parser.add_argument('--cartridge', type=Path, help='Your own AR6 PAL CRT; installs its F7 fastloader; quick/save cases only')
    parser.add_argument('--device', type=int, choices=range(8, 12))
    parser.add_argument('--passive', type=int, choices=range(8, 12))
    parser.add_argument('--kernal', action='store_true', help='Select KERNAL in quick/save cases')
    args = parser.parse_args()
    if sys.flags.optimize:
        parser.error('Do not use -O; the original qualification assertions must remain enabled')
    if args.case.startswith('ar6-'):
        if args.cartridge:
            parser.error('AR6 preset uses the supplied pinned CRT; use --case save for an external CRT')
        args.cartridge = PACK / 'runtime/cartridges/Action_Replay_V6.0_6.0_1989_PAL.crt'
        if not args.cartridge.is_file() or sha(args.cartridge.read_bytes()) != 'dffd3d3eea4f91e054671953fcc5bbb42cf9480b8b67fbf28221368db33e6618':
            parser.error('Pinned supplied AR6 PAL CRT is missing or has changed')
        if args.case == 'ar6-kernal-save':
            args.kernal = True
    if args.cartridge and args.case not in ('quick', 'save', 'protected-save', 'ar6-save', 'ar6-kernal-save', 'ar6-reload'):
        parser.error('--cartridge is supported for quick/save/protected-save only')
    if args.passive and args.passive == (args.device or 8):
        parser.error('Selected and passive devices must differ')
    for name in ('source_zip', 'image', 'manifest', 'boot_symbols'):
        value = getattr(args, name).resolve()
        if not value.is_file():
            parser.error('Missing ' + name.replace('_', ' ') + ': ' + str(value))
        setattr(args, name, value)
    try:
        bundle_digest = verify_bundle_bindings({name: getattr(args, name) for name in
                                                ('source_zip', 'image', 'manifest', 'boot_symbols')})
    except ValueError as error:
        parser.error(str(error))
    initial_image_digest = sha(args.image.read_bytes())
    if not args.verify_only:
        try:args.vice=locate_vice(args.vice,PACK,prompt=not args.no_prompt,require_c1541=args.case in ('1581','matrix'))
        except FileNotFoundError as error:parser.error(str(error))
    if args.cartridge and not args.cartridge.is_file():
        parser.error('Cartridge not found: ' + str(args.cartridge))
    workspace = (args.output or PACK / 'test-results' / (datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '-' + args.case)).resolve()
    workspace.mkdir(parents=True, exist_ok=False)
    summary = dict(status='running',case=args.case,results=[],scope='Native VICE checks; PAL/NTSC as recorded per case; physical hardware remains separate',
                   output=str(workspace),python=sys.version,vice=str(args.vice.resolve()) if args.vice else None,input_media_changed=False,
                   screenshot_adapter='Standard-library lossless RGB PNG from unchanged VICE indexed pixels and palette; no Pillow required')
    def save():
        (workspace / 'SUMMARY.json').write_text(json.dumps(summary, indent=2) + '\n')
    save()
    try:
        project, image, manifest, receipt = prepare(args.source_zip, args.image, args.manifest, args.boot_symbols, workspace, bundle_digest)
        summary['inputs'] = receipt
        if args.verify_only:
            summary['status'] = 'verified inputs; emulator not run'
        else:
            if args.case == 'matrix':
                cases = ('levels8', 'levels9', 'kernal8', 'kernal9', '1581')
            elif args.case == 'menu-matrix':
                cases = ('menu-features', 'menu-reset', 'menu-reset-protected', 'menu-ntsc','menu-switch')
            elif args.case in ('ar6-save', 'ar6-kernal-save'):
                cases = ('save',)
            elif args.case == 'ar6-reload':
                cases = ('save', 'reload')
            else:
                cases = (args.case,)
            for case in cases:
                print('\nRunning ' + case + ' ...', flush=True)
                case_image, expected_highscore = image, None
                if case == 'reload':
                    case_image = workspace / 'save/working-copy.d64'
                    reader = sys.modules['qualify_combined_loader'].read_disk
                    expected_highscore = workspace / 'saved-highscore.prg'
                    expected_highscore.write_bytes(reader(case_image.read_bytes())['1F'])
                    if len(expected_highscore.read_bytes()) != 243:
                        raise RuntimeError('Persisted high-score file has the wrong length')
                    summary['persisted_highscore_sha256'] = sha(expected_highscore.read_bytes())
                summary['results'].append(run_case(case, project, case_image, manifest, workspace / case,
                    args.vice.resolve(), args.cartridge.resolve() if args.cartridge else None,
                    args.device,args.passive,args.kernal,expected_highscore))
                save()
            summary['status'] = 'pass'
    except BaseException as error:
        summary['status'] = 'fail'
        summary['error'] = repr(error)
        (workspace / 'ERROR.txt').write_text(traceback.format_exc())
        save()
        raise
    finally:
        summary['input_media_changed'] = sha(args.image.read_bytes()) != initial_image_digest
        save()
    print('\n' + summary['status'].upper() + '\nResults: ' + str(workspace / 'SUMMARY.json'), flush=True)


if __name__ == '__main__':
    main()
