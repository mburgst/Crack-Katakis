"""Check master/gear gates and expected-byte composition on qualified core."""
from pathlib import Path
import json,sys
from py65.devices.mpu6502 import MPU
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/trainers'));sys.path.insert(0,str(ROOT/'src/fixes'))
from gear_options import select_options
from gameplay_fixes import build_patches

def main():
    source=(ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg').read_bytes();plain=bytearray(65536)
    load=int.from_bytes(source[:2],'little');plain[load:load+len(source)-2]=source[2:]
    for p in build_patches(speed_marker_address=0xb04,speed_setter_address=0x64b9)['patches']:
        if p['role']=='game-core-low':
            a=p['address'];plain[a:a+len(bytes.fromhex(p['after_hex']))]=bytes.fromhex(p['after_hex'])
    cases=0;no_changes=0
    for master in (0,1,0x80):
        for keep in (0,1,0x80):
            for maximum in (0,1,0x80):
                selected=select_options(master,keep,maximum,source);ram=plain[:]
                for p in selected['patches']:
                    a=p['address'];n=p['bytes'];assert bytes(ram[a:a+n]).hex()in p['current_expected_variants'],(hex(a),ram[a:a+n].hex())
                    ram[a:a+n]=bytes.fromhex(p['after_hex'])
                for p in selected['pokes']:ram[p['address']]=p['value']
                if not master or not(keep or maximum):
                    assert ram==plain and not selected['patches']and not selected['pokes'];no_changes+=1
                if master and keep:assert ram[0x34a3:0x34a6]==bytes.fromhex('4c0235')
                if master and maximum:
                    assert ram[0x1507:0x150b]==bytes.fromhex('a9048524')
                    assert ram[0x1524:0x152e]==bytes.fromhex('a90485332061354c3d15')
                    assert ram[0x221a]==2 and ram[0x2d0f]==3
                cases+=1
    def run(m,stop):
        for _ in range(10000):
            if m.pc==stop:return
            m.step()
        raise AssertionError(f'Repeat game fixture timed out at ${m.pc:04x}')
    def call(m,entry):
        m.sp=0xfd;m.memory[0x1fe:0x200]=bytes([0xff,5]);m.pc=entry;run(m,0x600)
    repeated=0
    for keep in (False,True):
        for mode in (0,1,0x80):
            selected=select_options(True,keep,True,source);ram=plain[:]
            for p in selected['patches']:ram[p['address']:p['address']+p['bytes']]=bytes.fromhex(p['after_hex'])
            # Only one frontend state-poke application for the whole session.
            for p in selected['pokes']:ram[p['address']]=p['value']
            m=MPU(memory=ram);m.p=0x24;ram[0x202]=0x8f
            for new_game in range(3):
                ram[0x2ea3]=mode;ram[0x40d6]=ram[0x2905]=3;call(m,0x2adf)
                m.x=5;m.pc=0x8a1;run(m,0x8b5)
                m.x=0;m.a=0;m.pc=0x8ca;run(m,0x8db)
                call(m,0x158f);call(m,0x14d2)
                assert (ram[0x221a],ram[0x2d0f],ram[0x24],ram[0x33],ram[0x4277])==(2,3,4,4,18)
                m.pc=0x3499;run(m,0x355c);call(m,0x3697);call(m,0x14d2)
                assert (ram[0x221a],ram[0x2d0f],ram[0x24],ram[0x33],ram[0x4277])==(2,3,4,4,18)
                repeated+=1
    report=dict(cases=cases,failures=0,all_off_or_master_off_entire_qualified_memory_unchanged_cases=no_changes,
                repeated_newgame_cycles_after_one_frontend_poke_application=repeated,
                composition='Keep first, Max last; expected bytes checked at every selected write.',extra_resident_bytes=0,
                native_integration_pending=True)
    (ROOT/'analysis/trainers/gear-gates-proof.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))

if __name__=='__main__':main()
