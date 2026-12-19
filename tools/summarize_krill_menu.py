"""Aggregate the ten hash-pinned native menu cases for one Katakis candidate."""
from pathlib import Path
import argparse,hashlib,json

ROOT=Path(__file__).resolve().parents[1]
def sha(data):return hashlib.sha256(data).hexdigest()
def relative(path):
    path=path.resolve()
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,required=True)
    p.add_argument('--prefix',required=True)
    p.add_argument('--image',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    image_sha=sha(a.image.read_bytes());manifest_sha=sha(a.manifest.read_bytes())
    manifest=json.loads(a.manifest.read_text());assert image_sha==manifest['disk_sha256']
    rows=[];identities=set()
    for path in sorted(a.folder.glob(a.prefix+'*/result.json')):
        raw=path.read_bytes();r=json.loads(raw)
        assert r['status']=='pass',(path,r.get('error'))
        assert r['source_sha256']==image_sha and r['manifest_sha256']==manifest_sha,path
        assert r['source_image_unchanged'] and r['closure']['process_closed'],path
        assert not r['game_memory_writes'] and not r['game_register_writes'],path
        assert all(r['checks'].values()),path
        identity=(r['scenario'],r['machine'],r['device'],r['passive_device'])
        assert identity not in identities,identity
        identities.add(identity)
        suffix='ntsc8' if r['machine']=='ntsc' else '9-passive8' if r['device']==9 else '8'
        label={'view-cancel-ending':'view-ending','kernal-to-auto':'mode-history'}.get(r['scenario'],r['scenario'])
        rows.append(dict(name='menu-'+label+'-'+suffix,group='menus',evidence=str(path.resolve()),proof_sha256=sha(raw),
            native_status=r['status'],path=relative(path),sha256=sha(raw),scenario=r['scenario'],machine=r['machine'],
            device=r['device'],passive_device=r['passive_device'],status=r['status'],
            checks=r['checks'],events=len(r['events']),inputs=len(r['inputs']),
            real_backend_runtime_checks=r['backend_runtime_checks'],
            private_disk_initial_sha256=r['private_disk_initial_sha256'],
            private_disk_final_sha256=r['private_disk_final_sha256']))
    expected={(scenario,machine,device,passive)
        for scenario in ('view-cancel-ending','kernal-to-auto')
        for machine,device,passive in [('pal',8,None),('pal',9,8),('ntsc',8,None)]}
    expected|={(scenario,'pal',device,passive) for scenario in ('reset','reset-protected')
        for device,passive in [(8,None),(9,8)]}
    assert identities==expected,dict(missing=sorted(expected-identities),unexpected=sorted(identities-expected))
    report=dict(status='pass',scope='Native keyboard/joystick menu, score, ending and restart qualification on private hash-pinned media; no game RAM/register writes. Reset cases seed only a valid score file before boot. Emulator evidence, not physical SD2IEC certification.',
        image=relative(a.image),image_sha256=image_sha,manifest=relative(a.manifest),manifest_sha256=manifest_sha,
        groups=['menus'],source_image_unchanged=True,physical_sd2iec_tested=False,natural_untrained_all_level_playthrough=False,
        cases=rows,case_count=len(rows),all_sources_unchanged=True,all_owned_processes_closed=True,
        total_checks=sum(len(r['checks']) for r in rows),total_events=sum(r['events'] for r in rows))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(report,indent=2)+'\n')
    print('PASS',len(rows),'native cases;',report['total_checks'],'checks;',image_sha)

if __name__=='__main__':main()
