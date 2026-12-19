"""Assemble the Krill v0.4 buddy pack from digest-bound passing evidence.

Does not build, qualify, replace an earlier release, or include VICE. Stage only
after the production matrix and both rebuilds pass. Refresh portable authoring
helpers, generate CONTENTS for portable QA, then finalize the verified ZIP.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,zipfile
from audit_release import audit
from backend_contract import BackendContract
from qualify_krill_matrix import plan

ROOT=Path(__file__).resolve().parents[1]
AUTHOR=ROOT/'handoff/authoring-v04'
OLD=ROOT/'handoff/staging/Katakis_Buddy_Test_Pack'
VERSION='0.4'
SOURCE_NAME='Katakis_Ultimate_v0.4-sources.zip'
BUDDY_NAME='Katakis_Ultimate_v0.4_Buddy_Test_Pack.zip'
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
        'RUN_STARTUP_ENDING_TEST':'run_startup_measurements.py'}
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
    summary,evidence=strict_evidence(a.evidence_summary,digest,manifest)
    for build in (a.clean,a.source_rebuild):
        assert load(build/'rebuild-proof.json')['status'].lower()=='pass',('Rebuild proof missing/failed',build)
    assert (a.clean/'katakis-auto.d64').read_bytes()==image.read_bytes(),'Clean disk differs'
    assert load(a.clean/'manifest-auto.json')['disk_sha256']==digest
    timings,comparison=timing_evidence(a.krill_timing,digest)
    transitions,startup_comparison=transition_evidence(a.startup_current,a.startup_reference,a.ending_cache_proof,digest,manifest)
    a.output.mkdir(parents=True,exist_ok=True);a.staging.mkdir(parents=True)
    d64=a.output/'Katakis_Ultimate_v0.4-preview.d64';copy(image,d64)
    p1581=next(p for p,r in evidence if r.get('drive_type')==1581 and r.get('all_12_levels_and_ending_loaded_exactly'))
    d81=a.output/'Katakis_Ultimate_v0.4-preview.d81';copy(p1581.parent/'working-copy.d81',d81)
    copy(manifest,a.output/'BUILD-MANIFEST.json');dump(a.output/'DISK-AUDIT.json',disk_audit)
    dump(a.output/'ACTUAL-GAME-LOAD-COMPARISON.json',comparison)
    dump(a.output/'STARTUP-ENDING-COMPARISON.json',startup_comparison)
    qualification=dict(version=VERSION,edition='Original Rainbow Arts Katakis only',status='Emulator-qualified preview; physical hardware pending',
        d64=dict(file=d64.name,sha256=digest,bytes=d64.stat().st_size,used_blocks=m['occupied_file_blocks'],free_blocks=m['free_file_blocks']),
        d81=dict(file=d81.name,sha256=sha(d81),bytes=d81.stat().st_size),backend=BackendContract(m).describe(),
        loader='Loader by Krill: r194 + matching bundled Dali; native 1541/1571/1581, standard KERNAL load/save compatibility path',
        qualification_summary=dict(path=a.evidence_summary.relative_to(ROOT).as_posix(),sha256=sha(a.evidence_summary)),
        evidence=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),status=r['status']) for p,r in evidence],
        clean_rebuild=dict(byte_identical=True,path=a.clean.relative_to(ROOT).as_posix()),original_capture_rebuild=a.source_rebuild.relative_to(ROOT).as_posix(),
        actual_level_pair_comparison=comparison,startup_and_ending_comparison=startup_comparison,
        onefile_startup=True,lazy_highscore_load=True,lazy_loader_initialization=True,ending_return_disk_reads=0,
        original_resource_streams=28,original_payload_bytes=271586,
        original_only=True,other_crack_implementation_inputs=False,vice_included=False,physical_sd2iec_tested=False,
        historical_benchmark_scope='648-file selection retains preview v0.1 standalone loader fixtures; never current game qualification',
        limitations=['Physical C64/drives/SD2IEC firmware and cartridge freeze/resume remain untested',
            'All-level progression uses actual trainer F1 and original completion, not twelve natural boss victories',
            'Score/caller save fixtures are declared; naturally earned name entry remains an independent test',
            '1581 loading qualified; 1581 saving is not qualified',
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
                 'analysis/krill-bus-audit-01','handoff/authoring-v04'):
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
    sources.update(p for p,r in evidence);sources.update(p for p,r in timings);sources.update(p for p,r in transitions)
    component_proofs=set((ROOT/'analysis').glob('krill-*.json'))
    for base in ('analysis/krill-backend','analysis/krill-save','analysis/krill-dali-roundtrip-02','analysis/backend-contract-audit-01'):
        component_proofs.update((ROOT/base).rglob('*.json'))
    for relative in ('analysis/v04-warm-reload-cause.json','analysis/frontend-v04-cpu/proof.json'):
        path=ROOT/relative;r=load(path)
        assert r['status']=='pass'
        if relative.endswith('cause.json'):
            assert r['fixed_image_sha256']==digest and r['fixed_frontend_source_sha256']==m['frontend']['source_sha256']
            trace=resolved(r['trace']);assert sha(trace)==r['trace_sha256'];component_proofs.add(trace)
        else:assert r['frontend_source_sha256']==m['frontend']['source_sha256']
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
    for p,r in evidence:
        if p.name=='compiled-options-proof.json':copy(p,a.staging/'evidence/project'/p.relative_to(ROOT))
        else:tree(p.parent,a.staging/'evidence/project'/p.parent.relative_to(ROOT))
    for base in ('analysis/trainers','analysis/ntsc-audit','analysis/new-game-flags','analysis/krill-bus-audit-01'):tree(ROOT/base,a.staging/'evidence/project'/base)
    for p,r in timings:tree(p.parent,a.staging/'evidence/project'/p.parent.relative_to(ROOT))
    for p,r in transitions:
        if p==a.ending_cache_proof:copy(p,a.staging/'evidence/project'/p.relative_to(ROOT))
        else:tree(p.parent,a.staging/'evidence/project'/p.parent.relative_to(ROOT))
    for p in component_proofs:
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
    dump(a.staging/'CONTENTS.json',dict(title='Katakis Ultimate v0.4 Krill Buddy Test Pack',version=VERSION,
        disk_sha256=m['disk_sha256'],vice_included=False,external_vice_reference='3.10',loader='Loader by Krill r194 + matching Dali',
        onefile_startup=True,ending_return_disk_reads=0,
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
    for name,default in (('frozen','build/frozen-streamline-v04-final'),('clean','build/clean-streamline-v04-final'),('source-rebuild','build/source-rebuild-v04'),
                         ('evidence-summary','tests/streamline-v04-final/SUMMARY.json'),('krill-timing','analysis/game-load-measurement/streamline-v04-final-03/result.json'),
                         ('startup-current','analysis/startup-v04-final/result.json'),('startup-reference','analysis/startup-v03-ending-01/result.json'),
                         ('ending-cache-proof','analysis/ending-v04-final-full-cpu.json'),
                         ('output','release/v0.4'),('staging','handoff/staging-v04/Katakis_Buddy_Test_Pack')):
        p.add_argument('--'+name,type=Path,default=ROOT/default)
    a=p.parse_args()
    for name in ('frozen','clean','source_rebuild','evidence_summary','krill_timing','startup_current','startup_reference','ending_cache_proof','output','staging'):setattr(a,name,resolved(getattr(a,name)))
    if a.stage:stage(a)
    elif a.refresh:refresh(a)
    else:finalize(a)

if __name__=='__main__':main()
