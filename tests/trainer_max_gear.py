"""Original-only static frontend max-upgrade derivation and CPU fixtures."""
from pathlib import Path
import hashlib
import json
from py65.devices.mpu6502 import MPU

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg'
OUT=ROOT/'analysis/trainers'
RAW=SOURCE.read_bytes()
SHA256='ef77bf0b4d14a34a310fe4654d23cf3ede58459b205cb9f8cbab2edb8c14a99f'
MASTER=0x65f2
OPTION=0x65f8

# No new code residency: only original instructions/default data are changed.
# The disposable frontend performs both direct writes before the first startup
# after loading original LowCore; retained-LowCore repeat games are separately
# covered by trainer_gear_gates.py without reapplying those writes.
PATCHES=[
    (0x08cd,'8d1a22','ad1a22','retain frontend-initialized maximum missile level'),
    (0x08d0,'8d152d','8e152d','clear shield progress with X=0 independently of A'),
    (0x08d3,'8d0f2d','ad0f2d','retain frontend-initialized maximum shield level'),
    (0x08d7,'d3','01','maximum missile control default'),
    (0x1507,'a9028524','a9048524','maximum speed on every spawn; supersedes qualified speed/Keep JSR'),
    (0x1524,'a532f03eadd540d005ad','a90485332061354c3d15','force pod type4 and rebuild original cache'),
    (0x1c30,'c624','a524','retain maximum speed on slowdown pickups'),
    (0x42b2,'c4c407010000','d3d301281200','maximum main-weapon initialization'),
]
DEFAULT_ORIGINAL='00000000020200000000c4c4c4c4070701010000000000000000d3d39a9a4c4c3a3a'
DEFAULT_MAX=bytes([
    1,1, 4,4, 4,4, 0x12,0x12, 0,0, 0xd3,0xd3, 0xd3,0xd3,
    1,1, 0x28,0x28, 3,3, 0,0, 2,2, 0,0, 1,1, 0x9a,0x9a, 0x4c,0x4c,0x3a,0x3a])
PATCHES.append((0x4059,DEFAULT_ORIGINAL,DEFAULT_MAX.hex(),'maximum per-player inventory defaults'))
DIRECT_WRITES={0x221a:2,0x2d0f:3}
CURRENT_VARIANTS={0x1507:['a9028524','20b964ea'],
                  0x1524:['a532f03eadd540d005ad','add5400d1003f03aa533']}


def memory():
    assert hashlib.sha256(RAW).hexdigest()==SHA256
    load=int.from_bytes(RAW[:2],'little');ram=[0]*65536
    ram[load:load+len(RAW)-2]=RAW[2:]
    return ram


def apply(ram):
    if not (ram[MASTER] and ram[OPTION]):return False
    for address,expected,replacement,_ in PATCHES:
        old=bytes.fromhex(expected);new=bytes.fromhex(replacement)
        assert len(old)==len(new)
        current=bytes(ram[address:address+len(old)])
        assert current.hex() in CURRENT_VARIANTS.get(address,[expected]),(hex(address),current.hex())
        ram[address:address+len(new)]=new
    for address,value in DIRECT_WRITES.items():ram[address]=value
    return True


def execute(m,stops):
    for count in range(12000):
        if m.pc in stops:return count
        m.step()
    raise AssertionError(f'Did not reach fixture stop: ${m.pc:04x}')


def call(m,address):
    m.pc=address;m.sp=0xfd;m.memory[0x1fe:0x200]=[0xff,5]
    execute(m,{0x0600})


def gear(ram):
    return dict(speed=ram[0x24],pod_presence=ram[0x32],pod_type=ram[0x33],
                main_level=ram[0x4277],main_sprite=ram[0x4273],main_previous_sprite=ram[0x4274],
                main_colour=ram[0x4275],main_damage=ram[0x4276],shield_level=ram[0x2d0f],
                shield_progress=ram[0x2d15],missile_level=ram[0x221a],missile_progress=ram[0x221b],
                missile_rate=ram[0x221f],shield_active=ram[0x2d16],shield_duration=ram[0x2d13])


