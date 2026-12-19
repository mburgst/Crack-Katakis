"""Original-code fixtures for clear-screen and common completion primitives."""
from pathlib import Path
import hashlib,json
from py65.devices.mpu6502 import MPU
ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg'
OUT=Path(__file__).resolve().parent
def memory():
    raw=SOURCE.read_bytes();load=int.from_bytes(raw[:2],'little');ram=[0]*65536
    ram[load:load+len(raw)-2]=raw[2:];return ram
def execute(machine,stop):
    for _ in range(5000):
        if machine.pc==stop:return
        machine.step()
    raise AssertionError('Original path did not reach fixture stop')
def main():
    original=SOURCE.read_bytes();ram=memory()
    states=[0,1,0x80,0xff,2,0,3,0x81,1,0,1,1,0,0x80,1]
    for slot,state in enumerate(states):
        ram[0x56e+slot]=state;ram[0xbe+slot]=0x20+slot;ram[0xaf+slot]=0x40+slot;ram[0x66d+slot]=0x55
    # Explicit pickup sprite IDs: the original screen-clear does not filterthem.
    ram[0xaf+8]=0x6f;ram[0xaf+10]=0x70;ram[0xaf+11]=0x71
    ram[0x24c]=1;ram[0x249]=0
    machine=MPU(memory=ram);machine.pc=0x1ce8;machine.p=0x20
    execute(machine,0x1cf4)
    clear=[]
    for slot,before in enumerate(states):
        expected=0x80 if 0<before<0x80 else before
        assert ram[0x56e+slot]==expected
        if 0<before<0x80:assert [ram[0xbe+slot],ram[0xaf+slot],ram[0x66d+slot]]==[7,0x5e,2]
        clear.append(dict(slot=slot,before=before,after=ram[0x56e+slot],kind=ram[0xbe+slot],sprite=ram[0xaf+slot],animation_timer=ram[0x66d+slot]))
    assert ram[0x24c]==1 and ram[0x249]==0
    death=memory();death[0x249]=1;death[0x240]=77
    machine=MPU(memory=death);machine.pc=0x5e47;machine.p=0x20
    execute(machine,0x5e63)
    assert death[0x249]==0x80 and death[0x24d]==0xc8 and death[0x240]==0 and death[0x39f1]==0x19 and machine.a==3
    cleanup=[]
    for level in range(12):
        for mode in (0,1,0x80):
            for p1_finished,p2_finished in ((0,0),(1,0),(0,1),(1,1)):
                ram=memory();ram[0x200]=level;ram[0x2ea3]=mode;ram[0x40d3]=p1_finished;ram[0x40d4]=p2_finished
                for address in range(0xc770,0xc790):ram[address]=0x77
                for address in (0x249,0x242,0x24c,0x220):ram[address]=0x66
                machine=MPU(memory=ram);machine.pc=0x5f0b;machine.p=0x20
                execute(machine,0x5f54)
                next_level=level+1
                if level==11 and (mode!=1 or p1_finished and p2_finished):next_level=0xd3
                assert ram[0x200]==next_level
                assert all(ram[address]==0 for address in (0x249,0x242,0x24c,0x220))
                assert ram[0xc770:0xc790]==[0]*32
                assert [ram[0x234],ram[0x233],ram[0x232],ram[0x310]]==[0x41,0,1,1]
                cleanup.append(dict(level=level+1,mode=mode,p1_finished=p1_finished,p2_finished=p2_finished,next_0200=next_level))
    report=dict(source=str(SOURCE),source_sha256=hashlib.sha256(original).hexdigest(),source_unchanged=SOURCE.read_bytes()==original,
                clear_screen=dict(entry='$1ce8',stop='$1cf4',slots=clear,boss_state_untouched=True,pickups_also_marked_for_death=True),
                boss_defeat_start=dict(entry='$5e47',stop_before_audio_call='$5e63',flag_0249=death[0x249],timer_024d=death[0x24d],counter_0240=death[0x240],music_argument=machine.a if False else 3),
                common_completion=dict(entry='$5f0b',stop_before_boss_loop_tail='$5f54',cases=len(cleanup),rows=cleanup),
                limitations=['Original isolated CPU paths only, not full native trainer qualification.',
                             'Several routines require original IRQ/call-stack context and cannot be called as arbitrary JSRsubroutines.'])
    (OUT/'trainer-path-primitives-proof.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(clear_slots=len(clear),completion_cases=len(cleanup),source_unchanged=report['source_unchanged']),indent=2))
if __name__=='__main__':main()
