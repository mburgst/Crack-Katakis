"""Observe a pristine working copy with real drive emulation; capture evidence."""
from pathlib import Path
import argparse, hashlib, json, shutil, struct, time
from hidden_vice import HiddenViceBinary

VICE = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('image',type=Path)
    p.add_argument('--folder',type=Path,required=True)
    p.add_argument('--machine',default='pal',choices=['pal','ntsc'])
    p.add_argument('--samples',type=int,default=6)
    p.add_argument('--interval',type=float,default=5)
    p.add_argument('--key',default='')
    a=p.parse_args(); a.folder.mkdir(parents=True,exist_ok=False)
    original=a.image.resolve(); media=(a.folder/('working-copy'+original.suffix)).resolve()
    shutil.copyfile(original,media)
    report={'image':str(original),'sha256':digest(original),'machine':a.machine,
            'samples':[],'game_memory_writes':False,'game_register_writes':False,
            'scope':'Original boot/input observation; no full gameplay qualification'}
    v=HiddenViceBinary(VICE,a.folder/'vice.log',machine=a.machine,extra_cli=[
        '-drive8type','1541','-drive8truedrive','+autostart-handle-tde',
        '-8',str(media)])
    try:
        with v:
            for name,value in [('TrapDevice8',0),('Drive8TrueEmulation',1),
                               ('AutostartHandleTrueDriveEmulation',0),('Speed',0)]:
                name=name.encode('ascii')
                v.request(0x52,bytes([1,len(name)])+name+b'\4'+struct.pack('<I',value))
            v.autostart(media)
            for i in range(a.samples):
                if i==2 and a.key:
                    v.key_buffer(a.key.encode('ascii'))
                v.request(0xaa); time.sleep(a.interval)
                regs=v.registers(); ram=v.memory(0,65535,'ram')
                (a.folder/f'ram-{i:02}.bin').write_bytes(ram)
                v.screenshot(a.folder/f'screen-{i:02}.png')
                v.snapshot(a.folder/f'state-{i:02}.vsf')
                report['samples'].append({'sample':i,'registers':regs,
                    'ram_sha256':hashlib.sha256(ram).hexdigest()})
                (a.folder/'boot.json').write_text(json.dumps(report,indent=2)+'\n')
                print('sample',i,'PC',hex(regs['PC']),flush=True)
    finally:
        report['closure']=v.close();report['original_unchanged']=digest(original)==report['sha256']
        (a.folder/'boot.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
