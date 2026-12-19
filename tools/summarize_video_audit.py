"""Rebuild a bounded PAL/NTSC audit receipt from retained native observations."""
from pathlib import Path
import hashlib
import json
import re
import tarfile

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'analysis/ntsc-audit'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    dependency = ROOT / 'handoff/authoring/dependencies/vice-3.10.tar.gz'
    with tarfile.open(dependency) as archive:
        member = archive.getmember('vice-3.10/src/c64/c64.h')
        source = archive.extractfile(member).read().decode()
    constants = {}
    for standard in ('PAL', 'NTSC'):
        constants[standard.lower()] = {
            key.lower(): int(re.search(r'^#define C64_' + standard + '_' + key +
                                       r'\s+(\d+)', source, re.M).group(1))
            for key in ('CYCLES_PER_SEC', 'CYCLES_PER_LINE', 'SCREEN_LINES')}
        row = constants[standard.lower()]
        row['buscycles_per_field'] = row['cycles_per_line'] * row['screen_lines']
        row['fields_per_second'] = row['cycles_per_sec'] / row['buscycles_per_field']
    report = {
        'scope': 'Original-derived frozen v02 native NTSC bounded compatibility and timing audit',
        'primary_clock_definitions': {'archive': str(dependency.relative_to(ROOT)),
                                     'archive_sha256': digest(dependency),
                                     'member': member.name, 'constants': constants},
        'runs': [], 'product_files_modified': False,
    }
    proofs = {}
    for name in ('pal-f1-01', 'ntsc-f1-01', 'ntsc-f3-01', 'ntsc-f5-01'):
        path = FOLDER / name / 'proof.json'
        proof = json.loads(path.read_text())
        assert proof['status'] == 'pass'
        assert proof['source_image_unchanged'] and proof['working_copy_unchanged']
        assert all(item['exact'] for item in proof['resource_checks'])
        assert proof['game_ram_writes'] is False and proof['game_register_writes'] is False
        assert len(proof['samples']) == 121
        expected = constants[proof['machine']]['buscycles_per_field']
        intervals = [b['clock'] - a['clock'] for a, b in zip(proof['samples'], proof['samples'][1:])]
        assert all(abs(interval - expected) <= 8 for interval in intervals)
        assert all(event['flags'] == [0] * 13 for event in proof['events'])
        selected = next(event for event in proof['events'] if event['label'] == 'mode-selected')['mode']
        assert selected == {'F1': 0, 'F3': 1, 'F5': 128}[proof['mode']]
        report['runs'].append({'path': str(path.relative_to(ROOT)), 'sha256': digest(path),
                               'machine': proof['machine'], 'mode': proof['mode'],
                               'native_mode_value': selected, 'cadence': proof['cadence'],
                               'one_field_per_sampled_interval': True,
                               'sample_seconds': sum(intervals) / constants[proof['machine']]['cycles_per_sec']})
        proofs[name] = proof
    stable = ('level', 'scroll_pointer', 'scroll_pixels', 'game_phase', 'dead', 'transition', 'lives')
    pal, ntsc = proofs['pal-f1-01'], proofs['ntsc-f1-01']
    report['equal_field_F1_comparison'] = {
        'observations': len(pal['samples']), 'keys': stable,
        'all_observations_equal': all(all(a[k] == b[k] for k in stable)
                                      for a, b in zip(pal['samples'], ntsc['samples'])),
        'scroll_pointer_delta_each': [p['samples'][-1]['scroll_pointer'] - p['samples'][0]['scroll_pointer']
                                      for p in (pal, ntsc)],
        'note': 'No pixel-exact or actor/RNG-state equality is claimed.'}
    assert report['equal_field_F1_comparison']['all_observations_equal']
    report['measured_equal_field_scroll_real_time_speed_ratio'] = (
        constants['ntsc']['fields_per_second'] / constants['pal']['fields_per_second'])
    # Verify the original scheduler bytes directly, rather than trusting a
    # linear disassembler's code/data classification.
    low_path = ROOT / 'analysis/resource-extraction/side1-bootstrap/game-stage2.prg'
    low = low_path.read_bytes()
    base = int.from_bytes(low[:2], 'little')
    windows = {0x129e: 'a9d98d12d0a9418d1403a90f8d1503',
               0x0fe4: 'ad2502d00418200068a9018d19d0a9428d12d0a9ee8d1403a90c8d150358',
               0x1007: '20d84020b338206339'}
    for at, expected in windows.items():
        assert low[at - base + 2:at - base + 2 + len(expected)//2] == bytes.fromhex(expected)
    report['original_scheduler_bytes'] = {'path': str(low_path.relative_to(ROOT)),
                                         'sha256': digest(low_path),
                                         'windows': {f'${at:04X}': value for at, value in windows.items()},
                                         'raster_217_to_next_66_span_buscycles': {
                                             standard: (row['screen_lines'] - 217 + 66) * row['cycles_per_line']
                                             for standard, row in constants.items()},
                                         'scope_limit': 'Raster span is a scheduling boundary, not measured free CPU or maximum path cost.'}
    progress_path = FOLDER / 'ntsc-all-levels-01/qualification.json'
    progression = json.loads(progress_path.read_text())
    assert progression['status'] == 'fail' and progression['machine'] == 'ntsc'
    assert len(progression['levels']) == 12
    assert all(all(resource['matches_candidate_expected'] for resource in level['resources'])
               and level['live_gameplay_observed'] for level in progression['levels'])
    assert progression['ending']['matches_candidate_expected']
    assert progression['events'][-1]['registers']['PC'] in (0x7ab8, 0x7abb, 0x7abd)
    assert progression['original_catalog_sources_unchanged'] and progression['input_image_unchanged']
    report['all_level_progression'] = {'path': str(progress_path.relative_to(ROOT)),
                                       'sha256': digest(progress_path), 'all_12_loads_exact': True,
                                       'ending_load_exact': True, 'original_ending_text_visible': False,
                                       'unreachable_original_ending_irq_deadlock': True,
                                       'scope': progression['scope_limit']}
    ending_path = FOLDER / 'ntsc-ending-candidate-01/proof.json'
    ending = json.loads(ending_path.read_text())
    assert ending['status'] == 'pass' and ending['baseline']['original_deadlock_reproduced']
    assert ending['candidate']['expected_original_ending_text_visible']
    assert ending['candidate']['only_two_expected_ending_bytes_changed']
    assert ending['source_image_unchanged'] and ending['original_catalog_sources_unchanged']
    report['ending_candidate_fixture'] = {'path': str(ending_path.relative_to(ROOT)),
                                           'sha256': digest(ending_path),
                                           'baseline': ending['baseline'], 'candidate': ending['candidate'],
                                           'patches': ending['candidate_patches'],
                                           'integration_status': 'Candidate fixture only; no product file changes by this audit.'}
    conditional_path = FOLDER / 'conditional-ending-native-01/proof.json'
    conditional = json.loads(conditional_path.read_text())
    cpu_path = FOLDER / 'ending-adapter-cpu-proof.json'
    cpu = json.loads(cpu_path.read_text())
    assert conditional['status'] == cpu['status'] == 'pass'
    assert cpu['cases'] == 5376
    assert all(run['status'] == 'pass' and run['native_backend_machine_flag_selected_correct_branch']
               and run['original_animation_and_visible_text_pass'] for run in conditional['runs'])
    report['conditional_adapter_proof'] = {
        'module': 'src/fixes/ntsc_ending.py',
        'native_path': str(conditional_path.relative_to(ROOT)), 'native_sha256': digest(conditional_path),
        'cpu_path': str(cpu_path.relative_to(ROOT)), 'cpu_sha256': digest(cpu_path),
        'cpu_cases': cpu['cases'], 'native_PAL_and_NTSC_ending_text_visible': True,
        'extra_resident_state_bytes': 0,
        'scope_limit': 'Documented code patches installed in RAM; final fire-to-menu not exercised.'}
    report['status'] = 'audit_complete_original_NTSC_ending_fault_proven_candidate_fix_passes'
    report['scope_limit'] = ('These samples do not certify dense all-level natural play, all boss phases, '
                             'SID tempo/pitch or physical NTSC hardware. Original field-driven game speed is retained.')
    (FOLDER / 'comparison.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
