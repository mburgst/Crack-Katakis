"""CPU proof of emitted original-derived ending input bytes.

This checks the final input phase, not the ending's audiovisual timing.
Native PAL/NTSC and cached-menu transition qualification remains separate.
"""
from pathlib import Path
import hashlib
import json
import struct
import sys

from py65.devices.mpu6502 import MPU

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/fixes'))
import ending_controls as patch


class Memory(list):
    def __init__(self):
        super().__init__([0] * 65536)
        self.pa = self.pb = 255
        self.writes = []
        self.track = False

    def __getitem__(self, address):
        if address == 0xdc00:
            return self.pa
        if address == 0xdc01:
            return self.pb
        return list.__getitem__(self, address)

    def __setitem__(self, address, value):
        if self.track and isinstance(address, int):
            self.writes.append((address, value))
        list.__setitem__(self, address, value)


def physical_ports(key=None, joy1=0, joy2=0):
    # PRA7F/PRB00/DDRAFF/DDRB00: ordinary single-key passive switch model.
    # Joystick masks have active-high up/down/left/right/fire bits0..4.
    low = {7}
    low.update(8 + bit for bit in range(5) if joy1 & (1 << bit))
    low.update(bit for bit in range(5) if joy2 & (1 << bit))
    if key:
        a, b = key[0], 8 + key[1]
        if a in low or b in low:
            low.update((a, b))
    pa = sum(1 << bit for bit in range(8) if bit not in low)
    pb = sum(1 << bit for bit in range(8) if 8 + bit not in low)
    return pa, pb


original = (ROOT / 'analysis/resource-extraction/side2-all/resource-t17-s12.prg').read_bytes()
accepted = (ROOT / 'build/frozen-intro-controls-v041-final/resources/1B-ending.prg').read_bytes()
recipe = patch.build_patches(original, accepted)
changed = bytearray(accepted)
allowed_offsets = set()
for row in recipe['patches']:
    at = 2 + row['address'] - patch.SOURCE_BASE
    assert changed[at:at + row['bytes']].hex() == row['before_hex']
    changed[at:at + row['bytes']] = bytes.fromhex(row['after_hex'])
    allowed_offsets.update(range(at, at + row['bytes']))
assert all(a == b or at in allowed_offsets for at, (a, b) in enumerate(zip(accepted, changed)))
assert len(changed) == len(accepted)

mem = Memory()
mem[patch.SOURCE_BASE:patch.SOURCE_BASE + len(changed) - 2] = changed[2:]
mem[0xdc02:0xdc04] = [255, 0]
cpu = MPU(memory=mem)
mem.track = True
cases = 0
cycles = set()
flags_mask = cpu.CARRY | cpu.INTERRUPT | cpu.DECIMAL | cpu.OVERFLOW


def run(pa, pb, status=0x25, start=None):
    global cases
    mem.pa, mem.pb = pa, pb
    cpu.pc = patch.POLL if start is None else start
    cpu.a, cpu.x, cpu.y, cpu.sp, cpu.p = 0xa5, pa, pb, 0xf9, status
    mem.writes.clear()
    initial_cycles = cpu.processorCycles
    for step in range(30):
        cpu.step()
        if cpu.pc == 0x83b2 or (cpu.pc == patch.POLL and (start is None or step > 1)):
            break
    else:
        raise AssertionError('Poll never returned')
    expected = not (pa & pb & 16)
    assert (cpu.pc == 0x83b2) == expected
    assert cpu.a == (0 if expected else 16) and bool(cpu.p & cpu.ZERO) == expected
    assert cpu.x == pa and cpu.y == pb and cpu.sp == 0xf9
    assert cpu.p & flags_mask == status & flags_mask
    assert all(0x100 <= a < 0x200 for a, v in mem.writes), mem.writes
    assert mem[0xdc02:0xdc04] == [255, 0]
    if start is None:
        cycles.add(cpu.processorCycles - initial_cycles)
    cases += 1
    return expected


for pa in range(256):
    for pb in range(256):
        run(pa, pb)

