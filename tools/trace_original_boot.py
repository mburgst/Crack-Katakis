"""Checkpoint original bootstrap on a disposable image, without game patches."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
from hidden_vice import HiddenViceBinary

VICE = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--addresses', nargs='+', type=lambda s: int(s,16),
                        default=[0x0334,0x0361,0x0380,0x038d,0x039a,0xa28c])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    media = (args.out/'working-copy.g64').resolve()
    shutil.copyfile(args.image, media)
    report = dict(source=str(args.image.resolve()), source_sha256=digest(args.image),
                  scope='Original bootstrap read-only execution observation; disposable writable image',
                  game_patches=False, events=[])
    vice = HiddenViceBinary(VICE, args.out/'vice.log', extra_cli=[
        '-drive8type','1541','-drive8truedrive','+autostart-handle-tde','-8',str(media)])
    try:
        with vice:
            for name, value in [('TrapDevice8',0),('Drive8TrueEmulation',1),
                                ('AutostartHandleTrueDriveEmulation',0),('Speed',0)]:
                key = name.encode('ascii')
                vice.request(0x52,bytes([1,len(key)])+key+b'\4'+struct.pack('<I',value))
            vice.autostart(media)
            for address in args.addresses:
                vice.resume_until(address,timeout=40)
                stem = f'pc-{address:04x}'
                ram = vice.memory(0,65535,'ram')
                (args.out/(stem+'-ram.bin')).write_bytes(ram)
                drive = vice.request(0x01,struct.pack('<BHHBH',0,0,0x7ff,1,0))[2:]
                (args.out/(stem+'-drive8.bin')).write_bytes(drive)
                vice.snapshot(args.out/(stem+'.vsf'))
                vice.screenshot(args.out/(stem+'.png'))
                report['events'].append(dict(pc=f'{address:04x}', registers=vice.registers(),
                    ram_sha256=hashlib.sha256(ram).hexdigest(),drive_ram_sha256=hashlib.sha256(drive).hexdigest()))
                print(stem,flush=True)
                (args.out/'trace.json').write_text(json.dumps(report,indent=2)+'\n')
    except Exception as error:
        report['error']=repr(error)
        raise
    finally:
        report['closure']=vice.close()
        report['original_unchanged']=digest(args.image)==report['source_sha256']
        report['working_copy_sha256_after']=digest(media)
        (args.out/'trace.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__ == '__main__':
    main()
