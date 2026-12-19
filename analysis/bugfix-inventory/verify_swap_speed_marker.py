"""Isolated proof for the allocated 16-byte turn-swap marker/speed setter.

Only stopped py65 fixture memory is changed; production resources stay intact.
"""
from pathlib import Path
import hashlib,json
from py65.devices.mpu6502 import MPU
from verify_satellite_cache import call
ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg'
OUT=Path(__file__).resolve().parent
MARKER=bytes.fromhex('a9808dd54060')
SETTER=bytes.fromhex('2cd5403004a902852460')
MARKER_ADDRESS=0x0b04
SETTER_ADDRESS=0x64b9
assert len(MARKER)==6 and len(SETTER)==10

def run(scenario,speed,player,pod,patched,preexisting_flag=0,entry_status=0x20,entry_address=0x14d2):
    raw=SOURCE.read_bytes();load=int.from_bytes(raw[:2],'little');ram=[0]*65536;ram[load:load+len(raw)-2]=raw[2:]
    m=MPU(memory=ram);m.p=entry_status;ram[0x40d5]=preexisting_flag;ram[0x24]=speed;ram[0x32]=1 if pod else 0;ram[0x33]=pod
    if pod:call(m,0x3561)
    ram[0x0202]=0x8f;ram[0x40d2]=player;ram[0x40d6]=3;ram[0x2905]=3
    if patched:
        assert bytes(ram[0x2915:0x2918])==bytes.fromhex('eed540')
        assert bytes(ram[0x1507:0x150b])==bytes.fromhex('a9028524')
        ram[MARKER_ADDRESS:MARKER_ADDRESS+len(MARKER)]=MARKER
        ram[SETTER_ADDRESS:SETTER_ADDRESS+len(SETTER)]=SETTER
        ram[0x2915:0x2918]=[0x20,MARKER_ADDRESS&255,MARKER_ADDRESS>>8]
        ram[0x1507:0x150b]=[0x20,SETTER_ADDRESS&255,SETTER_ADDRESS>>8,0xea]
    after_swap_registers=None
    if scenario in ('swap-death','swap-completion'):
        incoming_bank=1-player
        ram[0x2afd+incoming_bank]=1 if pod else 0;ram[0x2aff+incoming_bank]=pod
        ram[0x2b01+incoming_bank]=speed;ram[0x2b19+incoming_bank]=0x8f
        ram[0x24]=2;ram[0x32]=0;ram[0x33]=1
        call(m,0x3561)
        m.p=entry_status
        call(m,0x2915)
        after_swap_registers=dict(A=m.a,X=m.x,Y=m.y,P=m.p,SP=m.sp)
        if scenario=='swap-death':call(m,0x373b)
    elif scenario=='own-death':
        ram[0x32]=0;call(m,0x373b)
    elif scenario=='same-player-level':ram[0x0310]=1
    # Seed the actual respawn entry independently: this guarantees that V=1
    # reaches the BIT-based setter, regardless of earlier original arithmetic.
    m.p=entry_status
    before=dict(flag=ram[0x40d5],speed=ram[0x24],pod=ram[0x33],presence=ram[0x32],entry_status=m.p)
    call(m,entry_address)
    after=dict(flag=ram[0x40d5],speed=ram[0x24],pod=ram[0x33],presence=ram[0x32],
               registers=dict(A=m.a,X=m.x,Y=m.y,P=m.p,SP=m.sp))
    # The new marker must not leak into a subsequent ordinary own-death.
    subsequent=None
    if patched and scenario.startswith('swap'):
        ram[0x32]=0;call(m,0x373b);next_flag=ram[0x40d5]
        call(m,0x14d2);subsequent=dict(flag_before=next_flag,flag_after=ram[0x40d5],speed=ram[0x24])
        assert subsequent==dict(flag_before=1,flag_after=0,speed=2)
    return dict(before=before,after=after,after_swap_registers=after_swap_registers,subsequent_own_death=subsequent)

