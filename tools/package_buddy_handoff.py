"""Prepare the portable reviewer/tester handoff; game bytes are never changed."""
from pathlib import Path
import argparse,hashlib,json,shutil,zipfile,time
ROOT=Path(__file__).resolve().parents[1]
STAGE=ROOT/'handoff/staging/Katakis_Buddy_Test_Pack'
DEPS=ROOT/'handoff/authoring/dependencies'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def copy(source,target):
    source=Path(source);target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source,target)
def tree(source,target):
    shutil.copytree(source,target,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
def extract(archive,target,prefix=''):
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for name in z.namelist():
            if name.endswith('/') or not name.startswith(prefix):continue
            relative=Path(name[len(prefix):]);assert not relative.is_absolute() and '..' not in relative.parts
            p=target/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(name))

def stage():
    STAGE.mkdir(parents=True,exist_ok=False)
    for p in (ROOT/'release').iterdir():
        if p.suffix in ('.d64','.d81'):copy(p,STAGE/'media'/p.name)
        elif p.suffix!='.zip':copy(p,STAGE/'docs'/p.name)
    source=ROOT/'release/Katakis_Ultimate_v0.1-sources.zip'
    copy(source,STAGE/'source'/source.name);extract(source,STAGE/'source/project')
    for p in (ROOT/'handoff/authoring').glob('*.md'):copy(p,STAGE/'docs'/p.name)
    for p in (ROOT/'handoff/authoring').glob('*.json'):copy(p,STAGE/'docs'/p.name)
    copy(ROOT/'handoff/authoring/TEST-CHECKLIST.md',STAGE/'TEST-CHECKLIST.md')
    copy(ROOT/'handoff/authoring/TEST-REPORT-TEMPLATE.md',STAGE/'TEST-REPORT-TEMPLATE.md')
    for name in ('play_buddy.py','rebuild_buddy.py','verify_bundle.py'):
        copy(ROOT/'handoff/authoring'/name,STAGE/'tools'/name)
    copy(ROOT/'tools/run_buddy_tests.py',STAGE/'tools/run_buddy_tests.py')
    symbol_files={'boot-code.sym':'build/game-v02/boot-code.sym','save-error.sym':'build/game-v02/save-error.sym',
        'frontend.sym':'build/frontend/frontend.sym','backend.sym':'build/game-backend/backend.sym',
        'runtime.sym':'build/trainers/runtime.sym'}
    for name,path in symbol_files.items():copy(ROOT/path,STAGE/'test-support'/name)
    extract(DEPS/'GTK3VICE-3.10-win64.zip',STAGE/'runtime/vice','GTK3VICE-3.10-win64/')
    tree(ROOT/'handoff/dependencies/python',STAGE/'runtime/python')
    copy(Path(r'C:\C64\Tools\dali035-win_x64\dali035.exe'),STAGE/'runtime/dali/dali035.exe')
    copy(Path(r'C:\C64\Tools\acme\acme.exe'),STAGE/'runtime/acme/acme.exe')
    extract(DEPS/'acme0.94.4win.zip',STAGE/'runtime/acme','acme0.94.4win/acme/')
    # The exact qualified local ACME executable wins over archive differences.
    copy(Path(r'C:\C64\Tools\acme\acme.exe'),STAGE/'runtime/acme/acme.exe')
    crt=Path(r'C:\C64\Tools\Action_Replay\Action_Replay_V6.0_6.0_1989_PAL.crt')
    assert sha(crt)=='dffd3d3eea4f91e054671953fcc5bbb42cf9480b8b67fbf28221368db33e6618'
    copy(crt,STAGE/'runtime/cartridges'/crt.name)
    for p in DEPS.iterdir():
        if p.is_file() and p.name not in ('GTK3VICE-3.10-win64.zip','bitfire-tree.json','vice-local-file-hashes.json'):
            copy(p,STAGE/'toolchain-sources-and-licenses'/p.name)
    for p in (ROOT/'handoff/dependencies').glob('*provenance.json'):
        copy(p,STAGE/'toolchain-sources-and-licenses'/p.name)
    copy(ROOT/'handoff/dependencies/python/LICENSE.txt',STAGE/'toolchain-sources-and-licenses/Python-LICENSE.txt')
    copy(ROOT/'handoff/dependencies/python/Lib/site-packages/py65-1.2.0.dist-info/LICENSE.txt',STAGE/'toolchain-sources-and-licenses/py65-LICENSE.txt')
    tree(ROOT/'original',STAGE/'original-captures')
    # Retain final native screenshots, RAM, logs, snapshots and private media.
    final_dirs=[f'tests/levels/final2-{n}-01' for n in ('fast8','fast9-passive8','kernal8','kernal9-passive8','1581')]
    final_dirs += [f'analysis/native/frozen-v02-{n}-01' for n in
        ('ar6-save','ar6-kernal-save','kernal9-save','save-protected','ar6-reload','f3-natural','f5-natural')]
    final_dirs += ['analysis/native/hotkeys-final-02','analysis/native/options-level12-final-02',
                   'analysis/new-game-flags','analysis/protection','analysis/raw-captures']
    for relative in final_dirs:
        if (ROOT/relative).is_dir():tree(ROOT/relative,STAGE/'evidence/project'/relative)
    for relative in ('tests/levels/final2-matrix-summary.json','analysis/native/frozen-v02-save-matrix.json',
                     'build/source-rebuild-final/rebuild-proof.json','build/source-rebuild-final/catalog.json',
                     'analysis/release-audit.json'):
        if (ROOT/relative).is_file():copy(ROOT/relative,STAGE/'evidence/project'/relative)
    for base in ('analysis','research'):
        for p in (ROOT/base).glob('*.md'):copy(p,STAGE/'docs/research'/p.name)
    # Launchers use only paths relative to the extracted pack.
    commands={'VERIFY.cmd':'tools\\verify_bundle.py',
        'PLAY_D64.cmd':'tools\\play_buddy.py','PLAY_D81.cmd':'tools\\play_buddy.py --d81',
        'PLAY_DRIVE9.cmd':'tools\\play_buddy.py --device 9','PLAY_AR6.cmd':'tools\\play_buddy.py --ar6',
        'RUN_QUICK_TEST.cmd':'tools\\run_buddy_tests.py --case quick',
        'RUN_FULL_MATRIX.cmd':'tools\\run_buddy_tests.py --case matrix',
        'RUN_HOTKEY_TEST.cmd':'tools\\run_buddy_tests.py --case hotkeys',
        'RUN_PROTECTED_SAVE_TEST.cmd':'tools\\run_buddy_tests.py --case protected-save',
        'RUN_AR6_SAVE_RELOAD.cmd':'tools\\run_buddy_tests.py --case ar6-reload',
        'REBUILD_FROM_ORIGINALS.cmd':'tools\\rebuild_buddy.py'}
    for name,command in commands.items():
        script,args=(command.split(' ',1)+[''])[:2] if ' ' in command else (command,'')
        text='@echo off\r\nsetlocal\r\npushd "%~dp0"\r\n"%~dp0runtime\\python\\python.exe" "%~dp0'+script+'" '+args+'\r\nset "katakis_result=%ERRORLEVEL%"\r\necho.\r\nif not "%katakis_result%"=="0" echo FAILED - see console and test-results.\r\npause\r\npopd\r\nexit /b %katakis_result%\r\n'
        (STAGE/name).write_bytes(text.encode('ascii'))
    copy(ROOT/'handoff/authoring/START-HERE.txt',STAGE/'START-HERE.txt')
    print(STAGE)

