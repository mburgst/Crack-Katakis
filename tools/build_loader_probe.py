"""Build and qualify the isolated Covert Bitops backend with native VICE.

Uses unchanged pinned upstream DASM sources. This is a standalone loader probe,
not a Katakis release build. No original game bytes are patched.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import time

from hidden_vice import HiddenViceBinary

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / 'tools/vendor/covert-bitops-v3'
SOURCE = ROOT / 'src/loader'
TESTS = ROOT / 'tests/probe-loader'
DASM = TESTS / 'toolchain/dasm.exe'
C1541 = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\c1541.exe')
VICE = C1541.with_name('x64sc.exe')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(command, folder):
    result = subprocess.run([str(item) for item in command], cwd=folder,
                            capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result.stdout + result.stderr


def symbols(path):
    result = {}
    for line in path.read_text().splitlines():
        match = re.match(r'^(\w+)\s+([0-9a-fA-F]{4})\s', line)
        if match:
            result[match[1]] = int(match[2], 16)
    return result


def build(include_save=0):
    build = TESTS / 'build'
    build.mkdir(parents=True, exist_ok=True)
    if not DASM.exists():
        raise FileNotFoundError('Pinned DASM v2.20.17 required at ' + str(DASM))
    if sha(DASM.read_bytes()) != 'a4d9b93ba4404fd90da7630255d2b9bf9e8304bb8e7fc65bf07e307234e7effe':
        raise ValueError('Pinned DASM executable hash differs')
    provenance = json.loads((VENDOR / 'upstream-provenance.json').read_text())
    for item in provenance['files']:
        if sha((VENDOR / item['path']).read_bytes()) != item['sha256']:
            raise ValueError('Pinned upstream file changed: ' + item['path'])
    configuration = (VENDOR / 'config.s').read_text()
    configuration = re.sub(r'(?m)^INCLUDESAVE\s*=\s*1',
                           f'INCLUDESAVE     = {include_save}', configuration)
    (build / 'config.s').write_text(configuration)
    expected0 = bytes(((index * 73 + 19) ^ (index >> 4)) & 255
                      for index in range(4099))
    expected1 = bytes((index * 37 + 251) & 255 for index in range(321))
    (build / 'payload00.prg').write_bytes(b'\x03\x40' + expected0)
    (build / 'payload01.raw').write_bytes(expected1)
    outputs = {}
    for mode in ('auto', 'kernal'):
        program = build / f'probe-{mode}.prg'
        symbolfile = build / f'probe-{mode}.sym'
        output = run([DASM, SOURCE / 'probe.s', '-f1', f'-o{program}',
                      f'-s{symbolfile}', f'-l{build / ("probe-" + mode + ".lst")}',
                      f'-I{build}', f'-I{VENDOR}', f'-I{SOURCE}',
                      f'-DFORCE_KERNAL={int(mode == "kernal")}'], build)
        (build / f'assembly-{mode}.log').write_text(output)
        disk = build / f'probe-{mode}.d64'
        if disk.exists():
            disk.unlink()
        commands = [C1541, '-format', 'loaderprobe,lp', 'd64', disk,
                    '-write', program, 'probe',
                    '-write', build / 'payload00.prg', '00',
                    '-write', build / 'payload01.raw', '01']
        (build / f'disk-{mode}.log').write_text(run(commands, build))
        outputs[mode] = {'disk': disk, 'program': program,
                         'symbols': symbols(symbolfile)}
    manifest = {'scope': 'Standalone native loader probe, no Katakis integration',
                'upstream_revision': 'a844829c0154dd6ba753ff9ab117ea2ae18cd5e9',
                'assembler': str(DASM), 'assembler_sha256': sha(DASM.read_bytes()),
                'include_save': include_save,
                'generated_config_sha256': sha(configuration.encode()),
                'c1541_sha256': sha(C1541.read_bytes()),
                'source_sha256': {str(p.relative_to(ROOT)): sha(p.read_bytes())
                                  for p in SOURCE.glob('*.s')},
                'build_script_sha256': sha(Path(__file__).read_bytes()),
                'fixture_sha256': {'00': sha(expected0), '01': sha(expected1)},
                'builds': {mode: {'disk_sha256': sha(row['disk'].read_bytes()),
                                  'program_sha256': sha(row['program'].read_bytes()),
                                  'symbols': row['symbols']}
                           for mode, row in outputs.items()}}
    (build / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return outputs, expected0, expected1


def native_case(outputs, expected0, expected1, device, passive, mode, name):
    folder = TESTS / 'native' / name
    folder.mkdir(parents=True, exist_ok=False)
    disk = outputs[mode]['disk']
    cli = ['-drive8type', '0', '-drive9type', '0',
           '-drive10type', '0', '-drive11type', '0',
           f'-drive{device}type', '1541', f'-drive{device}truedrive',
           f'-{device}', str(disk), '+autostart-handle-tde']
    if passive:
        cli += [f'-drive{passive}type', '1541', f'-drive{passive}truedrive']
    report = {'device': device, 'passive_device': passive, 'requested_mode': mode,
              'disk_sha256': sha(disk.read_bytes()),
              'boot_method': 'Actual KERNAL LOAD from selected device through BASIC keyboard commands',
              'native_complete': False}
    started = time.monotonic()
    vice = HiddenViceBinary(VICE, folder / 'vice.log', extra_cli=cli)
    try:
        with vice:
            vice.resume_until(0xa474, timeout=20)
            vice.key_buffer(f'LOAD"PROBE",{device},1\rRUN\r'.encode('ascii'))
            syms = outputs[mode]['symbols']
            stop = vice.resume_until_any([syms['ProbeDone'], syms['ProbeFailure']], timeout=60)
            ram = vice.memory(0, 65535, 'ram')
            (folder / 'ram.bin').write_bytes(ram)
            vice.snapshot(folder / 'state.vsf')
            vice.screenshot(folder / 'screen.png')
            checks = {'program_success': stop == syms['ProbeDone'] and ram[0x1ff0] == 0x42,
                      'boot_device_preserved': ram[0x1ff1] == device and ram[syms['BackendDevice']] == device,
                      'prg_payload_exact': ram[0x4003:0x4003 + len(expected0)] == expected0,
                      'raw_payload_exact': ram[0x6000:0x6000 + len(expected1)] == expected1,
                      'selected_mode': ram[0x1ff2] == (0xff if mode == 'auto' else 0)}
            report.update(native_complete=all(checks.values()), checks=checks,
                          actual_mode=ram[0x1ff2], registers=vice.registers(),
                          ram_sha256=sha(ram), elapsed_seconds=time.monotonic() - started)
    except BaseException as error:
        report['error'] = repr(error)
        if vice.sock:
            try:
                report['registers_on_error'] = vice.registers()
            except BaseException:
                pass
    finally:
        report['closure'] = vice.close()
        (folder / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'case': name, **report}), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--test', action='store_true')
    parser.add_argument('--run-id', default=time.strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--include-save', type=int, choices=[0, 1], default=0)
    parser.add_argument('--case', action='append', choices=['fast8', 'fast9passive8', 'fast8passive9',
                                         'fast10', 'fast11', 'kernal8', 'kernal9passive8'])
    args = parser.parse_args()
    outputs, expected0, expected1 = build(args.include_save)
    print(json.dumps({'build_complete': True,
                      'resident_end': hex(outputs['auto']['symbols']['ProbeResidentEnd']),
                      'full_end': hex(outputs['auto']['symbols']['ProbeEnd'])}), flush=True)
    if not args.test:
        return
    cases = [('fast8', 8, None, 'auto'), ('fast9passive8', 9, 8, 'auto'),
             ('fast8passive9', 8, 9, 'auto'), ('fast10', 10, None, 'auto'),
             ('fast11', 11, None, 'auto'), ('kernal8', 8, None, 'kernal'),
             ('kernal9passive8', 9, 8, 'kernal')]
    results = []
    for name, device, passive, mode in cases:
        if args.case and name not in args.case:
            continue
        results.append(native_case(outputs, expected0, expected1, device, passive,
                                   mode, args.run_id + '-' + name))
    (TESTS / f'results-{args.run_id}.json').write_text(json.dumps(results, indent=2) + '\n')
    if not all(result['native_complete'] for result in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
