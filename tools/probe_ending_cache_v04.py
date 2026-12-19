"""CPU proof for the v0.4 packed-menu cache using actual Krill resident bytes.

This is a declared routine fixture, independent of the native ending and VIC
bank tests. The matching no-inplace stream must also work through the integrated
decoder's inplace configuration when its source is safely below the output.
"""
from pathlib import Path
import argparse
import hashlib
import json
from py65.devices.mpu6502 import MPU
from qualify_krill_dali import step

ROOT = Path(__file__).resolve().parents[1]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prove(backend_path, menu_path, cache_path):
    backend = json.loads(backend_path.read_text())
    menu, cache = menu_path.read_bytes(), cache_path.read_bytes()
    assert menu[:2] == b'\x00\xc0' and cache[:2] == b'\x00\x68'
    assert 0 < len(cache)-2 <= 0x73f9-0x6800
    memory = bytearray(65536)
    resident = []
    for row in backend['segments']:
        path = ROOT / row['path']
        raw = path.read_bytes()
        assert sha(raw) == row['prg_sha256']
        assert int.from_bytes(raw[:2], 'little') == row['start']
        memory[row['start']:row['end_exclusive']] = raw[2:]
        resident.append(dict(name=row['name'], sha256=sha(raw)))
    memory[0x6800:0x6800+len(cache)-2] = cache[2:]
    # Distinct guards make an accidental clear/overwrite observable.
    memory[0x65f2:0x65ff] = bytes(range(13))
    memory[0x670f:0x6800] = bytes((i*37+19)&255 for i in range(241))
    cpu = MPU(memory=memory)
    cpu.pc = backend['symbols']['MemoryOnlyDecomp']
    cpu.x, cpu.y, cpu.sp = 0, 0x68, 0xfd
    memory[0x1fe:0x200] = bytes.fromhex('ff05')
    before = bytes(memory)
    for instructions in range(10000000):
        if cpu.pc == 0x600:
            break
        step(cpu)
    else:
        raise RuntimeError('Decoder did not return: PC=$%04X' % cpu.pc)
    exact = memory[0xc000:0xc000+len(menu)-2] == menu[2:]
    cache_exact = memory[0x6800:0x6800+len(cache)-2] == cache[2:]
    options_exact = memory[0x65f2:0x65ff] == before[0x65f2:0x65ff]
    scores_exact = memory[0x670f:0x6800] == before[0x670f:0x6800]
    assert exact and cache_exact and options_exact and scores_exact
    return dict(status='pass', scope=__doc__, backend_manifest=str(backend_path),
                backend_manifest_sha256=sha(backend_path.read_bytes()),
                menu_source=str(menu_path), menu_prg_sha256=sha(menu),
                cache_source=str(cache_path), cache_prg_sha256=sha(cache),
                cache_payload_bytes=len(cache)-2, cache_capacity=3065,
                cached_source=0x6800, decoded_destination=0xc000,
                decoded_menu_bytes=len(menu)-2, exact_menu_output=exact,
                packed_cache_unchanged=cache_exact, options_exact=options_exact,
                scores_exact=scores_exact, instructions=instructions,
                cpu_cycles=cpu.processorCycles, actual_resident_segments=resident,
                cpu_model='py65 NMOS6502 plus explicit 6510 LAX zp operation',
                native_ending_or_vic_dma_qualification=False)


