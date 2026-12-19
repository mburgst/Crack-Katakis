"""Original-only CPU fixtures for static trainer patches and start-level setup.

All patches are applied to private stopped py65 memory. No game resource or
production runtime source is modified. Run from any working directory.
"""
from pathlib import Path
import hashlib
import json
from py65.devices.mpu6502 import MPU

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'analysis/resource-extraction/side1-bootstrap/game-stage2.prg'
OUT = ROOT / 'analysis/trainers'
RAW = SOURCE.read_bytes()
SOURCE_SHA256 = 'ef77bf0b4d14a34a310fe4654d23cf3ede58459b205cb9f8cbab2edb8c14a99f'
PATCHES = {
    0x36af: ('ced640', 'add640'),
    0x36d7: ('ce0529', 'ad0529'),
    0x3717: ('ced640', 'add640'),
    0x3499: ('a9', '60'),
    0x2cd9: ('ce132d', 'ad132d'),
}


def memory():
    assert hashlib.sha256(RAW).hexdigest() == SOURCE_SHA256
    load = int.from_bytes(RAW[:2], 'little')
    ram = [0] * 65536
    ram[load:load + len(RAW) - 2] = RAW[2:]
    for address, (expected, _) in PATCHES.items():
        assert bytes(ram[address:address + len(bytes.fromhex(expected))]).hex() == expected
    return ram


def patch(ram, address):
    expected, replacement = PATCHES[address]
    assert bytes(ram[address:address + len(bytes.fromhex(expected))]).hex() == expected
    ram[address:address + len(bytes.fromhex(replacement))] = bytes.fromhex(replacement)


def registers(m):
    return dict(A=m.a, X=m.x, Y=m.y, P=m.p, SP=m.sp)


def prepare(m, address):
    m.pc = address
    m.sp = 0xfd
    m.memory[0x1fe] = 0xff
    m.memory[0x1ff] = 0x05


def execute(m, stops):
    for count in range(10000):
        if m.pc in stops:
            return count
        m.step()
    raise AssertionError(f'Path failed to stop: ${m.pc:04x}')


def call(m, address):
    prepare(m, address)
    execute(m, {0x0600})


def life_case(mode, player, lives, other_lives, status, patched):
    ram = memory()
    m = MPU(memory=ram)
    m.p = status
    m.a = 0x5a
    m.x = 0x12
    m.y = 0x34
    ram[0x2ea3] = mode
    ram[0x40d2] = player
    ram[0x40d6] = lives if player == 0 or mode != 1 else other_lives
    ram[0x2905] = lives if player == 1 and mode == 1 else other_lives
    ram[0x40d3] = int(mode == 1 and player == 1 and other_lives == 0)
    ram[0x40d4] = int(mode == 1 and player == 0 and other_lives == 0)
    ram[0xcc17] = 1
    ram[0xcc18] = 2
    if patched:
        for address in (0x36af, 0x36d7, 0x3717):
            patch(ram, address)
    prepare(m, 0x3697)
    execute(m, {0x373b, 0x63f8})
    return m, ram


def verify_lives():
    count = 0
    for mode, players in ((0, (0,)), (0x80, (0,)), (1, (0, 1))):
        for player in players:
            for lives in range(256):
                for other_lives in (0, 3):
                    for status in (0x20, 0x61):
                        fixed, ram = life_case(mode, player, lives, other_lives, status, True)
                        # Original DEC with input L+1 produces retained result L.
                        oracle, oracle_ram = life_case(mode, player, (lives + 1) & 255, other_lives, status, False)
                        assert fixed.pc == oracle.pc and registers(fixed) == registers(oracle)
                        for address in (0x36af, 0x36d7, 0x3717):
                            oracle_ram[address] = ram[address]
                        assert ram == oracle_ram
                        assert ram[0x2905 if mode == 1 and player == 1 else 0x40d6] == lives
                        if lives:
                            assert fixed.pc == 0x373b
                        count += 1
    # At each patch instruction, LDA intentionally changes A; N/Z and C/V/I
    # match DEC's retained-result oracle. Subsequent original code consumes
    # only N/Z before overwriting A, as proved by the complete paths above.
    instruction_cases = 0
    for address in (0x36af, 0x36d7, 0x3717):
        for value in range(256):
            ram = memory()
            patch(ram, address)
            target = ram[address + 1] | ram[address + 2] << 8
            ram[target] = value
            m = MPU(memory=ram)
            m.pc = address
            m.p = 0x61
            m.a = 0x5a
            m.step()
            assert m.a == value and ram[target] == value
            assert m.p & 0x7d == 0x61  # C/V/I/D/B/U unchanged, Z/N tested below.
            assert bool(m.p & 2) == (value == 0)
            assert bool(m.p & 0x80) == bool(value & 0x80)
            instruction_cases += 1
    return dict(path_cases=count, instruction_cases=instruction_cases, failures=0,
                final_branch_and_registers_match_retained_life_original_oracle=True,
                zero_lives_not_resurrected=True, all_byte_values_tested=True)


