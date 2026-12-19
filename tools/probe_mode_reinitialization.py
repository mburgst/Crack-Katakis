"""Declared native v07 routine fixture for the KERNAL-to-AUTO reinit edge.

Restore the retained real-control KERNAL drive9 game-entry snapshot, load file
1C through its existing backend, request AUTO initialization, inspect native
runtime bytes and attempt a real file03 request. CPU A/flags/return stack are
explicit fixtures; this is not a natural ending/menu history or speed test.
"""
from pathlib import Path
import hashlib
import json

from hidden_vice import HiddenViceBinary
from qualify_combined_loader import read_disk

ROOT = Path(__file__).resolve().parents[1]
VICE = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    folder = ROOT / 'analysis/native/v07-mode-causal-01'
    folder.mkdir(parents=True, exist_ok=False)
    image = ROOT / 'build/game-v07/katakis-auto.d64'
    manifest = json.loads((image.parent / 'manifest-auto.json').read_text())
    assert sha(image) == manifest['disk_sha256'] == '946a805699ac9b1a631c48df5638b9379d7c49e473f2c35904e900523ea9f5c1'
    source = ROOT / 'analysis/native/v02-ui-final-kernal9-save-01'
    snapshot, media = source / 'game-entry.vsf', source / 'working-copy.d64'
    snapshot_sha, media_sha = sha(snapshot), sha(media)
    original_files, media_files = read_disk(image.read_bytes()), read_disk(media.read_bytes())
    assert media_files.keys() == original_files.keys()
    assert all(media_files[k] == value for k, value in original_files.items() if k != '1F')
    backend = manifest['backend']['symbols']
    boot = (image.parent / 'boot-unpacked.prg').read_bytes()
    base = int.from_bytes(boot[:2], 'little')
    getbyte = backend['GetByte']
    fast_signature = boot[getbyte-base+2:getbyte-base+18]
    report = dict(scope=__doc__, status='running', image_sha256=sha(image),
                  snapshot=str(snapshot.relative_to(ROOT)), snapshot_sha256=snapshot_sha,
                  source_media_sha256=media_sha, source_media_difference='Only existing saved score1F differs from clean image',
                  game_register_and_stack_fixtures=True, direct_game_opcode_writes=False,
                  product_files_modified=False, events=[])
    v = HiddenViceBinary(VICE, folder / 'vice.log', extra_cli=[
        '-drive8type', '1541', '-drive8truedrive', '-drive9type', '1541', '-drive9truedrive', '-9', str(media)])

    def save():
        (folder / 'proof.json').write_text(json.dumps(report, indent=2)+'\n')

    def capture(label):
        ram = v.memory(0, 65535, 'ram')
        (folder / (label+'.bin')).write_bytes(ram)
        v.snapshot(folder / (label+'.vsf'))
        row = dict(label=label, registers=v.registers(), loader_mode=ram[backend['loaderMode']],
                   boot_device=ram[backend['GameBootDevice']], file_open=ram[backend['fileOpen']],
                   getbyte_hex=ram[getbyte:getbyte+16].hex(),
                   getbyte_matches_pristine_fast=ram[getbyte:getbyte+16] == fast_signature)
        report['events'].append(row)
        save()
        print(label, row, flush=True)
        return ram

    try:
        v.__enter__()
        v.restore(snapshot)
        before = capture('native-kernal-game-entry')
        assert before[backend['loaderMode']] == 0 and before[backend['GameBootDevice']] == 9
        assert before[getbyte:getbyte+16] != fast_signature
        v.set_registers(A=0x1c)
        v.call(0x647a, timeout=30)
        init = next(row for row in manifest['auxiliary_resources'] if row['role'] == 'loader-init')
        expected_init = (ROOT / init['source']).read_bytes()
        at = int.from_bytes(expected_init[:2], 'little')
        assert v.memory(at, at+len(expected_init)-3, 'ram') == expected_init[2:]
        capture('loader-init-read-through-old-kernal')
        registers = v.registers()
        v.set_registers(FL=(registers['FL'] | 4) & 0xfe)  # C=0 requests AUTO.
        v.call(backend['InitLoader'], timeout=30)
        after = capture('auto-reinitialized-with-kernal-runtime')
        assert after[backend['loaderMode']] == 255
        assert after[getbyte:getbyte+16] == before[getbyte:getbyte+16]
        assert after[getbyte:getbyte+16] != fast_signature
        report['causal_result'] = dict(auto_mode_claims_fast=True, slow_getbyte_unchanged=True,
                                       fast_runtime_not_restored=True,
                                       expected_fast_getbyte_hex=fast_signature.hex(),
                                       actual_getbyte_hex=after[getbyte:getbyte+16].hex(),
                                       boot_device_preserved=after[backend['GameBootDevice']] == 9)
        request = dict(file_id=3, expected_first_two_bytes=original_files['03'][:2].hex(),
                       scope='Bounded functionality request, no timing/speed inference')
        report['request'] = request
        try:
            v.set_registers(A=3)
            v.call(backend['OpenFile'], timeout=6)
            request['file_open'] = v.memory(backend['fileOpen'], backend['fileOpen'], 'ram')[0]
            if request['file_open']:
                actual = []
                for _ in range(2):
                    v.call(backend['GetByte'], timeout=6)
                    actual.append(v.registers()['A'])
                request['actual_first_two_bytes'] = bytes(actual).hex()
                request['returned_expected_data'] = bytes(actual) == original_files['03'][:2]
            else:
                request['returned_expected_data'] = False
        except TimeoutError as error:
            request['bounded_request_timeout'] = True
            request['error'] = str(error)
            request['returned_expected_data'] = False
        capture('file-request-observation')
        report['classification'] = ('AUTO mode flag claims custom fast loading but retains the KERNAL GetByte runtime; '
                                    'runtime-selection/performance defect. The observed file request is recorded separately; '
                                    'no load hang or throughput measurement is inferred.')
        report['status'] = 'causal_fault_reproduced'
    except BaseException as error:
        report['status'] = 'unexpected_failure'
        report['error'] = repr(error)
        if v.sock:
            try:
                capture('failure')
            except BaseException:
                pass
        raise
    finally:
        report['closure'] = v.close()
        report['source_image_unchanged'] = sha(image) == report['image_sha256']
        report['source_snapshot_unchanged'] = sha(snapshot) == snapshot_sha
        report['source_private_media_unchanged'] = sha(media) == media_sha
        save()
    print(report['status'], report['request'], flush=True)


if __name__ == '__main__':
    main()