def prove_wire_return(backend_path, menu_path, cache_path, wire_path, container_path, ending_path):
    backend = json.loads(backend_path.read_text())
    memory = bytearray(65536)
    for row in backend['segments']:
        raw = (ROOT / row['path']).read_bytes()
        assert sha(raw) == row['prg_sha256']
        memory[row['start']:row['end_exclusive']] = raw[2:]
    wire, container = wire_path.read_bytes(), container_path.read_bytes()
    menu, cache, ending = menu_path.read_bytes(), cache_path.read_bytes(), ending_path.read_bytes()
    assert container[:2] == b'\x00\x68' and wire[2:4] == b'\x68\x00'
    assert ending[:2] == b'\xf9\x73'
    assert container[2:len(cache)] == cache[2:]
    assert not any(container[len(cache):2+0x73f9-0x6800])
    assert container[2+0x73f9-0x6800:] == ending[2:]
    source = int.from_bytes(wire[:2], 'little')
    memory[source:source+len(wire)-2] = wire[2:]
    memory[0x65f2:0x65ff] = bytes(range(13))
    memory[0x670f:0x6800] = bytes((i*37+19)&255 for i in range(241))
    before = bytes(memory)
    cpu = MPU(memory=memory)
    cpu.pc = backend['symbols']['MemoryOnlyDecomp']
    cpu.x, cpu.y, cpu.sp = source & 255, source >> 8, 0xfd
    memory[0x1fe:0x200] = bytes.fromhex('ff05')
    for outer_instructions in range(10000000):
        if cpu.pc == 0x600:
            break
        step(cpu)
    else:
        raise RuntimeError('Outer container decoder did not return: PC=$%04X' % cpu.pc)
    assert memory[0x6800:0x6800+len(container)-2] == container[2:]
    outer_cycles = cpu.processorCycles
    # Execute the real ending's patched jump and return helper. This reuses the
    # resident decoder state left by the outer container, rather than reseeding.
    cpu.pc = 0x83b2
    for return_instructions in range(10000000):
        if cpu.pc == 0xc003:
            break
        step(cpu)
    else:
        raise RuntimeError('Actual ending return helper did not return: PC=$%04X' % cpu.pc)
    assert memory[0xc000:0xc000+len(menu)-2] == menu[2:]
    assert memory[0x6800:0x6800+len(cache)-2] == cache[2:]
    assert memory[0x73f9:0x73f9+len(ending)-2] == ending[2:]
    assert memory[0x65f2:0x65ff] == before[0x65f2:0x65ff]
    assert memory[0x670f:0x6800] == before[0x670f:0x6800]
    assert memory[1] == 0x36 and all(memory[a] == 0 for a in (0xd011,0xd020,0xd021,0xd01a,0xd015))
    return dict(status='pass', scope='CPU fixture: actual resident decodes physical wire, then executes actual ending$83B2/local helper through$C003; no native VIC/IRQ qualification',
                wire_prg_sha256=sha(wire), container_prg_sha256=sha(container),
                logical_ending_sha256=sha(ending), wire_placement=source,
                wire_decodes_entire_container_exact=True, return_helper_decodes_cached_menu_exact=True,
                logical_ending_preserved=True, packed_cache_preserved=True, options_scores_preserved=True,
                black_blank_register_writes=True, kernal_visibility_restored=True,
                outer_instructions=outer_instructions, return_instructions=return_instructions,
                outer_cycles=outer_cycles, return_cycles=cpu.processorCycles-outer_cycles)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend', type=Path, required=True)
    parser.add_argument('--menu', type=Path, required=True)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--wire', type=Path, help='Optional physical ending file1B PRG; supply all three wire/container/ending arguments')
    parser.add_argument('--container', type=Path)
    parser.add_argument('--ending', type=Path, help='Logical patched original ending PRG at$73F9')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = prove(args.backend.resolve(), args.menu.resolve(), args.cache.resolve())
    if any((args.wire, args.container, args.ending)):
        assert all((args.wire, args.container, args.ending)), 'Supply --wire, --container and --ending together'
        report['sequential_wire_and_return'] = prove_wire_return(
            args.backend.resolve(), args.menu.resolve(), args.cache.resolve(),
            args.wire.resolve(), args.container.resolve(), args.ending.resolve())
    assert not args.output.exists(), 'Existing component evidence is not replaced'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k:report[k] for k in ('status','cache_payload_bytes','decoded_menu_bytes','instructions','cpu_cycles')}, indent=2))


if __name__ == '__main__':
    main()
