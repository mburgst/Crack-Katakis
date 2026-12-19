"""Recover Heureka Sprint transfer streams using only original disk loader code.

The input D64 is a verified logical view of the acquired original. This program
executes the original drive's pure GCR decode fragment in py65, then reconstructs
its serial bit-pair stream algebraically. It does not run game/protection code.
"""
import argparse
import hashlib
import json
from pathlib import Path

from py65.devices.mpu6502 import MPU

GCR = (0x0a, 0x0b, 0x12, 0x13, 0x0e, 0x0f, 0x16, 0x17,
       0x09, 0x19, 0x1a, 0x1b, 0x0d, 0x1d, 0x1e, 0x15)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sectors(track):
    return 21 if track <= 17 else 19 if track <= 24 else 18 if track <= 30 else 17


def sector(image, track, number):
    if not 1 <= track <= 35 or not 0 <= number < sectors(track):
        raise ValueError(f'Invalid sector {track}/{number}')
    index = sum(sectors(t) for t in range(1, track)) + number
    if len(image) == 175531 and image[174848 + index] != 1:
        raise ValueError(f'Unverified sector {track}/{number}')
    return image[index * 256:(index + 1) * 256]


class Decoder:
    def __init__(self, loader_image):
        self.base = bytearray(65536)
        self.loader_sectors = []
        for number, address in ((17, 0x300), (2, 0x400), (8, 0x500),
                                (14, 0x600), (20, 0x700)):
            data = sector(loader_image, 17, number)
            self.base[address:address + 256] = data
            self.loader_sectors.append({'track': 17, 'sector': number,
                                        'address': f'${address:04x}',
                                        'sha256': sha(data)})
        if self.base[0x6f0:0x6f2] != b'\xa2\x03':
            raise ValueError('Unrecognised original drive decoder')

    def decode(self, image, track, number):
        data = sector(image, track, number)
        checksum = 0
        for byte in data:
            checksum ^= byte
        block = bytes([7]) + data + bytes([checksum, 0, 0])
        bits = ''.join(f'{GCR[byte >> 4]:05b}{GCR[byte & 15]:05b}'
                       for byte in block)
        # The drive sync helper consumes the final sync byte. Its following
        # reads begin with the first full encoded marker byte.
        encoded = b'\xff' + bytes(int(bits[n:n + 8], 2)
                                  for n in range(0, len(bits), 8))
        machine = MPU(memory=list(self.base))
        machine.sp = 0x10  # Original loader TXS at $03e2, outside data buffer.
        machine.memory[0x280] = 9  # Original transfer-control byte at $03d5.
        machine.memory[0x86] = 1
        machine.pc = 0x6f0  # Return from original sync helper at $06ed.
        machine.a = encoded[0]
        cursor = 1
        for steps in range(3000):
            if machine.pc == 0x7e4:
                break
            opcode = machine.memory[machine.pc:machine.pc + 3]
            if opcode[0] == 0x50:  # VIA byte-ready sets V for BVC waits.
                machine.p |= 0x40
            if opcode in ([0xad, 1, 0x1c], [0xac, 1, 0x1c]):
                if cursor >= len(encoded):
                    raise ValueError('Decoder exhausted encoded sector')
                machine.memory[0x1c01] = encoded[cursor]
                cursor += 1
            if machine.pc == 0x6d1:
                raise ValueError(f'Original decoder rejects {track}/{number}')
            machine.step()
        else:
            raise ValueError('Original decoder did not return')
        if cursor != 323:
            raise ValueError(f'Unexpected encoded-byte count {cursor}')

        # Original drive transfer loop $053d-$05a0. Each pair of IEC signal
        # lines yields two bits at the C64; original C64 loop shifts them in.
        writes = []
        memory = machine.memory
        for y in range(63, -1, -1):
            for address in (0x200, 0x240):
                value = memory[address + y]
                table = memory[0x30d + value]
                writes.extend((value, table, (table << 1) & 15))
            if y < 32:
                for address in (0x2a0, 0x280):
                    value = memory[address + y]
                    writes.extend((value, (value << 1) & 15))
            for address in (0x2c0, 0x1c0):
                value = memory[address + y]
                table = memory[0x30d + value]
                writes.extend((value, table, (table << 1) & 15))
        reads = [((~value & 2) << 6) | ((~value & 8) << 3) | 7
                 for value in writes]
        received = bytes((((((reads[n] >> 2) ^ reads[n + 1]) >> 2)
                             ^ reads[n + 2]) >> 2) ^ reads[n + 3]
                         for n in range(0, len(reads), 4))[::-1]
        if len(received) != 224 or received[1] & 0x80:
            raise ValueError(f'Invalid transfer result at {track}/{number}')
        return received, (memory[0x80], memory[0x81])

    def extract(self, image, start):
        current = start
        visited = set()
        blocks = []
        result = bytearray()
        destination = None
        while current not in visited:
            visited.add(current)
            received, following = self.decode(image, *current)
            final_count, status = received[:2]
            offset = 2
            if destination is None:
                destination = int.from_bytes(received[2:4], 'little')
                offset = 4
            if status & ~0x40:
                raise ValueError(f'Unexpected host status ${status:02x}')
            capacity = 224 - offset
            count = min(capacity, final_count) if status & 0x40 else capacity
            payload = received[offset:offset + count]
            blocks.append({'track': current[0], 'sector': current[1],
                           'next': list(following), 'host_status': status,
                           'last_count_field': final_count,
                           'extracted_bytes': count,
                           'sector_sha256': sha(sector(image, *current)),
                           'transfer_sha256': sha(received)})
            result.extend(payload)
            if status & 0x40:
                return destination, bytes(result), blocks
            current = following
        raise ValueError(f'Custom chain loop at {current}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('--loader-image', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--entry', action='append', default=[],
                        help='Name=hextrack/hexsector, e.g. intro=04/02')
    parser.add_argument('--native-ram', type=Path,
                        help='Compare first entry to a saved native RAM image')
    parser.add_argument('--discover', action='store_true',
                        help='Decode every sector and extract every independent custom chain root')
    args = parser.parse_args()
    image = args.image.read_bytes()
    if len(image) not in (174848, 175531):
        raise ValueError('Expected standard 35-track logical D64')
    loader_image = (args.loader_image or args.image).read_bytes()
    decoder = Decoder(loader_image)
    entries = args.entry or ['intro=04/02', 'game-stage1=09/11',
                             'game-stage2=1c/06']
    discovery = None
    if args.discover:
        good, rejected = {}, []
        for track in range(1, 36):
            for number in range(sectors(track)):
                try:
                    transfer, following = decoder.decode(image, track, number)
                    if transfer[1] not in (0, 0x40):
                        raise ValueError('Non-file host status')
                    good[track, number] = (transfer, following)
                except ValueError as error:
                    rejected.append({'track': track, 'sector': number,
                                     'reason': str(error)})
        inbound = {}
        for location, (transfer, following) in good.items():
            if not transfer[1] & 0x40:
                inbound.setdefault(following, []).append(location)
        roots = sorted(set(good) - set(inbound))
        entries = [f'resource-t{track:02d}-s{number:02d}={track:02x}/{number:02x}'
                   for track, number in roots]
        discovery = {'decoded_custom_blocks': len(good),
                     'non_custom_or_rejected_blocks': rejected,
                     'roots': [list(root) for root in roots]}
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = {'schema_version': 1, 'image': str(args.image.resolve()),
                'image_sha256': sha(image),
                'loader_image_sha256': sha(loader_image),
                'extractor_sha256': sha(Path(__file__).read_bytes()),
                'original_loader_sectors': decoder.loader_sectors,
                'resources': [],
                'limitations': ['Known bootstrap entrypoints only unless additional --entry arguments are provided.',
                                'No claim that all game resources have been enumerated.',
                                'These are original packed/loaded streams, not fully depacked game assets.']}
    if discovery:
        manifest['discovery'] = discovery
        manifest['limitations'] = [
            'All independent checksum-valid custom file chains are enumerated; runtime file-ID/level-name mapping still needs confirmation.',
            'DOS files, loader-code sectors, protection tracks and unused sectors are separate from these custom streams.',
            'These are original loaded streams; resource types and internal packing require separate analysis.']
    used = set()
    for index, entry in enumerate(entries):
        name, location = entry.split('=', 1)
        if not name or any(char not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for char in name):
            raise ValueError('Unsafe resource name')
        start = tuple(int(item, 16) for item in location.split('/'))
        destination, payload, blocks = decoder.extract(image, start)
        target = args.out / f'{name}.prg'
        prg = destination.to_bytes(2, 'little') + payload
        target.write_bytes(prg)
        info = {'name': name, 'start': list(start),
                'load_address': f'${destination:04x}',
                'end_exclusive': f'${destination + len(payload):04x}',
                'payload_bytes': len(payload), 'prg_bytes': len(prg),
                'prg_sha256': sha(prg), 'output': str(target.resolve()),
                'blocks': blocks}
        if index == 0 and args.native_ram:
            native = args.native_ram.read_bytes()
            actual = native[destination:destination + len(payload)]
            different = [i for i, (left, right) in enumerate(zip(payload, actual))
                         if left != right]
            info['native_comparison'] = {
                'file': str(args.native_ram.resolve()),
                'sha256': sha(native), 'matches': actual == payload,
                'different_byte_count': len(different),
                'first_differences': different[:20]}
        manifest['resources'].append(info)
        used.update((block['track'], block['sector']) for block in blocks)
        (args.out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        print(json.dumps({key: value for key, value in info.items()
                          if key != 'blocks'}), flush=True)
    if sha(args.image.read_bytes()) != manifest['image_sha256']:
        raise ValueError('Input changed during extraction')
    if discovery:
        discovery['covered_custom_blocks'] = len(used)
        discovery['uncovered_custom_blocks'] = [list(item) for item in sorted(set(good) - used)]
        discovery['block_reference_count'] = sum(len(item['blocks']) for item in manifest['resources'])
        discovery['chains_are_disjoint'] = discovery['block_reference_count'] == len(used)
        manifest['total_payload_bytes'] = sum(item['payload_bytes'] for item in manifest['resources'])
        manifest['total_prg_bytes'] = sum(item['prg_bytes'] for item in manifest['resources'])
        (args.out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        print(json.dumps({'discovery_complete': True,
                          'resources': len(manifest['resources']),
                          'covered_custom_blocks': len(used),
                          'uncovered_custom_blocks': discovery['uncovered_custom_blocks'],
                          'total_payload_bytes': manifest['total_payload_bytes']}), flush=True)


if __name__ == '__main__':
    main()
