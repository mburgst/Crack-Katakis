"""Bound the v0.4.4 loader-init successor to qualified v0.4.3 bytes.

This static comparison accounts for every logical resource, bootstrap byte,
menu/cache change and DOS file. It does not rerun inherited native cases;
fresh menu input, presentation and ending-return qualification is separate.
"""
from pathlib import Path
import argparse
import hashlib
import json

from audit_release import audit
from audit_ending_controls_build import chains, hashes

ROOT = Path(__file__).resolve().parents[1]
BASE_SHA = '2237f9534664e8c1e36a9040fd58f74c78189d067aedf7ab2fe26642adce8479'
FRONTEND_SOURCE_SHA = hashlib.sha256((ROOT/'src/frontend-v044.s').read_bytes()).hexdigest()
FRONTEND_BINARY_SHA = hashlib.sha256((ROOT/'analysis/frontend-v044-cpu/inputs/frontend.bin').read_bytes()).hexdigest()
ENDING_SHA = '4145e072da3b97dccc65a1dd77a77193e9f51d92ed39a62e07c82b0185f6b03b'
POINTER_BYTES = {0x0ad7, 0x0af8}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    return sha(Path(path).read_bytes())


def source(folder, row, key='source'):
    """Prefer the compared folder's frozen copy to its old authoring path."""
    relative = Path(row[key])
    subdir = 'files' if key == 'packed' else 'resources'
    local = folder / subdir / relative.name
    return (local if local.exists() else ROOT / relative).read_bytes()


def changed_addresses(before, after):
    assert before[:2] == after[:2] and len(before) == len(after)
    base = int.from_bytes(before[:2], 'little')
    return [base + index for index, (a, b) in enumerate(zip(before[2:], after[2:])) if a != b]


