"""Trace original native gameplay IRQ input liveness; no production edits."""
from pathlib import Path
from py65.devices.mpu6502 import MPU
from py65.disassembler import Disassembler
import hashlib
import json

ROOT=Path(__file__).resolve().parents[2]
CAPTURES=ROOT/'analysis/native/c64pp-r-original-oneplayer-01'
OUT=Path(__file__).resolve().parent
Y_DEFINITIONS={'LDY','TAY'}
Y_READS={'STY','TYA','INY','DEY','CPY'}
X_DEFINITIONS={'LDX','TAX','TSX'}
X_READS={'STX','TXA','TXS','INX','DEX','CPX'}
C_DEFINITIONS={'CLC','SEC','CMP','CPX','CPY','ADC','SBC','ASL','LSR','ROL','ROR','PLP','RTI'}
C_READS={'BCC','BCS','ADC','SBC','ROL','ROR','PHP'}
V_DEFINITIONS={'CLV','ADC','SBC','BIT','PLP','RTI'}
V_READS={'BVC','BVS','PHP'}


def run(raw,music_disabled,pause,music_phase,entry_status,entry_y,entry_x,entry):
    ram=list(raw)
    ram[0x0225]=music_disabled
    ram[0x024e]=pause
    ram[0xff]=music_phase
    ram[0xdc00]=ram[0xdc01]=255
    m=MPU(memory=ram);m.pc=entry;m.sp=0xf9
    m.a=0 if entry==0xf61 else 0xa5;m.x=entry_x;m.y=entry_y;m.p=entry_status
    # Hardware IRQ P/PC and KERNAL FF48's A/X/Y frame, before $0314 dispatch.
    ram[0x1fa:0x200]=[0x77,0x66,0x55,0x61,0x00,0x06]
    frame=ram[0x1fa:0x200]
    d=Disassembler(m)
    defined={k:False for k in ('X','Y','C','V')}
    first_def={};first_read={};bad=[]
    trace=[]
    for count in range(50000):
        if m.pc==0x10b6:
            break
        length,instruction=d.instruction_at(m.pc)
        mnemonic=instruction.split()[0]
        trace.append((m.pc,instruction))
        reads={'X':mnemonic in X_READS or ',X' in instruction,
               'Y':mnemonic in Y_READS or ',Y' in instruction,
               'C':mnemonic in C_READS,'V':mnemonic in V_READS}
        writes={'X':mnemonic in X_DEFINITIONS,'Y':mnemonic in Y_DEFINITIONS,
                'C':mnemonic in C_DEFINITIONS,'V':mnemonic in V_DEFINITIONS}
        for flag in defined:
            if reads[flag]:
                first_read.setdefault(flag,dict(address=f'${m.pc:04x}',instruction=instruction))
                if not defined[flag]:bad.append(dict(input=flag,address=f'${m.pc:04x}',instruction=instruction))
            if writes[flag]:
                defined[flag]=True
                first_def.setdefault(flag,dict(address=f'${m.pc:04x}',instruction=instruction))
        assert mnemonic!='???',f'Unsupported opcode ${m.pc:04x}'
        m.step()
    else:
        raise AssertionError(f'No original IRQ exit: ${m.pc:04x}')
    assert not bad,bad
    assert ram[0x1fa:0x200]==frame
    for _ in range(8):
        if m.pc==0x0600:break
        m.step()
    assert m.pc==0x0600
    assert (m.a,m.x,m.y,m.p & 0xef,m.sp)==(0x55,0x66,0x77,0x61,0xff), (m.a,m.x,m.y,m.p,m.sp)
    # Dead temporary stack bytes below the KERNAL frame are outside observable
    # program state; interrupted registers and hardware P restore from frame.
    normalized=bytes(ram[:0x100]+[0]*0xfa+ram[0x1fa:])
    return dict(first_definitions=first_def,first_reads=first_read,instructions=count,
                kernel_frame_unchanged=True,interrupt_context_restored=True),hashlib.sha256(normalized).hexdigest()


def main():
    rows=[]
    for name in ('one-player-02.bin','one-player-03.bin','one-player-04.bin','one-player-05.bin','one-player-06.bin'):
        raw=(CAPTURES/name).read_bytes()
        for music_disabled in (0,1):
            for pause in (0,1):
                for music_phase in (0,1):
                    for entry in (0xf41,0xf5f,0xf61):
                        baseline=None
                        for status in (0x24,0x25,0x64,0x65):
                            for y in (0,0x7f,0xff):
                                for x in (0,0x7f,0xff):
                                    result,state_hash=run(raw,music_disabled,pause,music_phase,status,y,x,entry)
                                    if baseline is None:baseline=state_hash
                                    assert state_hash==baseline
                                    rows.append(dict(capture=name,music_disabled=music_disabled,pause=pause,music_phase=music_phase,
                                                     entry_pc=f'${entry:04x}',entry_status=f'${status:02x}',entry_y=y,entry_x=x,**result))
    report=dict(cases=len(rows),failures=0,entry_pc=['$0f41','$0f5f','$0f61'],exit_pc='$10b6',
                kernel_stack=dict(SP='$f9',layout_at_01fa='Y X A P PClo PChi',restored_SP='$ff'),
                all_input_X_Y_C_V_dead_before_use=True,all_interrupted_contexts_restored=True,
                no_production_source_or_captures_modified=True,
                limitation='Isolated 6502 traces of captured original RAM with controlled music/pause branches; no VIC/CIA timing or nested hardware interrupts simulated.',rows=rows)
    (OUT/'irq-input-liveness-proof.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items()if k!='rows'},indent=2))


if __name__=='__main__':main()
