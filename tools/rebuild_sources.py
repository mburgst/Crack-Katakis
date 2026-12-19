"""Recreate all extracted inputs from the acquired original NBZ pair."""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import unpack_nbz
from extract_resources import sector

ROOT=Path(__file__).resolve().parents[1]


def sha(data):return hashlib.sha256(data).hexdigest()


def catalog(source_root,output):
    lookup={};manifests=[]
    for side in (1,2):
        manifest=json.loads((source_root/f'side{side}-all/manifest.json').read_text())
        discovery=manifest['discovery']
        assert discovery['chains_are_disjoint'] and not discovery['uncovered_custom_blocks']
        for row in manifest['resources']:lookup[side,tuple(row['start'])]=row
        manifests.append(manifest)
    selected=[]
    def add(role,side,start):
        row=dict(lookup.pop((side,tuple(start))));row.update(role=role,side=side)
        selected.append(row)
        return row
    add('intro',1,(4,2));add('game-core-high',1,(9,17))
    low=add('game-core-low',1,(28,6))
    prg=Path(low['output']).read_bytes();assert prg[:2]==b'\x99\x08'
    # This audited edition's tables are read from the original core, not a crack.
    assert prg[2+0xa95-0x899:2+0xa99-0x899]==bytes.fromhex('e005f023')
    def byte(address,index):return prg[2+address-0x899+index]
    for index in range(12):
        side=1 if index<5 else 2
        main=add(f'level{index+1:02d}-main',side,(byte(0xbc0,index),byte(0xbcc,index)))
        companion=add(f'level{index+1:02d}-companion',side,(byte(0xbd8,index),byte(0xbe4,index)))
        assert main['load_address']=='$6800'
        assert companion['load_address'] in ('$e8c0','$e500')
    add('ending',2,(17,12))
    assert not lookup and len(selected)==28
    report=dict(schema_version=1,mapping_evidence=dict(core=low['output'],core_sha256=low['prg_sha256'],
        level_track_table='$0bc0',level_sector_table='$0bcc',companion_track_table='$0bd8',
        companion_sector_table='$0be4',level_side_boundary='Original CPX #5 / BEQ at $0a95'),
        resources=selected,all_custom_chains_named=True,
        custom_blocks=sum(m['discovery']['covered_custom_blocks'] for m in manifests),
        total_payload_bytes=sum(r['payload_bytes'] for r in selected))
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(report,indent=2)+'\n')
    return report


def rebuild(output):
    output=output.resolve();output.mkdir(parents=True,exist_ok=True)
    receipt=json.loads((ROOT/'original/c64pp-provenance.json').read_text())
    originals=[]
    for side in (1,2):
        name=f'katakis_s{side}[rainbow_arts_1988](r1)(!).nbz'
        source=ROOT/'original/c64pp'/name
        expected=next(r for r in receipt['files'] if Path(r['path']).name==name)
        assert sha(source.read_bytes())==expected['sha256']
        originals.append(source)
    unpack_nbz.OUT=output/'raw-captures'
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        captures=list(pool.map(unpack_nbz.audit_nbz,originals))
    for name,side,logical,report in captures:
        assert report['standard_35_track_valid_sectors']==683 and report['source_unchanged']
        raw=Path(report['expanded_nib']).read_bytes()
        track_dir=output/'raw-tracks'/f'side{side}';track_dir.mkdir(parents=True,exist_ok=True)
        for track,(flags,data) in unpack_nbz.nib_tracks(raw).items():
            (track_dir/f'track-{track:04.1f}.gcr-sample.bin').write_bytes(data)
        drive_dir=output/'drive-loader'/f'side{side}';drive_dir.mkdir(parents=True,exist_ok=True)
        for number,address in ((17,0x300),(2,0x400),(8,0x500),(14,0x600),(20,0x700)):
            (drive_dir/f't17-s{number:02d}-addr-{address:04x}.bin').write_bytes(logical[17,number])
    images=[output/f'raw-captures/side{s}-verified/logical-diagnostic-with-errors.d64' for s in (1,2)]
    def extract(side):
        destination=output/f'side{side}-all'
        command=[sys.executable,str(ROOT/'tools/extract_resources.py'),str(images[side-1]),
                 '--loader-image',str(images[0]),'--discover','--out',str(destination)]
        result=subprocess.run(command,capture_output=True,text=True,timeout=300)
        (output/f'extract-side{side}.log').write_text(result.stdout+result.stderr)
        if result.returncode:raise RuntimeError(result.stdout+result.stderr)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(extract,(1,2)))
    result=catalog(output,output/'catalog.json')
    accepted=json.loads((ROOT/'analysis/resource-extraction/catalog.json').read_text())
    expected={r['role']:r['prg_sha256'] for r in accepted['resources']}
    comparisons=[dict(role=r['role'],sha256=r['prg_sha256'],matches=r['prg_sha256']==expected[r['role']])
                 for r in result['resources']]
    assert all(r['matches'] for r in comparisons)
    proof=dict(status='pass',originals_unchanged=True,resources=comparisons,
               total_payload_bytes=result['total_payload_bytes'],custom_blocks=result['custom_blocks'],
               script_sha256=sha(Path(__file__).read_bytes()))
    (output/'rebuild-proof.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps({k:v for k,v in proof.items() if k!='resources'},indent=2))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT/'build/source-rebuild')
    args=parser.parse_args();rebuild(args.out)
