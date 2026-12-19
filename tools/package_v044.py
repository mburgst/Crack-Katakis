"""Assemble the Krill v0.4.4 loader-init buddy pack from digest-bound passing evidence.

Does not build, qualify, replace an earlier release, or include VICE. Stage only
after new loader-init/RR, trainer-start, static-diff and rebuild gates pass.
The v0.4 29-case matrix/timings, v0.4.1 intro and v0.4.2 ending cases retain
their original inherited scopes.
Refresh portable authoring helpers, generate CONTENTS for portable QA, then
finalize the verified ZIP.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,zipfile
from audit_release import audit
from backend_contract import BackendContract
from qualify_krill_matrix import plan

ROOT=Path(__file__).resolve().parents[1]
AUTHOR=ROOT/'handoff/authoring-v044'
OLD=ROOT/'handoff/staging/Katakis_Buddy_Test_Pack'
VERSION='0.4.4'
SOURCE_NAME='Katakis_Ultimate_v0.4.4-sources.zip'
BUDDY_NAME='Katakis_Ultimate_v0.4.4_Buddy_Test_Pack.zip'
BASELINE_V043_SHA='2237f9534664e8c1e36a9040fd58f74c78189d067aedf7ab2fe26642adce8479'
BASELINE_V042_SHA='9985a337a409a6f8de0c9b7b1d5ca2518f64876d4535b91846dae467e04c5133'
BASELINE_V041_SHA='bb21428d5214c927272d5277bc292e42bee4770a15cd5251bb8825b34767916d'
BASELINE_V04_SHA='639c3a85faa9851c24215460fc3853818d1ce4d399dc9ad1eca694abd5bc6b36'
KRILL_V03_SHA='8ce3b285e201ea5192dba586a81a0a9e2c538239f8e005f6761951ef1b1f5d2f'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,v):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2)+'\n')
def copy(a,b):
    b.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(a,b)
def allowed(p):
    p=Path(p);name=p.name.lower();parts=[v.lower() for v in p.parts]
    if '__pycache__' in parts or '.git' in parts or p.suffix.lower()=='.pyc':return False
    if any(parts[i:i+2]==['runtime','vice'] for i in range(len(parts)-1)):return False
    if name in ('x64.exe','x64sc.exe','x128.exe','xvic.exe','xplus4.exe','c1541.exe','vsid.exe'):return False
    return not (name.startswith(('vice-','gtk3vice-','sdl2vice-','winvice-')) and name.endswith(('.zip','.tar.gz','.7z','.exe')))
def tree(a,b):
    for p in Path(a).rglob('*'):
        if p.is_file() and allowed(p):copy(p,b/p.relative_to(a))
def archive(p,items):
    with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for source,name in sorted(items,key=lambda x:x[1]):
            assert allowed(Path(name)),name
            item=zipfile.ZipInfo(name,(2026,10,28,0,0,0));item.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(item,source.read_bytes())
    with zipfile.ZipFile(p) as z:assert z.testzip() is None
def resolved(value):
    p=Path(value);p=p if p.is_absolute() else ROOT/p
    p=p.resolve();assert p.is_relative_to(ROOT),('Evidence outside project',p)
    return p
def load(p):return json.loads(Path(p).read_text())
def bound_digest(r,digest):
    return digest in (r.get('image_sha256'),r.get('input_sha256'),r.get('source_sha256'),r.get('frozen_image_sha256'),r.get('disk_sha256'))

def strict_evidence(summary,digest,manifest):
    s=load(summary);assert s['status']=='pass' and s['image_sha256']==digest
    assert s['manifest_sha256']==sha(manifest) and s['source_image_unchanged']
    expected={r['name'] for r in plan(manifest.parent/'katakis-auto.d64',manifest,summary.parent,ROOT/'fixture.crt')}
    expected.update(('save-ar6-cold-reload','compiled-options'))
    cases={r['name']:r for r in s['cases']};assert expected<=cases.keys(),('Missing production cases',sorted(expected-cases.keys()))
    found=[]
    for name in sorted(expected):
        case=cases[name];assert case['status']=='pass',(name,case)
        path=resolved(case['evidence']);assert sha(path)==case['proof_sha256'],('Changed evidence',name)
        r=load(path);assert bound_digest(r,digest),(name,'Different source disk')
        if name=='compiled-options':
            assert r['status']=='pass' and r['compiled_cases']==3072
            assert r['master_off_cases']==r['master_on_cases']==1536
            assert len(r['cases'])==3072 and all(c['whole_low_core_exact'] and c['other_memory_exact'] and not c['unexpected_stores'] for c in r['cases'])
            assert any(b['same_disk_as_compiled_fixture'] and b['native_disk_sha256']==digest and b['all_sites_exact'] for b in r['native_bindings'])
        else:
            assert not r.get('error') and r['closure']['process_closed'] and not r['closure'].get('kill_used')
            assert r.get('input_image_unchanged',r.get('source_image_unchanged',False))
            if name.startswith('levels-'):assert r['status']=='pass' and r['all_12_levels_and_ending_loaded_exactly'] and r['ending_visible_text_verified']
            if name.startswith('menu-'):assert r['status']=='pass' and r['checks'] and all(r['checks'].values())
            if name.startswith('save-') and name!='save-ar6-cold-reload':assert r['save_fixture']['result_matches_media']
            if name=='save-ar6-cold-reload':assert r['startup_highscore']['actual_loaded_exact']
            if name=='hotkeys':assert r['native_F3']['original_victory_and_next_level']
            if name in ('natural-f3','natural-f5'):assert 'natural' in r['status'] and r['mode']==name[-2:].upper()
        found.append((path,r))
    # Extra matching native receipts may add detail, never satisfy a missing case.
    known={p for p,r in found}
    for path in (
        ROOT/'tests/streamline-v04-03-critical-history8/result.json',
        ROOT/'tests/streamline-v04-03-critical-auto-kernal8/result.json',
        ROOT/'tests/streamline-v04-03-critical-auto-kernal9/result.json',
    ):
        if not path.is_file():continue
        r=load(path)
        if not bound_digest(r,digest):continue
        assert r['status']=='pass' and not r.get('error')
        assert r['manifest_sha256']==sha(manifest)
        assert r['checks'] and all(r['checks'].values())
        assert r['closure']['process_closed'] and not r['closure'].get('kill_used')
        assert r['source_image_unchanged'] and not r['game_memory_writes'] and not r['game_register_writes']
        found.append((path,r));known.add(path)
    for base in (ROOT/'analysis/native',ROOT/'tests/streamline-v04-final'):
        for p in base.rglob('*.json'):
            if p in known or p.name not in ('result.json','probe.json','qualification.json'):continue
            try:r=load(p)
            except (OSError,ValueError):continue
            if not bound_digest(r,digest) or r.get('error') or not r.get('closure',{}).get('process_closed'):continue
            if not r.get('input_image_unchanged',r.get('source_image_unchanged',False)):continue
            found.append((p,r));known.add(p)
    return s,found

def intro_evidence(summary,digest,manifest):
    """Authenticate the released v0.4.1 intro baseline under its own digest."""
    s=load(summary)
    assert s['status']=='pass' and s['image_sha256']==digest
    assert s['manifest_sha256']==sha(manifest) and s['source_image_unchanged']
    assert s['all_owned_processes_closed_normally']
    cases=s['cases']
    expected={'pal8-space','pal8-port1','pal8-port2','ntsc8-space','ntsc8-port2','kernal9-space','1581-port2'}
    assert {case['name'] for case in cases}==expected, 'Complete released seven-case intro baseline required'
    found=[]
    for case in cases:
        assert case['status']=='pass',case
        path=resolved(case['evidence']);assert sha(path)==case['proof_sha256']
        r=load(path);assert r['status']=='pass' and bound_digest(r,digest)
        assert r['manifest_sha256']==sha(manifest)
        assert r['script_sha256']==sha(ROOT/'tools/qualify_intro_controls.py')
        assert r['closure']['process_closed'] and not r['closure'].get('kill_used')
        assert r.get('input_image_unchanged',r.get('source_image_unchanged',False))
        assert r['game_ram_writes'] is False and r['game_register_writes'] is False
        required=('actual_show_intro_boot','minimal_intro_helper_reads_cia_without_writes',
            'neutral_nonspace_and_directions_do_not_exit','released_negative_inputs_restore_cia_state',
            'original_intro_irq_remains_active','original_intro_vic_updates_remain_active',
            'original_intro_display_remains_enabled',
            'held_selected_control_accepted_and_poll_state_preserved','input_released_and_intro_exits_once',
            'selected_backend_and_high_core_exact','original_title_F1_and_both_level01_resources_exact',
            'ordinary_gameplay_continues_without_extra_intro_exit','private_media_unchanged',
            'source_image_unchanged','owned_process_closed_normally')
        assert all(r['checks'][name] is True for name in required)
        found.append((path,r))
    # Named positive/negative observations establish the exit and continuation;
    # a case filename alone never meets this gate.
    assert all(r.get('checks') and all(r['checks'].values()) for p,r in found)
    settings={r['case']:(r['control'],r['machine'],r['device'],r['passive_device'],r['kernal'],r['drive_type']) for p,r in found}
    assert settings=={
        'pal8-space':('space','pal',8,None,False,1541),'pal8-port1':('port1','pal',8,None,False,1541),
        'pal8-port2':('port2','pal',8,None,False,1541),'ntsc8-space':('space','ntsc',8,None,False,1541),
        'ntsc8-port2':('port2','ntsc',8,None,False,1541),'kernal9-space':('space','pal',9,8,True,1541),
        '1581-port2':('port2','pal',8,None,False,1581)}
    d81=next(r for p,r in found if r['drive_type']==1581)
    assert d81['media']['source_d64_sha256']==digest and d81['media']['all_file_bytes_readback_exact']
    assert len(d81['media']['files'])==32 and all(row['readback_exact'] for row in d81['media']['files'])
    assert d81['private_media_initial_sha256']==d81['private_media_final_sha256']==d81['media']['sha256']
    return s,found


def inherited_ending_evidence(summary,digest,manifest):
    """Authenticate the released v0.4.2 ending baseline under its own digest."""
    s=load(summary)
    assert s['status']=='pass' and s['image_sha256']==digest
    assert s['manifest_sha256']==sha(manifest) and s['source_image_unchanged']
    assert s['all_owned_processes_closed_normally']
    expected={'pal8-space','pal8-port1','pal8-port2','ntsc8-space','ntsc8-port2','kernal9-space','1581-port2'}
    assert {case['name'] for case in s['cases']}==expected
    from qualify_combined_loader import read_disk
    source_files=read_disk((manifest.parent/'katakis-auto.d64').read_bytes())
    found=[]
    for case in s['cases']:
        path=resolved(case['evidence']);assert case['status']=='pass' and sha(path)==case['proof_sha256']
        r=load(path);assert r['status']=='pass' and bound_digest(r,digest)
        assert r['manifest_sha256']==sha(manifest) and r['script_sha256']==sha(ROOT/'tools/qualify_ending_controls.py')
        assert r['closure']['process_closed'] and not r['closure'].get('kill_used')
        assert r['source_image_unchanged'] and r['game_ram_writes'] is False and r['game_register_writes'] is False
        assert r['checks'] and all(r['checks'].values())
        required=('ending_route_resource_and_backend_exact','minimal_helper_and_actual_cia_state_exact',
            'original_final_screen_visible_and_negative_inputs_rejected','held_control_accepted_with_cpu_and_cia_latches_preserved',
            'cached_menu_return_uses_zero_disk_calls','held_input_does_not_trigger_menu_actions_or_modify_state',
            'released_input_returns_to_normal_menu','view_displays_current_persistent_scores',
            'master_off_restart_and_high_core_exact','original_title_F1_and_level01_resources_exact',
            'ordinary_gameplay_continues','private_media_unchanged','source_image_unchanged','owned_process_closed_normally')
        assert all(r['checks'][key] is True for key in required)
        assert not any(r['ending_return_disk_call_counts'].values())
        assert not any(r['held_menu_safety']['action_hits'].values()) and not r['held_menu_safety']['option_writes']
        assert r['held_menu_safety']['selected_input_still_held']
        assert r['private_media_initial_sha256']==r['private_media_final_sha256']
        assert r['valid_score_fixture_seeded']==(r['drive_type']!=1581)
        if r['drive_type']!=1581:
            assert r['clean_media_sha256']==digest
            private=path.parent/'working-copy.d64';assert sha(private)==r['private_media_final_sha256']
            private_files=read_disk(private.read_bytes());assert private_files.keys()==source_files.keys()
            assert {name for name in source_files if source_files[name]!=private_files[name]}=={'1F'}
        if r['route']=='level12':
            assert r['checks']['actual_selected_level12_and_original_completion']
            assert len(r['level12_resources'])==2 and all(row['matches_candidate_expected'] for row in r['level12_resources'])
        found.append((path,r))
    settings={r['case']:(r['control'],r['machine'],r['device'],r['passive_device'],r['kernal'],r['drive_type']) for p,r in found}
    assert settings=={
        'pal8-space':('space','pal',8,None,False,1541),'pal8-port1':('port1','pal',8,None,False,1541),
        'pal8-port2':('port2','pal',8,None,False,1541),'ntsc8-space':('space','ntsc',8,None,False,1541),
        'ntsc8-port2':('port2','ntsc',8,None,False,1541),'kernal9-space':('space','pal',9,8,True,1541),
        '1581-port2':('port2','pal',8,None,False,1581)}
    assert {r['case']:r['route'] for p,r in found}=={name:('level12' if name=='pal8-space' else 'preview') for name in expected}
    d81=next(r for p,r in found if r['drive_type']==1581)
    assert d81['media']['source_d64_sha256']==digest and d81['media']['all_file_bytes_readback_exact']
    assert len(d81['media']['files'])==32 and all(row['readback_exact'] for row in d81['media']['files'])
    assert d81['private_media_initial_sha256']==d81['private_media_final_sha256']==d81['media']['sha256']
    return s,found


def ending_diff_evidence(path,digest,manifest,baseline_manifest):
    r=load(path)
    assert r['status']=='pass' and r['image_sha256']==digest and r['manifest_sha256']==sha(manifest)
    assert r['baseline_image_sha256']==BASELINE_V041_SHA and r['baseline_manifest_sha256']==sha(baseline_manifest)
    assert r['source_image_unchanged'] and r['original_resource_hashes_retained']==28
    assert r['unchanged_non_ending_resources']==26
    assert all(r[key] for key in ('all_auxiliary_payloads_unchanged','options_unchanged',
        'low_core_code_unchanged_except_ending_source_address','bootstrap_code_unchanged_except_ending_source_address',
        'cached_menu_unchanged','intro_controls_unchanged','original_ending_content_and_cleanup_unchanged_except_input_check'))
    assert all(r['components'][name]['unchanged'] for name in ('backend','frontend','trainer','saver','stream'))
    assert r['added_patches'] and all(row['role']=='ending' for row in r['added_patches'])
    assert '1B' in r['changed_dos_files'] and set(r['changed_dos_files'])<=set(('1B','02','1C'))
    assert set(r['low_core_changed_addresses'])<=set((0x0ad7,0x0af8))
    assert set(r['bootstrap_changed_addresses'])<=set((0x0ad7,0x0af8))
    assert set(r['ending_changed_addresses'])<=set(range(0x83ab,0x83b0))|set(range(0x83e7,0x83f0))
    assert r['allocation']['all_file_chains_identical']==(not r['allocation']['changed_file_chains'])
    assert not r['inherited_qualification']['native_cases_rerun_on_current_image']
    return r


def ending_cpu_evidence(path,current,baseline):
    r=load(path);assert r['status']=='pass'
    ending=next(row for row in current['resources'] if row['role']=='ending')
    old=next(row for row in baseline['resources'] if row['role']=='ending')
    assert r['original_ending_sha256']==ending['original_prg_sha256']
    assert r['accepted_v041_ending_sha256']==old['patched_prg_sha256']
    assert r['patched_ending_sha256']==ending['patched_prg_sha256']
    assert r['source_sha256']==sha(ROOT/'src/fixes/ending_controls.py')
    assert r['helper_sha256']==hashlib.sha256(bytes.fromhex('ad00dc2d01dc291060')).hexdigest()
    assert r['cpu_cases']==65700 and r['exhaustive_pin_pairs']==65536 and r['flag_combinations']==16
    assert r['poll_cycles']==[28,29]
    assert all(r[key] for key in ('all_X_Y_SP_and_C_I_D_V_preserved','no_CIA_VIC_SID_or_ZP_writes',
        'only_call_stack_writes','original_final_entry_branch_return_and_NTSC_helpers_unchanged'))
    snapshot=resolved(r['snapshot']['path']);assert sha(snapshot)==r['snapshot']['sha256']
    assert r['snapshot']['pra_prb_ddra_ddrb']=='7f00ff00' and r['snapshot']['cia1_module_version']==[2,5]
    return r


def current_cache_evidence(path,m):
    r=load(path)
    assert r['status']=='pass' and not r['native_ending_or_vic_dma_qualification']
    assert r['exact_menu_output'] and r['packed_cache_unchanged'] and r['options_exact'] and r['scores_exact']
    assert r['cache_payload_bytes']<=3065 and r['cached_source']==0x6800 and r['decoded_destination']==0xc000
    assert {row['name']:row['sha256'] for row in r['actual_resident_segments']}=={
        row['name']:row['prg_sha256'] for row in m['backend']['segments']}
    ending=next(row for row in m['resources'] if row['role']=='ending')
    menu=next(row for row in m['auxiliary_resources'] if row['role']=='menu-overlay')
    assert r['menu_prg_sha256']==m['combined_ending_menu']['menu_prg_sha256']
    assert r['cache_prg_sha256']==menu['packed_sha256']
    wire=r['sequential_wire_and_return']
    assert wire['status']=='pass' and wire['wire_prg_sha256']==ending['packed_sha256']
    assert wire['container_prg_sha256']==ending['wire_prg_sha256']
    assert wire['logical_ending_sha256']==ending['patched_prg_sha256']
    assert all(wire[key] for key in ('wire_decodes_entire_container_exact','return_helper_decodes_cached_menu_exact',
        'logical_ending_preserved','packed_cache_preserved','options_scores_preserved',
        'black_blank_register_writes','kernal_visibility_restored'))
    return r


def current_transition_evidence(path,digest,manifest):
    r=load(path)
    assert r['status']=='pass' and r['image_sha256']==digest and r['manifest_sha256']==sha(manifest)
    assert r['source_image_unchanged'] and r['closure']['process_closed'] and not r['closure'].get('kill_used')
    assert not r['game_ram_writes'] and not r['game_register_writes']
    assert r['emulated_cpu_cycles'] and not r['host_warp_time_used']
    assert r['cold_load_count']==1 and len(r['cold_loads'])==1
    assert r['cold_loads'][0]['api']=='kernal' and r['cold_loads'][0]['name']=='*'
    assert [row['name'] for row in r['ending_preview_loads']]==['1B']
    visible=r['menu_visible_observation']
    assert visible['display_enabled'] and visible['raster_wraps']>=2 and visible['visible_upper_bound_not_first_pixel']
    for key in ('ending_cache_cpu_access_proof','ending_score_cpu_access_proof'):
        assert r[key]['all_zero'] and r[key]['bytes_unchanged']
    returned=r['ending_return']
    assert not returned['disk_requests'] and not any(returned['disk_call_hits'].values())
    assert all(returned[key] for key in ('menu_ready','menu_visible','options_exact','scores_exact','boot_device_exact',
        'same_pixels_as_cold_menu'))
    assert returned['cold_menu_png_sha256']==returned['returned_menu_png_sha256']
    assert sha(path.parent/'trainer-complete-scanout.png')==returned['cold_menu_png_sha256']
    assert sha(path.parent/'ending-return-menu-visible.png')==returned['returned_menu_png_sha256']
    return r


def menu_start_evidence(summary,digest,manifest):
    s=load(summary)
    assert s['status']=='pass' and s['image_sha256']==digest and s['manifest_sha256']==sha(manifest)
    assert s['source_image_unchanged'] and s['all_owned_processes_closed_normally']
    expected={'pal8-return','pal8-space','pal8-port1','pal8-port2','ntsc8-space','ntsc8-port2','kernal9-space','kernal9-return','1581-port2'}
    assert {row['name'] for row in s['cases']}==expected
    from qualify_combined_loader import read_disk
    source_files=read_disk((manifest.parent/'katakis-auto.d64').read_bytes())
    found=[]
    for case in s['cases']:
        path=resolved(case['evidence']);assert case['status']=='pass' and sha(path)==case['proof_sha256']
        r=load(path);assert r['status']=='pass' and bound_digest(r,digest) and r['manifest_sha256']==sha(manifest)
        assert r['script_sha256']==sha(ROOT/'tools/qualify_menu_start_controls.py')
        assert r['game_ram_writes'] is False and r['game_register_writes'] is False
        assert r['source_image_unchanged'] and r['closure']['process_closed'] and not r['closure'].get('kill_used')
        assert r['checks'] and all(r['checks'].values())
        required=('cold_entry_requires_release_before_fresh_start','neutral_nonstart_keys_and_directions_do_not_start',
            'ordinary_setting_keys_preserve_selected_options_without_starting',
            'score_help_and_reset_cancel_keep_original_navigation_and_data',
            'fresh_selected_start_accepted_once_and_waits_for_release_before_loading',
            'release_launches_exact_original_intro_with_selected_settings_and_scores',
            'original_intro_is_shown_and_not_skipped_by_held_start',
            'fresh_intro_exit_preserves_cia_and_selected_game_backend',
            'original_title_F1_and_level01_resources_exact','ordinary_gameplay_continues',
            'private_media_unchanged','source_image_unchanged','owned_process_closed_normally')
        assert all(r['checks'][key] is True for key in required)
        assert not any(r['held_start_disk_call_counts'].values())
        assert r['intro_activity']['irq_executions']>0 and r['intro_activity']['vic_writes']>0
        assert r['private_media_initial_sha256']==r['private_media_final_sha256']
        assert r['valid_score_fixture_seeded']==(r['drive_type']!=1581)
        if r['drive_type']!=1581:
            assert r['clean_media_sha256']==digest
            private=path.parent/'working-copy.d64';assert sha(private)==r['private_media_final_sha256']
            private_files=read_disk(private.read_bytes());assert private_files.keys()==source_files.keys()
            assert {name for name in source_files if source_files[name]!=private_files[name]}=={'1F'}
        if r['history']:
            assert r['checks']['held_ending_return_requires_release_and_fresh_start']
            assert r['checks']['KERNAL_ending_to_AUTO_warm_start_preserves_scores_device_and_exact_level01']
            assert all(r['warm_history_counts'].values())
        else:assert not any(r['warm_history_counts'].values())
        found.append((path,r))
    settings={r['case']:(r['control'],r['machine'],r['device'],r['passive_device'],r['kernal'],r['drive_type'],r['history']) for p,r in found}
    assert settings=={
        'pal8-return':('return','pal',8,None,False,1541,False),
        'pal8-space':('space','pal',8,None,False,1541,False),'pal8-port1':('port1','pal',8,None,False,1541,False),
        'pal8-port2':('port2','pal',8,None,False,1541,False),'ntsc8-space':('space','ntsc',8,None,False,1541,False),
        'ntsc8-port2':('port2','ntsc',8,None,False,1541,False),'kernal9-space':('space','pal',9,8,True,1541,True),
        'kernal9-return':('return','pal',9,8,True,1541,False),'1581-port2':('port2','pal',8,None,False,1581,False)}
    d81=next(r for p,r in found if r['drive_type']==1581)
    assert d81['media']['source_d64_sha256']==digest and d81['media']['all_file_bytes_readback_exact']
    assert len(d81['media']['files'])==32 and all(row['readback_exact'] for row in d81['media']['files'])
    assert d81['private_media_initial_sha256']==d81['private_media_final_sha256']==d81['media']['sha256']
    return s,found


def menu_diff_evidence(path,digest,manifest,baseline_manifest):
    r=load(path)
    assert r['status']=='pass' and r['image_sha256']==digest and r['manifest_sha256']==sha(manifest)
    assert r['baseline_image_sha256']==BASELINE_V043_SHA and r['baseline_manifest_sha256']==sha(baseline_manifest)
    m=load(manifest)
    assert r['source_image_unchanged'] and r['original_resource_hashes_retained']==28
    assert r['unchanged_non_low_logical_resources']==27
    assert all(r[key] for key in ('original_game_code_unchanged_except_ending_source_pointer','frontend_changed_expected',
        'fixed_frontend_abi_unchanged','compiled_options_fragment_unchanged','frontend_font_backup_and_decoder_unchanged',
        'ending_cached_menu_matches_current_frontend','bootstrap_changes_only_frontend_initializer_and_ending_pointer',
        'native_installer_and_templates_unchanged',
        'intro_controls_unchanged','ending_controls_unchanged','options_unchanged','original_ordered_game_patch_log_preserved'))
    assert not r['added_game_patches']
    assert all(r['components'][name]['unchanged'] for name in ('trainer','saver','stream'))
    assert r['components']['backend']['runtime_unchanged'] and r['components']['backend']['init_changed']
    assert not r['components']['backend']['unchanged']
    assert all(0x9000<=address<0x9100 for address in r['initializer_changed_addresses'])
    assert r['frontend_source_sha256']==m['frontend']['source_sha256']
    assert r['frontend_binary_sha256']==m['frontend']['binary_sha256']
    assert r['ending_logical_sha256']==next(row['patched_prg_sha256'] for row in m['resources'] if row['role']=='ending')
    assert set(r['low_core_changed_addresses'])<=set((0x0ad7,0x0af8))
    helper_start,helper_end=r['input_helper_range'];assert (helper_start,helper_end)==(0xce87,0xcea2)
    assert all(0xc000<=address<0xcc00 or helper_start<=address<helper_end for address in r['frontend_changed_addresses'])
    assert set(r['bootstrap_changed_addresses'])==set(r['frontend_changed_addresses'])|set(r['low_core_changed_addresses'])|set(r['initializer_changed_addresses'])
    assert all(0x6800<=address<0x73f9 for address in r['ending_wire_changed_addresses'])
    assert r['cached_menu_bytes']==m['combined_ending_menu']['cache_bytes']<=r['cached_menu_capacity']==3065
    assert {'1C','1B'}<=set(r['changed_dos_files'])<=set(('1C','02','1B'))
    chains=r['allocation']['file_chains'];assert len(chains)==32
    changed={row['name'] for row in chains if row['previous']!=row['current']}
    assert changed==set(r['allocation']['changed_file_chains'])
    assert r['allocation']['all_file_chains_identical']==(not changed)
    assert r['disk_audit']['image_sha256']==digest and r['disk_audit']['all_files_exact']
    cpu=r['frontend_cpu_proof'];assert cpu['status']=='pass' and cpu['current_manifest_sha256']==sha(manifest)
    assert cpu['sha256']==sha(resolved(cpu['path'])) and cpu['typed_main_input_cases']==1024
    assert cpu['source_sha256']==m['frontend']['source_sha256'] and cpu['binary_sha256']==m['frontend']['binary_sha256']
    init=r['initializer_cpu_proof'];assert init['status']=='pass' and init['current_manifest_sha256']==sha(manifest)
    assert init['sha256']==sha(resolved(init['path'])) and init['init_sha256']==m['backend']['init_sha256']
    assert init['source_sha256']==m['backend']['init_source_sha256'] and init['actual_auxiliary_and_bootstrap_bytes_exact']
    assert init['shared_frontend_policy_address']==m['frontend']['symbols']['InitAvailable']==0x6704
    assert not r['inherited_qualification']['native_cases_rerun_on_current_image']
    return r


def frontend_cpu_evidence(path,m):
    r=load(path);assert r['status']=='pass'
    assert r['frontend_source_sha256']==m['frontend']['source_sha256']
    assert r['frontend_binary_sha256']==m['frontend']['binary_sha256']
    assert r['cold']['no_disk_or_init_before_menu'] and r['cold']['boot_device']==9
    assert r['cold']['manual_scan_irq_masked_after_ROM_output']
    assert r['manual_scan_irq_guard_cases']==len(r['manual_scan_irq_guards'])==4
    assert {(row['routine'],row['input_irq_disabled']) for row in r['manual_scan_irq_guards']}=={(routine,masked) for routine in ('ReadKey','WaitRelease') for masked in (False,True)}
    assert all(all(row[key] for key in ('ROM_output_reenabled_IRQ','manual_SCNKEY_irq_disabled','return_irq_disabled')) for row in r['manual_scan_irq_guards'])
    assert {(row['action'],row['requested_policy']) for row in r['warm']}=={(action,policy) for action in (1,2) for policy in (0,1)}
    assert all(row['previous_policy']==1-row['requested_policy'] and row['init_available']==1+row['requested_policy'] for row in r['warm'])
    assert all(all(row[key] for key in ('state_restored_before_manual_screen','no_irq_reenabling_rom_reset',
        'ram_under_io_restore_exact')) for row in r['warm'])
    assert r['warm_stash']['screen_buffer_untouched'] and r['warm_stash']['ram_under_io_stash_exact']
    assert {row['loader_ready'] for row in r['lazy_score_reads']}=={0,1}
    assert all(row['raw_file_ids']==[31] and row['calls_per_invocation']==[1,0] for row in r['lazy_score_reads'])
    assert all(r['reset_copy'][key] for key in ('old_scores_exact','factory_scores_installed','screen_buffer_untouched'))
    assert r['main_input_map_cases']==len(r['main_input_map'])==1024
    assert {(row['input'],row['keyboard']) for row in r['main_input_map']}=={
        (kind,key) for kind in ('neutral','port1_fire','port2_fire','both_fire') for key in range(256)}
    assert all(row['result']==(13 if row['input']!='neutral' or row['keyboard']==32 else row['keyboard'])
        for row in r['main_input_map'])
    assert len(r['release'])==8 and all(row['cia_latches_ddrs_and_control_unchanged'] for row in r['release'])
    assert all(row['released']==(row['input']=='neutral') for row in r['release'])
    assert len(r['dialog_controls'])==8
    assert all(row['accepted']==(row['panel']=='return_panel' and row['input']=='Return') for row in r['dialog_controls'])
    assert {row['input'] for row in r['held_reentry']}=={'Space','port1_fire','port2_fire'}
    assert all(all(row[key] for key in ('held_blocks_main_dispatch','release_reaches_main_wait_without_start',
        'options_preserved')) for row in r['held_reentry'])
    assert {row['input'] for row in r['start_release_before_load']}=={'Return','Space','port1_fire','port2_fire'}
    assert all(all(row[key] for key in ('held_blocks_all_loads','release_reaches_start_action','keyboard_buffer_cleared'))
        for row in r['start_release_before_load'])
    return r




def irq_cause_evidence(path):
    r=load(path);assert r['status']=='pass'
    assert r['snapshot_replay'] and r['emulator_state_restored']
    assert r['direct_game_ram_or_register_edits'] is False
    assert r['original_engineering_image_sha256']=='6440925274f58a46d025295a4c09aeb0579cc251ffd6019c7a0a79e5a01ac4f2'
    assert r['checks'] and all(r['checks'].values())
    assert r['closure']['process_closed'] and not r['closure'].get('kill_used') and r['private_media_unchanged']
    snapshot=resolved(r['snapshot']);assert sha(snapshot)==r['snapshot_sha256']
    assert sha(snapshot.parent/'working-copy.d64')==r['private_media_sha256']
    assert sha(snapshot.parent/'result.json')==r['original_failed_case_sha256']
    assert sha(path.parent/'trace.py')==r['script_sha256']
    assert b'CARTRR' not in snapshot.read_bytes()
    events={event['label']:event for event in r['events']}
    assert events['UDTIM-read-0']['io']['0xdc00']==0 and events['UDTIM-read-0']['io']['0xdc01']==0x7f
    bad=events['UDTIM-about-to-store-false-STOP'];assert bad['registers']['A']==0x7f and bad['io']['0xdc00']==0x7f and bad['io']['0xdc01']==0xff
    assert events['false-STOP-stored']['stkey']==0x7f and events['ROM-load-tests-STOP']['stkey']==0x7f
    final=events['game-receives-ROM-abort'];assert final['registers']['A']==0 and final['registers']['FL']&1
    assert not r['interrupted_manual_SCNKEY']['irq_disabled']
    return r


def init_cpu_evidence(path,m):
    r=load(path);assert r['status']=='pass'
    assert r['init_sha256']==m['backend']['init_sha256']
    assert r['init_source_sha256']==m['backend']['init_source_sha256']
    assert r['init_adapter_bytes']==240 and r['init_adapter_limit']==256
    assert r['cold_fixture_cases']==len(r['cold'])==256
    assert all(row['instructions']==11 and row['cycles']==37 and row['dd00_reads']==1 for row in r['cold'])
    assert r['warm_fixture_cases']==len(r['warm'])==5
    assert {row['name'] for row in r['warm']}=={'idle','data-low-clock-high','data-high-clock-low','both-low','full-timeout'}
    assert all(row['normalization_exact'] for row in r['warm'])
    timeout=next(row for row in r['warm'] if row['name']=='full-timeout')
    assert timeout['rounds_remaining']==0 and timeout['dd00_reads']==1048577
    assert r['full_init_cases']==len(r['full_init'])==32
    assert {row['marker'] for row in r['full_init']}=={1,2}
    assert {row['boot_device'] for row in r['full_init']}=={8,9}
    assert all(all(row[key] for key in ('public_carry_policy_preserved','return_carry_clear',
        'return_port35_irq_disabled','options_scores_boot_device_unchanged','runtime_dispatch_exact','only_expected_writes')) for row in r['full_init'])
    assert all(r[key] for key in ('cold_skip_with_busy_IEC','always_normalizes_CIA2_exactly',
        'warm_wait_requires_both_DATA_and_CLK_high','original_16_round_bound_preserved',
        'public_carry_ABI_preserved','no_options_scores_boot_device_changes','all_pristine_runtime_templates_restored_exactly'))
    inputs=path.parent/'inputs'
    assert sha(inputs/'init.bin')==r['init_sha256'] and sha(inputs/'init-adapter.bin')==r['adapter_sha256']
    assert sha(inputs/'backend.json')==r['metadata_sha256']
    assert (inputs/'init.bin').read_bytes()[:r['init_adapter_bytes']]==(inputs/'init-adapter.bin').read_bytes()
    assert len(r['warm_emitted_baseline_comparisons'])==5 and all(row['identical_poll_count_and_result'] and row['added_policy_check_cycles']==8 for row in r['warm_emitted_baseline_comparisons'])
    assert sha(inputs/'baseline-init.bin')==r['baseline_init_sha256']
    assert load(inputs/'baseline-backend.json')['init_sha256']==r['baseline_init_sha256']
    return r


def rr_init_evidence(summary,digest,manifest):
    s=load(summary);assert s['status']=='pass' and s['image_sha256']==digest and s['manifest_sha256']==sha(manifest)
    found=[];seen=set();expected_rom='25b643b6dd3afb8c79c8b1ec8aa4c1fc292ae4a39e92d596a71b875d9b823727'
    for row in s['cases']:
        path=resolved(row['evidence']);assert row['status']=='pass' and sha(path)==row['proof_sha256']
        r=load(path);assert r['status']=='pass' and r['image_sha256']==digest and r['manifest_sha256']==sha(manifest)
        assert r['script_sha256']==sha(ROOT/'tools/trace_loader_init_v044.py')
        assert r['game_ram_writes'] is False and r['game_register_writes'] is False
        assert r['source_unchanged'] and r['private_media_unchanged'] and r['cartridge_unchanged']
        assert r['closure']['process_closed'] and not r['closure'].get('kill_used')
        assert r['checks'] and all(r['checks'].values())
        assert r['drive_type']==1542 and r['device']==8
        assert r['emulated_cpu_clocks'] and not r['host_warp_timing_used']
        for key,value in {'TrapDevice8':0,'BusDevice8':0,'Drive8IdleMethod':0,'Drive8RPM':30000,
            'Drive8WobbleFrequency':75,'Drive8WobbleAmplitude':200,'Drive8ParallelCable':0,
            'Drive8RAM2000':0,'Drive8RAM4000':0,'Drive8RAM6000':0,'Drive8RAM8000':0,'Drive8RAMA000':0}.items():
            assert r['resources'][key]==value
        if r['cartridge_sha256'] is not None:
            assert r['cartridge_sha256']==expected_rom;seen.add(r['scenario'])
        scenario=r['scenario'];events={event['label']:event for event in r['events']}
        assert events['bus-release-entry']['init_available']==(2 if scenario=='auto-kernal' else 1)
        if scenario=='auto-kernal':assert r['poll_round_entries']>0
        else:assert r['poll_round_entries']==0 and r['bus_wait_pal_seconds']<.001
        assert events['low-request']['backend_mode']==(0 if r['requested_policy'] else 255)
        assert all(event['rr_load_save_hooks']==r['initial_load_save_hooks'] for event in r['events'])
        assert r['intro_resource']['matches_candidate_expected'] and r['high_core_resource']['matches_candidate_expected']
        assert len(r['level01_resources'])==2 and all(item['matches_candidate_expected'] for item in r['level01_resources'])
        if r['history']:assert r['checks']['actual_ending_cached_return_preserves_state_and_requires_fresh_start'] and not any(r['history_return_disk_calls'].values())
        found.append((path,r))
    assert seen=={'cold-auto','cold-kernal','kernal-auto','auto-kernal'}
    save_scenarios=set()
    for row in s['save_cases']:
        path=resolved(row['evidence']);assert row['status']=='pass' and sha(path)==row['proof_sha256']
        r=load(path);assert r['status']=='pass' and r['image_sha256']==digest and r['manifest_sha256']==sha(manifest)
        assert r['script_sha256']==sha(ROOT/'tools/qualify_rr_save_v044.py')
        assert r['cartridge_sha256']==expected_rom and r['source_unchanged'] and r['cartridge_unchanged']
        assert r['game_ram_writes'] is False and r['game_register_writes'] is False
        assert r['valid_private_score_fixture'] and r['fixture_changes_only_1F']
        assert r['checks'] and all(r['checks'].values())
        assert r['closure']['process_closed'] and not r['closure'].get('kill_used')
        assert r['poll_round_entries']==0 and r['score_file_after_sha256']==r['expected_factory_prg_sha256']
        assert all(event['hooks']==r['initial_load_save_hooks'] for event in r['events'])
        events={event['label']:event for event in r['events']}
        assert events['bus-release-entry']['init_available']==1
        assert events['actual-menu-saver']['backend_mode']==(0 if r['requested_policy'] else 255)
        save_scenarios.add(r['scenario']);found.append((path,r))
    assert save_scenarios=={'save-auto','save-kernal'}
    baselines=[]
    for row in s['baselines']:
        path=resolved(row['evidence']);assert sha(path)==row['proof_sha256'];r=load(path)
        if path.name=='result.json':
            assert r['status']=='pass' and r['image_sha256']==BASELINE_V043_SHA
            assert r['closure']['process_closed'] and not r['closure'].get('kill_used')
            assert r['source_unchanged'] and r['private_media_unchanged']
        baselines.append((path,r))
    baseline=next(r for p,r in baselines if p.name=='result.json' and r.get('cartridge_sha256')==expected_rom)
    baseline_events={event['label']:event for event in baseline['events']}
    baseline_bus=(baseline_events['bus-release-done']['clock']-baseline_events['bus-release-entry']['clock'])/985248
    current=next(r for p,r in found if r['scenario']=='cold-auto' and r['cartridge_sha256']==expected_rom)
    assert 14<baseline_bus<15 and current['bus_wait_pal_seconds']<.001
    assert current['start_to_intro_entry_pal_seconds']<baseline['start_to_intro_entry_pal_seconds']-13
    return s,found,baselines



def current_save_evidence(summary,digest,manifest):
    s=load(summary);assert s['status']=='pass' and s['image_sha256']==digest and s['manifest_sha256']==sha(manifest)
    assert s['source_image_unchanged'] and s['groups']==['saves']
    expected={'save-fast8','save-fast9-passive8','save-kernal9-passive8','save-ar6-fast8','save-ar6-kernal8','save-protected8','save-ar6-cold-reload'}
    assert {row['name'] for row in s['cases']}==expected
    found=[]
    for row in s['cases']:
        path=resolved(row['evidence']);assert row['status']=='pass' and sha(path)==row['proof_sha256']
        r=load(path);assert bound_digest(r,digest) and r['build_manifest_sha256']==sha(manifest)
        assert not r.get('error') and r['input_image_unchanged']
        assert r['closure']['process_closed'] and not r['closure'].get('kill_used')
        assert r['boot_device_retained'] and r['backend_runtime']['actual_runtime_selection_verified']
        assert len(r['level01_resource_checks'])==2 and all(item['exact'] for item in r['level01_resource_checks'])
        if row['name'].startswith('save-ar6-'):
            assert r['cartridge']['sha256']=='dffd3d3eea4f91e054671953fcc5bbb42cf9480b8b67fbf28221368db33e6618'
            index=next(i for i,event in enumerate(r['events']) if event['label']=='cartridge-fastload-installed')
            assert all(event['kernal_load_vector']=='$df6d' and event['kernal_save_vector']=='$df6f' for event in r['events'][index:])
        if row['name']=='save-ar6-cold-reload':assert r['startup_highscore']['actual_loaded_exact']
        else:
            fixture=r['save_fixture'];assert fixture['result_matches_media'] and fixture['disk_file_exact']
            assert fixture['all_other_files_unchanged'] and fixture['highscore_source_unchanged']
            assert fixture['failure_feedback_verified'] and fixture['disk_unchanged_when_protected']
            assert fixture['save_status_65fc']==(1 if row['name']=='save-protected8' else 0)
        found.append((path,r))
    return s,found


def timing_evidence(krill,digest):
    covert=ROOT/'analysis/game-load-measurement/covert-v02-02/result.json'
    reports=[]
    for path,expected in ((covert,'73e66fc8ca537d3cc98558fd7368160fe0d6f7ff6082a5dc39d5baebf2196442'),(krill,digest)):
        r=load(path);assert r['status']=='pass' and r['image_sha256']==expected and r['repeat']>=3
        assert r['source_image_unchanged'] and r['original_sources_unchanged'] and r['all_24_level_resources_exact_in_each_campaign']
        assert r['device']==8 and r['drive_type']==1541 and r['video_standard']=='PAL' and not r['forced_kernal'] and not r['immunity_selected']
        assert all(c['closure']['process_closed'] and not c['closure'].get('kill_used') and len(c['pairs'])==12 for c in r['campaigns'])
        assert not r['game_ram_writes'] and not r['game_register_writes'] and not r['synthetic_game_calls']
        assert not r['timing']['host_warp_elapsed_time_used']
        assert all(pair['actual_F1_and_original_completion_commit'] and len(pair['resources'])==2 and
            all(resource['matches_candidate_expected'] for resource in pair['resources']) for campaign in r['campaigns'] for pair in campaign['pairs'])
        reports.append((path,r))
    assert reports[1][1]['backend']['kind']=='krill'
    assert reports[0][1]['timing']==reports[1][1]['timing'] and reports[0][1]['interval']==reports[1][1]['interval']
    # The level outputs are identical; high/low bus integration patches differ.
    def resources(r):return {resource['role']:resource['expected_payload_sha256'] for pair in r['campaigns'][0]['pairs'] for resource in pair['resources']}
    assert resources(reports[0][1])==resources(reports[1][1]) and len(resources(reports[0][1]))==24
    old,new=(r['total_pair_median_cycles'] for p,r in reports)
    return reports,dict(scope='Actual integrated twelve level-pair requests; three fresh PAL 1541 device8 campaigns, master ON, no immunity',
        cold_install_included=False,host_time_used=False,same_24_decoded_level_outputs=True,
        covert_v02_median_cycles=old,krill_v04_median_cycles=new,
        covert_v02_pal_seconds=old/985248,krill_v04_pal_seconds=new/985248,
        speed_ratio_covert_over_krill=old/new,loading_time_reduction_percent=100*(1-new/old),
        universally_fastest_or_hardware_certified=False,
        reports=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p)) for p,r in reports])

def transition_evidence(current,reference,cache_proof,digest,manifest):
    """Require native one-file startup and no-I/O ending return, not just a build flag."""
    reports=[]
    for path,expected in ((reference,KRILL_V03_SHA),(current,digest)):
        r=load(path)
        assert r['status']=='pass' and r['image_sha256']==expected
        assert r['source_image_unchanged'] and r['closure']['process_closed'] and not r['closure'].get('kill_used')
        assert r['emulated_cpu_cycles'] and not r['host_warp_time_used']
        assert not r['game_ram_writes'] and not r['game_register_writes'] and r['device']==8
        assert r['pal_cpu_hz']==985248
        reports.append((path,r))
    old,new=(r for p,r in reports)
    assert new['manifest_sha256']==sha(manifest)
    assert new['cold_load_count']==1 and len(new['cold_loads'])==1
    assert new['cold_loads'][0]['api']=='kernal' and new['cold_loads'][0]['name']=='*'
    assert new['run_to_menu_cycles']<old['run_to_menu_cycles']
    visible=new['menu_visible_observation']
    assert visible['display_enabled'] and visible['raster_wraps']>=2
    assert visible['visible_upper_bound_not_first_pixel']
    display=next(r['display'] for r in new['events'] if r['label']=='trainer-complete-scanout')
    assert (display['d020']&15)==(display['d021']&15)==0
    assert display['d018']==0x15 and display['dd00']&3==3
    assert [r['name'] for r in new['ending_preview_loads']]==['1B']
    for key in ('ending_cache_cpu_access_proof','ending_score_cpu_access_proof'):
        assert new[key]['all_zero'] and new[key]['bytes_unchanged']
    returned=new['ending_return']
    assert not returned['disk_requests'] and not any(returned['disk_call_hits'].values())
    assert all(returned[k] for k in ('menu_ready','menu_visible','options_exact','scores_exact','boot_device_exact'))
    assert returned['same_pixels_as_cold_menu']
    assert returned['cold_menu_png_sha256']==returned['returned_menu_png_sha256']
    assert sha(current.parent/'trainer-complete-scanout.png')==returned['cold_menu_png_sha256']
    assert sha(current.parent/'ending-return-menu-visible.png')==returned['returned_menu_png_sha256']
    m=load(manifest);proof=load(cache_proof)
    assert proof['status']=='pass' and proof['exact_menu_output'] and proof['packed_cache_unchanged']
    assert proof['options_exact'] and proof['scores_exact'] and proof['cache_payload_bytes']<=3065
    assert {r['name']:r['sha256'] for r in proof['actual_resident_segments']}=={
        r['name']:r['prg_sha256'] for r in m['backend']['segments']}
    ending=next(r for r in m['resources'] if r['role']=='ending')
    menu=next(r for r in m['auxiliary_resources'] if r['role']=='menu-overlay')
    assert proof['menu_prg_sha256']==m['combined_ending_menu']['menu_prg_sha256']
    assert proof['cache_prg_sha256']==menu['packed_sha256']
    wire=proof['sequential_wire_and_return']
    assert wire['status']=='pass' and wire['wire_prg_sha256']==ending['packed_sha256']
    assert wire['container_prg_sha256']==ending['wire_prg_sha256']
    assert wire['logical_ending_sha256']==ending['patched_prg_sha256']
    assert all(wire[k] for k in ('wire_decodes_entire_container_exact','return_helper_decodes_cached_menu_exact',
        'logical_ending_preserved','packed_cache_preserved','options_scores_preserved',
        'black_blank_register_writes','kernal_visibility_restored'))
    reports.append((cache_proof,proof))
    def initial_load_to_menu(r):
        ready=next(e['clock'] for e in r['events'] if e['label']=='trainer-input-ready')
        return (ready-r['loads'][0]['entry_clock'])/985248
    comparison=dict(scope='Actual PAL1541 device8 BASIC boot/RUN to trainer and E-preview/final-fire return; emulated clocks',
        previous_version='0.3',current_version=VERSION,previous_disk_sha256=KRILL_V03_SHA,current_disk_sha256=digest,
        old_run_to_menu_pal_seconds=old['run_to_menu_pal_seconds'],new_run_to_menu_pal_seconds=new['run_to_menu_pal_seconds'],
        old_initial_load_to_menu_pal_seconds=initial_load_to_menu(old),
        new_initial_load_to_menu_pal_seconds=initial_load_to_menu(new),
        new_run_to_menu_visible_upper_bound_pal_seconds=new['run_to_menu_visible_upper_bound_pal_seconds'],
        new_initial_load_to_menu_visible_upper_bound_pal_seconds=new['initial_load_to_menu_visible_upper_bound_pal_seconds'],
        current_cold_loads=new['cold_loads'],current_ending_preview_loads=new['ending_preview_loads'],
        ending_preview_to_entry_pal_seconds=new['ending_preview_to_entry_pal_seconds'],
        ending_return=returned,physical_hardware_certified=False,
        visible_observation='Complete post-draw scanout upper bound, not first-pixel latency',
        reports=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p)) for p,r in reports])
    return reports,comparison


def refresh(a):
    stage=a.staging
    assert stage.is_dir(),'Stage the qualified pack first'
    for p in AUTHOR.iterdir():
        if p.is_file() and p.suffix=='.py':copy(p,stage/'tools'/p.name)
        elif p.is_file() and p.suffix=='.md':copy(p,stage/'docs'/p.name)
    for name in ('run_buddy_tests.py','vice_location.py'):copy(ROOT/'tools'/name,stage/'tools'/name)
    for name in ('TEST-CHECKLIST.md','TEST-REPORT-TEMPLATE.md','START-HERE.txt'):copy(AUTHOR/name,stage/name)
    commands={'VERIFY':'verify_bundle.py','PLAY_D64':'play_buddy.py','PLAY_D81':'play_buddy.py --d81',
        'PLAY_DRIVE9':'play_buddy.py --device 9','PLAY_AR6':'play_buddy.py --ar6','RUN_QUICK_TEST':'run_buddy_tests.py --case quick',
        'RUN_FULL_MATRIX':'run_buddy_tests.py --case matrix','RUN_MENU_TESTS':'run_buddy_tests.py --case menu-matrix',
        'RUN_HOTKEY_TEST':'run_buddy_tests.py --case hotkeys','RUN_PROTECTED_SAVE_TEST':'run_buddy_tests.py --case protected-save',
        'RUN_AR6_SAVE_RELOAD':'run_buddy_tests.py --case ar6-reload','REBUILD_FROM_ORIGINALS':'rebuild_buddy.py',
        'RUN_LOADER_BENCHMARKS':'run_loader_benchmarks.py','RUN_GAME_LOAD_MEASUREMENTS':'run_game_load_measurements.py',
        'RUN_STARTUP_ENDING_TEST':'run_startup_measurements.py','RUN_INTRO_CONTROL_TEST':'run_intro_controls.py','RUN_ENDING_CONTROL_TEST':'run_ending_controls.py','RUN_MENU_START_TEST':'run_menu_start_controls.py','RUN_LOADER_INIT_TEST':'run_loader_init_tests.py'}
    for name,command in commands.items():
        script,_,args=command.partition(' ')
        (stage/(name+'.cmd')).write_bytes(('@echo off\r\nsetlocal\r\npushd "%~dp0"\r\n"%~dp0runtime\\python\\python.exe" "%~dp0tools\\'+script+'" '+args+'\r\nset "katakis_result=%ERRORLEVEL%"\r\npause\r\npopd\r\nexit /b %katakis_result%\r\n').encode('ascii'))

def stage(a):
    assert not a.staging.exists(),'Existing review material is never reset; choose a new --staging path'
    image=a.frozen/'katakis-auto.d64';manifest=a.frozen/'manifest-auto.json';m=load(manifest);digest=sha(image)
    assert m['disk_sha256']==digest and m['backend']['kind']=='krill'
    BackendContract(m);disk_audit=audit(image,manifest)
    assert m['version']==VERSION and m['onefile_startup'] and m['lazy_highscore_load'] and m['lazy_loader_initialization']
    assert m['boot_filename']=='1C' and disk_audit['files']==32
    assert [r['name'] for r in disk_audit['directory']].count('1C')==1
    assert '1D' not in {r['name'] for r in disk_audit['directory']}
    warm=m['warm_state_buffer']
    assert 0xd000<=warm['start']<warm['end_exclusive']<=0xd200
    assert m['boot_sfx_relocated_stream_start']>=max(0xd200,(warm['end_exclusive']+255)&~255)
    assert m['combined_ending_menu']['wire_destination']==0x6800 and m['combined_ending_menu']['return_disk_reads']==0
    baseline_manifest=a.baseline_v04/'manifest-auto.json'
    assert sha(a.baseline_v04/'katakis-auto.d64')==BASELINE_V04_SHA
    baseline=load(baseline_manifest)
    summary,inherited=strict_evidence(a.evidence_summary,BASELINE_V04_SHA,baseline_manifest)
    immediate_manifest=a.baseline_v041/'manifest-auto.json'
    assert sha(a.baseline_v041/'katakis-auto.d64')==BASELINE_V041_SHA
    immediate=load(immediate_manifest)
    intro_summary,inherited_intro=intro_evidence(a.intro_summary,BASELINE_V041_SHA,immediate_manifest)
    ending_baseline_manifest=a.baseline/'manifest-auto.json'
    assert sha(a.baseline/'katakis-auto.d64')==BASELINE_V042_SHA
    ending_baseline=load(ending_baseline_manifest)
    ending_summary,inherited_ending=inherited_ending_evidence(a.ending_summary,BASELINE_V042_SHA,ending_baseline_manifest)
    ending_diff_evidence(a.ending_diff,BASELINE_V042_SHA,ending_baseline_manifest,immediate_manifest)
    prior_manifest=a.baseline_v043/'manifest-auto.json'
    assert sha(a.baseline_v043/'katakis-auto.d64')==BASELINE_V043_SHA
    prior=load(prior_manifest)
    prior_summary,inherited_menu=menu_start_evidence(a.prior_menu_summary,BASELINE_V043_SHA,prior_manifest)
    current_summary,evidence=menu_start_evidence(a.menu_start_summary,digest,manifest)
    diff=menu_diff_evidence(a.menu_start_diff,digest,manifest,prior_manifest)
    init_cpu=init_cpu_evidence(a.init_cpu_proof,m)
    irq_cause=irq_cause_evidence(a.irq_cause)
    rr_summary,rr_evidence,rr_baselines=rr_init_evidence(a.rr_summary,digest,manifest)
    current_saves,save_evidence=current_save_evidence(a.save_summary,digest,manifest)
    frontend_cpu=frontend_cpu_evidence(a.frontend_cpu_proof,m)
    ending_cpu=ending_cpu_evidence(a.ending_cpu_proof,m,immediate)
    current_cache=current_cache_evidence(a.current_ending_cache_proof,m)
    current_transition=current_transition_evidence(a.current_transition,digest,manifest)
    cpu_proof=load(a.intro_cpu_proof)
    intro=next(row for row in m['resources'] if row['role']=='intro')
    old_intro=next(row for row in baseline['resources'] if row['role']=='intro')
    assert cpu_proof['status']=='pass' and cpu_proof['cpu_cases']==65699 and cpu_proof['exhaustive_pin_pairs']==65536
    assert cpu_proof['original_intro_sha256']==intro['original_prg_sha256']
    assert cpu_proof['accepted_v04_intro_sha256']==old_intro['patched_prg_sha256']
    assert cpu_proof['patched_intro_sha256']==intro['patched_prg_sha256']
    assert cpu_proof['helper_sha256']==hashlib.sha256(bytes.fromhex('ad00dc2d01dc291060')).hexdigest()
    assert cpu_proof['flag_combinations']==16 and cpu_proof['poll_cycles']==[28,29]
    assert cpu_proof['all_X_Y_SP_and_C_I_D_V_preserved'] and cpu_proof['no_CIA_VIC_SID_or_ZP_writes']
    assert a.intro_cpu_reproducer.is_file()
    for build in (a.clean,a.source_rebuild):
        assert load(build/'rebuild-proof.json')['status'].lower()=='pass',('Rebuild proof missing/failed',build)
    clean_proof=load(a.clean/'rebuild-proof.json')
    assert clean_proof['image_sha256']==digest and clean_proof['byte_identical']
    assert clean_proof['original_resources_exact']==28 and clean_proof['original_payload_bytes']==271586
    assert clean_proof['candidate_manifest_sha256']==sha(manifest)
    assert clean_proof['original_capture_proof_sha256']==sha(a.source_rebuild/'rebuild-proof.json')
    source_proof=load(a.source_rebuild/'rebuild-proof.json')
    assert source_proof['originals_unchanged'] and len(source_proof['resources'])==28
    assert all(row['matches'] for row in source_proof['resources'])
    assert (a.clean/'katakis-auto.d64').read_bytes()==image.read_bytes(),'Clean disk differs'
    assert load(a.clean/'manifest-auto.json')['disk_sha256']==digest
    timings,comparison=timing_evidence(a.krill_timing,BASELINE_V04_SHA)
    transitions,startup_comparison=transition_evidence(a.startup_current,a.startup_reference,a.ending_cache_proof,BASELINE_V04_SHA,baseline_manifest)
    for report in (comparison,startup_comparison):
        report['inherited_baseline_version']='0.4'
        report['inherited_baseline_disk_sha256']=BASELINE_V04_SHA
        report['fresh_measurement_of_patch_release']=False
        report['patch_release_version']=VERSION
        report['patch_release_disk_sha256']=digest
    startup_comparison['current_version']='0.4' 
    a.output.mkdir(parents=True,exist_ok=True);a.staging.mkdir(parents=True)
    d64=a.output/'Katakis_Ultimate_v0.4.4-preview.d64';copy(image,d64)
    p1581,r1581=next((p,r) for p,r in evidence if r.get('drive_type')==1581)
    assert (p1581.parent/'working-copy.d81').is_file(), 'Missing fresh current 1581 media' 
    assert sha(p1581.parent/'working-copy.d81')==r1581['media']['sha256']
    d81=a.output/'Katakis_Ultimate_v0.4.4-preview.d81';copy(p1581.parent/'working-copy.d81',d81)
    copy(manifest,a.output/'BUILD-MANIFEST.json');dump(a.output/'DISK-AUDIT.json',disk_audit)
    dump(a.output/'ACTUAL-GAME-LOAD-COMPARISON.json',comparison)
    dump(a.output/'STARTUP-ENDING-COMPARISON.json',startup_comparison)
    copy(a.intro_diff,a.output/'INTRO-CONTROLS-DIFF.json')
    copy(a.intro_summary,a.output/'INTRO-CONTROLS-QUALIFICATION.json')
    copy(a.intro_cpu_proof,a.output/'INTRO-CONTROLS-CPU-PROOF.json')
    copy(a.ending_summary,a.output/'ENDING-CONTROLS-QUALIFICATION.json')
    copy(a.ending_diff,a.output/'ENDING-CONTROLS-DIFF.json')
    copy(a.ending_cpu_proof,a.output/'ENDING-CONTROLS-CPU-PROOF.json')
    copy(a.current_ending_cache_proof,a.output/'ENDING-CACHE-CPU-PROOF.json')
    copy(a.current_transition,a.output/'CURRENT-STARTUP-ENDING-OBSERVATION.json')
    copy(a.menu_start_summary,a.output/'MENU-START-QUALIFICATION.json')
    copy(a.menu_start_diff,a.output/'MENU-START-DIFF.json')
    copy(a.frontend_cpu_proof,a.output/'FRONTEND-CPU-PROOF.json')
    copy(a.init_cpu_proof,a.output/'LOADER-INIT-CPU-PROOF.json')
    copy(a.irq_cause,a.output/'MENU-IRQ-STOP-CAUSE.json')
    copy(a.rr_summary,a.output/'LOADER-INIT-RR-QUALIFICATION.json')
    copy(a.save_summary,a.output/'CURRENT-SAVE-QUALIFICATION.json')
    copy(a.prior_menu_summary,a.output/'INHERITED-V043-MENU-QUALIFICATION.json')
    qualification=dict(version=VERSION,edition='Original Rainbow Arts Katakis only',status='Targeted loader-init/RR and trainer-start emulator-qualified patch; older matrices remain inherited; physical hardware pending',
        d64=dict(file=d64.name,sha256=digest,bytes=d64.stat().st_size,used_blocks=m['occupied_file_blocks'],free_blocks=m['free_file_blocks']),
        d81=dict(file=d81.name,sha256=sha(d81),bytes=d81.stat().st_size),backend=BackendContract(m).describe(),
        loader='Loader by Krill: r194 + matching bundled Dali; native 1541/1571/1581, standard KERNAL load/save compatibility path',
        qualification_summary=dict(path=a.menu_start_summary.relative_to(ROOT).as_posix(),sha256=sha(a.menu_start_summary),
            scope='Fresh targeted trainer-start input, release guards, SHOW intro and named compatibility histories'),
        inherited_v043_menu_qualification=dict(path=a.prior_menu_summary.relative_to(ROOT).as_posix(),sha256=sha(a.prior_menu_summary),
            image_sha256=BASELINE_V043_SHA,manifest_sha256=sha(prior_manifest),cases=len(prior_summary['cases']),rerun_on_patch_release=False),
        current_save_qualification=dict(path=a.save_summary.relative_to(ROOT).as_posix(),sha256=sha(a.save_summary),cases=len(current_saves['cases']),
            scope='Fresh seven declared score/caller save fixtures including AR6 active hooks, drive9, protected recovery and actual cold score reload; not naturally earned score entry'),
        menu_irq_stop_cause=dict(path=a.irq_cause.relative_to(ROOT).as_posix(),sha256=sha(a.irq_cause),
            scope='Actual failed engineering-image snapshot/IRQ race cause; separate from final-image qualification'),
        loader_init_cpu_proof=dict(path=a.init_cpu_proof.relative_to(ROOT).as_posix(),sha256=sha(a.init_cpu_proof),
            reproducer=a.init_cpu_reproducer.relative_to(ROOT).as_posix(),reproducer_sha256=sha(a.init_cpu_reproducer)),
        rr_rom_included=False,rr_snapshot_scope='RR-specific VSF files omitted because VICE embeds external cartridge ROM; hashes listed in RR-SNAPSHOT-OMISSIONS.json',
        loader_init_rr_qualification=dict(path=a.rr_summary.relative_to(ROOT).as_posix(),sha256=sha(a.rr_summary),
            cases=len(rr_summary['cases']),save_cases=len(rr_summary['save_cases']),
            scope='Fresh Retro Replay 3.8Q cold AUTO/KERNAL, loader-policy histories and actual R/Y reset save/readback; input-only emulator tests'),
        inherited_v042_ending_qualification=dict(path=a.ending_summary.relative_to(ROOT).as_posix(),sha256=sha(a.ending_summary),
            image_sha256=BASELINE_V042_SHA,manifest_sha256=sha(ending_baseline_manifest),cases=len(ending_summary['cases']),
            rerun_on_patch_release=False,scope='Released v0.4.2 ending-only seven-case baseline'),
        inherited_ending_evidence=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),status=r['status'],
            image_sha256=BASELINE_V042_SHA) for p,r in inherited_ending],
        menu_start_diff=dict(path=a.menu_start_diff.relative_to(ROOT).as_posix(),sha256=sha(a.menu_start_diff)),
        frontend_cpu_proof=dict(path=a.frontend_cpu_proof.relative_to(ROOT).as_posix(),sha256=sha(a.frontend_cpu_proof),
            reproducer=a.frontend_cpu_reproducer.relative_to(ROOT).as_posix(),reproducer_sha256=sha(a.frontend_cpu_reproducer),
            scope='Current emitted frontend CPU fixture, distinct from native input/history qualification'),
        trainer_start_inputs=['Return','Space','joystick-port-1 fire','joystick-port-2 fire'],
        menu_start_score_fixture_scope='D64 cases use declared private file1F seeds for V/reset-cancel; clean D81 keeps defaults; no naturally earned name entry claim',
        inherited_v041_intro_qualification=dict(path=a.intro_summary.relative_to(ROOT).as_posix(),sha256=sha(a.intro_summary),
            image_sha256=BASELINE_V041_SHA,manifest_sha256=sha(immediate_manifest),cases=len(intro_summary['cases']),
            rerun_on_patch_release=False,scope='Released v0.4.1 intro-only seven-case baseline'),
        inherited_intro_evidence=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),status=r['status'],
            image_sha256=BASELINE_V041_SHA) for p,r in inherited_intro],
        ending_controls_diff=dict(path=a.ending_diff.relative_to(ROOT).as_posix(),sha256=sha(a.ending_diff)),
        ending_cpu_proof=dict(path=a.ending_cpu_proof.relative_to(ROOT).as_posix(),sha256=sha(a.ending_cpu_proof),
            reproducer=a.ending_cpu_reproducer.relative_to(ROOT).as_posix(),reproducer_sha256=sha(a.ending_cpu_reproducer),
            inherited_baseline_version='0.4.2',inherited_baseline_disk_sha256=BASELINE_V042_SHA,
            scope='Retained ending CPU helper fixture; current logical ending bytes remain identical'),
        current_ending_cache_cpu_proof=dict(path=a.current_ending_cache_proof.relative_to(ROOT).as_posix(),
            sha256=sha(a.current_ending_cache_proof),scope='Actual current packed1B/resident decoder/cached menu routine fixture; no native timing claim'),
        current_startup_ending_observation=dict(path=a.current_transition.relative_to(ROOT).as_posix(),sha256=sha(a.current_transition),
            scope='Fresh current PAL8 cold menu/E-preview/default port2 cached return, zero disk I/O and exact returned pixels; no new level-loader benchmark'),
        ending_exit_inputs=['Space','joystick-port-1 fire','joystick-port-2 fire'],
        ending_score_fixture_scope='D64 ending cases use declared private score-file seeds; D81 keeps clean defaults; no naturally earned name-entry claim',
        inherited_v04_qualification=dict(path=a.evidence_summary.relative_to(ROOT).as_posix(),sha256=sha(a.evidence_summary),
            image_sha256=BASELINE_V04_SHA,manifest_sha256=sha(baseline_manifest),cases=len(summary['cases']),
            full_matrix_rerun_on_patch_release=False,
            scope='Released v0.4 29-case baseline; retained under its original image hash'),
        intro_controls_diff=dict(path=a.intro_diff.relative_to(ROOT).as_posix(),sha256=sha(a.intro_diff)),
        intro_cpu_proof=dict(path=a.intro_cpu_proof.relative_to(ROOT).as_posix(),sha256=sha(a.intro_cpu_proof),
            reproducer=a.intro_cpu_reproducer.relative_to(ROOT).as_posix(),reproducer_sha256=sha(a.intro_cpu_reproducer),
            cpu_cases=65699,inherited_baseline_version='0.4.1',inherited_baseline_disk_sha256=BASELINE_V041_SHA,
            scope='Retained intro CPU helper fixture; seven native intro cases remain inherited v0.4.1 evidence'),
        intro_exit_inputs=['Space','joystick-port-1 fire','joystick-port-2 fire'],
        frontend_display_label='V0.4.4',
        inherited_evidence=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),status=r['status'],
            image_sha256=BASELINE_V04_SHA) for p,r in inherited],
        evidence=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),status=r['status']) for p,r in evidence+rr_evidence+save_evidence],
        inherited_menu_evidence=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),status=r['status'],image_sha256=BASELINE_V043_SHA) for p,r in inherited_menu],
        inherited_rr_baselines=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),status=r.get('status','comparison-only')) for p,r in rr_baselines],
        clean_rebuild=dict(byte_identical=True,path=a.clean.relative_to(ROOT).as_posix()),original_capture_rebuild=a.source_rebuild.relative_to(ROOT).as_posix(),
        actual_level_pair_comparison=comparison,startup_and_ending_comparison=startup_comparison,
        onefile_startup=True,lazy_highscore_load=True,lazy_loader_initialization=True,ending_return_disk_reads=0,
        original_resource_streams=28,original_payload_bytes=271586,
        original_only=True,other_crack_implementation_inputs=False,vice_included=False,physical_sd2iec_tested=False,
        historical_benchmark_scope='648-file selection retains preview v0.1 standalone loader fixtures; never current game qualification',
        limitations=['The v0.4 full29/v0.4.1 intro7/v0.4.2 ending7/v0.4.3 menu9 matrices remain inherited on their original hashes; fresh menu-start cases are listed separately',
            'Twelve level-pair benchmark retains the v0.4 disk hash; current RR startup timing is separately measured',
            'Physical C64/drives/SD2IEC firmware and cartridge freeze/resume remain untested',
            'All-level progression uses actual trainer F1 and original completion, not twelve natural boss victories',
            'Score/caller save fixtures are declared; naturally earned name entry remains an independent test',
            'Fresh v0.4.4 1581 case covers trainer start/SHOW intro/first-stage continuation; all-level 1581 belongs to inherited v0.4; saving is unqualified',
            'Original NTSC field-driven gameplay cadence retained without PAL-speed normalization',
            'Initial BASIC LOAD reads the complete bootstrap file1C; native installation and mutable score loading are deferred until needed',
            'Original presentation begins after starting the game with SHOW selected; it is not executed over the trainer or unfinished memory setup',
            'Warm loader-policy changes may reload the same bootstrap while preserving scores/settings under I/O; they are separate from cold one-file startup',
            'Generic SD2IEC compatibility uses explicit KERNAL loading/saving; physical firmware testing remains pending'])
    dump(a.output/'QUALIFICATION.json',qualification);copy(ROOT/'README.md',a.output/'README.md')
    sources=set()
    def addtree(base,exclude=('.vsf','.png','.log')):
        sources.update(p for p in (ROOT/base).rglob('*') if p.is_file() and allowed(p) and p.suffix.lower() not in exclude)
    for base in ('src','tools','analysis/resource-extraction','analysis/gameplay-fixes','analysis/trainers','tests/probe-loader/toolchain',
                 'analysis/krill-bus-audit-01','handoff/authoring-v044'):
        addtree(base)
    addtree('analysis/frontend-v044-cpu')
    addtree('analysis/loader-init-v044-cpu')
    addtree(a.irq_cause.parent.relative_to(ROOT),exclude=('.png','.log'))
    cause_snapshot=resolved(irq_cause['snapshot']);assert sha(cause_snapshot)==irq_cause['snapshot_sha256']
    assert b'CARTRR' not in cause_snapshot.read_bytes(),'IRQ control input must remain no-cartridge'
    sources.add(cause_snapshot)
    cause_native_result=cause_snapshot.parent/'result.json';sources.add(cause_native_result)
    cause_disk=cause_snapshot.parent/'working-copy.d64';assert sha(cause_disk)==irq_cause['private_media_sha256'];sources.add(cause_disk)
    assert sha(a.init_cpu_proof.parent/'inputs/init.bin')==m['backend']['init_sha256']
    # Immutable CPU-fixture inputs stay separate from the frontend builder's
    # mutable output directory used by an offline game rebuild.
    assert sha(a.frontend_cpu_proof.parent/'inputs/frontend.bin')==m['frontend']['binary_sha256']
    assert load(a.frontend_cpu_proof.parent/'inputs/manifest.json')['binary_sha256']==m['frontend']['binary_sha256']
    for name in ('dali-krill-r194.exe','provenance.json','build.log'):sources.add(ROOT/'build/krill-dali-tool'/name)
    sources.update((ROOT/'tests').glob('*.py'))
    for base in (a.frozen,Path(m['disk']).parent):addtree(base,exclude=('.vsf','.png'))
    # The production performance reference is our own released v0.2 image,
    # separate from the immutable v0.1 generic benchmark selection below.
    covert_reference=ROOT/'build/frozen-v05'
    sources.update(covert_reference/name for name in ('katakis-auto.d64','manifest-auto.json','boot-code.sym'))
    for resource in load(covert_reference/'manifest-auto.json')['resources']:
        p=ROOT/resource['source'];assert sha(p)==resource['patched_prg_sha256'];sources.add(p)
    # Our own v0.3 image is the startup/ending reference, separate from both
    # current media and the historical generic loader fixtures.
    krill_reference=ROOT/'build/frozen-krill-v01'
    assert sha(krill_reference/'katakis-auto.d64')==KRILL_V03_SHA
    sources.update(krill_reference/name for name in ('katakis-auto.d64','manifest-auto.json','boot-code.sym'))
    for resource in load(krill_reference/'manifest-auto.json')['resources']:
        p=ROOT/resource['source'];assert sha(p)==resource['patched_prg_sha256'];sources.add(p)
    # Exact released v0.4 media/source are inherited references, not current play media.
    for base in (a.baseline_v04,Path(baseline['disk']).parent):addtree(base,exclude=('.vsf','.png'))
    for resource in baseline['resources']:
        p=ROOT/resource['source'];assert sha(p)==resource['patched_prg_sha256'];sources.add(p)
    # Our v0.4.1 intro-control baseline and all seven receipts retain their
    # own digest; they never satisfy a current ending-input case.
    for base in (a.baseline_v041,Path(immediate['disk']).parent):addtree(base,exclude=('.vsf','.png'))
    for resource in immediate['resources']:
        p=ROOT/resource['source'];assert sha(p)==resource['patched_prg_sha256'];sources.add(p)
    # The released v0.4.2 ending controls and all seven receipts are inherited
    # references, separate from the current trainer-start UI qualification.
    for base in (a.baseline,Path(ending_baseline['disk']).parent):addtree(base,exclude=('.vsf','.png'))
    for resource in ending_baseline['resources']:
        p=ROOT/resource['source'];assert sha(p)==resource['patched_prg_sha256'];sources.add(p)
    # v0.4.3 remains a separately bound menu/input and RR-delay reference.
    for base in (a.baseline_v043,Path(prior['disk']).parent):addtree(base,exclude=('.vsf','.png'))
    for resource in prior['resources']:
        p=ROOT/resource['source'];assert sha(p)==resource['patched_prg_sha256'];sources.add(p)
    # verify_vendor authenticates every original archive member before building.
    # Preserve the complete pristine tree, including unused generic tools; the
    # game still calls only the selected Krill/Dali/saver/cc1541 components.
    addtree('benchmarks/krill/vendor/upstream',exclude=())
    sources.add(ROOT/'benchmarks/krill/vendor/loader-v194.zip')
    sources.update(ROOT/p for p in ('README.md','Build.cmd','SOURCE_STATUS.json','original/c64pp-provenance.json','analysis/vice-original-side1/files/01-HI.prg'))
    sources.update((ROOT/'original/c64pp').glob('*(!)*.nbz'))
    for base in ('analysis','research'):sources.update((ROOT/base).glob('*.md'))
    for base in ('analysis/ntsc-audit','analysis/new-game-flags'):sources.update((ROOT/base).rglob('*.json'))
    selection=load(ROOT/'benchmarks/PACKAGE-FILES.json');selected=selection['files'];assert len(selected)==648
    for row in selected:
        p=ROOT/row['path'];assert allowed(p) and sha(p)==row['sha256'] and p.stat().st_size==row['bytes'];sources.add(p)
    sources.add(ROOT/'benchmarks/PACKAGE-FILES.json')
    for name in ('ca65.exe','ld65.exe'):sources.add(ROOT/'benchmarks/krill/toolchain/cc65/bin'/name)
    sources.update(p for p,r in evidence+save_evidence+rr_evidence+rr_baselines+inherited+inherited_intro+inherited_ending+inherited_menu);sources.update(p for p,r in timings);sources.update(p for p,r in transitions)
    sources.update((a.intro_summary,a.intro_diff,a.intro_cpu_proof,a.intro_cpu_reproducer,
        a.ending_summary,a.ending_diff,a.ending_cpu_proof,a.ending_cpu_reproducer,a.current_ending_cache_proof,a.current_transition,
        a.menu_start_summary,a.menu_start_diff,a.frontend_cpu_proof,a.frontend_cpu_reproducer,
        a.prior_menu_summary,a.init_cpu_proof,a.init_cpu_reproducer,a.rr_summary,a.save_summary))
    sources.add(resolved(ending_cpu['snapshot']['path']))
    component_proofs=set((ROOT/'analysis').glob('krill-*.json'))
    for base in ('analysis/krill-backend','analysis/krill-save','analysis/krill-dali-roundtrip-02','analysis/backend-contract-audit-01'):
        component_proofs.update((ROOT/base).rglob('*.json'))
    for relative in ('analysis/v04-warm-reload-cause.json','analysis/frontend-v04-cpu/proof.json'):
        path=ROOT/relative;r=load(path)
        assert r['status']=='pass'
        if relative.endswith('cause.json'):
            assert r['fixed_image_sha256']==BASELINE_V04_SHA and r['fixed_frontend_source_sha256']==baseline['frontend']['source_sha256']
            trace=resolved(r['trace']);assert sha(trace)==r['trace_sha256'];component_proofs.add(trace)
        else:assert r['frontend_source_sha256']==baseline['frontend']['source_sha256']
        component_proofs.add(path)
    # Component reports retain their own source hashes and scope. They never
    # satisfy a missing final-image game case or turn old failures into passes.
    sources.update(component_proofs)
    for path in (a.evidence_summary,a.clean/'rebuild-proof.json',a.source_rebuild/'rebuild-proof.json'):sources.add(path)
    sources.update(a.output.glob('*.json'))
    assert all(p.is_file() and allowed(p) for p in sources)
    source_zip=a.output/SOURCE_NAME;archive(source_zip,[(p,p.relative_to(ROOT).as_posix()) for p in sources])
    for p in a.output.iterdir():
        if p.name=='BUDDY-ZIP-VERIFICATION.json':continue
        if p.suffix in ('.d64','.d81'):copy(p,a.staging/'media'/p.name)
        elif p.suffix!='.zip':copy(p,a.staging/'docs'/p.name)
    copy(source_zip,a.staging/'source'/SOURCE_NAME)
    with zipfile.ZipFile(source_zip) as z:z.extractall(a.staging/'source/project')
    for base in ('python','acme','dali','cartridges'):tree(OLD/'runtime'/base,a.staging/'runtime'/base)
    copy(ROOT/'build/krill-dali-tool/dali-krill-r194.exe',a.staging/'runtime/dali-krill/dali-krill-r194.exe')
    copy(ROOT/'build/krill-dali-tool/provenance.json',a.staging/'runtime/dali-krill/provenance.json')
    tree(OLD/'toolchain-sources-and-licenses',a.staging/'toolchain-sources-and-licenses')
    tree(ROOT/'original',a.staging/'original-captures')
    for p,r in evidence+save_evidence+inherited+inherited_intro+inherited_ending+inherited_menu:
        if p.name=='compiled-options-proof.json':copy(p,a.staging/'evidence/project'/p.relative_to(ROOT))
        else:tree(p.parent,a.staging/'evidence/project'/p.parent.relative_to(ROOT))
    omitted_rr_snapshots=[]
    for p,r in rr_evidence+rr_baselines:
        if p.name!='result.json':
            copy(p,a.staging/'evidence/project'/p.relative_to(ROOT));continue
        for item in p.parent.rglob('*'):
            if not item.is_file() or not allowed(item):continue
            if item.suffix.lower()=='.vsf' and r.get('cartridge_sha256'):
                omitted_rr_snapshots.append(dict(path=item.relative_to(ROOT).as_posix(),bytes=item.stat().st_size,sha256=sha(item)))
            else:copy(item,a.staging/'evidence/project'/item.relative_to(ROOT))
    dump(a.staging/'docs/RR-SNAPSHOT-OMISSIONS.json',dict(reason='VICE CARTRR snapshots embed the external full cartridge ROM even with save_roms=0; regenerate them using your own ROM',snapshots=omitted_rr_snapshots,external_rr_rom_included=False))
    for base in ('analysis/trainers','analysis/ntsc-audit','analysis/new-game-flags','analysis/krill-bus-audit-01'):tree(ROOT/base,a.staging/'evidence/project'/base)
    for p,r in timings:tree(p.parent,a.staging/'evidence/project'/p.parent.relative_to(ROOT))
    for p,r in transitions:
        if p==a.ending_cache_proof:copy(p,a.staging/'evidence/project'/p.relative_to(ROOT))
        else:tree(p.parent,a.staging/'evidence/project'/p.parent.relative_to(ROOT))
    tree(a.current_transition.parent,a.staging/'evidence/project'/a.current_transition.parent.relative_to(ROOT))
    for p in component_proofs:
        copy(p,a.staging/'evidence/project'/p.relative_to(ROOT))
    for p in (a.intro_diff,a.intro_cpu_proof,a.intro_cpu_reproducer,a.ending_diff,a.ending_cpu_proof,a.ending_cpu_reproducer,a.current_ending_cache_proof,a.menu_start_diff,a.frontend_cpu_proof):
        copy(p,a.staging/'evidence/project'/p.relative_to(ROOT))
    tree(a.frontend_cpu_proof.parent,a.staging/'evidence/project'/a.frontend_cpu_proof.parent.relative_to(ROOT))
    tree(a.init_cpu_proof.parent,a.staging/'evidence/project'/a.init_cpu_proof.parent.relative_to(ROOT))
    tree(a.irq_cause.parent,a.staging/'evidence/project'/a.irq_cause.parent.relative_to(ROOT))
    for p in (cause_snapshot,cause_native_result,cause_disk):copy(p,a.staging/'evidence/project'/p.relative_to(ROOT))
    copy(a.rr_summary,a.staging/'evidence/project'/a.rr_summary.relative_to(ROOT))
    for row in selected:copy(ROOT/row['path'],a.staging/'evidence/project'/row['path'])
    for name in ('COMPARISON.md','comparison.json','comparison.csv','comparison-level-pairs.csv'):copy(ROOT/'benchmarks'/name,a.staging/'docs/historical-v01-loader-fixtures'/name)
    for p in (OLD/'docs/reference-menu-evidence').rglob('*.png'):copy(p,a.staging/'docs/reference-menu-evidence'/p.relative_to(OLD/'docs/reference-menu-evidence'))
    for base in ('research','analysis'):
        for p in (ROOT/base).glob('*.md'):copy(p,a.staging/'docs/research'/p.name)
    for name,values in (('frontend.sym',m['frontend']['symbols']),('backend.sym',m['backend']['symbols']),('runtime.sym',m['trainer']['symbols'])):
        path=a.staging/'test-support'/name;path.parent.mkdir(exist_ok=True);path.write_text(''.join(f'{k} {v:04x} \n' for k,v in values.items()))
    for name in ('boot-code.sym','save-error.sym'):copy(a.frozen/name,a.staging/'test-support'/name)
    refresh(a);print(json.dumps(dict(staged=str(a.staging),source_files=len(sources),disk_sha256=digest),indent=2))

def finalize(a):
    refresh(a);rows=[]
    with zipfile.ZipFile(a.staging/'source'/SOURCE_NAME) as z:source_names={'source/project/'+n for n in z.namelist()}
    for p in sorted(a.staging.rglob('*')):
        if not p.is_file() or not allowed(p):continue
        name=p.relative_to(a.staging).as_posix()
        if name=='CONTENTS.json' or name.startswith('test-results/'):continue
        if name.startswith('source/project/') and name not in source_names:continue
        rows.append(dict(path=name,bytes=p.stat().st_size,sha256=sha(p)))
    m=load(a.staging/'docs/BUILD-MANIFEST.json');assert m['backend']['kind']=='krill'
    dump(a.staging/'CONTENTS.json',dict(title='Katakis Ultimate v0.4.4 Krill Buddy Test Pack',version=VERSION,
        disk_sha256=m['disk_sha256'],vice_included=False,external_vice_reference='3.10',loader='Loader by Krill r194 + matching Dali',
        onefile_startup=True,ending_return_disk_reads=0,
        intro_exit_inputs=['Space','joystick-port-1 fire','joystick-port-2 fire'],
        ending_exit_inputs=['Space','joystick-port-1 fire','joystick-port-2 fire'],
        trainer_start_inputs=['Return','Space','joystick-port-1 fire','joystick-port-2 fire'],
        inherited_menu_matrix_version='0.4.3',inherited_menu_matrix_disk_sha256=BASELINE_V043_SHA,
        loader_init_wait_policy='Cold pristine and KERNAL-to-AUTO skip polling; previous native policy retains reset readiness wait',
        inherited_ending_matrix_version='0.4.2',inherited_ending_matrix_disk_sha256=BASELINE_V042_SHA,
        inherited_intro_matrix_version='0.4.1',inherited_intro_matrix_disk_sha256=BASELINE_V041_SHA,
        inherited_full_matrix_version='0.4',inherited_full_matrix_disk_sha256=BASELINE_V04_SHA,
        full_matrix_rerun_on_current_image=False,
        fastest_loader_proven=False,benchmark_scope='Historical standalone v0.1 fixtures and separately bounded actual integrated game measurements',files=rows))
    if a.manifest_only:print(json.dumps(dict(status='manifest ready for portable QA',files=len(rows),disk_sha256=m['disk_sha256']),indent=2));return
    dest=a.output.parent/BUDDY_NAME;assert not dest.exists(),'Existing release ZIP is never overwritten'
    archive(dest,[(a.staging/n,'Katakis_Buddy_Test_Pack/'+n) for n in ['CONTENTS.json']+[r['path'] for r in rows]])
    with zipfile.ZipFile(dest) as z:
        assert all(allowed(Path(n)) for n in z.namelist())
        for r in rows:assert hashlib.sha256(z.read('Katakis_Buddy_Test_Pack/'+r['path'])).hexdigest()==r['sha256']
    dest.with_suffix('.zip.sha256').write_text(sha(dest)+'  '+dest.name+'\n')
    dump(a.output/'BUDDY-ZIP-VERIFICATION.json',dict(status='pass',file=dest.name,bytes=dest.stat().st_size,sha256=sha(dest),
        payload_files=len(rows),all_payload_hashes_exact=True,zip_crc_pass=True,vice_included=False))
    print((a.output/'BUDDY-ZIP-VERIFICATION.json').read_text())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True);mode.add_argument('--stage',action='store_true');mode.add_argument('--finalize',action='store_true');mode.add_argument('--manifest-only',action='store_true');mode.add_argument('--refresh',action='store_true')
    for name,default in (('frozen','build/frozen-loader-init-v044-final-02'),('clean','build/clean-loader-init-v044-final-02'),('source-rebuild','build/source-rebuild-v044'),
                         ('baseline','build/frozen-ending-controls-v042-final'),('baseline-v043','build/frozen-menu-start-v043-final'),
                         ('prior-menu-summary','tests/menu-start-v043-final/SUMMARY.json'),
                         ('irq-cause','analysis/ntsc-score-stop-cause-v044-mounted/result.json'),('init-cpu-proof','analysis/loader-init-v044-cpu/proof.json'),('init-cpu-reproducer','analysis/loader-init-v044-cpu/verify.py'),
                         ('rr-summary','analysis/loader-init-v044-rr-final/SUMMARY.json'),('save-summary','tests/loader-init-v044-final-02-saves/SUMMARY.json'),('baseline-v041','build/frozen-intro-controls-v041-final'),('baseline-v04','build/frozen-streamline-v04-final'),
                         ('menu-start-summary','tests/loader-init-v044-final-02/SUMMARY.json'),('menu-start-diff','analysis/loader-init-v044-final-02-diff.json'),
                         ('frontend-cpu-proof','analysis/frontend-v044-cpu/proof.json'),
                         ('frontend-cpu-reproducer','analysis/frontend-v044-cpu/verify.py'),
                         ('ending-summary','tests/ending-controls-v042-final-02/SUMMARY.json'),('ending-diff','analysis/ending-controls-v042-final-diff.json'),
                         ('ending-cpu-proof','analysis/ending-controls-cpu/proof.json'),('ending-cpu-reproducer','analysis/ending-controls-cpu.py'),
                         ('current-ending-cache-proof','analysis/loader-init-v044-final-02-cache-cpu.json'),
                         ('current-transition','analysis/loader-init-v044-final-02-transition/result.json'),
                         ('intro-summary','tests/intro-controls-v041-final/SUMMARY.json'),('intro-diff','analysis/intro-controls-v041-final-diff.json'),
                         ('intro-cpu-proof','analysis/intro-controls-cpu/proof.json'),('intro-cpu-reproducer','analysis/intro-controls-cpu.py'),
                         ('evidence-summary','tests/streamline-v04-final/SUMMARY.json'),('krill-timing','analysis/game-load-measurement/streamline-v04-final-03/result.json'),
                         ('startup-current','analysis/startup-v04-final/result.json'),('startup-reference','analysis/startup-v03-ending-01/result.json'),
                         ('ending-cache-proof','analysis/ending-v04-final-full-cpu.json'),
                         ('output','release/v0.4.4'),('staging','handoff/staging-v044/Katakis_Buddy_Test_Pack')):
        p.add_argument('--'+name,type=Path,default=ROOT/default)
    a=p.parse_args()
    for name in ('frozen','clean','source_rebuild','baseline','baseline_v043','prior_menu_summary','irq_cause','init_cpu_proof','init_cpu_reproducer','rr_summary','save_summary','baseline_v041','baseline_v04','menu_start_summary','menu_start_diff','frontend_cpu_proof','frontend_cpu_reproducer','ending_summary','ending_diff','ending_cpu_proof','ending_cpu_reproducer','current_ending_cache_proof','current_transition','intro_summary','intro_diff','intro_cpu_proof','intro_cpu_reproducer','evidence_summary','krill_timing','startup_current','startup_reference','ending_cache_proof','output','staging'):setattr(a,name,resolved(getattr(a,name)))
    if a.stage:stage(a)
    elif a.refresh:refresh(a)
    else:finalize(a)

if __name__=='__main__':main()