def assert_max(ram):
    state=gear(ram)
    for key,value in dict(speed=4,pod_presence=1,pod_type=4,main_level=0x12,
                          main_sprite=0xd3,main_colour=1,main_damage=0x28,
                          shield_level=3,missile_level=2,missile_rate=1).items():
        assert state[key]==value,(key,state)
    assert ram[0x361e:0x3624]==[ram[address+4]for address in (0x3600,0x3605,0x360a,0x360f,0x3614,0x3619)]
    return state


def new_game(mode,status=0x20,qualified_cache_fix=False,keep=False):
    ram=memory();ram[MASTER]=ram[OPTION]=1
    if qualified_cache_fix:
        assert bytes(ram[0x1536:0x1538])==bytes.fromhex('d005')
        ram[0x1537]=2
    if keep:
        assert bytes(ram[0x34a3:0x34a6]).hex()=='ad7742'
        ram[0x34a3:0x34a6]=bytes.fromhex('4c0235')
        ram[0x1507:0x150b]=bytes.fromhex('20b964ea')
        ram[0x64b9:0x64c3]=bytes.fromhex('add540d004a902852460')
        assert bytes(ram[0x1524:0x1532]).hex()=='a532f03eadd540d005ad1003f034'
        ram[0x1524:0x1532]=bytes.fromhex('add5400d1003f03aa533f036eaea')
    apply(ram)
    # Stale progress and active effects demonstrate original startup still clears
    # upgrade progress; active shield is intentionally not granted by max levels.
    ram[0x221b]=5;ram[0x2d15]=6
    m=MPU(memory=ram);m.p=status
    ram[0x2ea3]=mode
    if mode:call(m,0x2adf)
    m.x=5;m.pc=0x08a1
    execute(m,{0x08b5})
    assert ram[0x4273:0x4279]==list(bytes.fromhex('d3d301281200'))
    m.a=0;m.x=0;m.pc=0x08ca
    execute(m,{0x08db})
    assert m.x==0 and ram[0x221b]==ram[0x2d15]==0
    assert ram[0x221a]==2 and ram[0x2d0f]==3 and ram[0x221f]==1
    call(m,0x158f)
    call(m,0x14d2)
    assert_max(ram)
    assert ram[0x2d16]==0
    return m,ram


def verify_gate():
    cases=0
    for master in (0,1,0x80):
        for option in (0,1,0x80):
            ram=memory();ram[MASTER]=master;ram[OPTION]=option;before=ram.copy()
            changed=apply(ram)
            assert changed==bool(master and option)
            if not changed:assert ram==before
            cases+=1
    return dict(cases=cases,failures=0,either_flag_off_no_byte_or_state_changes=True)


def verify_spawn_death_and_swap():
    rows=[]
    for mode in (0,1,0x80):
        for status in (0x20,0x61):
            for cache_fix in (False,True):
                for keep in (False,True):
                    m,ram=new_game(mode,status,cache_fix,keep)
                    for phase in ('initial','own-death','same-player-level','swap-death','swap-completion'):
                        if phase.startswith('swap') and mode!=1:continue
                        if phase=='own-death':
                            m.pc=0x3499
                            execute(m,{0x355c})
                            assert ram[0x4277]==0x12 and ram[0x2d0f]==3 and ram[0x221a]==2
                            assert ram[0x32]==0 and ram[0x2d16]==0
                            call(m,0x373b)
                        elif phase=='same-player-level':ram[0x0310]=1
                        elif phase.startswith('swap'):
                            ram[0x40d2]^=1;ram[0x40d6]=ram[0x2905]=3
                            call(m,0x2915)
                            if phase=='swap-death':call(m,0x373b)
                        call(m,0x14d2)
                        state=assert_max(ram)
                        assert ram[0x40d5]==ram[0x0310]==0
                        rows.append(dict(mode=mode,entry_status=f'${status:02x}',qualified_cache_fix=cache_fix,
                                         keep_gear_also_enabled=keep,phase=phase,gear=state,death_or_level_flags_cleared=True))
    return dict(cases=len(rows),failures=0,rows=rows,
                main_shield_missile_caps_naturally_survive_original_death=True,
                shield_activation_and_duration_not_granted_or_frozen=True)


