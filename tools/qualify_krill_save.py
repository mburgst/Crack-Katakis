"""Declared native saver/ROM-vector fixtures on private DOS images.

This is not game play: code, score payload, mode metadata and selected RAM
guards are injected after a real BASIC LOAD establishes the device number.
"""
from pathlib import Path
import argparse,hashlib,json,re,struct,subprocess,sys
from hidden_vice import HiddenViceBinary
from build_krill_save import build as build_saver

ROOT=Path(__file__).resolve().parents[1]
VICE=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')
C1541=VICE.with_name('c1541.exe')
ACME=Path(r'C:\C64\Tools\acme\acme.exe')

def sha(data):return hashlib.sha256(data).hexdigest()
def run(args,cwd):
    r=subprocess.run([str(a) for a in args],cwd=cwd,capture_output=True,text=True,timeout=120)
    if r.returncode:raise RuntimeError(r.stdout+r.stderr)
    return r.stdout+r.stderr
def labels(path):return {n:int(v,16)for n,v in re.findall(r'^\s*(\w+)\s*=\s*\$([0-9a-fA-F]+)',path.read_text(),re.M)}
def files(raw,drive_type):
    def count(t):return 40 if drive_type==1581 else 21 if t<=17 else 19 if t<=24 else 18 if t<=30 else 17
    def sector(t,s):
        at=(sum(count(i) for i in range(1,t))+s)*256
        return raw[at:at+256]
    t,s=sector(40 if drive_type==1581 else 18,0)[:2];found={}
    while t:
        block=sector(t,s);t,s=block[:2]
        for offset in range(0,256,32):
            e=block[offset:offset+32]
            if not e[2]:continue
            name=e[5:21].rstrip(b'\xa0').decode('latin1');track,sec=e[3:5];data=bytearray();seen=set()
            while track:
                assert (track,sec)not in seen;seen.add((track,sec))
                chunk=sector(track,sec);track,sec=chunk[:2]
                data+=chunk[2:]if track else chunk[2:sec+1]
            found[name]=bytes(data)
    return found

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--backend',type=Path,default=ROOT/'build/krill-game-backend')
    p.add_argument('--device',type=int,default=8);p.add_argument('--passive',type=int)
    p.add_argument('--drive-type',type=int,choices=(1541,1571,1581),default=1541)
    p.add_argument('--kernal',action='store_true');p.add_argument('--write-protect',action='store_true')
    p.add_argument('--ntsc',action='store_true')
    p.add_argument('--bad-stop-vector',action='store_true',help='Reproduce original game $F6E1 STOP vector in mode0')
    p.add_argument('--repeat',type=int,default=2)
    a=p.parse_args();assert not a.bad_stop_vector or a.kernal
    folder=a.out.resolve();folder.mkdir(parents=True,exist_ok=False)
    base=a.backend.resolve();backend=json.loads((base/'backend.json').read_text())
    production=backend.get('kind')=='krill'
    saver=build_saver(base,folder/'save-build',read_raw=0x65e3 if production else 0xa20)
    bs=backend['symbols'];install=bs['InitLoader'] if production else int.from_bytes((base/'install.prg').read_bytes()[:2],'little')
    resident=int.from_bytes((base/'resident.prg').read_bytes()[:2],'little')
    readcode='lda #$1f\n jsr $65e3' if production else f'ldx #<$08e0\n ldy #>$08e0\n jsr ${bs["loadraw"]:04x}'
    fixture=f'''!cpu 6510
*=$0900
Prepare
 cld
 sei
 ldx #$ff
 txs
 lda #$36
 sta $01
 lda #$7f
 sta $dc0d
 sta $dd0d
 lda $dc0d
 lda $dd0d
 lda #0
 sta $d015
 sta $d01a
 lda #$0b
 sta $d011
Prepared
 jmp Prepared
*=$0940
InitEntry
 {'sec' if a.kernal else 'clc'}
 jsr ${install:04x}
 sta $08f1
 php
 pla
 sta $08f2
InitDone
 jmp InitDone
*=$0980
SaveEntry
 sei
 lda #$36
 sta $01
 lda #$1f
 jsr $8000
 sta $08f1
 php
 pla
 sta $08f2
SaveDone
 jmp SaveDone
*=$09c0
ReadEntry
 sei
 lda #$36
 sta $01
 {readcode}
 sta $08f1
 php
 pla
 sta $08f2
ReadDone
 jmp ReadDone
*=$0a20
ReadBackAID
 lda #$31
 sta $08e0
 lda #$46
 sta $08e1
 lda #0
 sta $08e2
 ldx #<$08e0
 ldy #>$08e0
 jsr ${bs['loadraw']:04x}
 rts
'''
    (folder/'fixture.asm').write_text(fixture)
    (folder/'fixture.log').write_text(run([ACME,'-f','plain','-o','fixture.bin','-l','fixture.lbl','fixture.asm'],folder))
    sym=labels(folder/'fixture.lbl')
    boot=bytearray(0x903-0x801);boot[:12]=bytes.fromhex('0b080a009e32333034000000');boot[0x900-0x801:]=bytes.fromhex('4c0009')
    (folder/'boot.prg').write_bytes(b'\x01\x08'+boot)
    original=(ROOT/'analysis/vice-original-side1/files/01-HI.prg').read_bytes()
    (folder/'hi.prg').write_bytes(original)
    ext='d81'if a.drive_type==1581 else'd64';disk=folder/('working.'+ext)
    (folder/'dummy.prg').write_bytes(b'\x00\x38\x00')
    command=[C1541,'-format','krill-save,ks',ext,disk,
        '-write',folder/'boot.prg','boot','-write',folder/'hi.prg','1f']
    for number in range(16):command+=['-write',folder/'dummy.prg',f'd{number:x}']
    (folder/'disk.log').write_text(run(command,folder))
    before_disk=disk.read_bytes();before=files(before_disk,a.drive_type)
    cli=['-drive8type','0','-drive9type','0','-drive10type','0','-drive11type','0',
         f'-drive{a.device}type',str(a.drive_type),f'-drive{a.device}truedrive',f'-{a.device}',str(disk),'+autostart-handle-tde']
    if a.passive:cli += [f'-drive{a.passive}type','1541',f'-drive{a.passive}truedrive']
    if a.write_protect:cli += [f'-attach{a.device}ro']
    if a.ntsc:cli+=['-ntsc']
    v=HiddenViceBinary(VICE,folder/'vice.log',extra_cli=cli)
    report=dict(scope=__doc__,status='running',device=a.device,passive=a.passive,drive_type=a.drive_type,
        kernal=a.kernal,write_protected=a.write_protect,backend=backend,saver=saver,
        video_standard='NTSC' if a.ntsc else 'PAL',bad_stop_vector=a.bad_stop_vector,verifier_sha256=sha(Path(__file__).read_bytes()),
        original_hi_sha256=sha(original),disk_sha256_before=sha(before_disk),rounds=[])
    expected=original
    def save():(folder/'proof.json').write_text(json.dumps(report,indent=2)+'\n')
    try:
        report['stage']='basic-boot';save();print('boot',flush=True)
        v.__enter__();v.resume_until(0xa474,30)
        v.key_buffer(f'LOAD"BOOT",{a.device},1\rRUN\r'.encode());v.resume_until(0x900,90)
        assert v.memory(0xba,0xba,'ram')[0]==a.device
        v.write(0x900,(folder/'fixture.bin').read_bytes());v.resume_until(sym['Prepared'],30)
        if production:
            for segment in backend['segments']:
                data=(ROOT/segment['path']).read_bytes();assert sha(data)==segment['prg_sha256'];v.write(segment['start'],data[2:])
            v.write(0x65eb,bytes([a.device]))
            v.write(0x9000,(base/'init.prg').read_bytes()[2:])
            report['stage']='production-install';save();print('production-install',flush=True)
            v.set_registers(PC=sym['InitEntry']);v.resume_until(sym['InitDone'],120)
            status=v.memory(0x8f1,0x8f2,'ram');assert not status[1]&1,('Init failed',status.hex())
            assert v.memory(0x65e9,0x65e9,'ram')[0]==(0 if a.kernal else 255)
        elif not a.kernal:
            report['stage']='native-install';save();print('install',flush=True)
            v.write(install,(base/'install.prg').read_bytes()[2:]);v.set_registers(PC=sym['InitEntry'])
            v.resume_until(sym['InitDone'],120)
            status=v.memory(0x8f1,0x8f2,'ram');assert not status[1]&1,('Init failed',status.hex())
        if not production:v.write(resident,(base/'resident.prg').read_bytes()[2:])
        v.write(0x8000,(folder/'save-build/save.prg').read_bytes()[2:])
        v.write(0x65e9,bytes([0 if a.kernal else 255]));v.write(0x65eb,bytes([a.device]))
        if not a.kernal:
            report['stage']='native-initial-file';save();print('initial-read',flush=True)
            # Production obtains this overlay through the loader, so its
            # directory/cache has been initialized before invoking the saver.
            v.write(0x8e0,b'1F\0');v.set_registers(PC=sym['ReadEntry'])
            v.resume_until(sym['ReadDone'],120)
            assert v.memory(0x670f,0x67ff,'ram')==original[2:]
            report['native_initial_file_read_exact']=True
        # Guard original game/table RAM while retaining actual installed ROM
        # vectors $0314..$0333, including cartridge hooks when used separately.
        v.write(0x200,bytes((i*37+11)&255 for i in range(256)))
        v.write(0x334,bytes((i*41+9)&255 for i in range(0xcc)))
        if a.bad_stop_vector:v.write(0x328,b'\xe1\xf6')
        for index in range(a.repeat):
            report['stage']=f'save-{index}';save();print('save',index,flush=True)
            payload=bytearray(original[2:]);payload[15:21]=f'{index+123456:06}'.encode()
            payload[4:14]=(b'KRILL TEST'if index%2==0 else b'SAVE ROUND')
            v.write(0x670f,payload)
            old_zp=v.memory(2,255,'ram');old_tables=v.memory(0x200,0x3ff,'ram');ports=v.registers()
            old_meta=v.memory(0x65e9,0x65fe,'ram')
            v.set_registers(PC=sym['SaveEntry']);v.resume_until(sym['SaveDone'],120)
            status=v.memory(0x8f1,0x8f2,'ram')
            row=dict(index=index,carry=bool(status[1]&1),zero=bool(status[1]&2),status=status[0],
                zp_exact=v.memory(2,255,'ram')==old_zp,
                pages0200_03ff_exact=v.memory(0x200,0x3ff,'ram')==old_tables,
                score_ram_exact=v.memory(0x670f,0x67ff,'ram')==payload,
                cpu_ddr_exact=v.registers()['00']==ports['00'])
            after_meta=bytearray(v.memory(0x65e9,0x65fe,'ram'));before_meta=bytearray(old_meta)
            after_meta[0x65fc-0x65e9]=before_meta[0x65fc-0x65e9]=0
            row['metadata_options_exact_except_save_result']=after_meta==before_meta
            assert row['zp_exact'] and row['pages0200_03ff_exact'] and row['score_ram_exact'] and row['cpu_ddr_exact'] and row['metadata_options_exact_except_save_result'],row
            if a.write_protect:
                assert row['carry'],('Protected save unexpectedly reported success',row)
                assert row['status'] and not row['zero'],('Protected save flags disagree',row)
            else:
                assert not row['carry'],('Save failed',row)
                assert row['status']==0 and row['zero'],('Successful save flags disagree',row)
                expected=b'\x0f\x67'+payload
            if not a.kernal:
                v.write(0x670f,bytes(b^255 for b in payload));v.write(0x8e0,b'1F\0')
                v.set_registers(PC=sym['ReadEntry']);v.resume_until(sym['ReadDone'],120)
                read_status=v.memory(0x8f1,0x8f2,'ram')
                assert not read_status[1]&1,('Readback failed',read_status.hex())
                row['native_readback_exact']=v.memory(0x670f,0x67ff,'ram')==expected[2:]
                assert row['native_readback_exact'],row
            report['rounds'].append(row);save()
            print('round',index,'carry',row['carry'],'status',row['status'],flush=True)
        report['status']='pass'
    except BaseException as e:
        report['status']='fail';report['error']=repr(e)
        if v.sock:
            try:v.snapshot(folder/'failure.vsf');report['failure_registers']=v.registers()
            except BaseException:pass
        raise
    finally:
        report['closure']=v.close()
        after=files(disk.read_bytes(),a.drive_type)
        report['file1f_exact']=after.get('1F')==expected
        report['all_other_files_unchanged']=after.keys()==before.keys() and all(after[k]==value for k,value in before.items() if k!='1F')
        report['disk_unchanged_when_protected']=not a.write_protect or disk.read_bytes()==before_disk
        report['original_hi_unchanged']=(ROOT/'analysis/vice-original-side1/files/01-HI.prg').read_bytes()==original
        save()
    assert report['file1f_exact'] and report['all_other_files_unchanged'] and report['disk_unchanged_when_protected']
    print(json.dumps({k:v for k,v in report.items() if k not in ('backend','saver')},indent=2))

if __name__=='__main__':main()
