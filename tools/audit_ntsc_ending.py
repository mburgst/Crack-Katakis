"""Reproduce original NTSC ending deadlock and test a bounded two-byte candidate.

Replay starts from a retained native original-control level-12 snapshot. The
baseline changes no game RAM/register. The candidate changes exactly two ending
immediate bytes after verifying the loaded original-derived ending. This is an
explicit RAM-patch candidate fixture, not an edited product or natural victory.
"""
from pathlib import Path
import hashlib
import json
import shutil
import sys

from hidden_vice import HiddenViceBinary
from qualify_levels import prepared_inputs, comparison

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'benchmarks'))
from timing import take_clock

VICE = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    folder = ROOT / 'analysis/ntsc-audit/ntsc-ending-candidate-01'
    folder.mkdir(parents=True, exist_ok=False)
    image = ROOT / 'build/frozen-v02/katakis-auto.d64'
    snapshot = ROOT / 'analysis/ntsc-audit/ntsc-all-levels-01/level12-F1-up-keys.vsf'
    manifest, _, pinned = prepared_inputs(image, image.parent / 'manifest-auto.json')
    media = folder / 'working-copy.d64'
    shutil.copyfile(image, media)
    report = dict(scope=__doc__, machine='ntsc', status='running', source_image_sha256=sha(image),
                  replay_snapshot=str(snapshot.relative_to(ROOT)), replay_snapshot_sha256=sha(snapshot),
                  game_register_writes=False, product_files_modified=False, candidate_patches=[
                      {'address': '$7B7E', 'before': '1b', 'after': 'fa'},
                      {'address': '$7B83', 'before': '9b', 'after': '1b'}], events=[])
    v = HiddenViceBinary(VICE, folder / 'vice.log', machine='ntsc', extra_cli=[
        '-drive8type', '1541', '-drive8truedrive', '-8', str(media), '+autostart-handle-tde'])

    def save():
        (folder / 'proof.json').write_text(json.dumps(report, indent=2) + '\n')

    def capture(label):
        ram = v.memory(0, 65535, 'ram')
        (folder / (label + '.bin')).write_bytes(ram)
        v.snapshot(folder / (label + '.vsf'))
        v.screenshot(folder / (label + '.png'))
        report['events'].append({'label': label, 'registers': v.registers(),
                                  'animation_step_7c9a': ram[0x7c9a],
                                  'phase_counter_7ce6': ram[0x7ce6],
                                  'irq_vector': f'${ram[0x314] + 256*ram[0x315]:04X}',
                                  'ram_sha256': hashlib.sha256(ram).hexdigest()})
        save()
        print(label, report['events'][-1], flush=True)
        return ram

    try:
        v.__enter__()
        v.restore(snapshot)
        v.resume_until(0xab9, 120)
        report['original_ending_load'] = comparison('ending', v.memory(0, 65535, 'ram'), pinned)
        assert report['original_ending_load']['matches_candidate_expected']
        v.resume_until(0x73f9, 30)
        capture('original-ending-entry')
        v.resume_until(0x7ab8, 30)
        before = capture('original-unreachable-irq-wait')
        assert before[0x7c9a] == 0 and before[0x314:0x316] == bytes.fromhex('937b')
        start = take_clock(v, folder / 'baseline-clock-before.vsf')
        for _ in range(3):
            v.run_instructions(65535)
        end = take_clock(v, folder / 'baseline-clock-after.vsf')
        after = capture('original-still-waiting')
        assert end - start > 30 * 17095
        assert after[0x7c9a] == 0 and v.registers()['PC'] in (0x7ab8, 0x7abb, 0x7abd)
        report['baseline'] = dict(buscycles_observed=end-start, minimum_ntsc_fields=(end-start)//17095,
                                  animation_counter_before=before[0x7c9a], animation_counter_after=after[0x7c9a],
                                  original_deadlock_reproduced=True, game_ram_writes=False)
        v.restore(folder / 'original-ending-entry.vsf')
        original = v.memory(0, 65535, 'ram')
        assert original[0x7b7e] == 0x1b and original[0x7b83] == 0x9b
        v.write(0x7b7e, b'\xfa', 'ram')
        v.write(0x7b83, b'\x1b', 'ram')
        patched = v.memory(0, 65535, 'ram')
        assert [i for i, (a, b) in enumerate(zip(original, patched)) if a != b] == [0x7b7e, 0x7b83]
        capture('candidate-ending-entry')
        v.resume_until(0x7b93, 30)
        capture('candidate-animation-irq-entered')
        v.resume_until(0x7e73, 30)
        capture('candidate-text-wait')
        d018 = v.memory(0xd018, 0xd018, 'io')[0]
        dd00 = v.memory(0xdd00, 0xdd00, 'io')[0]
        screen = (3 - (dd00 & 3)) * 0x4000 + ((d018 >> 4) & 15) * 0x400

        def char(value):
            value &= 127
            return chr(value+64) if value < 32 else chr(value) if value < 96 else '.'

        for row in range(93):
            v.resume_until(0x7ef1, 30)
            text = ''.join(map(char, v.memory(screen, screen+999, 'ram')))
            if 'THANKS TO YOUR BRAVE FIGHTING' in text and 'THE END' in text:
                break
        else:
            raise AssertionError('Expected original ending text not presented')
        for _ in range(3):
            v.resume_until(0x7ef1, 30)
        v.resume_until(0x7e7e, 15)
        v.resume_until(0x7e7e, 15)
        v.resume_until(0x7e73, 15)
        visible = capture('candidate-ending-visible')
        text = ''.join(map(char, visible[screen:screen+1000]))
        assert 'THANKS TO YOUR BRAVE FIGHTING' in text and 'THE END' in text
        (folder / 'candidate-ending-visible.txt').write_text('\n'.join(text[i:i+40] for i in range(0, 1000, 40))+'\n')
        report['candidate'] = dict(only_two_expected_ending_bytes_changed=True,
                                   original_animation_irq_executed=True, original_text_scroller_executed=True,
                                   expected_original_ending_text_visible=True, screen_address=f'${screen:04X}',
                                   native_scroll_rows_until_expected_text=row+1,
                                   game_ram_writes='Exactly $7B7E and $7B83 at ending entry')
        report['status'] = 'pass'
    except BaseException as error:
        report['status'] = 'fail'
        report['error'] = repr(error)
        if v.sock:
            try:
                capture('failure')
            except BaseException:
                pass
        raise
    finally:
        report['closure'] = v.close()
        report['source_image_unchanged'] = sha(image) == report['source_image_sha256']
        report['replay_snapshot_unchanged'] = sha(snapshot) == report['replay_snapshot_sha256']
        report['original_catalog_sources_unchanged'] = all(
            hashlib.sha256(Path(source['catalog_path']).read_bytes()).hexdigest() == source['catalog_prg_sha256']
            for source in pinned.values())
        save()
    print(json.dumps(report['candidate'], indent=2))


if __name__ == '__main__':
    main()
