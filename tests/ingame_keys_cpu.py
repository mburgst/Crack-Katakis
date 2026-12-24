"""CPU fixture: emitted switch code against a CIA matrix model with both joysticks.

Covers what VICE's monitor cannot feed (control port 1): every joystick position on
either port, alone and with a switch key held, must toggle exactly what was pressed.
"""
from pathlib import Path
import re
from py65.devices.mpu6502 import MPU
import os
VER = os.environ.get('KATAKIS_VERSION', 'v046')   # build folder suffix, e.g. v047
ROOT = Path(__file__).resolve().parents[1]
RAW = (ROOT/f'build/frontend-{VER}/frontend.bin').read_bytes()
SYM = {m[1]: int(m[2], 16) for m in re.finditer(r'^(\w+)\s+([0-9a-f]{4})\s', (ROOT/f'build/frontend-{VER}/frontend.sym').read_text(), re.M)}
HOME = SYM['KeysTarget']
HELPER = bytes.fromhex('aa290249028d44088a60')   # $0b1d, as installed by build_game_v046.py
LOW = (ROOT/f'build/game-{VER}/trainer-resident.prg').read_bytes()[2:]
KEYS = {'ARROW': (7, 1), 'F1': (0, 4), 'F3': (0, 5), 'F5': (0, 6), '2': (7, 3), '3': (1, 0), '4': (1, 3)}
OPS = {0x36af: 0xce, 0x36d7: 0xce, 0x3717: 0xce, 0x3499: 0xa9, 0x2cd9: 0xce}


class Memory(list):
    joy1 = joy2 = 0; keys = ()
    def __getitem__(self, a):
        if a == 0xdc01:
            rows = super().__getitem__(0xdc00) & (255 ^ self.joy2)
            value = 255 ^ self.joy1
            for k in self.keys:
                row, col = KEYS[k]
                if not rows >> row & 1: value &= 255 ^ (1 << col)
            return value
        if a == 0xdc00: return super().__getitem__(a) & (255 ^ self.joy2)
        return super().__getitem__(a)


def machine():
    m = Memory([0]*65536); m[0xc000:0xc000+len(RAW)] = list(RAW)
    for a, x in OPS.items(): m[a] = x
    m[0xdc00] = 0x7f; m[0x2ea3] = 0x80
    m[0xb1d:0xb1d+len(HELPER)] = list(HELPER); m[0x827:0x827+len(LOW)-14] = list(LOW[14:]); m[0xbfd] = 0x60
    core = (ROOT/f'build/game-{VER}/resources/02-game-core-low.prg').read_bytes()[2:]
    assert core[0xb1d-0x899:0xb27-0x899] == HELPER
    cpu = MPU(memory=m); call(cpu, SYM['InstallKeys'])
    assert m[0x108b:0x108e] == [0x20, HOME & 255, HOME >> 8] and m[0xf61:0xf64] == [0x20, 0x27, 0x08]
    return cpu


def call(cpu, entry):
    cpu.stPushWord(0xfffe); cpu.pc = entry; start = cpu.processorCycles
    while cpu.pc != 0xffff: cpu.step()
    return cpu.processorCycles-start


def poll(cpu, keys=(), joy1=0, joy2=0):
    m = cpu.memory; m.keys, m.joy1, m.joy2 = keys, joy1, joy2
    n = call(cpu, HOME)
    assert cpu.a == 0x80 and cpu.p & 0x80, 'displaced LDA $2ea3 flags'
    assert list.__getitem__(m, 0xdc00) == 0x7f, 'row select restored without stick bits'
    return n


def state(m): return [m[0x65f3+i] for i in range(3)]


worst = 0
for port in (1, 2):
    for joy in range(32):
        a = dict(joy1=joy) if port == 1 else dict(joy2=joy)
        cpu = machine(); m = cpu.memory
        for _ in range(3): poll(cpu, **a); poll(cpu)
        assert state(m) == [0, 0, 0] and not m[0x65fa], (port, joy)
        for index, key in enumerate('234'):
            for want in (1, 0):
                seq = [{}, a, {}, a, a, {}, a]
                for s in seq: worst = max(worst, poll(cpu, keys=(key,), **s))
                assert m[0x65f3+index] == want, (port, joy, key)
                poll(cpu, **a); poll(cpu)
                assert m[0x65f3+index] == want
                ops = [m[x] for x in OPS]
                on = state(m); exp = [0xad if on[0] else 0xce]*3+[0x60 if on[1] else 0xa9, 0xad if on[2] else 0xce]
                assert ops == exp, (ops, exp)
        for _ in range(20): poll(cpu)
        assert m[0xd020] == 0


def scan(cpu, keys=(), joy1=0, joy2=0):
    """Both per-frame routines; returns which one-shot trainer ran (skip, boss, nuke)."""
    m = cpu.memory; poll(cpu, keys, joy1, joy2)
    cpu.stPushWord(0xfffe); cpu.pc = 0x827; ran = []
    while cpu.pc != 0xffff:
        if cpu.pc in (0xbfd, 0x861, 0x870): ran.append({0xbfd: 'ARROW', 0x861: 'F3', 0x870: 'F5'}[cpu.pc])
        cpu.step()
    assert list.__getitem__(m, 0xdc00) == 0x7f
    return ran


for port in (1, 2):
    for joy in range(32):
        a = dict(joy1=joy) if port == 1 else dict(joy2=joy)
        cpu = machine(); got = []
        for s in (a, {}, a, a, {}): got += scan(cpu, **s)
        assert not got, ('stick alone', port, joy, got)
        for key in ('ARROW', 'F1', 'F3', 'F5'):
            cpu = machine(); scan(cpu); got = scan(cpu, (key,)) + scan(cpu, (key,))
            assert got == ([] if key == 'F1' else [key]), (key, got)
        cpu = machine(); scan(cpu); got = scan(cpu, ('ARROW',))
        for s in (a, {}, a, a, {}, a): got += scan(cpu, ('ARROW',), **s)
        assert got.count('ARROW') == 1, ('arrow held, stick moves', port, joy, got)
        for _ in range(3): got += scan(cpu)
        assert got.count('ARROW') == 1
print('PASS: left arrow skips once per press on all stick positions, F1 does nothing')
print('PASS: 2 ports x 32 positions x 3 keys; worst case', worst, 'cycles; idle', poll(machine()), 'cycles')
