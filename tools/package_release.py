"""Package the frozen, independently qualified original-Katakis preview."""
from pathlib import Path
import hashlib,json,shutil,zipfile
from audit_release import audit
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'release'
FROZEN=ROOT/'build/frozen-v02'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads((ROOT/path).read_text())
def archive(path,files):
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for source,name in sorted(files,key=lambda p:p[1]):
            info=zipfile.ZipInfo(name,(2026,10,26,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,Path(source).read_bytes())

def main():
    OUT.mkdir(exist_ok=True)
    image=FROZEN/'katakis-auto.d64';manifest=FROZEN/'manifest-auto.json'
    build=json.loads(manifest.read_text());digest=sha(image)
    audit_result=audit(image,manifest)
    assert (ROOT/'build/clean-game-v02/katakis-auto.d64').read_bytes()==image.read_bytes()
    extraction=read('build/source-rebuild-final/rebuild-proof.json')
    assert extraction['status']=='pass' and all(r['matches'] for r in extraction['resources'])
    paths=[f'tests/levels/final2-{name}-01/qualification.json' for name in
           ('fast8','fast9-passive8','kernal8','kernal9-passive8','1581')]
    levels=[]
    for path in paths:
        r=read(path);assert r['status']=='pass' and r['image_sha256']==digest
        assert r['all_12_levels_and_ending_loaded_exactly'] and len(r['levels'])==12
        assert r['ending_visible_text_verified']
        assert r['input_image_unchanged'] and r['closure']['process_closed']
        levels.append(dict(evidence=path,device=r['device'],drive_type=r['drive_type'],
                           kernal=r['frontend_kernal_selected'],levels=12,ending_exact=True,
                           native_gameplay=True,ending_visible_text=True,input_unchanged=True))
    save_paths=[f'analysis/native/frozen-v02-{name}-01/result.json' for name in
                ('ar6-save','ar6-kernal-save','kernal9-save','save-protected')]
    saves=[]
    for path in save_paths:
        r=read(path);assert r['image_sha256']==digest and r['input_image_unchanged']
        assert r['save_fixture']['result_matches_media'] and r['closure']['process_closed']
        assert all(x['exact'] for x in r['level01_resource_checks'])
        saves.append(dict(evidence=path,device=r['device'],mode=r['expected_mode'],
                          result=r['save_fixture']['save_status_65fc'],
                          exact_media_result=True,natural_title_and_level01_continuation=True,
                          scope='Actual game saver with explicitly declared score/caller fixture'))
    hotkeys=read('analysis/native/hotkeys-final-02/probe.json')
    assert hotkeys['image_sha256']==digest and hotkeys['native_F3']['original_victory_and_next_level']
    assert hotkeys['native_F5']['exact'] and hotkeys['input_image_unchanged']
    multiplayer_paths=[f'analysis/native/frozen-v02-{mode}-natural-01/probe.json' for mode in ('f3','f5')]
    for path in multiplayer_paths:
        r=read(path);assert r['input_sha256']==digest and r['source_image_unchanged']
        assert not r['game_memory_writes'] and not r['game_register_writes']
    options=read('analysis/native/options-level12-final-02/probe.json')
    assert options['image_sha256']==digest and options['first_level']==12
    assert all(x['exact'] for x in options['first_level_resource_comparisons'])
    flags=read('analysis/new-game-flags/proof.json')
    native_flags=read('analysis/new-game-flags/native-v02-01/proof.json')
    assert flags['failures']==0 and flags['repeated_history_cases']==4
    assert flags['fresh_zero_flag_completion_checkpoint_cases']==216
    assert native_flags['all_cases_pass'] and native_flags['frozen_disk_sha256']==digest
    for row in build['resources']:
        if row['role'] in flags['compiled_binding']:
            assert row['patched_prg_sha256']==flags['compiled_binding'][row['role']]['sha256']
    reload_path='analysis/native/frozen-v02-ar6-reload-01/result.json'
    reload_report=read(reload_path)
    assert not reload_report['game_memory_writes'] and not reload_report['game_register_writes']
    assert reload_report['input_image_unchanged'] and reload_report['closure']['process_closed']
    source_receipt=read('original/c64pp-provenance.json')
    source_files=[r for r in source_receipt['files'] if '(!)' in r['path']]
    for row in source_files:
        assert sha(ROOT/'original/c64pp'/Path(row['path']).name)==row['sha256']
    d64=OUT/'Katakis_Ultimate_v0.1-preview.d64';shutil.copyfile(image,d64)
    d81_source=ROOT/'tests/levels/final2-1581-01/working-copy.d81'
    d81=OUT/'Katakis_Ultimate_v0.1-preview.d81';shutil.copyfile(d81_source,d81)
    shutil.copyfile(manifest,OUT/'BUILD-MANIFEST.json')
    (OUT/'DISK-AUDIT.json').write_text(json.dumps(audit_result,indent=2)+'\n')
    qualification=dict(schema_version=1,title='Katakis',edition='Original Rainbow Arts Katakis only',
        status='PAL emulator-qualified preview; physical hardware pending',
        d64=dict(file=d64.name,sha256=digest,bytes=d64.stat().st_size,used_blocks=611,free_blocks=53),
        d81=dict(file=d81.name,sha256=sha(d81),bytes=d81.stat().st_size,
                 provenance='Exact files from the D64; all-file equality and native1581 progression checked'),
        original_source_receipt='original/c64pp-provenance.json',original_sources=source_files,
        original_resource_streams=28,original_payload_bytes=271586,originals_unchanged=True,
        clean_rebuild=dict(source='Fresh preferred NBZ extraction',all28_original_hashes_exact=True,
            output_d64_byte_identical=True,evidence='build/source-rebuild-final/rebuild-proof.json'),
        level_loading=levels,save_fixtures=saves,
        native_hotkeys=dict(F1='All12 original completion transitions in every final loader case',
            F3='Natural first-boss request, original victory and next-level load',
            F5='Actual enemy states exactly match intended explosion changes; other RAM unchanged',
            evidence='analysis/native/hotkeys-final-02/probe.json'),
        natural_multiplayer=multiplayer_paths,
        warm_new_game_fix=dict(cpu_history_cases=4,fresh_checkpoint_cases=216,
            native_original_vs_fixed_history_cases=4,
            evidence='analysis/new-game-flags/native-v02-01/proof.json',
            scope='Declared state/routine fixtures; a stale completion flag bug, distinct from literal fresh-game checkpoint inheritance'),
        options_native='analysis/native/options-level12-final-02/probe.json',
        action_replay_report='research/AR-COMPATIBILITY.md',
        action_replay_cold_saved_reload=reload_path,
        physical_hardware_tested=False,sd2iec_hardware_tested=False,
        limitations=['PAL build; no NTSC conversion certified',
            'All-level transition tests use trainer F1; not a natural untrained full playthrough',
            'Save fixtures deliberately supply a score/caller; naturally earned name entry is not certified',
            'Physical drives, SD2IEC firmware, cartridge freeze/resume and other AR revisions untested',
            '1581 loading tested with exact-file D81; 1581 saving not qualified',
            'Reported walker-bullet and checkpoint-inheritance defects require causal reproduction; no speculative patch'])
    (OUT/'QUALIFICATION.json').write_text(json.dumps(qualification,indent=2)+'\n')
    shutil.copyfile(ROOT/'README.md',OUT/'README.md')
    docs=['research/AR-COMPATIBILITY.md','research/RELEASE-NOTES-AND-TRAINERS.md',
          'analysis/LEVEL4-FIX.md','analysis/LEVEL2-BULLETS.md','analysis/PROTECTION-AUDIT.md',
          'analysis/NATIVE-MULTIPLAYER.md','analysis/REMAINING-BUG-TARGETS.md',
          'analysis/NEW-GAME-FLAGS.md']
    for path in docs:shutil.copyfile(ROOT/path,OUT/Path(path).name)
    for source,name in [('tests/levels/final2-fast8-01/ending-visible.png','original-ending.png'),
                        ('tests/levels/final2-fast8-01/level01-ready.png','original-gameplay.png'),
                        ('analysis/native/frozen-v02-save-protected-01/save-error-message.png','save-error.png')]:
        shutil.copyfile(ROOT/source,OUT/name)
    # Source archive deliberately excludes every external reference crack.
    sources=set()
    for directory in ('src','tools','analysis/resource-extraction','analysis/new-game-flags',
                      'analysis/gameplay-fixes','analysis/trainers','tests/probe-loader/toolchain'):
        sources.update(p for p in (ROOT/directory).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    sources.update(ROOT/p for p in ('README.md','Build.cmd','SOURCE_STATUS.json',
        'original/c64pp-provenance.json','analysis/vice-original-side1/files/01-HI.prg'))
    sources.update(ROOT/'original/c64pp'/Path(r['path']).name for r in source_files)
    sources.update(ROOT/p for p in docs)
    sources.update((ROOT/'tests').glob('*.py'))
    sources.update(p for p in (ROOT/'tests').rglob('*.asm') if '__pycache__' not in p.parts)
    for path in paths+save_paths+multiplayer_paths+[reload_path,'analysis/native/hotkeys-final-02/probe.json',
            'analysis/native/options-level12-final-02/probe.json']:
        sources.add(ROOT/path)
    archive(OUT/'Katakis_Ultimate_v0.1-sources.zip',[(p,str(p.relative_to(ROOT)).replace('\\','/')) for p in sources])
    binaries=[(p,p.name) for p in OUT.iterdir() if p.is_file() and p.suffix!='.zip' and p.name!='SHA256SUMS.txt']
    archive(OUT/'Katakis_Ultimate_v0.1-preview.zip',binaries)
    sums=''.join(sha(p)+'  '+p.name+'\n' for p in sorted(OUT.iterdir()) if p.is_file() and p.name!='SHA256SUMS.txt')
    (OUT/'SHA256SUMS.txt').write_text(sums)
    print(json.dumps(dict(status='packaged',disk_sha256=digest,source_files=len(sources),
                         release_files=[p.name for p in OUT.iterdir() if p.is_file()]),indent=2))

if __name__=='__main__':main()
