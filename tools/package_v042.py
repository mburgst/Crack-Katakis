"""Assemble the Krill v0.4.2 ending-controls buddy pack from digest-bound passing evidence.

Does not build, qualify, replace an earlier release, or include VICE. Stage only
after new ending/native compatibility, static-diff and rebuild gates pass.
The v0.4 29-case matrix/timings and v0.4.1 intro cases retain their original
inherited scopes.
Refresh portable authoring helpers, generate CONTENTS for portable QA, then
finalize the verified ZIP.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,zipfile
from audit_release import audit
from backend_contract import BackendContract
from qualify_krill_matrix import plan

ROOT=Path(__file__).resolve().parents[1]
AUTHOR=ROOT/'handoff/authoring-v042'
OLD=ROOT/'handoff/staging/Katakis_Buddy_Test_Pack'
VERSION='0.4.2'
SOURCE_NAME='Katakis_Ultimate_v0.4.2-sources.zip'
BUDDY_NAME='Katakis_Ultimate_v0.4.2_Buddy_Test_Pack.zip'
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


def ending_evidence(summary,digest,manifest):
    """Fresh seven-case ending control gate; inherited cases never meet it."""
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
        'RUN_STARTUP_ENDING_TEST':'run_startup_measurements.py','RUN_INTRO_CONTROL_TEST':'run_intro_controls.py','RUN_ENDING_CONTROL_TEST':'run_ending_controls.py'}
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
    immediate_manifest=a.baseline/'manifest-auto.json'
    assert sha(a.baseline/'katakis-auto.d64')==BASELINE_V041_SHA
    immediate=load(immediate_manifest)
    intro_summary,inherited_intro=intro_evidence(a.intro_summary,BASELINE_V041_SHA,immediate_manifest)
    current_summary,evidence=ending_evidence(a.ending_summary,digest,manifest)
    diff=ending_diff_evidence(a.ending_diff,digest,manifest,immediate_manifest)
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
    d64=a.output/'Katakis_Ultimate_v0.4.2-preview.d64';copy(image,d64)
    p1581,r1581=next((p,r) for p,r in evidence if r.get('drive_type')==1581)
    assert (p1581.parent/'working-copy.d81').is_file(), 'Missing fresh current 1581 media' 
    assert sha(p1581.parent/'working-copy.d81')==r1581['media']['sha256']
    d81=a.output/'Katakis_Ultimate_v0.4.2-preview.d81';copy(p1581.parent/'working-copy.d81',d81)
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
    qualification=dict(version=VERSION,edition='Original Rainbow Arts Katakis only',status='Targeted ending-controls emulator-qualified patch; v0.4 full matrix and v0.4.1 intro matrix inherited; physical hardware pending',
        d64=dict(file=d64.name,sha256=digest,bytes=d64.stat().st_size,used_blocks=m['occupied_file_blocks'],free_blocks=m['free_file_blocks']),
        d81=dict(file=d81.name,sha256=sha(d81),bytes=d81.stat().st_size),backend=BackendContract(m).describe(),
        loader='Loader by Krill: r194 + matching bundled Dali; native 1541/1571/1581, standard KERNAL load/save compatibility path',
        qualification_summary=dict(path=a.ending_summary.relative_to(ROOT).as_posix(),sha256=sha(a.ending_summary),
            scope='Fresh targeted ending input, cached return and explicitly named native compatibility cases'),
        inherited_v041_intro_qualification=dict(path=a.intro_summary.relative_to(ROOT).as_posix(),sha256=sha(a.intro_summary),
            image_sha256=BASELINE_V041_SHA,manifest_sha256=sha(immediate_manifest),cases=len(intro_summary['cases']),
            rerun_on_patch_release=False,scope='Released v0.4.1 intro-only seven-case baseline'),
        inherited_intro_evidence=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),status=r['status'],
            image_sha256=BASELINE_V041_SHA) for p,r in inherited_intro],
        ending_controls_diff=dict(path=a.ending_diff.relative_to(ROOT).as_posix(),sha256=sha(a.ending_diff)),
        ending_cpu_proof=dict(path=a.ending_cpu_proof.relative_to(ROOT).as_posix(),sha256=sha(a.ending_cpu_proof),
            reproducer=a.ending_cpu_reproducer.relative_to(ROOT).as_posix(),reproducer_sha256=sha(a.ending_cpu_reproducer),
            scope='CPU helper fixture, separate from seven native ending cases'),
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
        frontend_display_label='V0.4 (frontend bytes unchanged)',
        inherited_evidence=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),status=r['status'],
            image_sha256=BASELINE_V04_SHA) for p,r in inherited],
        evidence=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),status=r['status']) for p,r in evidence],
        clean_rebuild=dict(byte_identical=True,path=a.clean.relative_to(ROOT).as_posix()),original_capture_rebuild=a.source_rebuild.relative_to(ROOT).as_posix(),
        actual_level_pair_comparison=comparison,startup_and_ending_comparison=startup_comparison,
        onefile_startup=True,lazy_highscore_load=True,lazy_loader_initialization=True,ending_return_disk_reads=0,
        original_resource_streams=28,original_payload_bytes=271586,
        original_only=True,other_crack_implementation_inputs=False,vice_included=False,physical_sd2iec_tested=False,
        historical_benchmark_scope='648-file selection retains preview v0.1 standalone loader fixtures; never current game qualification',
        limitations=['The v0.4 full29 and v0.4.1 intro7 matrices were not rerun on v0.4.2; fresh ending cases are listed separately',
            'Integrated loader/transition timings retain the v0.4 disk hash and were not remeasured for this patch release',
            'Physical C64/drives/SD2IEC firmware and cartridge freeze/resume remain untested',
            'All-level progression uses actual trainer F1 and original completion, not twelve natural boss victories',
            'Score/caller save fixtures are declared; naturally earned name entry remains an independent test',
            'Fresh v0.4.2 1581 case covers the ending/cached menu return and named continuation checks; all-level 1581 belongs to inherited v0.4; saving is unqualified',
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
                 'analysis/krill-bus-audit-01','handoff/authoring-v042'):
        addtree(base)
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
    for base in (a.baseline,Path(immediate['disk']).parent):addtree(base,exclude=('.vsf','.png'))
    for resource in immediate['resources']:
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
    sources.update(p for p,r in evidence+inherited+inherited_intro);sources.update(p for p,r in timings);sources.update(p for p,r in transitions)
    sources.update((a.intro_summary,a.intro_diff,a.intro_cpu_proof,a.intro_cpu_reproducer,
        a.ending_summary,a.ending_diff,a.ending_cpu_proof,a.ending_cpu_reproducer,a.current_ending_cache_proof,a.current_transition))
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
    for p,r in evidence+inherited+inherited_intro:
        if p.name=='compiled-options-proof.json':copy(p,a.staging/'evidence/project'/p.relative_to(ROOT))
        else:tree(p.parent,a.staging/'evidence/project'/p.parent.relative_to(ROOT))
    for base in ('analysis/trainers','analysis/ntsc-audit','analysis/new-game-flags','analysis/krill-bus-audit-01'):tree(ROOT/base,a.staging/'evidence/project'/base)
    for p,r in timings:tree(p.parent,a.staging/'evidence/project'/p.parent.relative_to(ROOT))
    for p,r in transitions:
        if p==a.ending_cache_proof:copy(p,a.staging/'evidence/project'/p.relative_to(ROOT))
        else:tree(p.parent,a.staging/'evidence/project'/p.parent.relative_to(ROOT))
    tree(a.current_transition.parent,a.staging/'evidence/project'/a.current_transition.parent.relative_to(ROOT))
    for p in component_proofs:
        copy(p,a.staging/'evidence/project'/p.relative_to(ROOT))
    for p in (a.intro_diff,a.intro_cpu_proof,a.intro_cpu_reproducer,a.ending_diff,a.ending_cpu_proof,a.ending_cpu_reproducer,a.current_ending_cache_proof):
        copy(p,a.staging/'evidence/project'/p.relative_to(ROOT))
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
    dump(a.staging/'CONTENTS.json',dict(title='Katakis Ultimate v0.4.2 Krill Buddy Test Pack',version=VERSION,
        disk_sha256=m['disk_sha256'],vice_included=False,external_vice_reference='3.10',loader='Loader by Krill r194 + matching Dali',
        onefile_startup=True,ending_return_disk_reads=0,
        intro_exit_inputs=['Space','joystick-port-1 fire','joystick-port-2 fire'],
        ending_exit_inputs=['Space','joystick-port-1 fire','joystick-port-2 fire'],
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
    for name,default in (('frozen','build/frozen-ending-controls-v042-final'),('clean','build/clean-ending-controls-v042-final'),('source-rebuild','build/source-rebuild-v042'),
                         ('baseline','build/frozen-intro-controls-v041-final'),('baseline-v04','build/frozen-streamline-v04-final'),
                         ('ending-summary','tests/ending-controls-v042-final-02/SUMMARY.json'),('ending-diff','analysis/ending-controls-v042-final-diff.json'),
                         ('ending-cpu-proof','analysis/ending-controls-cpu/proof.json'),('ending-cpu-reproducer','analysis/ending-controls-cpu.py'),
                         ('current-ending-cache-proof','analysis/ending-controls-v042-cache-cpu.json'),
                         ('current-transition','analysis/ending-controls-v042-transition/result.json'),
                         ('intro-summary','tests/intro-controls-v041-final/SUMMARY.json'),('intro-diff','analysis/intro-controls-v041-final-diff.json'),
                         ('intro-cpu-proof','analysis/intro-controls-cpu/proof.json'),('intro-cpu-reproducer','analysis/intro-controls-cpu.py'),
                         ('evidence-summary','tests/streamline-v04-final/SUMMARY.json'),('krill-timing','analysis/game-load-measurement/streamline-v04-final-03/result.json'),
                         ('startup-current','analysis/startup-v04-final/result.json'),('startup-reference','analysis/startup-v03-ending-01/result.json'),
                         ('ending-cache-proof','analysis/ending-v04-final-full-cpu.json'),
                         ('output','release/v0.4.2'),('staging','handoff/staging-v042/Katakis_Buddy_Test_Pack')):
        p.add_argument('--'+name,type=Path,default=ROOT/default)
    a=p.parse_args()
    for name in ('frozen','clean','source_rebuild','baseline','baseline_v04','ending_summary','ending_diff','ending_cpu_proof','ending_cpu_reproducer','current_ending_cache_proof','current_transition','intro_summary','intro_diff','intro_cpu_proof','intro_cpu_reproducer','evidence_summary','krill_timing','startup_current','startup_reference','ending_cache_proof','output','staging'):setattr(a,name,resolved(getattr(a,name)))
    if a.stage:stage(a)
    elif a.refresh:refresh(a)
    else:finalize(a)

if __name__=='__main__':main()
