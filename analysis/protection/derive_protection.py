"""Derive an audit from ORIGINAL RAM captures; never patch a game image.

The isolated flat-memory CPU fixture executes only a copy of the original
destructive RAM-wipe routine and stops before reset. It has no disk I/O.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path

from py65.devices.mpu6502 import MPU
from py65.disassembler import Disassembler

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SOURCE = ROOT / 'analysis/native/working-original-trace-01'
BEFORE = SOURCE / 'pc-a2c6-ram.bin'
AFTER = SOURCE / 'pc-a2c9-ram.bin'
DRIVE = SOURCE / 'pc-a2c9-drive8.bin'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def listing(raw, lo, hi):
    cpu = MPU(memory=list(raw))
    dis = Disassembler(cpu)
    out = []
    while lo <= hi:
        length, text = dis.instruction_at(lo)
        out.append(f'{lo:04x}  {raw[lo:lo+length].hex():8} {text}')
        lo += length
    return '\n'.join(out) + '\n'


class LoggedMemory(list):
    def __init__(self):
        super().__init__([0xa5] * 65536)
        self.writes = Counter()

    def __setitem__(self, address, value):
        if isinstance(address, int):
            self.writes[address] += 1
        super().__setitem__(address, value)


def main():
    before, after, drive = BEFORE.read_bytes(), AFTER.read_bytes(), DRIVE.read_bytes()
    assert len(before) == len(after) == 65536 and len(drive) == 2048
    assert before[0xa2c6:0xa2c9] == bytes.fromhex('207092')
    assert before[0x9270:0x9273] == bytes.fromhex('20e392')
    assert before[0x93b3] == 0x18 and after[0x93b3] == 0x38
    assert drive[0x400:0x500] == after[0x93b3:0x94b3]
    assert drive[0x600] == 1 and 0x22 <= drive[0x601] < 0x2d

    memory = LoggedMemory()
    memory[0x100:0x180] = before[0x928c:0x930c]
    cpu = MPU(memory=memory)
    cpu.pc = 0x100
    steps = 0
    executed = Counter()
    while cpu.pc != 0x144:
        if steps >= 1000000:
            raise RuntimeError('Wipe fixture exceeded bound')
        executed[cpu.pc] += 1
        cpu.step()
        steps += 1
    wiped = [a for a in range(0x200, 65536) if memory.writes[a]]
    assert wiped == list(range(0x200,0xfe00))
    assert all(memory[a] == 0 for a in wiped)
    assert not any(memory.writes[a] for a in range(0xfe00,65536))
    assert not executed[0x135]

    engine = bytearray(65536)
    engine_inputs = {}
    for name in ['game-stage1.prg','game-stage2.prg']:
        file = ROOT/'analysis/resource-extraction/side1-bootstrap'/name
        raw = file.read_bytes()
        address = int.from_bytes(raw[:2], 'little')
        engine[address:address+len(raw)-2] = raw[2:]
        engine_inputs[str(file.relative_to(ROOT))] = {
            'bytes':len(raw),'sha256':sha(raw),'load_address':f'{address:04x}'}
    assert engine[0x6cb6:0x6cc6] == bytes.fromhex('adbe2bc9a0f009ad96338d544f8d2733')
    assert engine[0x2bbe:0x2bc0] == bytes.fromhex('a003')
    assert engine[0x3396] == 0x32
    anti_tamper = []
    for opcode in [0xa0,0x60]:
        fixture = list(engine)
        fixture[0x2bbe] = opcode
        test = MPU(memory=fixture)
        test.pc = 0x6cb6
        instructions = 0
        while test.pc != 0x6cc6:
            test.step()
            instructions += 1
            assert instructions < 10
        expected = (0xcd,0x20) if opcode == 0xa0 else (0x32,0x32)
        assert (fixture[0x3327],fixture[0x4f54]) == expected
        anti_tamper.append({'isolated_fixture_only':True,
             'tested_opcode_at_2bbe':f'{opcode:02x}',
             'result_opcode_3327':f'{fixture[0x3327]:02x}',
             'result_opcode_4f54':f'{fixture[0x4f54]:02x}',
             'instructions':instructions,'cycles':test.processorCycles})
    life_guard = []
    assert engine[0x2897:0x28a6] == bytes.fromhex('ad0002d00aadd640c90590034c834f')
    for level, lives in [(0,3),(0,4),(0,5),(0,99),(1,99)]:
        fixture = list(engine)
        fixture[0x200] = level
        fixture[0x40d6] = lives
        test = MPU(memory=fixture)
        test.pc = 0x2897
        instructions = 0
        while test.pc not in [0x28a6,0x4f83]:
            test.step()
            instructions += 1
            assert instructions < 10
        expected_pc = 0x4f83 if level==0 and lives>=5 else 0x28a6
        assert test.pc == expected_pc
        life_guard.append({'isolated_fixture_only':True,'state_0200':level,
            'life_counter_40d6':lives,'continuation':f'{test.pc:04x}',
            'instructions':instructions,'cycles':test.processorCycles})
    stream_scan = []
    for side in ['side1-all','side2-all']:
        for file in sorted((ROOT/'analysis/resource-extraction'/side).glob('*.prg')):
            raw=file.read_bytes()
            address=int.from_bytes(raw[:2],'little')
            payload=raw[2:]
            candidates=[]
            for index in range(len(payload)-18):
                if (payload[index] in [0xad,0xbd,0xb9] and payload[index+3]==0xc9
                    and payload[index+4] in [0xa0,0xa5,0xa9,0xad,0xcd,0xce,0xea,0x20,0x60,0x4c,0xd0,0xf0,0x32]
                    and payload[index+5] in [0xf0,0xd0,0x90,0xb0]):
                    candidates.append({'address':f'{address+index:04x}',
                                       'bytes':payload[index:index+20].hex()})
            life_tests=[]
            for index in range(len(payload)-9):
                if (payload[index]==0xad and payload[index+1:index+3] in [b'\xd6\x40',b'\x05\x29']
                    and payload[index+3]==0xc9):
                    life_tests.append({'address':f'{address+index:04x}',
                                       'bytes':payload[index:index+16].hex()})
            stream_scan.append({'file':str(file.relative_to(ROOT)),
                 'bytes':len(raw),'sha256':sha(raw),
                 'opcode_like_compare_candidates':candidates,
                 'direct_life_counter_immediate_compare_candidates':life_tests})
    assert len(stream_scan)==28

    deltas = []
    start = None
    for index in range(65537):
        different = index < 65536 and before[index] != after[index]
        if different and start is None:
            start = index
        elif not different and start is not None:
            deltas.append({'start': f'{start:04x}', 'end': f'{index-1:04x}',
                           'before_hex':before[start:index].hex(),
                           'after_hex':after[start:index].hex()})
            start = None
    report = {
        'scope':'Original capture derivation only; isolated CPU fixture has no disk I/O',
        'inputs': {str(f.relative_to(ROOT)):{'bytes':len(raw),'sha256':sha(raw)}
                   for f,raw in [(BEFORE,before),(AFTER,after),(DRIVE,drive)]},
        'original_engine_inputs':engine_inputs,
        'anti_tamper_probe_6cb6':anti_tamper,
        'life_guard_2897':life_guard,
        'all_28_stream_bounded_pattern_scan':stream_scan,
        'pattern_scan_limitation':'Byte-pattern candidates only, not proof of complete reachable-code or hidden/packed-code coverage',
        'native_return_measurement_hex':drive[0x600:0x602].hex(),
        'native_return_registers_from_trace': next(e['registers'] for e in
             json.loads((SOURCE/'trace.json').read_text())['events'] if e['pc']=='a2c9'),
        'uploaded_mode_check_program_matches_drive_0400_04ff':True,
        'normal_return_ram_deltas':deltas,
        'ram_port_shadow_caveat':'RAM bank bytes0000/0001 are not the actual 6510 DDR/port; use native trace registers',
        'isolated_wipe_fixture':{
            'entry':'0100','stop_before_indirect_reset_jump':'0144',
            'instructions':steps,'cycles':cpu.processorCycles,
            'written_game_ram_start':'0200','written_game_ram_end':'fdff',
            'written_game_ram_bytes':len(wiped),'all_zero':True,
            'fe00_ffff_never_written':True,
            'dead_tail_0135_not_executed':True,
            'cpu_port_before_reset':memory[1], 'cpu_ddr_before_reset':memory[0]},
        'unclassified_retained_wrapper_copies': ['b752','cc03'],
        'actual_patches_applied':False,
        'inputs_unchanged':BEFORE.read_bytes()==before and AFTER.read_bytes()==after and DRIVE.read_bytes()==drive,
    }
    (HERE/'derivation.json').write_text(json.dumps(report,indent=2)+'\n')
    (HERE/'host-original.txt').write_text(listing(before,0x9270,0x93b2))
    (HERE/'drive-original.txt').write_text(listing(drive+bytes(65536-len(drive)),0x400,0x4a2))
    (HERE/'engine-anti-tamper-original.txt').write_text(listing(engine,0x6cb3,0x6ccb))
    (HERE/'engine-life-guard-original.txt').write_text(listing(engine,0x2897,0x28ac))
    print(json.dumps(report['isolated_wipe_fixture'],indent=2))


if __name__=='__main__':
    main()
