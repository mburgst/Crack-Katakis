"""Read original drive state at its first custom transfer, without patches."""
from pathlib import Path
import hashlib,json,shutil,struct,time
from hidden_vice import HiddenViceBinary
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'analysis/native/first-drive-transfer-01'
folder.mkdir(parents=True,exist_ok=False)
source=ROOT/'analysis/native-conversion/katakis-side1-no-sync-reduction.g64'
media=folder/'working-copy.g64';shutil.copyfile(source,media)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
report=dict(original_hash=sha(source),game_patches=False)
vice=HiddenViceBinary(Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe'),folder/'vice.log',extra_cli=['-drive8type','1541','-drive8truedrive','+autostart-handle-tde','-8',str(media)])
try:
    with vice:
        for name,value in [('TrapDevice8',0),('Drive8TrueEmulation',1),('AutostartHandleTrueDriveEmulation',0),('Speed',0)]:
            key=name.encode();vice.request(0x52,bytes([1,len(key)])+key+b'\4'+struct.pack('<I',value))
        vice.autostart(media);vice.resume_until(0x0334,40);vice.resume_until(0x0380,40)
        body=vice.request(0x12,struct.pack('<HHBBBBB',0x053d,0x053d,1,1,4,0,1))
        report['checkpoint_id']=struct.unpack_from('<I',body)[0]
        vice.events.clear();vice.request(0xaa)
        deadline=time.monotonic()+40;hit=False
        while True:
            if vice.events:response,body=vice.events.pop(0)
            else:response,error,request_id,body=vice.receive(deadline)
            if response==0x11 and body[4]:hit=True
            if response==0x62 and hit:break
        report['main_registers']=vice.registers()
        report['drive_registers_hex']=vice.request(0x31,b'\1').hex()
        report['drive_register_names_hex']=vice.request(0x83,b'\1').hex()
        for bank in (0,1):
            data=vice.request(0x01,struct.pack('<BHHBH',0,0,0x7ff,1,bank))[2:]
            (folder/f'drive8-bank{bank}.bin').write_bytes(data)
        (folder/'main-ram.bin').write_bytes(vice.memory(0,65535))
        vice.snapshot(folder/'transfer.vsf')
except Exception as error:
    report['error']=repr(error)
    raise
finally:
    report['closure']=vice.close();report['original_unchanged']=sha(source)==report['original_hash']
    (folder/'capture.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