PROTECTED = (0x2d16, 0x0239, 0x4273, 0x4274, 0x4275, 0x4276, 0x4277,
             0x4278, 0x2d15, 0x221b, 0x44fe, 0x44ff, 0x103e, 0x103f,
             0x32, 0x38aa, 0x0236)


def collision_case(kind, status, patched):
    ram = memory()
    ram[0x4277] = 5
    ram[0x4278] = 1
    ram[0x2d15] = 2
    ram[0x221b] = 2
    ram[0x32] = 4
    ram[0x0239] = ram[0x0236] = ram[0x38aa] = 0
    ram[0x25] = 110
    ram[0x27] = 120
    ram[0x2b] = 140
    ram[0x2d16] = 0
    m = MPU(memory=ram)
    m.p = status
    m.a, m.x, m.y = 0x5a, 0x12, 0x34
    if kind == 'direct-common-entry':
        entry = 0x3499
    elif kind == 'scenery':
        entry = 0x2bb9
        ram[0x2d], ram[0x2e] = 0, 0x90
        ram[0x9003] = 0x20
        ram[0x8d87 + 0x20] = 1
    elif kind == 'enemy-or-projectile-dispatch':
        entry = 0x1c05
        m.x = 0
        ram[0xaf] = 0x40
    elif kind == 'boss-body':
        entry = 0x5d94
        ram[0xd006] = 100
        ram[0x04c4] = 140
        ram[0x5b9b] = 2
        ram[0x5b9e] = 0
        ram[0x5bb0] = 8
    else:
        raise AssertionError(kind)
    if patched:
        patch(ram, 0x3499)
    prepare(m, entry)
    if patched:
        execute(m, {0x0600})
    else:
        execute(m, {0x3499})
    return m, ram


def verify_immunity():
    rows = []
    for kind in ('direct-common-entry', 'scenery', 'enemy-or-projectile-dispatch', 'boss-body'):
        for status in (0x20, 0x61, 0xe5):
            control, control_ram = collision_case(kind, status, False)
            fixed, fixed_ram = collision_case(kind, status, True)
            assert fixed.sp == 0xff and control.sp == 0xfd
            assert {k:v for k,v in registers(control).items() if k != 'SP'} == {k:v for k,v in registers(fixed).items() if k != 'SP'}
            assert [control_ram[a] for a in PROTECTED] == [fixed_ram[a] for a in PROTECTED]
            # Positive control executes the original death commitment, stopping
            # before the tail into external level sound code at $6806.
            execute(control, {0x355c})
            assert control_ram[0x0239] == 3 and control_ram[0x0236] == 1
            assert control_ram[0x32] == 0 and control_ram[0x38aa] == 0x0c
            assert fixed_ram[0x0239] == fixed_ram[0x0236] == fixed_ram[0x38aa] == 0
            assert fixed_ram[0x32] == 4
            rows.append(dict(path=kind,entry_status=f'${status:02x}',stack_balanced=True,
                             common_entry_registers_preserved=True,original_death_positive_control=True))
    return dict(cases=len(rows),failures=0,rows=rows,
                semantics='Suppresses the mapped common collision death commitment before upgrade loss; does not freeze timers or grant a shield.')


def shield_case(duration, divider, animation, status, patched):
    ram = memory()
    ram[0x2d13], ram[0x2d14], ram[0x2d0e], ram[0x2d16] = duration, divider, animation, 1
    if patched:
        patch(ram, 0x2cd9)
    m = MPU(memory=ram)
    m.p = status
    call(m, 0x2cb9)
    return m, ram