def normalize_patch(row):
    row = dict(row)
    if row['role'] == 'game-core-low' and row['address'] == '$0abc':
        data = bytearray.fromhex(row['after_hex'])
        assert len(data) == 66
        data[27] = data[60] = 0  # File1B's packed source low/high bytes only.
        row['after_hex'] = data.hex()
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--baseline', type=Path, default=ROOT / 'build/frozen-menu-start-v043-final')
    parser.add_argument('--cpu-proof', type=Path, default=ROOT / 'analysis/frontend-v044-cpu/proof.json')
    parser.add_argument('--init-cpu-proof', type=Path, default=ROOT / 'analysis/loader-init-v044-cpu/proof.json')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    current, baseline = args.build.resolve(), args.baseline.resolve()
    old = json.loads((baseline / 'manifest-auto.json').read_text())
    new = json.loads((current / 'manifest-auto.json').read_text())
    assert file_sha(baseline / 'katakis-auto.d64') == old['disk_sha256'] == BASE_SHA
    assert old['version'] == '0.4.3' and new['version'] == '0.4.4'
    audits = [audit(folder / 'katakis-auto.d64', folder / 'manifest-auto.json') for folder in (baseline, current)]

    assert len(old['resources']) == len(new['resources']) == 28
    resources = []
    low_changes = []
    for previous, now in zip(old['resources'], new['resources']):
        assert previous['role'] == now['role'] and previous['id'] == now['id']
        assert previous['original_prg_sha256'] == now['original_prg_sha256']
        before, after = source(baseline, previous), source(current, now)
        assert sha(before) == previous['patched_prg_sha256']
        assert sha(after) == now['patched_prg_sha256']
        assert previous['destination'] == now['destination'] and previous['raw_bytes'] == now['raw_bytes']
        packed_before, packed_after = source(baseline, previous, 'packed'), source(current, now, 'packed')
        assert sha(packed_before) == previous['packed_sha256'] and sha(packed_after) == now['packed_sha256']
        logical_same, packed_same = before == after, packed_before == packed_after
        if now['role'] == 'game-core-low':
            low_changes = changed_addresses(before, after)
            assert set(low_changes) <= POINTER_BYTES, ('Unexpected low-core change', low_changes)
        elif now['role'] == 'ending':
            assert logical_same and sha(after) == ENDING_SHA
        else:
            assert logical_same and packed_same, now['role']
        resources.append(dict(id=now['id'], role=now['role'],
                              original_sha256=now['original_prg_sha256'],
                              logical_unchanged=logical_same, packed_unchanged=packed_same,
                              previous_logical_sha256=sha(before), current_logical_sha256=sha(after),
                              previous_packed_sha256=sha(packed_before), current_packed_sha256=sha(packed_after)))
    assert sum(row['logical_unchanged'] for row in resources if row['role'] != 'game-core-low') == 27

    components = {}
    for name in ('backend', 'trainer', 'saver', 'stream'):
        before, after = hashes(old[name]), hashes(new[name])
        containers = {}
        if name == 'saver':
            for key in ('/resident_object_sha256', '/install_object_sha256'):
                containers[key] = dict(previous=before.pop(key), current=after.pop(key))
        init_changes = {}
        if name == 'backend':
            for key in ('/init_sha256','/init_source_sha256'):
                init_changes[key]=dict(previous=before.pop(key),current=after.pop(key))
        assert before == after, name
        if 'symbols' in old[name] and name != 'backend':
            assert old[name]['symbols'] == new[name]['symbols'], name
        if name == 'backend':
            for key,value in old[name]['symbols'].items():
                if key not in new[name]['symbols']:raise AssertionError(('Missing backend symbol',key))
                other=new[name]['symbols'][key]
                assert value==other or (0x9000<=value<0x9100 and 0x9000<=other<0x9100),(key,value,other)
        if name == 'backend':
            assert old[name]['configuration'] == new[name]['configuration']
            assert old[name]['source_edits'] == new[name]['source_edits']
        if name == 'stream':
            assert old[name] == new[name]
        components[name] = dict(unchanged=not bool(init_changes),runtime_unchanged=True,init_changed=bool(init_changes),runtime_and_source_hashes=after,initializer_changes=init_changes)
        if containers:
            components[name]['non_runtime_object_containers'] = containers
    for name in ('options', 'intro_controls', 'ending_controls', 'gameplay_fixes',
                 'ntsc_ending_adapter', 'ending_menu_return', 'runtime_symbols'):
        assert old[name] == new[name], name
    emitted = {}
    for name in ('boot-code.bin', 'runtime-flat.bin', 'save.bin', 'lives-helper.bin', 'options.bin'):
        before, after = (folder / name for folder in (baseline, current))
        assert before.read_bytes() == after.read_bytes(), name
        emitted[name] = file_sha(after)

    assert len(old['auxiliary_resources']) == len(new['auxiliary_resources'])
    menus = []
    initializers = []
    auxiliary = []
    for previous, now in zip(old['auxiliary_resources'], new['auxiliary_resources']):
        assert previous['role'] == now['role'] and previous['id'] == now['id']
        before, after = source(baseline, previous), source(current, now)
        if now['role'] == 'menu-overlay':
            assert before != after
            menus = [before, after]
        elif now['role'] == 'loader-init':
            assert before[:2]==after[:2]==bytes.fromhex('0090') and len(before)==len(after)
            init_addresses=changed_addresses(before,after)
            assert init_addresses and set(init_addresses)<=set(range(0x9000,0x9100)),init_addresses
            assert before[2+0x100:]==after[2+0x100:],'Native installer/templates changed'
            assert sha(before[2:]) == old['backend']['init_sha256']
            assert sha(after[2:]) == new['backend']['init_sha256']
            initializers = [before, after]
        else:
            assert before == after and hashes(previous) == hashes(now), now['role']
        auxiliary.append(dict(role=now['role'], unchanged=before == after,
                              previous_sha256=sha(before), current_sha256=sha(after)))
    assert len(menus) == len(initializers) == 2
    menu_base = 0xc000
    old_front, new_front = old['frontend'], new['frontend']
    assert new_front['source_sha256'] == FRONTEND_SOURCE_SHA
    assert new_front['binary_sha256'] == FRONTEND_BINARY_SHA
    assert old_front['source_sha256'] != new_front['source_sha256']
    assert old_front['assembler_sha256'] == new_front['assembler_sha256']
    menu_changes = changed_addresses(*menus)
    assert set(menu_changes) <= set(range(0xc000, 0xcc00)) | set(range(0xce87, 0xcea2))
    assert menus[0][:2]==menus[1][:2] and all(menus[i][2+at]==0x4c for i in (0,1) for at in (0,3,6))
    assert old_front['lazy_startup'] == {k:v for k,v in new_front['lazy_startup'].items() if k!='init_available_values'}
    assert set(new_front['lazy_startup']['init_available_values'])=={'1','2'}
    fixed = ('FrontendEntry', 'FrontendReenter', 'FrontendWarmEntry', 'ApplyOptions',
             'RuntimeFontBackup', 'MemoryDepacker', 'MenuMemDepack', 'FrontendEnd',
             'WarmSfxExitOperand', 'BackupScores')
    for name in fixed:
        assert old_front['symbols'][name] == new_front['symbols'][name], name
    assert new_front['symbols']['FrontendCodeEnd'] <= 0xcc00
    assert new_front['symbols']['ReadFire'] == 0xce87
    assert new_front['symbols']['ReadMenuKey'] == 0xce90
    assert new_front['symbols']['MenuInputCodeEnd'] == 0xcea2 <= 0xceb0
    start = 2 + 0xce87 - menu_base
    helper_changes=[0xce87+i for i,(a,b) in enumerate(zip(menus[0][start:start+27],menus[1][start:start+27])) if a!=b]
    assert set(helper_changes)<=set((0xce91,0xce92))
    assert menus[1][start+9:start+12]==bytes([0x20,new_front['symbols']['ReadKey']&255,new_front['symbols']['ReadKey']>>8])
    assert menus[1][start:start+9] == bytes.fromhex('ad00dc2d01dc291060')
    # Remove the separately linked, unchanged options fragment to verify the
    # actual frontend bytes against its assembler and CPU-proof hashes.
    for folder, menu, frontend in zip((baseline, current), menus, (old_front, new_front)):
        raw = bytearray(menu[2:])
        options = (folder / 'options.bin').read_bytes()
        assert raw[0xcc00 - menu_base:0xcc00 - menu_base + len(options)] == options
        raw[0xcc00 - menu_base:0xcc00 - menu_base + len(options)] = b'\xff' * len(options)
        assert sha(raw) == frontend['binary_sha256']
    decoder_at = 2 + 0xceb0 - menu_base
    font_at = 2 + 0xcda0 - menu_base
    assert menus[0][decoder_at:] == menus[1][decoder_at:]
    assert menus[0][font_at:start] == menus[1][font_at:start] == bytes(0xe7)
    assert all(new_front[key]['maximum_printable_columns'] < 40 and new_front[key]['rows_used'] < 25
               for key in ('main_text_layout', 'help_text_layout'))

    old_end = next(row for row in old['resources'] if row['role'] == 'ending')
    new_end = next(row for row in new['resources'] if row['role'] == 'ending')
    wire_before, wire_after = source(baseline, old_end, 'wire_source'), source(current, new_end, 'wire_source')
    wire_changes = changed_addresses(wire_before, wire_after)
    assert sha(wire_before) == old_end['wire_prg_sha256'] and sha(wire_after) == new_end['wire_prg_sha256']
    assert set(wire_changes) <= set(range(0x6800, 0x73f9))
    assert wire_after[2 + 0x73f9 - 0x6800:] == source(current, new_end)[2:]
    cache_fields = {'cache_bytes', 'menu_prg_sha256', 'cache_sha256'}
    assert {k:v for k,v in old['combined_ending_menu'].items() if k not in cache_fields} == {
        k:v for k,v in new['combined_ending_menu'].items() if k not in cache_fields}
    menu_row = next(row for row in new['auxiliary_resources'] if row['role'] == 'menu-overlay')
    cache = source(current, menu_row, 'packed')[2:]
    cache_meta = new['combined_ending_menu']
    assert len(cache) == cache_meta['cache_bytes'] <= cache_meta['cache_capacity'] == 0x73f9 - 0x6800
    assert sha(cache) == cache_meta['cache_sha256'] and sha(menus[1]) == cache_meta['menu_prg_sha256']
    assert wire_after[2:2 + len(cache)] == cache
    assert wire_after[2 + len(cache):2 + 0x73f9 - 0x6800] == bytes(cache_meta['cache_capacity'] - len(cache))

    before_boot, after_boot = ((folder / 'boot-unpacked.prg').read_bytes() for folder in (baseline, current))
    assert sha(before_boot) == old['boot_unpacked_sha256'] and sha(after_boot) == new['boot_unpacked_sha256']
    boot_changes = changed_addresses(before_boot, after_boot)
    assert set(boot_changes) == set(menu_changes) | set(low_changes) | set(init_addresses)
    boot_at = 2 + menu_base - int.from_bytes(after_boot[:2], 'little')
    assert before_boot[boot_at:] == menus[0][2:] and after_boot[boot_at:] == menus[1][2:]
    for boot, initializer in zip((before_boot, after_boot), initializers):
        init_at = 2 + 0x9000 - int.from_bytes(boot[:2], 'little')
        assert boot[init_at:init_at + len(initializer) - 2] == initializer[2:], 'Bootstrap initializer differs from auxiliary CPU-bound image'
    assert [normalize_patch(row) for row in old['patches']] == [normalize_patch(row) for row in new['patches']], 'Ordered game patch log changed'

    cpu_path = args.cpu_proof.resolve()
    cpu = json.loads(cpu_path.read_text())
    assert cpu['status'] == 'pass'
    assert cpu['frontend_source_sha256'] == new_front['source_sha256']
    assert cpu['frontend_binary_sha256'] == new_front['binary_sha256']
    assert cpu['main_input_map_cases'] == 1024
    assert len(cpu['start_release_before_load']) == 4 and all(row['held_blocks_all_loads'] for row in cpu['start_release_before_load'])
    assert len(cpu['held_reentry']) == 3 and all(row['release_reaches_main_wait_without_start'] for row in cpu['held_reentry'])
    assert not any(row['accepted'] for row in cpu['dialog_controls'] if row['input'] != 'Return')
    assert {(row['action'], row['requested_policy'], row['init_available']) for row in cpu['warm']} == {
        (action, policy, 1 + policy) for action in (1, 2) for policy in (0, 1)}
    assert len(cpu['warm_policy_routes']) == 6

    init_cpu_path = args.init_cpu_proof.resolve()
    init_cpu = json.loads(init_cpu_path.read_text())
    assert init_cpu['status'] == 'pass'
    assert init_cpu['init_sha256'] == new['backend']['init_sha256'] == sha(initializers[1][2:])
    assert init_cpu['baseline_init_sha256'] == old['backend']['init_sha256'] == sha(initializers[0][2:])
    assert init_cpu['init_source_sha256'] == new['backend']['init_source_sha256'] == file_sha(ROOT/'src/loader/krill-init-v044.s')
    assert new_front['lazy_startup']['init_available'] == 0x6704
    assert init_cpu['init_adapter_bytes'] <= init_cpu['init_adapter_limit'] == 256
    assert sha(initializers[1][2:2 + init_cpu['init_adapter_bytes']]) == init_cpu['adapter_sha256']
    guard_at = 2 + new['backend']['symbols']['BusWaitRound'] - 0x9000 - 7
    assert initializers[1][guard_at:guard_at + 5] == bytes.fromhex('ad0467c902'), 'Initializer policy guard does not read frontend InitAvailable at $6704'
    assert init_cpu['cold_fixture_cases'] == 256 and init_cpu['warm_fixture_cases'] == 5 and init_cpu['full_init_cases'] == 32
    assert all(init_cpu[key] for key in ('cold_skip_with_busy_IEC','always_normalizes_CIA2_exactly',
        'warm_wait_requires_both_DATA_and_CLK_high','original_16_round_bound_preserved',
        'public_carry_ABI_preserved','no_options_scores_boot_device_changes','all_pristine_runtime_templates_restored_exactly'))
    assert len(init_cpu['warm_emitted_baseline_comparisons']) == 5
    assert all(row['identical_poll_count_and_result'] and row['added_policy_check_cycles'] == 8
               for row in init_cpu['warm_emitted_baseline_comparisons'])

    old_files, new_files = ({row['name']:row for row in result['directory']} for result in audits)
    assert old_files.keys() == new_files.keys()
    changed_files = [name for name in old_files if old_files[name]['sha256'] != new_files[name]['sha256']]
    assert set(changed_files) <= {'1C','02','1B'} and {'1C','1B'} <= set(changed_files)
    old_chains, new_chains = (chains((folder / 'katakis-auto.d64').read_bytes()) for folder in (baseline, current))
    chain_changes = [name for name in old_chains if old_chains[name] != new_chains[name]]
    allocation = dict(all_file_chains_identical=old_chains == new_chains,
                      changed_file_chains=chain_changes,
                      file_chains=[dict(name=name, payload_unchanged=old_files[name]['sha256'] == new_files[name]['sha256'],
                                        previous=old_chains[name], current=new_chains[name],
                                        previous_blocks=old_files[name]['blocks'], current_blocks=new_files[name]['blocks'])
                                   for name in old_chains])
    report = dict(schema_version=1, status='pass', scope=__doc__,
        image_sha256=new['disk_sha256'], manifest_sha256=file_sha(current / 'manifest-auto.json'),
        baseline_image_sha256=BASE_SHA, baseline_manifest_sha256=file_sha(baseline / 'manifest-auto.json'),
        source_image_unchanged=True, original_resource_hashes_retained=28,
        unchanged_non_low_logical_resources=27, resources=resources, components=components,
        unchanged_emitted_runtime_fragments=emitted, auxiliary_resources=auxiliary,
        original_game_code_unchanged_except_ending_source_pointer=True,
        low_core_changed_addresses=low_changes, ending_logical_sha256=ENDING_SHA,
        frontend_changed_expected=True, frontend_source_sha256=new_front['source_sha256'],
        frontend_binary_sha256=new_front['binary_sha256'], frontend_changed_addresses=menu_changes,
        fixed_frontend_abi_unchanged=True, compiled_options_fragment_unchanged=True,
        frontend_font_backup_and_decoder_unchanged=True, input_helper_range=[0xce87,0xcea2],
        ending_cached_menu_matches_current_frontend=True, ending_wire_changed_addresses=wire_changes,
        cached_menu_bytes=cache_meta['cache_bytes'], cached_menu_capacity=cache_meta['cache_capacity'],
        bootstrap_changes_only_frontend_initializer_and_ending_pointer=True, initializer_changed_addresses=init_addresses, native_installer_and_templates_unchanged=True, bootstrap_changed_addresses=boot_changes,
        intro_controls_unchanged=True, ending_controls_unchanged=True, options_unchanged=True,
        original_ordered_game_patch_log_preserved=True, added_game_patches=[],
        changed_dos_files=changed_files, allocation=allocation,
        frontend_cpu_proof=dict(status='pass',path=str(cpu_path.relative_to(ROOT)),sha256=file_sha(cpu_path),
            current_manifest_sha256=file_sha(current / 'manifest-auto.json'),source_sha256=new_front['source_sha256'],
            binary_sha256=new_front['binary_sha256'],typed_main_input_cases=cpu['main_input_map_cases'],
            scope=cpu['scope']),
        initializer_cpu_proof=dict(status='pass',path=str(init_cpu_path.relative_to(ROOT)),sha256=file_sha(init_cpu_path),
            current_manifest_sha256=file_sha(current / 'manifest-auto.json'),init_sha256=new['backend']['init_sha256'],
            source_sha256=init_cpu['init_source_sha256'],actual_auxiliary_and_bootstrap_bytes_exact=True,
            shared_frontend_policy_address=0x6704,scope=init_cpu['scope']),
        inherited_qualification=dict(summary='tests/menu-start-v043-final/SUMMARY.json',
            image_sha256=BASE_SHA,native_cases_rerun_on_current_image=False,
            limits='This report is byte/static inheritance evidence; current native menu-start cases are separate'),
        baseline_disk_audit=audits[0],disk_audit=audits[1])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    assert not args.output.exists(), 'Keep previous audit evidence immutable'
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(status='pass',image_sha256=new['disk_sha256'],changed_dos_files=changed_files,
                         changed_file_chains=chain_changes,cached_menu_bytes=cache_meta['cache_bytes']),indent=2))


if __name__ == '__main__':
    main()
