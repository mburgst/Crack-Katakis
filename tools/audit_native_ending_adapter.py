"""Native PAL/NTSC conditional ending-adapter candidate proof.

Each run replays a retained native original-control level-12 snapshot. Only the
documented ending-local code patches and required post-fire return companion are
installed in RAM. Backend machine detection, adapter execution, animation and
text are observed natively; no machine flag, CPU register or game state is set.
"""
from pathlib import Path
import hashlib
import json
import shutil
import sys

from hidden_vice import HiddenViceBinary
from qualify_levels import prepared_inputs, comparison

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/fixes'))
from ntsc_ending import build_patches

VICE = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    folder = ROOT / 'analysis/ntsc-audit/conditional-ending-native-01'
    folder.mkdir(parents=True, exist_ok=False)
    image = ROOT / 'build/frozen-v02/katakis-auto.d64'
    manifest, _, pinned = prepared_inputs(image, image.parent / 'manifest-auto.json')
    flag_address = manifest['backend']['symbols']['ntscFlag']
    original_ending = Path(pinned['ending']['catalog_path']).read_bytes()
    recipe = build_patches(flag_address, original_ending)
    report = dict(scope=__doc__, status='running', source_image_sha256=sha(image),
                  recipe=recipe, game_register_writes=False, product_files_modified=False, runs=[])

    def save():
        (folder / 'proof.json').write_text(json.dumps(report, indent=2)+'\n')

    for standard, snapshot_name in [
            ('pal', 'tests/levels/final2-fast8-01/level12-F1-up-keys.vsf'),
            ('ntsc', 'analysis/ntsc-audit/ntsc-all-levels-01/level12-F1-up-keys.vsf')]:
        work = folder / standard
        work.mkdir()
        media = work / 'working-copy.d64'
        shutil.copyfile(image, media)
        snapshot = ROOT / snapshot_name
        row = dict(machine=standard, replay_snapshot=snapshot_name,
                   snapshot_sha256=sha(snapshot), status='running', events=[])
        report['runs'].append(row)
        v = HiddenViceBinary(VICE, work / 'vice.log', machine=standard, extra_cli=[
            '-drive8type', '1541', '-drive8truedrive', '-8', str(media), '+autostart-handle-tde'])

        def capture(label):
            ram = v.memory(0, 65535, 'ram')
            v.snapshot(work / (label+'.vsf'))
            v.screenshot(work / (label+'.png'))
            (work / (label+'.bin')).write_bytes(ram)
            row['events'].append(dict(label=label, registers=v.registers(),
                                       backend_ntsc_flag=ram[flag_address],
                                       raster_low_immediate=ram[0x7b7e], raster_high_setup=ram[0x7b83],
                                       animation_step=ram[0x7c9a], text_rows=ram[0x7ce6],
                                       ram_sha256=hashlib.sha256(ram).hexdigest()))
            save()
            print(standard, label, row['events'][-1], flush=True)
            return ram

        try:
            v.__enter__()
            v.restore(snapshot)
            v.resume_until(0xab9, 120)
            row['ending_resource'] = comparison('ending', v.memory(0, 65535, 'ram'), pinned)
            assert row['ending_resource']['matches_candidate_expected']
            v.resume_until(0x73f9, 30)
            before = v.memory(0, 65535, 'ram')
            assert bool(before[flag_address]) == (standard == 'ntsc')
            for patch in recipe['patches']:
                at = patch['address']
                assert v.memory(at, at+patch['bytes']-1, 'ram') == bytes.fromhex(patch['before_hex'])
                v.write(at, bytes.fromhex(patch['after_hex']), 'ram')
            assert v.memory(0x83b2, 0x83b4, 'ram') == bytes.fromhex('a2008a')
            v.write(0x83b2, bytes.fromhex(recipe['required_companion_patch']['after_hex']), 'ram')
            installed = capture('adapter-installed-at-entry')
            entry_registers = v.registers()
            allowed_static = set(range(0x83b2,0x83b2+len(bytes.fromhex(recipe['required_companion_patch']['after_hex']))))
            for patch in recipe['patches']:
                allowed_static.update(range(patch['address'], patch['address']+patch['bytes']))
            assert all(i in allowed_static for i, (a, b) in enumerate(zip(before, installed)) if a != b)
            v.resume_until(0x73fc, 30)
            after = capture('original-entry-semantics-restored')
            regs = v.registers()
            assert regs['A'] == 0
            assert all(regs[key] == entry_registers[key] for key in ('X', 'Y', 'SP'))
            assert regs['FL'] == (entry_registers['FL'] | 6) & 0x7f
            expected = (0xfa, 0x1b) if standard == 'ntsc' else (0x1b, 0x9b)
            assert (after[0x7b7e], after[0x7b83]) == expected
            stack = entry_registers['SP']
            allowed_runtime = {0x100+stack, 0x100+((stack-1)&255)}
            if standard == 'ntsc':
                allowed_runtime.update((0x7b7e, 0x7b83))
            assert all(i in allowed_runtime for i, (a, b) in enumerate(zip(installed, after)) if a != b)
            row['native_backend_machine_flag_selected_correct_branch'] = True
            row['entry_register_semantics_restored'] = True
            row['only_expected_runtime_mutations'] = True
            v.resume_until(0x7b93, 30)
            capture('original-animation-irq')
            assert v.registers()['LIN'] == (250 if standard == 'ntsc' else 283)
            v.resume_until(0x7e73, 30)
            capture('original-text-wait')
            d018 = v.memory(0xd018, 0xd018, 'io')[0]
            dd00 = v.memory(0xdd00, 0xdd00, 'io')[0]
            screen = (3 - (dd00 & 3))*0x4000 + ((d018 >> 4)&15)*0x400

            def character(value):
                value &= 127
                return chr(value+64) if value < 32 else chr(value) if value < 96 else '.'

            for text_step in range(93):
                v.resume_until(0x7ef1, 30)
                text = ''.join(map(character, v.memory(screen, screen+999, 'ram')))
                if 'THANKS TO YOUR BRAVE FIGHTING' in text and 'THE END' in text:
                    break
            else:
                raise AssertionError('Expected original ending text absent')
            for _ in range(3):
                v.resume_until(0x7ef1, 30)
            v.resume_until(0x7e7e, 15)
            v.resume_until(0x7e7e, 15)
            v.resume_until(0x7e73, 15)
            visible = capture('original-ending-visible')
            text = ''.join(map(character, visible[screen:screen+1000]))
            assert 'THANKS TO YOUR BRAVE FIGHTING' in text and 'THE END' in text
            (work / 'ending-visible.txt').write_text('\n'.join(text[i:i+40] for i in range(0,1000,40))+'\n')
            row['original_animation_and_visible_text_pass'] = True
            row['scope_limit'] = 'Ending return patch installed as dependency; fire-to-menu is not exercised by this fixture.'
            row['status'] = 'pass'
        except BaseException as error:
            row['status'] = report['status'] = 'fail'
            row['error'] = repr(error)
            if v.sock:
                try:
                    capture('failure')
                except BaseException:
                    pass
            raise
        finally:
            row['closure'] = v.close()
            row['replay_snapshot_unchanged'] = sha(snapshot) == row['snapshot_sha256']
            report['source_image_unchanged'] = sha(image) == report['source_image_sha256']
            report['original_catalog_sources_unchanged'] = all(
                sha(Path(source['catalog_path'])) == source['catalog_prg_sha256'] for source in pinned.values())
            save()
    report['status'] = 'pass'
    save()
    print('Both native machine branches, original animation and original visible ending pass.')


if __name__ == '__main__':
    main()