for bits in range(16):
    status = 0x20 | sum(mask for index, mask in enumerate((1, 4, 8, 64)) if bits & (1 << index))
    for pa, pb in ((127, 255), (111, 255), (127, 239), (111, 239)):
        run(pa, pb, status)

single_keys = []
for row in range(8):
    for column in range(8):
        result = run(*physical_ports((row, column)))
        assert result == ((row, column) == (7, 4))
        single_keys.append(dict(row=row, column=column, exit=result))

directions = []
for port in (1, 2):
    for mask in range(16):
        assert not run(*physical_ports(joy1=mask if port == 1 else 0, joy2=mask if port == 2 else 0))
        directions.append(dict(port=port, mask=mask, exit=False))

held_cases = []
for control, key, joy1, joy2 in (
        ('Space', (7, 4), 0, 0), ('port1_fire', None, 16, 0),
        ('port2_fire', None, 0, 16), ('both_fire', None, 16, 16)):
    # Enter via the original final SEI/JMP with the control already held.
    # Original level-triggered semantics must remain; no new release guard.
    assert run(*physical_ports(key, joy1, joy2), status=0x25, start=patch.FINAL_ENTRY_JUMP - 1)
    held_cases.append(dict(control=control, already_held_on_entry=True, immediate_final_return=True))

# Recipe failures must stop before a rebuild could silently patch the wrong bytes.
rejections = []
for name, bad_original, bad_current in (
        ('unpatched_original_as_current', original, original),
        ('wrong_original_hash', bytes([original[0] ^ 1]) + original[1:], accepted),
        ('already_patched_current', original, changed)):
    try:
        patch.build_patches(bad_original, bad_current)
    except ValueError as error:
        rejections.append(dict(case=name, rejected=True, reason=str(error)))
    else:
        raise AssertionError(name + ' was not rejected')

snapshot_path = ROOT / recipe['baseline_snapshot']
snapshot = snapshot_path.read_bytes()
at = snapshot.find(b'CIA1' + bytes(12))
assert at >= 0 and snapshot.find(b'CIA1' + bytes(12), at + 1) == -1
version = list(snapshot[at + 16:at + 18])
module_size = struct.unpack_from('<I', snapshot, at + 18)[0]
latches = snapshot[at + 22:at + 26]
assert version == [2, 5] and module_size == 99 and latches == bytes.fromhex('7f00ff00')

out = ROOT / 'analysis/ending-controls-cpu'
out.mkdir(exist_ok=True)
proof = dict(status='pass', scope=__doc__, original_ending_sha256=hashlib.sha256(original).hexdigest(),
             accepted_v041_ending_sha256=hashlib.sha256(accepted).hexdigest(),
             patched_ending_sha256=hashlib.sha256(changed).hexdigest(),
             helper_sha256=hashlib.sha256(patch.POLL_BYTES).hexdigest(),
             source_sha256=hashlib.sha256((ROOT / 'src/fixes/ending_controls.py').read_bytes()).hexdigest(),
             cpu_cases=cases, exhaustive_pin_pairs=65536, flag_combinations=16,
             poll_cycles=sorted(cycles), all_X_Y_SP_and_C_I_D_V_preserved=True,
             no_CIA_VIC_SID_or_ZP_writes=True, only_call_stack_writes=True,
             original_final_entry_branch_return_and_NTSC_helpers_unchanged=True,
             snapshot=dict(path=recipe['baseline_snapshot'], sha256=hashlib.sha256(snapshot).hexdigest(),
                           cia1_module_version=version, cia1_module_bytes=module_size,
                           pra_prb_ddra_ddrb=latches.hex()),
             single_keys=single_keys, joystick_directions=directions, held_inputs=held_cases,
             precondition_rejections=rejections,
             physical_scope='Single keyboard keys and bare joystick directions use canonical CIA state; arbitrary simultaneous switch-network ghost combinations remain hardware behavior',
             patch_recipe=recipe)
(out / 'proof.json').write_text(json.dumps(proof, indent=2) + '\n')
print(json.dumps({k: proof[k] for k in ('status', 'cpu_cases', 'exhaustive_pin_pairs', 'poll_cycles',
                                     'patched_ending_sha256', 'source_sha256')}, indent=2))
