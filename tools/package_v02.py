"""Assemble the v0.2 source/reviewer pack from pinned, passing evidence.

Never imports a reference crack or a VICE distribution. Historical v0.1
archives stay intact. Use --stage, run portable checks, then --finalize.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,zipfile
from audit_release import audit

ROOT=Path(__file__).resolve().parents[1]
FROZEN=ROOT/'build/frozen-v05'
OUT=ROOT/'release/v0.2'
STAGE=ROOT/'handoff/staging-v02-final/Katakis_Buddy_Test_Pack'
OLD=ROOT/'handoff/staging/Katakis_Buddy_Test_Pack'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,v):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2)+'\n')
def copy(a,b):
    b.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(a,b)
def tree(a,b):
    shutil.copytree(a,b,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
def archive(p,items):
    with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for source,name in sorted(items,key=lambda x:x[1]):
            i=zipfile.ZipInfo(name,(2026,10,26,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(i,source.read_bytes())
    with zipfile.ZipFile(p) as z:assert z.testzip() is None
def allowed(p):
    n=p.name.lower();parts=[x.lower() for x in p.parts]
    return '__pycache__' not in parts and '.git' not in parts and p.suffix!='.pyc' and not (
        n in ('x64sc.exe','c1541.exe','gtk3vice-3.10-win64.zip','vice-3.10.tar.gz') or
        n.startswith('vice-') and n.endswith(('.zip','.tar.gz','.exe')))

def gather_evidence(digest):
    found=[]
    for base in ('analysis/native','tests/levels'):
        for p in (ROOT/base).glob('*/*.json'):
            if p.name not in ('result.json','probe.json','qualification.json'):continue
            try:r=json.loads(p.read_text())
            except (ValueError,OSError):continue
            if digest not in (r.get('image_sha256'),r.get('input_sha256'),r.get('source_sha256'),r.get('frozen_image_sha256')):continue
            if r.get('error') or not r.get('closure',{}).get('process_closed'):continue
            if not r.get('input_image_unchanged',r.get('source_image_unchanged',False)):continue
            found.append((p,r))
    return found

def stage():
    assert not STAGE.exists(),'Use a new staging path; existing review material is never reset'
    assert (ROOT/'analysis/menu-features-v08-summary.json').is_file(),'Final menu aggregate must exist before staging'
    assert (ROOT/'build/clean-game-v05/rebuild-proof.json').is_file(),'Clean rebuild receipt must exist before staging'
    image=FROZEN/'katakis-auto.d64';manifest=FROZEN/'manifest-auto.json'
    m=json.loads(manifest.read_text());digest=sha(image)
    disk_audit=audit(image,manifest)
    evidence=gather_evidence(digest)
    levels=[(p,r) for p,r in evidence if r.get('status')=='pass' and r.get('all_12_levels_and_ending_loaded_exactly')]
    required={(8,False,1541),(9,False,1541),(8,True,1541),(9,True,1541),(8,False,1581)}
    actual={(r['device'],r['frontend_kernal_selected'],r['drive_type']) for p,r in levels if r.get('video_standard','PAL')=='PAL'}
    assert required<=actual,(required-actual)
    assert all(r['ending_visible_text_verified'] for p,r in levels)
    assert any(r.get('video_standard')=='NTSC' for p,r in levels),'Need integrated NTSC all12+ending'
    menus=[(p,r) for p,r in evidence if r.get('scenario') and r.get('status')=='pass' and all(r.get('checks',{}).values())]
    assert len(menus)>=7,'Need both menu drive paths, NTSC return and four writable/protected resets'
    switches={(r.get('machine'),r['device']) for p,r in menus if r.get('scenario')=='kernal-to-auto'}
    assert {('pal',8),('pal',9),('ntsc',8)}<=switches,'Need actual KERNAL-to-AUTO histories'
    saves=[(p,r) for p,r in evidence if r.get('save_fixture',{}).get('result_matches_media')]
    assert len(saves)>=4,'Need AR6 fast/KERNAL, device9 and protected saver evidence'
    assert any(r.get('native_F3',{}).get('original_victory_and_next_level') for p,r in evidence)
    for mode in ('F3','F5'):assert any(r.get('mode')==mode and 'natural' in r.get('status','') for p,r in evidence)
    rebuild=json.loads((ROOT/'build/clean-game-v05/manifest-auto.json').read_text())
    assert rebuild['disk_sha256']==digest and (ROOT/'build/clean-game-v05/katakis-auto.d64').read_bytes()==image.read_bytes()
    OUT.mkdir(parents=True,exist_ok=True);STAGE.mkdir(parents=True)
    d64=OUT/'Katakis_Ultimate_v0.2-preview.d64';copy(image,d64)
    p1581=next(p for p,r in levels if r['drive_type']==1581)
    d81=OUT/'Katakis_Ultimate_v0.2-preview.d81';copy(p1581.parent/'working-copy.d81',d81)
    copy(manifest,OUT/'BUILD-MANIFEST.json');dump(OUT/'DISK-AUDIT.json',disk_audit)
    qualification=dict(version='0.2',edition='Original Rainbow Arts Katakis only',
        status='Emulator-qualified preview; physical hardware pending',
        d64=dict(file=d64.name,sha256=digest,bytes=d64.stat().st_size,used_blocks=m['occupied_file_blocks'],free_blocks=m['free_file_blocks']),
        d81=dict(file=d81.name,sha256=sha(d81),bytes=d81.stat().st_size),
        clean_rebuild=dict(byte_identical=True,original_capture_extraction='build/source-rebuild-v03/rebuild-proof.json'),
        evidence=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p),status=r['status']) for p,r in evidence],
        original_resource_streams=28,original_payload_bytes=271586,
        original_only=True,other_crack_implementation_inputs=False,vice_included=False,
        loader='Covert Bitops v3.06 + matching Dali035 streaming; AUTO ELoad and explicit KERNAL retained',
        benchmark_scope='Separate native loader fixtures with identical frozen-v02 Katakis packed streams; alternatives are not full game integrations',
        limitations=['Physical C64/drives/SD2IEC firmware and cartridge freeze/resume untested',
            'All-level progression uses actual trainer F1 and original completion; no natural untrained full playthrough',
            'Save tests explicitly supply a valid score/caller fixture; natural earned name entry remains to be tested',
            '1581 loading tested; 1581 saving unqualified',
            'NTSC retains original faster field-driven gameplay; no speed normalization',
            'Reported level2 walker bullets and literal fresh-game checkpoint inheritance not causally reproduced'])
    dump(OUT/'QUALIFICATION.json',qualification)
    copy(ROOT/'README.md',OUT/'README.md')
    # Rebuildable original game source, generic licensed loaders and independent tests.
    sources=set()
    for base in ('src','tools','analysis/resource-extraction','analysis/gameplay-fixes','analysis/trainers','tests/probe-loader/toolchain'):
        sources.update(p for p in (ROOT/base).rglob('*') if p.is_file() and allowed(p) and p.suffix not in ('.vsf','.png','.log'))
    sources.update((ROOT/'tests').glob('*.py'))
    for base in ('build/game-v08','build/frozen-v05'):
        sources.update(p for p in (ROOT/base).rglob('*') if p.is_file() and allowed(p))
    sources.update(ROOT/p for p in ('README.md','Build.cmd','SOURCE_STATUS.json','original/c64pp-provenance.json',
        'analysis/vice-original-side1/files/01-HI.prg'))
    for p in (ROOT/'original/c64pp').glob('*(!)*.nbz'):sources.add(p)
    for base in ('analysis','research'):
        sources.update((ROOT/base).glob('*.md'))
    for base in ('analysis/ntsc-audit','analysis/new-game-flags'):
        sources.update(p for p in (ROOT/base).rglob('*.json') if p.is_file())
    selection=json.loads((ROOT/'benchmarks/PACKAGE-FILES.json').read_text())
    selected=selection['files'] if isinstance(selection,dict) else selection
    for row in selected:
        name=row['path'] if isinstance(row,dict) else row;p=ROOT/name
        assert allowed(p) and 'research/references' not in p.as_posix()
        if isinstance(row,dict) and 'sha256' in row:assert sha(p)==row['sha256']
        sources.add(p)
    sources.add(ROOT/'benchmarks/PACKAGE-FILES.json')
    sources.update(p for p,r in evidence)
    for name in ('analysis/menu-features-v08-summary.json','build/source-rebuild-v03/rebuild-proof.json',
                 'build/clean-game-v05/rebuild-proof.json','analysis/native/v07-mode-causal-01/proof.json',
                 'tests/levels/v02-mode-final-matrix-summary.json','tests/levels/v02-mode-final-template-audit.json'):
        sources.add(ROOT/name)
    sources.add(OUT/'QUALIFICATION.json')
    source_zip=OUT/'Katakis_Ultimate_v0.2-sources.zip'
    archive(source_zip,[(p,p.relative_to(ROOT).as_posix()) for p in sources])
    for p in OUT.iterdir():
        if p.name=='BUDDY-ZIP-VERIFICATION.json':continue
        if p.suffix in ('.d64','.d81'):copy(p,STAGE/'media'/p.name)
        elif p.suffix!='.zip':copy(p,STAGE/'docs'/p.name)
    copy(source_zip,STAGE/'source'/source_zip.name)
    with zipfile.ZipFile(source_zip) as z:z.extractall(STAGE/'source/project')
    for base in ('python','acme','dali','cartridges'):tree(OLD/'runtime'/base,STAGE/'runtime'/base)
    for p in (OLD/'toolchain-sources-and-licenses').rglob('*'):
        if p.is_file() and allowed(p):copy(p,STAGE/'toolchain-sources-and-licenses'/p.relative_to(OLD/'toolchain-sources-and-licenses'))
    tree(ROOT/'original',STAGE/'original-captures')
    for p,r in evidence:tree(p.parent,STAGE/'evidence/project'/p.parent.relative_to(ROOT))
    for base in ('analysis/trainers','analysis/ntsc-audit','analysis/new-game-flags'):
        tree(ROOT/base,STAGE/'evidence/project'/base)
    for row in selected:
        name=row['path'] if isinstance(row,dict) else row
        copy(ROOT/name,STAGE/'evidence/project'/name)
    for name in ('COMPARISON.md','comparison.json','comparison.csv','comparison-level-pairs.csv'):
        copy(ROOT/'benchmarks'/name,STAGE/'docs'/name)
    for p in (OLD/'docs/reference-menu-evidence').rglob('*.png'):
        copy(p,STAGE/'docs/reference-menu-evidence'/p.relative_to(OLD/'docs/reference-menu-evidence'))
    for base in ('research','analysis'):
        for p in (ROOT/base).glob('*.md'):copy(p,STAGE/'docs/research'/p.name)
    for name,values in (('frontend.sym',m['frontend']['symbols']),('backend.sym',m['backend']['symbols']),('runtime.sym',m['trainer']['symbols'])):
        (STAGE/'test-support').mkdir(exist_ok=True)
        (STAGE/'test-support'/name).write_text(''.join(f'{k} {v:04x} \n' for k,v in values.items()))
    copy(FROZEN/'boot-code.sym',STAGE/'test-support/boot-code.sym')
    copy(FROZEN/'save-error.sym',STAGE/'test-support/save-error.sym')
    commands={'VERIFY':'verify_bundle.py','PLAY_D64':'play_buddy.py','PLAY_D81':'play_buddy.py --d81',
        'PLAY_DRIVE9':'play_buddy.py --device 9','PLAY_AR6':'play_buddy.py --ar6',
        'RUN_QUICK_TEST':'run_buddy_tests.py --case quick','RUN_FULL_MATRIX':'run_buddy_tests.py --case matrix',
        'RUN_MENU_TESTS':'run_buddy_tests.py --case menu-matrix','RUN_HOTKEY_TEST':'run_buddy_tests.py --case hotkeys',
        'RUN_PROTECTED_SAVE_TEST':'run_buddy_tests.py --case protected-save',
        'RUN_AR6_SAVE_RELOAD':'run_buddy_tests.py --case ar6-reload','REBUILD_FROM_ORIGINALS':'rebuild_buddy.py'}
    for name,command in commands.items():
        script,_,args=command.partition(' ')
        (STAGE/(name+'.cmd')).write_bytes(('@echo off\r\nsetlocal\r\npushd "%~dp0"\r\n"%~dp0runtime\\python\\python.exe" "%~dp0tools\\'+script+'" '+args+'\r\nset "katakis_result=%ERRORLEVEL%"\r\npause\r\npopd\r\nexit /b %katakis_result%\r\n').encode('ascii'))
    refresh()
    print(json.dumps(dict(staged=str(STAGE),source_files=len(sources),disk_sha256=digest),indent=2))

def refresh():
    for name in ('play_buddy.py','rebuild_buddy.py','verify_bundle.py'):
        copy(ROOT/'handoff/authoring'/name,STAGE/'tools'/name)
    for name in ('run_buddy_tests.py','vice_location.py'):copy(ROOT/'tools'/name,STAGE/'tools'/name)
    helper=ROOT/'handoff/authoring/run_loader_benchmarks.py'
    if helper.is_file():
        copy(helper,STAGE/'tools'/helper.name)
        (STAGE/'RUN_LOADER_BENCHMARKS.cmd').write_bytes(b'@echo off\r\nsetlocal\r\npushd "%~dp0"\r\n"%~dp0runtime\\python\\python.exe" "%~dp0tools\\run_loader_benchmarks.py"\r\nset "katakis_result=%ERRORLEVEL%"\r\npause\r\npopd\r\nexit /b %katakis_result%\r\n')
        for name in ('RUN_LOADER_BENCHMARKS.cmd','LOADER-BENCHMARK-RUNNER-VALIDATION.json'):
            source=ROOT/'handoff/authoring'/name
            if source.is_file():copy(source,STAGE/name if source.suffix=='.cmd' else STAGE/'docs'/name)
    for p in (ROOT/'handoff/authoring').glob('*.md'):copy(p,STAGE/'docs'/p.name)
    for p in (ROOT/'handoff/authoring').glob('*V02*.json'):
        if p.name=='PORTABLE-V02-VALIDATION.json':
            current=json.loads((STAGE/'docs/BUILD-MANIFEST.json').read_text())['disk_sha256']
            if json.loads(p.read_text()).get('disk_sha256')!=current:continue
        copy(p,STAGE/'docs'/p.name)
    for name in ('TEST-CHECKLIST.md','TEST-REPORT-TEMPLATE.md','START-HERE.txt'):
        copy(ROOT/'handoff/authoring'/name,STAGE/name)

def finalize(manifest_only=False):
    refresh();rows=[]
    with zipfile.ZipFile(STAGE/'source/Katakis_Ultimate_v0.2-sources.zip') as z:
        source_names={'source/project/'+n for n in z.namelist()}
    for p in sorted(STAGE.rglob('*')):
        if not p.is_file() or not allowed(p):continue
        name=p.relative_to(STAGE).as_posix()
        if name=='CONTENTS.json' or name.startswith('test-results/'):continue
        if name.startswith('source/project/') and name not in source_names:continue
        assert not name.startswith('runtime/vice/')
        rows.append(dict(path=name,bytes=p.stat().st_size,sha256=sha(p)))
    m=json.loads((STAGE/'docs/BUILD-MANIFEST.json').read_text())
    dump(STAGE/'CONTENTS.json',dict(title='Katakis Ultimate v0.2 Buddy Test Pack',version='0.2',
        disk_sha256=m['disk_sha256'],vice_included=False,external_vice_reference='3.10',
        feature_union_scope='Independently implemented features from bounded 2026-10-26 visible-menu survey',
        fastest_loader_proven=False,benchmark_scope='Native fixtures; see COMPARISON.md',files=rows))
    if manifest_only:
        print(json.dumps(dict(status='manifest ready for portable QA',files=len(rows),disk_sha256=m['disk_sha256']),indent=2));return
    dest=ROOT/'release/Katakis_Ultimate_v0.2_Buddy_Test_Pack.zip'
    archive(dest,[(STAGE/n,'Katakis_Buddy_Test_Pack/'+n) for n in ['CONTENTS.json']+[r['path'] for r in rows]])
    with zipfile.ZipFile(dest) as z:
        assert not any('/runtime/vice/' in n.lower() or not allowed(Path(n)) for n in z.namelist())
        c=json.loads(z.read('Katakis_Buddy_Test_Pack/CONTENTS.json'))
        for r in c['files']:assert hashlib.sha256(z.read('Katakis_Buddy_Test_Pack/'+r['path'])).hexdigest()==r['sha256']
    dest.with_suffix('.zip.sha256').write_text(sha(dest)+'  '+dest.name+'\n')
    dump(OUT/'BUDDY-ZIP-VERIFICATION.json',dict(status='pass',file=dest.name,bytes=dest.stat().st_size,
        sha256=sha(dest),payload_files=len(rows),all_payload_hashes_exact=True,zip_crc_pass=True,vice_included=False))
    print((OUT/'BUDDY-ZIP-VERIFICATION.json').read_text())

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stage',action='store_true');p.add_argument('--finalize',action='store_true');p.add_argument('--manifest-only',action='store_true');a=p.parse_args()
    if a.stage:stage()
    elif a.finalize or a.manifest_only:finalize(a.manifest_only)
    else:p.error('Choose --stage or --finalize')
