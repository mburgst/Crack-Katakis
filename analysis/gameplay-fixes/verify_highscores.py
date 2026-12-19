"""Original-only isolated fixtures for alternating-player highscore eligibility.

No external release implementation or live-game RAM is read or patched. The
original core and highscore file supply the bytes. This is CPU-fixture evidence,
not native integration or a complete game-playthrough qualification.
"""
from pathlib import Path
import hashlib,json
from py65.devices.mpu6502 import MPU

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
LOW=ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg'
HIGH=ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage1.prg'
HI=ROOT/'analysis/raw-captures/side1-verified/files/01-HI.prg'
DISPATCH=bytes.fromhex('a5cb38e904c903b0f2c9029002a9808da32e20df2aeaeaeaea')

def base_memory():
    memory=[0]*65536
    for path in (LOW,HIGH,HI):
        raw=path.read_bytes();start=int.from_bytes(raw[:2],'little')
        memory[start:start+len(raw)-2]=raw[2:]
    return memory

def run_to(machine,stop,maximum=100000):
    for steps in range(maximum):
        if machine.pc in stop:return machine.pc,steps
        machine.step()
    raise ValueError(f'Fixture exceeded instruction bound at {machine.pc:04x}')

def eligibility(fixed,mode,p1,p2):
    memory=base_memory()
    memory[0x2ea3]=mode;memory[0x40d2]=1;memory[0x40d7]=0xd3
    memory[0x3957:0x395d]=[int(x)for x in f'{p1:06d}']
    memory[0x395d:0x3963]=[int(x)for x in f'{p2:06d}']
    if fixed:memory[0x6c3e:0x6c41]=[0xea]*3
    machine=MPU(memory=memory);machine.pc=0x6c30
    run_to(machine,{0x6c41})
    resulting_mode=memory[0x2ea3]
    machine.pc=0x7083
    pc,steps=run_to(machine,{0x70ea,0x70e9})
    return dict(input_mode=mode,p1=p1,p2=p2,mode_after_title_initialization=resulting_mode,
                accepts_a_score=pc==0x70ea,selected_player=memory[0x40d2]+1,
                destination=f'${memory[0x1d]|memory[0x1e]<<8:04x}',steps=steps)

def dispatch(fixed,key,previous_mode):
    memory=base_memory();memory[0x2ea3]=previous_mode;memory[0xcb]=key;memory[0x40d2]=1
    if fixed:memory[0x6f41:0x6f5a]=DISPATCH
    machine=MPU(memory=memory);machine.pc=0x6f41
    pc,steps=run_to(machine,{0x6f3c,0x6f5a})
    return dict(key=key,previous_mode=previous_mode,accepted=pc==0x6f5a,
                mode=memory[0x2ea3],current_player=memory[0x40d2],steps=steps)

def main():
    assert len(DISPATCH)==25
    evidence=dict(scope=__doc__,inputs=[dict(file=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest())for p in (LOW,HIGH,HI)],eligibility=[],dispatch=[])
    for mode,p1,p2 in [(1,0,100),(1,100,0),(1,0,0),(0,100,900000),(0,0,100),(0x80,0,100)]:
        old=eligibility(False,mode,p1,p2);new=eligibility(True,mode,p1,p2)
        evidence['eligibility'].append(dict(original=old,patched=new))
    assert evidence['eligibility'][0]['original']['accepts_a_score'] is False
    assert evidence['eligibility'][0]['patched']['accepts_a_score'] is True
    assert evidence['eligibility'][0]['patched']['selected_player']==2
    for mode in (0,1,0x80):
        for key in range(256):
            result=dispatch(True,key,mode)
            expected={4:0,5:1,6:0x80}.get(key)
            assert result['accepted']==(expected is not None)
            assert result['mode']==(expected if expected is not None else mode)
            if expected is not None:assert result['current_player']==0
            if key in (0,4,5,6,7,255):evidence['dispatch'].append(result)
    for key in range(256):
        old=dispatch(False,key,0);new=dispatch(True,key,0)
        assert (old['accepted'],old['mode'])==(new['accepted'],new['mode'])
    evidence.update(status='isolated fixtures passed',mode_key_cases=768,
                    ordinary_cold_menu_cases_matching_original=256,
                    native_integration_tested=False)
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'highscore-fixtures.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(json.dumps({k:evidence[k]for k in ('status','mode_key_cases','ordinary_cold_menu_cases_matching_original','eligibility')},indent=2))

if __name__=='__main__':main()
