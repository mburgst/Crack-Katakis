"""Diagnose the native candidate from a captured original-derived entry state."""
from pathlib import Path
import argparse,json
from hidden_vice import HiddenViceBinary

p=argparse.ArgumentParser(description=__doc__);p.add_argument('snapshot',type=Path);p.add_argument('--out',type=Path,required=True)
a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
v=HiddenViceBinary(Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe'),a.out/'vice.log',extra_cli=['-drive8type','1541','-drive8truedrive'])
report=dict(snapshot=str(a.snapshot),events=[])
try:
    v.__enter__();v.restore(a.snapshot)
    for address in (0x6c00,0x6c3e,0x6cb6,0x6cc6,0x6cd1,0x6cfd,0x6d1d):
        v.resume_until(address,20)
        ram=v.memory(0,65535);(a.out/f'pc-{address:04x}.bin').write_bytes(ram)
        v.snapshot(a.out/f'pc-{address:04x}.vsf')
        v.screenshot(a.out/f'pc-{address:04x}.png')
        report['events'].append(dict(pc=f'{address:04x}',registers=v.registers()))
        print(f'{address:04x}',flush=True)
except Exception as error:
    report['error']=repr(error)
    if v.sock:
        report['registers']=v.registers();(a.out/'failure.bin').write_bytes(v.memory(0,65535));v.snapshot(a.out/'failure.vsf')
    raise
finally:
    report['closure']=v.close();(a.out/'trace.json').write_text(json.dumps(report,indent=2)+'\n')