def verify_shield():
    ticking = 0
    for duration in range(1,256):
        for animation in (0,1,16,17):
            for status in (0x20,0x61):
                fixed,ram = shield_case(duration,1,animation,status,True)
                oracle,oracle_ram = shield_case((duration + 1) & 255,1,animation,status,False)
                oracle_ram[0x2cd9] = ram[0x2cd9]
                assert ram == oracle_ram and registers(fixed) == registers(oracle)
                assert ram[0x2d13] == duration and ram[0x2d16] == 1
                ticking += 1
    idle = 0
    for divider in (0,2,255):
        for duration in (0,1,26,27,255):
            fixed,ram = shield_case(duration,divider,17,0x61,True)
            original,original_ram = shield_case(duration,divider,17,0x61,False)
            original_ram[0x2cd9] = ram[0x2cd9]
            assert ram == original_ram and registers(fixed) == registers(original)
            idle += 1
    _,expired = shield_case(1,1,0,0x20,False)
    assert expired[0x2d16] == 0 and expired[0x2d13] == 0
    _,zero = shield_case(0,1,0,0x20,True)
    assert zero[0x2d16] == 0  # No grant/resurrection when no positive duration exists.
    return dict(ticking_cases=ticking,non_tick_cases=idle,failures=0,
                final_registers_and_memory_match_original_retained_timer_oracle=True,
                requires_positive_active_shield_duration=True,zero_duration_still_expires=True,
                animation_and_warning_threshold_behavior_retained=True)


def verify_start_level():
    rows=[]
    for mode in (0,1,0x80):
        for level in range(12):
            ram=memory();m=MPU(memory=ram);m.p=0x61
            ram[0x2ea3]=mode
            if mode:
                call(m,0x2adf)
                assert ram[0x2b09:0x2b0b] == [0xc4,0xc4]
            # $0700 is a fixture-only temporary helper, not a residency claim.
            assert bytes(ram[0x08e5:0x08e8]).hex() == '8e0002'
            ram[0x08e5:0x08e8]=bytes.fromhex('200007')
            ram[0x0700:0x0706]=[0xa9,level,0x8d,0,2,0x60]
            m.x=0;m.pc=0x08e3
            execute(m,{0x08f0})
            assert ram[0x0200]==level and ram[0x0310]==ram[0x9d]==0
            assert m.x==0 and m.a==0x32 and m.p==0x61
            call(m,0x1677)
            assert ram[0x0220]==ram[0x13ee+level]
            assert ram[0x021e]==ram[0x13fa+level]
            assert ram[0x021f]==ram[0x1406+level]
            if mode==1:
                # The original alternation shares $0200; ship appearance pairs
                # are initialized from the original defaults and must remain so.
                ram[0x4273:0x4279]=ram[0x42b2:0x42b8]
                ram[0x40d6]=ram[0x2905]=3
                for current in (1,0):
                    ram[0x40d2]=current
                    call(m,0x2915)
                    assert ram[0x0200]==level
                assert ram[0x2b09:0x2b0b]==[0xc4,0xc4]
            rows.append(dict(mode=mode,level_index=level,global_level=ram[0x0200],
                             p2_initialization_used=bool(mode),ship_appearance_pair_unmodified=True))
    return dict(cases=len(rows),failures=0,rows=rows,
                candidate_hook=dict(address='$08e5',expected_hex='8e0002',replacement='JSR allocated_frontend_level_initializer',
                    helper='LDA #selected_level / STA $0200 / RTS',helper_bytes=6,
                    helper_fixture_address_only='$0700',production_address_not_assigned=True),
                level_is_shared_global_0200=True,pair_2b09_2b0a_is_ship_appearance_4274=True,
                pair_default_source='$4065/$4066',pair_default_hex='c4c4')


def main():
    report=dict(source=str(SOURCE),source_sha256=SOURCE_SHA256,
                patch_manifest=[dict(address=f'${a:04x}',expected_hex=e,replacement_hex=r)for a,(e,r) in PATCHES.items()],
                infinite_lives=verify_lives(),collision_immunity=verify_immunity(),
                unlimited_shield=verify_shield(),start_level=verify_start_level(),
                source_unchanged=SOURCE.read_bytes()==RAW,
                production_source_not_modified=True,
                limitations=['Isolated CPU paths and original expected bytes; native frontend/trainer/gameplay/raster qualification remains required.',
                             'The sound-code tail is not executed by the collision positive control.'])
    assert report['source_unchanged']
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'trainer-original-patches-proof.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('patch_manifest','collision_immunity','start_level')},indent=2))


if __name__=='__main__':
    main()
