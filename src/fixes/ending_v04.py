"""Original-derived ending return from an embedded packed-menu cache.

The ending's unused disk-restart continuation is replaced after the existing
NTSC raster recipe. The caller builds a container beginning at $6800: a
non-inplace matching-Dali menu stream followed by padding and the original
patched ending at $73F9. Nothing is loaded from another Katakis release.
"""
from pathlib import Path
import hashlib

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL_SHA256 = '0654daea98459a8d7b580dc094004e26ae7251eb603e1de194ed6153f687f3ec'
ENDING_ENTRY = 0x73F9
CACHE_SOURCE = 0x6800
CACHE_CAPACITY = ENDING_ENTRY - CACHE_SOURCE
RETURN_JUMP = 0x83B2
RETURN_HELPER = 0x83B5
NTSC_HELPER = 0x8407


def build_patches(memory_only_decomp, ending_bytes=None):
    if not isinstance(memory_only_decomp, int) or not 0 <= memory_only_decomp <= 0xffff:
        raise ValueError('Expected this backend configuration MemoryOnlyDecomp address')
    raw = ending_bytes if ending_bytes is not None else (
        ROOT / 'analysis/resource-extraction/side2-all/resource-t17-s12.prg').read_bytes()
    if hashlib.sha256(raw).hexdigest() != ORIGINAL_SHA256 or raw[:2] != b'\xf9\x73':
        raise ValueError('Expected the authenticated original Katakis ending PRG')
    payload = raw[2:]
    helper = bytes.fromhex(
        '78'          # SEI: no game/ending IRQ while restoring the menu.
        'a97f8d0ddc8d0ddd'  # Disable both CIA interrupt sources.
        'ad0ddcad0ddd'      # Acknowledge pending CIA IRQ/NMI latches.
        'a9008d1ad08d15d0'  # Mask raster IRQ and sprites before changing VIC RAM.
        '8d11d08d20d08d21d0'  # Blank DEN and black both colours during the rewrite.
        'a9358501'          # RAM + I/O visible for the resident memory decoder.
        'a200a068'          # X/Y = source $6800, beginning with destination BE.
        '20') + bytes((memory_only_decomp & 255, memory_only_decomp >> 8)) + bytes.fromhex(
        'a9368501'          # Restore KERNAL visibility for the text-menu routines.
        '4c03c0')           # Fixed, now-restored menu reentry.
    assert RETURN_HELPER + len(helper) <= NTSC_HELPER
    original_helper = payload[RETURN_HELPER-ENDING_ENTRY:RETURN_HELPER-ENDING_ENTRY+len(helper)]
    assert len(original_helper) == len(helper)
    # The existing one-side return recipe has already replaced A2 00 8A here.
    jump_before = bytes.fromhex('4c1709')
    jump_after = bytes((0x4c, RETURN_HELPER & 255, RETURN_HELPER >> 8))
    patches = [
        dict(role='ending', address=RETURN_JUMP, bytes=3, before_hex=jump_before.hex(),
             after_hex=jump_after.hex(),
             reason='After original final fire, return locally through the bundled menu cache instead of loading file1D.'),
        dict(role='ending', address=RETURN_HELPER, bytes=len(helper), before_hex=original_helper.hex(),
             after_hex=helper.hex(),
             reason='In the dead original disk-restart continuation, mask ending interrupts/sprites and restore the packed menu from cache$6800 using the resident matching-Dali memory decoder; no disk request.'),
    ]
    return dict(schema_version=1, original_source_sha256=ORIGINAL_SHA256,
                requires_previous_return_patch=jump_before.hex(), patches=patches,
                ending_entry=ENDING_ENTRY, cache_source=CACHE_SOURCE,
                cache_capacity=CACHE_CAPACITY, cache_format='Matching r194 Dali no-inplace payload, excluding its two-byte PRG placement word',
                helper_address=RETURN_HELPER, helper_bytes=len(helper),
                resident_memory_decoder=memory_only_decomp, menu_reentry=0xc003,
                preserves_ntsc_helper_at=NTSC_HELPER, disk_reads_on_final_fire=0,
                transition_display='DEN off, black border/background until the restored MenuScreen configures and renders the menu',
                preserved_options='$65F2-$65FE', preserved_scores='$670F-$67FF',
                compatibility='Uses no fast-loader disk call on return; identical memory path for native/KERNAL and boot devices')
