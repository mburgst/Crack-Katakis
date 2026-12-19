"""Declared standalone native fixture for the production Krill/Dali backend.

The fixture uses actual BASIC disk boot, then explicitly injects the candidate
backend and calls its API with register/return-stack fixtures. It verifies all
decoded bytes; this is not a natural Katakis gameplay or cartridge test.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,struct,subprocess
from hidden_vice import HiddenViceBinary
from vice_location import locate_vice

ROOT=Path(__file__).resolve().parents[1]
DALI=ROOT/'build/krill-dali-tool/dali-krill-r194.exe'

def sha(data):return hashlib.sha256(data).hexdigest()
def run(args,cwd):
    p=subprocess.run(list(map(str,args)),cwd=cwd,capture_output=True,text=True,timeout=120)
    if p.returncode:raise RuntimeError(p.stdout+p.stderr)
    return p.stdout+p.stderr

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--backend',type=Path,default=ROOT/'build/krill-game-backend')
    p.add_argument('--vice',type=Path,help='User-installed x64sc; otherwise VICE_HOME or PATH. VICE is not redistributed.')
    p.add_argument('--kernal',action='store_true');p.add_argument('--ntsc',action='store_true')
    p.add_argument('--virtual',action='store_true');p.add_argument('--device',type=int,default=8)
    p.add_argument('--passive',type=int);p.add_argument('--limit',type=int);p.add_argument('--repeat-install',action='store_true')
    p.add_argument('--init-history',help='Comma-separated fresh initializer selections, each followed by an exact intro load: auto,kernal,auto')
    a=p.parse_args()
    vice=locate_vice(a.vice)
    history=a.init_history.split(',') if a.init_history else []
    assert all(x in ('auto','kernal') for x in history),history
    folder=a.out.resolve();folder.mkdir(parents=True,exist_ok=False);build=folder/'build';build.mkdir()
    backend=json.loads((a.backend/'backend.json').read_text());segments=[]
    for row in backend['segments']:
        data=(ROOT/row['path']).read_bytes();assert sha(data)==row['prg_sha256']
        target=build/Path(row['path']).name;target.write_bytes(data);segments.append((row,data))
    init=(a.backend/'init.bin').read_bytes();(build/'init.bin').write_bytes(init)
    (build/'backend.json').write_text(json.dumps(backend,indent=2)+'\n')
    boot=bytearray(0x903-0x801);boot[:12]=bytes.fromhex('0b080a009e32333034000000');boot[0x900-0x801:]=bytes.fromhex('4c0009')
    (build/'boot.prg').write_bytes(b'\x01\x08'+boot)
    source_manifest=json.loads((ROOT/'build/frozen-v05/manifest-auto.json').read_text())
    resources=[];lo=bytearray(33);hi=bytearray(33)
    for row in source_manifest['resources']:
        if row['id']==2:continue
        source=ROOT/row['source'];expected=source.read_bytes();packed=build/(f"{row['id']:02X}.prg")
        cached=ROOT/'tests/krill-backend/native8-01/build'/packed.name
        if cached.is_file():packed.write_bytes(cached.read_bytes())
        else:
            log=run([DALI,'-o',packed,source],build);packed.with_suffix('.log').write_text(log)
        data=packed.read_bytes();start=int.from_bytes(data[:2],'little');lo[row['id']]=start&255;hi[row['id']]=start>>8
        resources.append(dict(id=row['id'],role=row['role'],packed=data,expected=expected,file=packed,raw=False))
    low=next(r for r in source_manifest['resources'] if r['id']==2)
    lowfile=build/'02.prg';cached=ROOT/'tests/krill-backend/native8-01/build/02.prg'
    if cached.is_file():lowfile.write_bytes(cached.read_bytes())
    else:run([DALI,'--no-inplace','--relocate-packed','26624','-o',lowfile,ROOT/low['source']],build)
    lowbytes=lowfile.read_bytes();assert lowbytes[:2]==b'\0\x68'
    resources.append(dict(id=2,role='buffered-low-raw',packed=lowbytes,expected=lowbytes,file=lowfile,raw=True))
    hifile=build/'1F.prg';hifile.write_bytes((ROOT/'analysis/vice-original-side1/files/01-HI.prg').read_bytes())
    resources.append(dict(id=31,role='original-highscore-raw',packed=hifile.read_bytes(),expected=hifile.read_bytes(),file=hifile,raw=True))
    disk=folder/'working-copy.d64'
    args=[vice.with_name('c1541.exe'),'-format','krill,k3','d64',disk,'-write',build/'boot.prg','boot']
    for row in resources:args+=['-write',row['file'],f"{row['id']:02x}"]
    (build/'disk.log').write_text(run(args,build));initial=sha(disk.read_bytes())
    cli=['-drive8type','0','-drive9type','0',f'-drive{a.device}type','1541',f'-drive{a.device}truedrive',f'-{a.device}',str(disk),'+autostart-handle-tde']
    if a.passive:cli += [f'-drive{a.passive}type','1541',f'-drive{a.passive}truedrive']
    if a.ntsc:cli += ['-ntsc']
    if a.virtual:cli += [f'+drive{a.device}truedrive',f'-trapdevice{a.device}']
    report=dict(scope=__doc__,status='running',device=a.device,passive=a.passive,kernal=a.kernal,ntsc=a.ntsc,
                virtual=a.virtual,backend=backend,source_image_sha256=source_manifest['disk_sha256'],rows=[])
    v=HiddenViceBinary(vice,folder/'vice.log',extra_cli=cli)
    def save():(folder/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    try:
        v.__enter__();v.resume_until(0xa474,30);v.key_buffer(f'LOAD"BOOT",{a.device},1\rRUN\r'.encode());v.resume_until(0x900,60)
        for row,data in segments:v.write(row['start'],data[2:],'ram')
        v.write(0x9000,init,'ram');v.write(0xabc,lo+hi,'ram')
        v.write(0x830,bytes.fromhex('4c3008'),'ram');v.write(0x65eb,bytes([a.device]),'ram')
        for address,data in [(0xdc0d,b'\x7f'),(0xdd0d,b'\x7f'),(0xd015,b'\0'),(0xd01a,b'\0'),(0xd011,b'\x0b')]:v.write(address,data,'io')
        v.memory(0xdc0d,0xdc0d,'io');v.memory(0xdd0d,0xdd0d,'io')
        v.set_registers(A=0,X=0,Y=0,FL=0x25 if a.kernal else 0x24,SP=0xff)
        v.call(0x9000,0x830,120)
        state=v.memory(0x65e3,0x65eb,'ram');report['installed']=state.hex();report['install_registers']=v.registers()
        expected_kernel=a.kernal or a.virtual
        assert state[6]==(0 if expected_kernel else 255),(state.hex(),report['install_registers'])
        assert bool(state[7])==a.ntsc,(state.hex(),'video detection')
        assert state[8]==a.device
        sigs=backend['runtime_signatures']['kernal' if expected_kernel else 'fast']
        for s in sigs:assert v.memory(s['address'],s['address']+len(bytes.fromhex(s['bytes_hex']))-1,'ram').hex()==s['bytes_hex']
        save();print('installed',state.hex(),flush=True)
        chosen=resources[:a.limit] if a.limit else resources
        for row in chosen:
            expected=row['packed'][2:] if row['raw'] else row['expected'][2:]
            dest=int.from_bytes(row['packed'][:2] if row['raw'] else row['expected'][:2],'little')
            v.write(dest,bytes(b^255 for b in expected),'ram')
            v.set_registers(A=row['id'],FL=0x24)
            v.call(0x65e3 if row['raw'] else 0x65e6,0x830,120)
            regs=v.registers();actual=v.memory(dest,dest+len(expected)-1,'ram')
            result=dict(id=row['id'],role=row['role'],raw=row['raw'],registers=regs,exact=actual==expected,
                        expected_sha256=sha(expected),actual_sha256=sha(actual),bytes=len(expected))
            report['rows'].append(result);save();assert not(regs['FL']&1) and result['exact'],result
            print(row['id'],row['role'],'PASS',flush=True)
        if a.repeat_install:
            v.write(0x9000,init,'ram');v.set_registers(FL=0x24)
            v.call(0x9000,0x830,120)
            report['reinstall']=dict(registers=v.registers(),state=v.memory(0x65e3,0x65eb,'ram').hex())
            assert v.memory(0x65e9,0x65e9,'ram')==b'\xff'
            row=resources[0];dest=int.from_bytes(row['expected'][:2],'little');expected=row['expected'][2:]
            v.write(dest,bytes(x^255 for x in expected),'ram');v.set_registers(A=0,FL=0x24);v.call(0x65e6,0x830,120)
            report['reinstall']['intro_exact']=v.memory(dest,dest+len(expected)-1,'ram')==expected
            assert report['reinstall']['intro_exact']
        report['init_history']=[]
        for selection in history:
            v.write(0x9000,init,'ram');v.set_registers(FL=0x25 if selection=='kernal' else 0x24)
            v.call(0x9000,0x830,120)
            expected_mode=0 if selection=='kernal' or a.virtual else 255
            state=v.memory(0x65e3,0x65eb,'ram')
            transition=dict(selection=selection,registers=v.registers(),state=state.hex(),expected_mode=expected_mode)
            report['init_history'].append(transition);save()
            assert state[6]==expected_mode,transition
            assert state[8]==a.device,transition
            for sig in backend['runtime_signatures']['fast' if expected_mode else 'kernal']:
                assert v.memory(sig['address'],sig['address']+len(bytes.fromhex(sig['bytes_hex']))-1,'ram').hex()==sig['bytes_hex']
            row=resources[0];dest=int.from_bytes(row['expected'][:2],'little');expected=row['expected'][2:]
            v.write(dest,bytes(x^255 for x in expected),'ram');v.set_registers(A=0,FL=0x24);v.call(0x65e6,0x830,120)
            transition['intro_exact']=v.memory(dest,dest+len(expected)-1,'ram')==expected
            transition['load_registers']=v.registers();save()
            assert transition['intro_exact'] and not(transition['load_registers']['FL']&1),transition
            print('history',selection,'PASS',flush=True)
        report['status']='pass'
    except BaseException as e:
        report['error']=repr(e);report['status']='fail'
        if v.sock:
            try:v.snapshot(folder/'failure.vsf');report['failure_registers']=v.registers()
            except BaseException:pass
        raise
    finally:
        report['closure']=v.close();report['private_disk_unchanged']=sha(disk.read_bytes())==initial;save()
    print('PASS',len(report['rows']),'exact outputs')

if __name__=='__main__':main()
