"""Original-derived conditional NTSC ending raster adapter.

This recipe owns only the ending entry and a now-dead disk restart code span.
The caller must separately redirect the ending's post-fire $83B2 path to $0917,
which makes the old $83FB relocation of $8407 unreachable.
"""
from pathlib import Path
import hashlib

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL_SHA256 = '0654daea98459a8d7b580dc094004e26ae7251eb603e1de194ed6153f687f3ec'
HELPER = 0x8407


def build_patches(ntsc_flag_address, ending_bytes=None):
    """Return length-preserving patches using the manifest's Covert ntscFlag.

    flag=0 preserves PAL's original raster283 constants; any nonzero flag sets
    the original animation IRQ to reachable raster250. No state byte is added.
    """
    if not isinstance(ntsc_flag_address, int) or not 0 <= ntsc_flag_address <= 0xffff:
        raise ValueError('ntsc_flag_address must be the backend manifest ntscFlag address')
    raw = ending_bytes if ending_bytes is not None else (
        ROOT / 'analysis/resource-extraction/side2-all/resource-t17-s12.prg').read_bytes()
    if hashlib.sha256(raw).hexdigest() != ORIGINAL_SHA256:
        raise ValueError('Expected the authenticated original Katakis ending PRG')
    base = int.from_bytes(raw[:2], 'little')
    if base != 0x73f9:
        raise ValueError('Original ending load address differs')
    if base <= ntsc_flag_address < base + len(raw) - 2:
        raise ValueError('Backend ntscFlag must survive outside the loaded ending resource')
    payload = raw[2:]
    helper = bytes([0x78, 0xad, ntsc_flag_address & 255, ntsc_flag_address >> 8,
                    0xf0, 0x0a, 0xa9, 0xfa, 0x8d, 0x7e, 0x7b,
                    0xa9, 0x1b, 0x8d, 0x83, 0x7b, 0xa9, 0x00, 0x60])

    def item(address, expected_hex, after, reason):
        expected = bytes.fromhex(expected_hex)
        if payload[address-base:address-base+len(expected)] != expected:
            raise ValueError(f'Original ending bytes differ at ${address:04x}')
        if len(expected) != len(after):
            raise ValueError('Patch must preserve ending resource length')
        return dict(role='ending', address=address, bytes=len(after),
                    before_hex=expected.hex(), after_hex=after.hex(), reason=reason)

    patches = [item(0x73f9, '78a900', bytes.fromhex('200784'),
                    'At original ending entry call the disposable ending-local raster adapter; restore original SEI/LDA#0 semantics before continuing.'),
               item(HELPER, 'a909a211a0418d00c88e01c88c02c88c03c8a9', helper,
                    'In dead original disk-restart code, retain PAL raster283; when the surviving Covert ntscFlag is nonzero change the unreachable NTSC ending-animation IRQ to raster250, then restore original A=0 and return.')]
    return dict(schema_version=1, source_sha256=ORIGINAL_SHA256, patches=patches,
                helper_address=HELPER, helper_bytes=len(helper),
                backend_ntsc_flag_address=ntsc_flag_address, backend_symbol='ntscFlag',
                extra_resident_state_bytes=0, replacement_storage='Ending-local dead disk-restart span $8407..$8419',
                required_companion_patch=dict(role='ending', address=0x83b2, after_hex='a90385054c1709',
                    reason='Restore Covert NTSC fastLoadEor=$03 in ZP05 after the original ending, then reload the menu; obsolete $83FB relocation of $8407 is unreachable.'),
                semantics='SEI; test existing backend ntscFlag; NTSC sets $7B7E=$FA/$7B83=$1B; PAL retains original constants; LDA#0; RTS')
