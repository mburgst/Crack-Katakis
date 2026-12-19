"""Build the compact game backend with explicit, hash-bound upstream edits."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
from build_loader_probe import symbols, DASM, VENDOR

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'build/game-backend'


def build(stream_entry=0x6188,include_save=1):
    BUILD.mkdir(parents=True,exist_ok=True)
    provenance=json.loads((VENDOR/'upstream-provenance.json').read_text())
    for row in provenance['files']:
        assert hashlib.sha256((VENDOR/row['path']).read_bytes()).hexdigest()==row['sha256']
    config=(VENDOR/'config.s').read_text()
    for name,value in [('INCLUDESAVE',str(include_save)),('loadBuffer','$6600'),('ELoadHelper','$6600'),('StopIrq','$65ff')]:
        config,count=re.subn(r'(?m)^'+name+r'\s*=\s*[^;\n]+',name+' = '+value+' ',config)
        assert count==1,name
    config+=f'\nStreamDepack = ${stream_entry:04x}\n'
    (BUILD/'config.s').write_text(config)
    runtime=(VENDOR/'loader.s').read_text()
    # Katakis blocks loading with IRQs off. Upstream's per-byte CLI assumes a
    # user IRQ vector in RAM; preserving SEI avoids mapping a KERNAL IRQ into
    # sprite bytes while $01=$35. NOP has the same two-cycle duration.
    assert runtime.count('                cli\n')==1
    runtime=runtime.replace('                cli\n','                nop\n')
    (BUILD/'loader.s').write_text(runtime)
    init=(VENDOR/'loaderinit.s').read_text()
    edit_receipts=[]
    old_init='                ldx #$00\n                stx fileOpen\n'
    new_init='                ldx #$00\n                stx loaderMode                 ;Reinitialization starts from documented KERNAL mode\n                stx fileOpen\n'
    assert init.count(old_init)==1
    init=init.replace(old_init,new_init)
    edit_receipts.append(dict(name='repeatable-loader-initialization',before=old_init,after=new_init,
        before_sha256=hashlib.sha256(old_init.encode()).hexdigest(),after_sha256=hashlib.sha256(new_init.encode()).hexdigest()))
    assert init.count('if ELoadHelperEnd > $0300')==1
    init=init.replace('if ELoadHelperEnd > $0300','if ELoadHelperEnd > ELoadHelper+$100')
    old_retry='''DrvDoJob:       sta DrvRetry+1
                jsr DrvLed
DrvRetry:       lda #$80
                ldx #$01
DrvExecJsr:     jsr Drv1541Exec                 ;Exec buffer 1 job
                cmp #$02                        ;Error?
                bcs DrvRetry                    ;Retry infinitely until success
'''
    new_retry='''DrvDoJob:       sta DrvRetry+1
                lda #$03                        ;At most three write/flush attempts
                sta drvWriteTries
                jsr DrvLed
DrvRetry:       lda #$80
                ldx #$01
DrvExecJsr:     jsr Drv1541Exec                 ;Exec buffer 1 job
                cmp #$02                        ;Error?
                bcc DrvSuccess
                lda DrvRetry+1
                cmp #$90                        ;Write job
                beq DrvBoundedWriteRetry
                cmp #$a2                        ;Flush job on non-1541 families
                bne DrvRetry                    ;Read jobs retain original retries
DrvBoundedWriteRetry:
                dec drvWriteTries
                bne DrvRetry
'''
    assert init.count(old_retry)==1,'Pinned upstream retry fragment changed'
    init=init.replace(old_retry,new_retry)
    old_variable='drvReceiveBuf:  dc.b 0\n'
    new_variable='drvWriteTries:  dc.b 0\ndrvReceiveBuf:  dc.b 0\n'
    assert init.count(old_variable)==1
    init=init.replace(old_variable,new_variable)
    for label,before,after in [('bounded-write-flush-jobs',old_retry,new_retry),
                              ('drive-retry-counter',old_variable,new_variable)]:
        edit_receipts.append(dict(name=label,before=before,after=after,
            before_sha256=hashlib.sha256(before.encode()).hexdigest(),
            after_sha256=hashlib.sha256(after.encode()).hexdigest()))
    (BUILD/'loaderinit.s').write_text(init)
    output=BUILD/'backend.bin';sym=BUILD/'backend.sym'
    asm=ROOT/('src/loader/game-backend-save.s' if include_save else 'src/loader/game-backend.s')
    command=[str(DASM),str(asm),'-f3',f'-o{output}',f'-s{sym}',
             f'-l{BUILD/"backend.lst"}',f'-I{BUILD}',f'-I{VENDOR}']
    result=subprocess.run(command,cwd=BUILD,capture_output=True,text=True)
    (BUILD/'assembly.log').write_text(result.stdout+result.stderr)
    if result.returncode:raise RuntimeError(result.stdout+result.stderr)
    names=symbols(sym)
    assert names['GetByte']==(0x6506 if include_save else 0x6503)
    assert names['GameResidentEnd']<=0x65ff
    assert names['drvReceiveBuf']<0x700,'Drive code exceeds original drive RAM allocation'
    data=output.read_bytes()
    assert len(data)==names['GameInitEnd']-0x6500
    (BUILD/'resident.bin').write_bytes(data[:0x100])
    (BUILD/'init.bin').write_bytes(data[0x9000-0x6500:])
    report=dict(symbols=names,resident_bytes=names['GameResidentEnd']-0x6500,
                init_base=0x9000,init_bytes=names['GameInitEnd']-0x9000,
                stream_depack_entry=f'${stream_entry:04x}',
                buffer='$6600-$66ff',highscores_preserved='$670f-$67ff',
                upstream_revision=provenance['revision'],
                worktree_edits=['INCLUDESAVE='+str(include_save),'loadBuffer=$6600','ELoadHelper=$6600',
                                'StopIrq=$65ff','ELoadHelper bound relative to configured base',
                                'Blocking game transfers: fast per-byte CLI replaced by equal-cycle NOP',
                                'Reset loaderMode before each installation so repeated initialization retains documented mode values',
                                'Write $90 and flush $A2 jobs limited to three attempts; read retries unchanged'],
                upstream_edit_receipts=edit_receipts,
                drive_retry_counter=f'${names["drvWriteTries"]:04x}',
                drive_last_byte=f'${names["drvReceiveBuf"]:04x}',
                backend_sha256=hashlib.sha256(data).hexdigest())
    (BUILD/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stream-entry',type=lambda s:int(s,16),default=0x6188)
    args=parser.parse_args()
    result=build(args.stream_entry)
    print(json.dumps({k:v for k,v in result.items() if k!='symbols'},indent=2))
