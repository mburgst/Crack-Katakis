"""Measure all original hidden streams using installed Dali; no fit promise."""
import concurrent.futures
import hashlib
import json
import math
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
DALI=Path(r'C:\C64\Tools\dali035-win_x64\dali035.exe')


def pack(source):
    side=source.parent.name
    output=ROOT/'build'/'packing-study'/side/source.name
    output.parent.mkdir(parents=True,exist_ok=True)
    command=[str(DALI),'--no-inplace','-o',str(output),str(source)]
    result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300)
    output.with_suffix('.log').write_bytes(result.stdout)
    if result.returncode:
        raise RuntimeError(str(source)+'\n'+result.stdout.decode(errors='replace'))
    original=source.read_bytes();packed=output.read_bytes()
    return dict(source=str(source.relative_to(ROOT)),source_sha256=hashlib.sha256(original).hexdigest(),
                destination=f'${int.from_bytes(original[:2],"little"):04x}',
                payload_bytes=len(original)-2,prg_bytes=len(original),
                packed_path=str(output.relative_to(ROOT)),packed_bytes=len(packed),
                packed_sha256=hashlib.sha256(packed).hexdigest(),
                dos_blocks=math.ceil(len(packed)/254),command=command)


if __name__=='__main__':
    sources=sorted((ROOT/'analysis'/'resource-extraction'/'side1-all').glob('*.prg'))
    sources+=sorted((ROOT/'analysis'/'resource-extraction'/'side2-all').glob('*.prg'))
    assert len(sources)==28, f'Expected complete 28-stream extraction, found {len(sources)}'
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        records=list(pool.map(pack,sources))
    blocks=sum(x['dos_blocks'] for x in records)
    report=dict(codec='Dali v0.3.5 --no-inplace, PRG inputs',
                dali_sha256=hashlib.sha256(DALI.read_bytes()).hexdigest(),
                scope='Packing measurement only; depacker roundtrip and release layout not yet qualified',
                resources=records,total_original_payload_bytes=sum(x['payload_bytes'] for x in records),
                total_packed_bytes=sum(x['packed_bytes'] for x in records),
                packed_resource_dos_blocks=blocks,normal_35_track_file_budget=664,
                blocks_left_before_boot_loader_menu_save=664-blocks,
                executable_release=False,depacker_roundtrip_verified=False)
    output=ROOT/'analysis'/'packing-study.json'
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='resources'},indent=2))