def main():
    original=SOURCE.read_bytes();rows=[]
    for scenario in ('initial','own-death','same-player-level','swap-death','swap-completion'):
        for player in (0,1):
            for speed in (1,2,3,4):
                for pod in (0,1,2,3,4):
                    for preexisting_flag in (0,1):
                        before=run(scenario,speed,player,pod,False,preexisting_flag)
                        fixed=run(scenario,speed,player,pod,True,preexisting_flag)
                        expected=speed if scenario.startswith('swap') else 2
                        assert fixed['after']['speed']==expected and fixed['after']['flag']==0
                        assert fixed['after']['pod']==before['after']['pod'] and fixed['after']['presence']==before['after']['presence']
                        assert fixed['after']['registers']==before['after']['registers']
                        if not scenario.startswith('swap'):assert fixed['after']==before['after']
                        else:
                            assert fixed['before']['flag']==(0x81 if scenario=='swap-death' else 0x80)
                            assert fixed['after_swap_registers']==before['after_swap_registers']
                        rows.append(dict(scenario=scenario,current_player=player+1,incoming_speed=speed,pod=pod,preexisting_flag=preexisting_flag,original=before,fixed=fixed,expected_speed=expected))
    # Test all combinations of the live C/V/I entry flags, both the direct
    # respawn return and its actual caller. D=0 is the game's original mode.
    status_seeds=(0x20,0x21,0x24,0x25,0x60,0x61,0x64,0x65)
    status_cases=0
    for row in rows:
        for entry_status in status_seeds:
            for entry_address in (0x14d2,0x1310):
                arguments=(row['scenario'],row['incoming_speed'],row['current_player']-1,row['pod'])
                original_case=run(*arguments,False,row['preexisting_flag'],entry_status,entry_address)
                fixed_case=run(*arguments,True,row['preexisting_flag'],entry_status,entry_address)
                assert original_case['before']['entry_status']==fixed_case['before']['entry_status']==entry_status
                assert original_case['after']['registers']==fixed_case['after']['registers']
                assert original_case['after_swap_registers']==fixed_case['after_swap_registers']
                assert fixed_case['after']['speed']==row['expected_speed']
                assert fixed_case['after']['flag']==0
                if not row['scenario'].startswith('swap'):
                    assert original_case['after']==fixed_case['after']
                status_cases+=1
    report=dict(cases=len(rows),original200_case_matrix_extended_with_preexisting_flags_0_and_1=True,
                failures=0,helper_bytes=16,source=str(SOURCE),source_sha256=hashlib.sha256(original).hexdigest(),source_unchanged=SOURCE.read_bytes()==original,
                original_sites=[dict(address='$2915',expected_hex='eed540',replacement='JSR marker'),dict(address='$1507',expected_hex='a9028524',replacement='JSR speedsetter / NOP')],
                marker_hex=MARKER.hex(),speedsetter_hex=SETTER.hex(),production_addresses_assigned_by_parent=True,
                marker_address=f'${MARKER_ADDRESS:04x}',speedsetter_address=f'${SETTER_ADDRESS:04x}',production_files_not_modified=True,
                non_swap_output_registers_exact=True,swap_return_output_registers_exact=True,
                all_final_output_registers_exact=True,post_swap_own_death_restores_default=True,
                entry_status_matrix=dict(cases=status_cases,failures=0,seeds=[f'${s:02x}'for s in status_seeds],
                    direct_and_actual_caller_entries=['$14d2','$1310'],
                    flags_varied=['C','V','I'],decimal_flag=0,
                    respawn_entry_explicitly_seeded=True,all_final_output_registers_exact=True,
                    explanation='BIT modifies V, but unconditional SBC at $343f and later ADC at $3464 replace V before $14d2 and $1310 return.'),
                caveats=['Isolated original CPU paths only; native all-mode and raster qualification remains required.',
                         'Actual allocated addresses are exercised in stopped py65 memory only; no production source is patched by this test.'],rows=rows)
    (OUT/'swap-speed-marker-proof.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k]for k in ('cases','failures','helper_bytes','non_swap_output_registers_exact','post_swap_own_death_restores_default','source_unchanged')},indent=2))
if __name__=='__main__':main()
