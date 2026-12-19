"""Run the production Krill game qualification with private native fixtures.

This orchestrates the existing strict, manifest-bound game harnesses; it neither
builds a game nor patches a disk. Loading, menu/history, score/caller fixtures,
ordinary multiplayer and CPU trainer proofs keep their separate recorded scope.
All native game paths use an installed VICE, never a bundled distribution.
"""
from pathlib import Path
import argparse,concurrent.futures,hashlib,json,subprocess,sys,time
from backend_contract import BackendContract
from qualify_combined_loader import read_disk

ROOT=Path(__file__).resolve().parents[1]
DEFAULT_CART=Path(r'C:\C64\Tools\Action_Replay\Action_Replay_V6.0_6.0_1989_PAL.crt')

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def plan(image,manifest,out,cartridge):
    common=['--image',str(image),'--manifest',str(manifest)]
    rows=[]
    def add(name,script,args,group,report='result.json',mode=None):
        rows.append(dict(name=name,script=script,args=args,group=group,
            folder=str(out/name),report=report,expected_mode=mode))
    for name,flags,mode in (
        ('levels-fast8',[],'fast'),('levels-fast9-passive8',['--device','9','--passive','8'],'fast'),
        ('levels-1571',['--drive-type','1571'],'fast'),('levels-1581',['--drive-type','1581'],'fast'),
        ('levels-kernal8',['--kernal'],'kernal'),('levels-kernal9-passive8',['--kernal','--device','9','--passive','8'],'kernal'),
        ('levels-ntsc8',['--ntsc'],'fast')):
        add(name,'tools/qualify_levels.py',common+['--ending-seconds','1']+flags,'levels','qualification.json',mode)
    for suffix,flags in (('8',[]),('9-passive8',['--device','9','--passive','8']),('ntsc8',['--ntsc'])):
        for scenario,label in (('view-cancel-ending','view-ending'),('kernal-to-auto','mode-history')):
            add('menu-'+label+'-'+suffix,'tools/qualify_menu_features.py',common+['--scenario',scenario]+flags,'menus')
    for suffix,flags in (('8',[]),('9-passive8',['--device','9','--passive','8'])):
        for scenario in ('reset','reset-protected'):
            add('menu-'+scenario+'-'+suffix,'tools/qualify_menu_features.py',common+['--scenario',scenario]+flags,'menus')
    for name,flags,mode in (
        ('save-fast8',[],'fast'),('save-fast9-passive8',['--device','9','--passive','8'],'fast'),
        ('save-kernal9-passive8',['--settings','8','--expect-mode','kernal','--device','9','--passive','8'],'kernal'),
        ('save-ar6-fast8',['--cartridge',str(cartridge)],'fast'),
        ('save-ar6-kernal8',['--cartridge',str(cartridge),'--settings','8','--expect-mode','kernal'],'kernal'),
        ('save-protected8',['--write-protect','--save-error-ui'],'fast')):
        add(name,'tools/qualify_game_devices.py',common+['--save-fixture']+flags,'saves','result.json',mode)
    for mode in ('F3','F5'):
        add('natural-'+mode.lower(),'tools/probe_multiplayer.py',common+['--mode',mode,'--frontend','--timeout','120'],'gameplay','probe.json')
    # probe_game takes its immutable manifest beside the image.
    add('hotkeys','tools/probe_game.py',['--image',str(image),'--settings','13','--hotkeys'],'gameplay','probe.json','fast')
    add('native-satellite-onehit','tools/probe_game.py',['--image',str(image),'--settings','1SB9'],'gameplay','probe.json','fast')
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,required=True);p.add_argument('--manifest',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--groups',nargs='+',choices=['levels','menus','saves','gameplay','cpu','all'],default=['all'])
    p.add_argument('--jobs',type=int,choices=range(1,5),default=3)
    p.add_argument('--cartridge',type=Path,default=DEFAULT_CART)
    p.add_argument('--dry-run',action='store_true')
    a=p.parse_args();image=a.image.resolve();manifest=(a.manifest or image.parent/'manifest-auto.json').resolve();out=a.out.resolve()
    m=json.loads(manifest.read_text());digest=sha(image);assert digest==m['disk_sha256']
    if not a.dry_run:assert m['backend'].get('kind')=='krill','Production matrix requires the Krill backend manifest'
    assert 1<=a.jobs<=4
    assert manifest==image.parent/'manifest-auto.json','Current gameplay probes require the pinned manifest beside the image'
    groups={'levels','menus','saves','gameplay','cpu'} if 'all' in a.groups else set(a.groups)
    rows=[r for r in plan(image,manifest,out,a.cartridge.resolve()) if r['group'] in groups]
    out.mkdir(parents=True,exist_ok=False);(out/'logs').mkdir()
    contract=BackendContract(m)
    report=dict(status='planned' if a.dry_run else 'running',scope=__doc__,image=str(image),
        image_sha256=digest,manifest=str(manifest),manifest_sha256=sha(manifest),groups=sorted(groups),
        jobs=a.jobs,backend_contract=contract.describe(),cases=[],planned_cases=rows,
        physical_sd2iec_tested=False,natural_untrained_all_level_playthrough=False)
    def save():(out/'SUMMARY.json').write_text(json.dumps(report,indent=2)+'\n')
    save()
    if a.dry_run:
        print(json.dumps(dict(status='planned; no emulator run',native_cases=len(rows),groups=sorted(groups),out=str(out)),indent=2));return
    if 'saves' in groups:
        assert a.cartridge.is_file(),'AR6 fixture required for the explicitly requested cartridge gate'
        assert sha(a.cartridge)=='dffd3d3eea4f91e054671953fcc5bbb42cf9480b8b67fbf28221368db33e6618'

    def run(row):
        start=time.monotonic();folder=Path(row['folder'])
        command=[sys.executable,str(ROOT/row['script']),*row['args'],'--folder',str(folder)]
        result=dict(name=row['name'],group=row['group'],status='running',command=command)
        try:
            with (out/'logs'/(row['name']+'.log')).open('wb') as log:
                proc=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=1200)
            result['exit_code']=proc.returncode;assert proc.returncode==0,'Native harness exited with error'
            proof=folder/row['report'];r=json.loads(proof.read_text())
            assert not r.get('error'),r.get('error')
            assert r.get('closure',{}).get('process_closed'),'Owned VICE process not closed'
            assert r.get('input_image_unchanged',r.get('source_image_unchanged',False)),'Input image changed'
            if row['group']=='levels':
                assert r['status']=='pass' and r['all_12_levels_and_ending_loaded_exactly'] and r['ending_visible_text_verified']
                result['runtime_check']=contract.check((folder/'game-entry.bin').read_bytes(),row['expected_mode'],r['device'])
            elif row['group']=='menus':assert r['status']=='pass' and all(r['checks'].values())
            elif row['expected_mode']:
                result['runtime_check']=contract.check((folder/'game-entry.bin').read_bytes(),row['expected_mode'],r['device'])
            result.update(status='pass',evidence=str(proof),proof_sha256=sha(proof),native_status=r['status'])
        except Exception as e:result.update(status='fail',error=repr(e))
        result['host_elapsed_seconds_for_progress_only']=time.monotonic()-start
        return result

    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        jobs={pool.submit(run,row):row for row in rows}
        for future in concurrent.futures.as_completed(jobs):
            result=future.result();report['cases'].append(result);save();print(result['name'],result['status'],flush=True)
    if 'saves' in groups:
        source=next((r for r in report['cases'] if r['name']=='save-ar6-fast8' and r['status']=='pass'),None)
        if source:
            media=out/'save-ar6-fast8/working-copy.d64';expected=out/'actual-ar6-saved-hi.prg'
            expected.write_bytes(read_disk(media.read_bytes())['1F']);assert len(expected.read_bytes())==243
            row=dict(name='save-ar6-cold-reload',group='saves',script='tools/qualify_game_devices.py',
                args=['--image',str(media),'--manifest',str(manifest),'--cartridge',str(a.cartridge.resolve()),
                    '--expected-highscore-file',str(expected)],folder=str(out/'save-ar6-cold-reload'),report='result.json',expected_mode='fast')
            report['cases'].append(run(row));save()
        else:report['cases'].append(dict(name='save-ar6-cold-reload',status='fail',error='Required preceding actual AR6 save failed'))
    if 'cpu' in groups:
        target=out/'compiled-options-proof.json';command=[sys.executable,str(ROOT/'tests/options_v02.py'),'--manifest',str(manifest),'--output',str(target)]
        native=out/'native-satellite-onehit'
        if (native/'probe.json').is_file():command+=['--native-folder',str(native)]
        try:
            with (out/'logs/compiled-options.log').open('wb') as log:
                proc=subprocess.run(command,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=300)
            assert proc.returncode==0;proof=json.loads(target.read_text());assert proof['status']=='pass'
            report['cases'].append(dict(name='compiled-options',group='cpu',status='pass',evidence=str(target),proof_sha256=sha(target),scope='CPU fixture; not gameplay'))
        except Exception as e:report['cases'].append(dict(name='compiled-options',group='cpu',status='fail',error=repr(e)))
    report['source_image_unchanged']=sha(image)==digest
    report['status']='pass' if report['source_image_unchanged'] and all(r['status']=='pass' for r in report['cases']) else 'fail'
    save();print(json.dumps(dict(status=report['status'],cases=len(report['cases']),summary=str(out/'SUMMARY.json')),indent=2))
    if report['status']!='pass':raise SystemExit(1)

if __name__=='__main__':main()
