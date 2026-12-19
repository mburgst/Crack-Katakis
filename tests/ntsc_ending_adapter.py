"""CPU proof of both machine branches of the original-derived ending adapter."""
from pathlib import Path
import hashlib
import json
import sys
from py65.devices.mpu6502 import MPU

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/fixes'))
from ntsc_ending import build_patches


def main():
    source = ROOT / 'analysis/resource-extraction/side2-all/resource-t17-s12.prg'
    raw = source.read_bytes()
    backend = json.loads((ROOT / 'build/frozen-v02/manifest-auto.json').read_text())['backend']['symbols']
    flag_address = backend['ntscFlag']
    recipe = build_patches(flag_address, raw)
    base = int.from_bytes(raw[:2], 'little')
    patched = bytearray(65536)
    patched[base:base+len(raw)-2] = raw[2:]
    for patch in recipe['patches']:
        address = patch['address']
        assert patched[address:address+patch['bytes']] == bytes.fromhex(patch['before_hex'])
        patched[address:address+patch['bytes']] = bytes.fromhex(patch['after_hex'])
    rows = []
    for flag in (0, 1, 255):
        for status in range(256):
            for stack in (0, 1, 0x7f, 0x80, 0xfd, 0xfe, 0xff):
                ram = patched.copy()
                ram[flag_address] = flag
                cpu = MPU(memory=ram, pc=0x73f9)
                cpu.a, cpu.x, cpu.y, cpu.p, cpu.sp = 0xa5, 0x39, 0xc7, status, stack
                before = ram.copy()
                steps = 0
                while cpu.pc != 0x73fc:
                    cpu.step()
                    steps += 1
                    assert steps < 30
                assert (cpu.a, cpu.x, cpu.y, cpu.sp) == (0, 0x39, 0xc7, stack)
                expected_status = (status | 0x06) & 0x7f
                assert cpu.p == expected_status, (flag, status, cpu.p, expected_status)
                expected = (0x1b, 0x9b) if flag == 0 else (0xfa, 0x1b)
                assert (ram[0x7b7e], ram[0x7b83]) == expected
                stack_cells = {0x100+stack, 0x100+((stack-1)&255)}
                mutations = {i for i, (a, b) in enumerate(zip(before, ram)) if a != b}
                allowed = stack_cells | ({0x7b7e, 0x7b83} if flag else set())
                assert mutations <= allowed, (flag, mutations-allowed)
                if status == 0x24 and stack == 0xff:
                    rows.append(dict(ntsc_flag=flag, adapter_instruction_cycles=cpu.processorCycles,
                                     original_entry_cycles=4, extra_cycles=cpu.processorCycles-4,
                                     raster_low=ram[0x7b7e], raster_high_setup=ram[0x7b83]))
    out = dict(status='pass', scope=__doc__, source_sha256=hashlib.sha256(raw).hexdigest(),
               recipe=recipe, cases=3*256*7,
               every_input_status_and_stack_boundary_verified=True,
               original_entry_semantics_verified='A=0 X/Y/SP unchanged; I/Z set, N clear, C/V/D preserved',
               allowed_runtime_writes='JSR return stack bytes; NTSC branch only two expected raster immediate bytes',
               cycle_examples=rows, source_unchanged=source.read_bytes()==raw)
    folder = ROOT / 'analysis/ntsc-audit'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'ending-adapter-cpu-proof.json').write_text(json.dumps(out, indent=2)+'\n')
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
