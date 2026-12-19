"""Original-only isolated turn-swap/respawn proof; no production source changes."""
from pathlib import Path
import hashlib,json
from py65.devices.mpu6502 import MPU
ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg'
OUT=Path(__file__).resolve().parent

def call(machine,address):
    machine.pc=address;machine.sp=0xfd
    machine.memory[0x1fe]=0xff;machine.memory[0x1ff]=0x05
    for _ in range(5000):
        if machine.pc==0x600:return
        machine.step()
    raise AssertionError(f'Original routine${address:04x} did not return')

def run(player,out_pod,in_pod,speed,patched=False,oracle=False):
    raw=SOURCE.read_bytes();load=int.from_bytes(raw[:2],'little');ram=[0]*65536
    ram[load:load+len(raw)-2]=raw[2:]
    machine=MPU(memory=ram);machine.p=0x20
    ram[0x33]=out_pod;call(machine,0x3561)
    ram[0x40d2]=player;ram[0x40d5]=0;ram[0x40d6]=2;ram[0x2905]=3
    # The outgoing ship has died and lost its pod. Its last pod cache remains.
    ram[0x32]=0;ram[0x24]=2;ram[0x2d0f]=0;ram[0x2d15]=1
    ram[0x0202]=0x8e
    incoming_presence=1 if in_pod else 0
    # P1activeatfirstswitch:flag1 savesP1tooddslotsandrestoresP2fromeven.
    # Thusoriginal2915 restores the opposite parity bank fromcurrent40d2.
    restored_bank=1-player
    ram[0x2afd+restored_bank]=incoming_presence
    ram[0x2aff+restored_bank]=in_pod
    ram[0x2b01+restored_bank]=speed
    shield=(in_pod+1)%4;meter=(speed+1)%7
    ram[0x2b0f+restored_bank]=shield;ram[0x2b11+restored_bank]=meter
    ram[0x2b19+restored_bank]=0x8f
    if patched:
        assert bytes(ram[0x1536:0x1538])==bytes.fromhex('d005')
        ram[0x1537]=2
    call(machine,0x2915)
    after_swap=dict(speed=ram[0x24],pod_presence=ram[0x32],pod_type=ram[0x33],
                    shield_level=ram[0x2d0f],shield_meter=ram[0x2d15],turn_flag=ram[0x40d5])
    assert after_swap==dict(speed=speed,pod_presence=incoming_presence,pod_type=in_pod,
                            shield_level=shield,shield_meter=meter,turn_flag=1)
    call(machine,0x373b)
    assert ram[0x40d5]==2
    normalized_pod=2 if in_pod==3 else in_pod
    expected_cache=[ram[address+normalized_pod]for address in (0x3600,0x3605,0x360a,0x360f,0x3614,0x3619)]
    if oracle and in_pod:
        for address,value in zip((0x361e,0x361f,0x3620,0x3621,0x3622,0x3623),expected_cache):ram[address]=value
        machine.y=normalized_pod
    call(machine,0x14d2)
    return dict(after_swap=after_swap,after_respawn=dict(speed=ram[0x24],pod_presence=ram[0x32],pod_type=ram[0x33],
                shield_level=ram[0x2d0f],shield_meter=ram[0x2d15],turn_flag=ram[0x40d5],
                attached=ram[0x022a],cache=ram[0x361e:0x3624],sprite_pointer=ram[0xcff8],
                pod_x=ram[0x29],pod_x_high=ram[0x2a],pod_y=ram[0x2c]),
                expected_cache=expected_cache,expected_shield=[shield,meter],
                output_registers=dict(A=machine.a,X=machine.x,Y=machine.y,P=machine.p,SP=machine.sp))

def main():
    source=SOURCE.read_bytes();rows=[]
    for player in (0,1):
        for out_pod in (1,2,3,4):
            for in_pod in (0,1,2,3,4):
                for speed in (1,2,3,4):
                    original=run(player,out_pod,in_pod,speed)
                    fixed=run(player,out_pod,in_pod,speed,True)
                    oracle=run(player,out_pod,in_pod,speed,oracle=True)
                    assert fixed['after_respawn']==oracle['after_respawn']
                    assert fixed['after_respawn']['shield_level']==original['expected_shield'][0]
                    assert fixed['after_respawn']['shield_meter']==original['expected_shield'][1]
                    wrong_cache=bool(in_pod) and original['after_respawn']['cache']!=original['expected_cache']
                    rows.append(dict(incoming_player=player+1,outgoing_pod=out_pod,incoming_pod=in_pod,incoming_speed=speed,
                                     original_cache_wrong=wrong_cache,original_speed_lost=speed!=original['after_respawn']['speed'],
                                     original=original,fixed=fixed,oracle_registers=oracle['output_registers']))
    report=dict(source=str(SOURCE),source_sha256=hashlib.sha256(source).hexdigest(),
                source_unchanged=SOURCE.read_bytes()==source,
                patch=dict(address='$1536',expected_hex='d005',replacement_hex='d002',meaning='Branch to originalJSR3561 for every retained pod type; keep3->2 attachment normalization'),
                cases=len(rows),original_wrong_cache_cases=sum(r['original_cache_wrong']for r in rows),
                original_incoming_speed_lost_cases=sum(r['original_speed_lost']for r in rows),
                fixed_cache_failures=0,swapped_shield_fields_preserved_through_respawn=True,
                limitations=['Isolated original CPU routines, not native full-game qualification.',
                             'Pairedsavebanks: evenparitystoresP2,oddparitystoresP1; incomingbankparityis1-currentplayerflag.',
                             'Speed loss is diagnosed but is not fixed by the cache patch.',
                             'Podtype3 means alternate orientation of medium pod, not maximum upgrade4.'],rows=rows)
    (OUT/'satellite-cache-proof.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ('cases','original_wrong_cache_cases','original_incoming_speed_lost_cases','fixed_cache_failures','swapped_shield_fields_preserved_through_respawn','source_unchanged')},indent=2))

if __name__=='__main__':main()