def finalize():
    # Refresh handoff-only scripts/docs after their portable validation.
    for name in ('play_buddy.py','rebuild_buddy.py','verify_bundle.py'):
        copy(ROOT/'handoff/authoring'/name,STAGE/'tools'/name)
    for name in ('run_buddy_tests.py','vice_location.py'):
        copy(ROOT/'tools'/name,STAGE/'tools'/name)
    for p in (ROOT/'handoff/authoring').glob('*.md'):copy(p,STAGE/'docs'/p.name)
    for p in (ROOT/'handoff/authoring').glob('*.json'):copy(p,STAGE/'docs'/p.name)
    copy(ROOT/'handoff/authoring/START-HERE.txt',STAGE/'START-HERE.txt')
    for p in (ROOT/'research').glob('*.md'):copy(p,STAGE/'docs/research'/p.name)
    for p in DEPS.iterdir():
        if p.is_file() and p.name not in ('GTK3VICE-3.10-win64.zip','vice-3.10.tar.gz','bitfire-tree.json','vice-local-file-hashes.json'):
            copy(p,STAGE/'toolchain-sources-and-licenses'/p.name)
    # Reference screenshots demonstrate menu labels, never executable inputs.
    for relative in ('research/references/new-survey/hf2024-menu/trainer-stable.png',
                     'research/references/new-survey/excess2020-trainers/trainers-visible.png'):
        p=ROOT/relative
        if p.is_file():copy(p,STAGE/'docs/reference-menu-evidence'/p.parent.name/p.name)
    # Generated working copies/rebuild output are never shipped as clean input.
    rows=[]
    for p in sorted(STAGE.rglob('*')):
        if not p.is_file():continue
        rel=p.relative_to(STAGE);name=rel.as_posix()
        if rel.parts[0]=='test-results' or name.startswith('source/project/build/') or '__pycache__' in rel.parts or p.suffix=='.pyc' or name=='CONTENTS.json':continue
        if name.startswith('runtime/vice/') or p.name in ('vice-3.10.tar.gz','GTK3VICE-3.10-win64.zip'):continue
        rows.append(dict(path=name,bytes=p.stat().st_size,sha256=sha(p)))
    contents=dict(title='Katakis Ultimate v0.1 Buddy Test Pack',disk_sha256=sha(STAGE/'media/Katakis_Ultimate_v0.1-preview.d64'),
        platform='Portable Windows x64 runtime; images/source/reports usable separately',
        vice_included=False,external_vice_reference='3.10',
        feature_union_complete=False,fastest_loader_proven=False,
        game_bytes_changed=False,files=rows)
    (STAGE/'CONTENTS.json').write_text(json.dumps(contents,indent=2)+'\n')
    dest=ROOT/'release/Katakis_Ultimate_v0.1_Buddy_Test_Pack.zip'
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in ['CONTENTS.json']+[r['path'] for r in rows]:
            info=zipfile.ZipInfo('Katakis_Buddy_Test_Pack/'+name,(2026,10,26,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,(STAGE/name).read_bytes())
    with zipfile.ZipFile(dest) as z:assert z.testzip() is None
    (dest.with_suffix('.zip.sha256')).write_text(sha(dest)+'  '+dest.name+'\n')
    print(json.dumps(dict(file=str(dest),bytes=dest.stat().st_size,sha256=sha(dest),files=len(rows)+1),indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--finalize',action='store_true');a=p.parse_args()
    finalize() if a.finalize else stage()
