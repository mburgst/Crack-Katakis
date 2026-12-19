"""Declared snapshot replay of the actual game SAVE caller for fault isolation."""
from pathlib import Path
import argparse,json,sys,shutil,struct
from hidden_vice import HiddenViceBinary
from qualify_combined_loader import read_disk

ROOT=Path(__file__).resolve().parents[1]
VICE=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fixture',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--mask-cia2',action='store_true')
    p.add_argument('--correct-stop',action='store_true')
    a=p.parse_args();source=a.fixture.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    report=dict(scope=__doc__,mask_cia2=a.mask_cia2,correct_stop=a.correct_stop,stops=[])
    media=out/'working-copy.d64';shutil.copy2(source/'working-copy.d64',media)
    v=HiddenViceBinary(VICE,out/'vice.log',extra_cli=['-drive8type','1541','-drive9type','1541','-drive9truedrive','-9',str(media)])
    def snap(name):
        ram=v.memory(0,65535,'ram');(out/(name+'.bin')).write_bytes(ram)
        report['stops'].append(dict(name=name,registers=v.registers(),zp=ram[:256].hex(),
            vectors=ram[0x314:0x334].hex(),cia2=v.memory(0xdd00,0xdd0f,'io').hex()))
        (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    try:
        v.__enter__();v.restore(source/'original-highscore-panel.vsf');snap('restored')
        ram=(source/'game-entry.bin').read_bytes();payload=bytearray(ram[0x670f:0x6800])
        payload[4:14]=bytes([3,15,4,5,24,32,19,1,22,5]);v.write(0x670f,payload)
        sp=v.registers()['SP'];v.write(0x100+sp-1,b'\x3b\x6f');v.set_registers(SP=sp-2,PC=0x7271)
        v.resume_until(0x8043,45);snap('kernal-save-entry')
        if a.mask_cia2:
            v.request(0x02,struct.pack('<BHHBH',1,0xdd0d,0xdd0d,0,v.banks['io'])+b'\x7f')
            v.request(0x01,struct.pack('<BHHBH',1,0xdd0d,0xdd0d,0,v.banks['io']))
        if a.correct_stop:v.write(0x328,b'\xed\xf6')
        v.resume_until(0xffd8,30);snap('ffd8-entry')
        v.resume_until(0x8070,60);snap('save-return')
        v.resume_until(0x729c,60);snap('verified-return')
        report['status']='complete'
    finally:
        report['closure']=v.close();(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],out=str(out))))

if __name__=='__main__':main()