def verify_pickup_caps():
    rows=[]
    for mode in (0,1,0x80):
        for status in (0x20,0x61):
            for kind,entry,a,colour in (
                ('speed-up',0x1c1f,0,8),('slowdown',0x1c1f,0,2),
                ('pod',0x1c40,0,2),('main-weapon',0x1d1a,2,2),
                ('shield',0x1d98,6,6),('missile',0x1e02,5,5)):
                m,ram=new_game(mode,status)
                m.x=0;m.a=a;ram[0xbe]=colour;ram[0x056e]=1;m.pc=entry
                oracle_ram=ram.copy();oracle_ram[0x1c30:0x1c32]=bytes.fromhex('c624')
                oracle=MPU(memory=oracle_ram)
                for register in ('a','x','y','p','sp','pc'):setattr(oracle,register,getattr(m,register))
                execute(m,{0x1e7a})
                execute(oracle,{0x1e7a})
                assert all(getattr(m,r)==getattr(oracle,r)for r in ('a','x','y','p','sp','pc'))
                assert oracle_ram[0x24]==(3 if kind=='slowdown'else 4)
                oracle_ram[0x24]=ram[0x24]
                oracle_ram[0x1c30:0x1c32]=ram[0x1c30:0x1c32]
                assert ram==oracle_ram
                state=assert_max(ram)
                if kind=='shield':assert ram[0x2d16]==1 and ram[0x2d13]==0xd3
                rows.append(dict(mode=mode,entry_status=f'${status:02x}',pickup=kind,gear=state,
                                 original_pickup_tail_reached=True))
    return dict(cases=len(rows),failures=0,rows=rows,
                original_caps_prevent_main_pod_shield_missile_overflow=True,
                original_pickup_registers_and_other_state_exact=True,
                speed_slowdown_intentionally_suppressed=True,
                pod_colour_selection_and_shield_pickup_effects_still_execute=True)


def main():
    report=dict(source=str(SOURCE),source_sha256=SHA256,
                option_flag='$65f8',master_flag='$65f2',semantics='Maximum upgrade levels at new game and every spawn; speed slowdown suppressed; shield remains a timed pickup effect.',
                patch_manifest=[dict(address=f'${a:04x}',phase='frontend before original low-core startup; after Keep composition',
                                     original_expected_hex=e,current_expected_variants=CURRENT_VARIANTS.get(a,[e]),
                                     replacement_hex=r,reason=reason)for a,e,r,reason in PATCHES],
                frontend_direct_state_writes=[dict(address=f'${a:04x}',value=value)for a,value in DIRECT_WRITES.items()],
                no_new_resident_helper_or_ram=True,old_zp_backup_08db_08e2_not_touched=True,
                gate=verify_gate(),spawn_death_and_swap=verify_spawn_death_and_swap(),pickup_caps=verify_pickup_caps(),
                integration_conflicts=[
                    '$1507..$150a optional speed/Keep JSR must be overridden by LDA#4/STA$24, not blindly overlaid at its operand.',
                    '$1524..$1531 Keep pod gate is superseded by max pod initialization; merge expected originals before applying.',
                    '$1536 qualified pod-cache fix remains unmodified but is bypassed by the max option explicit JSR$3561.',
                    'Perform both direct state writes before first startup after loading original LowCore; reapply if LowCore data is reloaded.'],
                source_unchanged=SOURCE.read_bytes()==RAW,production_source_not_modified=True,
                limitations=['Original isolated CPU paths; integrated native frontend/gameplay/raster qualification remains required.',
                             'Max levels do not grant permanent blue shield immunity; the shield pickup/timer retains original behavior.'])
    assert report['source_unchanged']
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'max-gear-proof.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(gate_cases=report['gate']['cases'],spawn_cases=report['spawn_death_and_swap']['cases'],
                         pickup_cases=report['pickup_caps']['cases'],source_unchanged=report['source_unchanged']),indent=2))


if __name__=='__main__':main()
