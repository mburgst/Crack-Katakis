"""Original Katakis ending: Space or fire in either joystick port.

The original final poll at $83AB reads PA4 (port-2 fire). Native snapshots
show the same CIA1 row-7 configuration used by the presentation: PRA=$7F,
PRB=$00, DDRA=$FF, DDRB=$00. PB4 therefore reads Space or port-1 fire.
The combined read adds these exits without writing any CIA register.

The nine-byte helper occupies $83E7-$83EF, dead original restart
instructions following the v0.4 cached-menu return. They neither overlap
that return ($83B5-$83E6) nor the NTSC helper beginning at $8407. The sole
original incoming jump and level-triggered final input semantics remain
unchanged. There was no original release wait; adding one would change
the established behavior of port-2 fire held through the ending.

The original final SEI at $7E7A, branch at $83B0, return jump at $83B2,
ending IRQ, display, music, CIA latches and DDRs are unchanged.
"""
import hashlib

ORIGINAL_SHA256 = '0654daea98459a8d7b580dc094004e26ae7251eb603e1de194ed6153f687f3ec'
SOURCE_BASE = 0x73f9
FINAL_ENTRY_JUMP = 0x7e7b
POLL = 0x83ab
HELPER = 0x83e7
NTSC_HELPER = 0x8407
POLL_BYTES = bytes.fromhex('ad00dc2d01dc291060')
HOOK = bytes.fromhex('20e783eaea')


def build_patches(original_ending_prg, current_ending_prg):
    """Return recipes after the v0.4 return and NTSC patches have been applied."""
    original, current = bytes(original_ending_prg), bytes(current_ending_prg)
    if hashlib.sha256(original).hexdigest() != ORIGINAL_SHA256:
        raise ValueError('Expected the authenticated original Katakis ending PRG')
    if len(current) != len(original) or current[:2] != original[:2] or int.from_bytes(original[:2], 'little') != SOURCE_BASE:
        raise ValueError('Ending length/load address changed')

    def read(raw, address, length):
        at = 2 + address - SOURCE_BASE
        return raw[at:at+length]

    for raw in (original, current):
        if read(raw, POLL, 7) != bytes.fromhex('ad00dc2910d0f9'):
            raise ValueError('Original final input poll/branch differs')
        if read(raw, FINAL_ENTRY_JUMP - 1, 4) != bytes.fromhex('784cab83'):
            raise ValueError('Original final SEI/entry jump differs')
    if read(current, 0x83b2, 3) != bytes.fromhex('4cb583'):
        raise ValueError('The v0.4 cached-menu return must already be installed')
    return_prefix = bytes.fromhex(
        '78a97f8d0ddc8d0dddad0ddcad0ddda9008d1ad08d15d0'
        '8d11d08d20d08d21d0a9358501a200a06820')
    if (read(current, 0x83b5, len(return_prefix)) != return_prefix or
            read(current, 0x83e0, 7) != bytes.fromhex('a93685014c03c0')):
        raise ValueError('Cached-menu return helper differs')
    if read(current, HELPER, NTSC_HELPER - HELPER) != read(original, HELPER, NTSC_HELPER - HELPER):
        raise ValueError('The dead original restart continuation is already in use')
    if read(current, SOURCE_BASE, 3) != bytes.fromhex('200784') or read(current, NTSC_HELPER, 1) != b'\x78':
        raise ValueError('Expected the existing NTSC entry helper at $8407')
    assert HELPER + len(POLL_BYTES) <= NTSC_HELPER

    rows = []
    for address, after, reason in (
        (HELPER, POLL_BYTES,
         'Use dead original restart instructions for a combined PA4/PB4 read; no CIA, VIC, SID, zero-page or interrupt-state writes.'),
        (POLL, HOOK,
         'Allow Space, port1 fire or original port2 fire to return to the cached menu; preserve the original BNE and return addresses.')):
        rows.append(dict(role='ending', address=address, bytes=len(after),
                         before_hex=read(current, address, len(after)).hex(), after_hex=after.hex(),
                         original_before_hex=read(original, address, len(after)).hex(), reason=reason))
    return dict(schema_version=1, source_sha256=ORIGINAL_SHA256,
                input_ending_sha256=hashlib.sha256(current).hexdigest(), patches=rows,
                source_base=SOURCE_BASE, final_entry_jump=FINAL_ENTRY_JUMP,
                runtime_poll=POLL, poll_after_jsr=POLL+3, original_branch=POLL+5,
                original_exit=0x83b2, cached_return=0x83b5,
                helper_address=HELPER, helper_end_exclusive=HELPER+len(POLL_BYTES),
                helper_return_address=HELPER+len(POLL_BYTES)-1,
                preserves_ntsc_helper_at=NTSC_HELPER,
                helper_assembly=['LDA $DC00', 'AND $DC01', 'AND #$10', 'RTS'],
                helper_return=dict(no_exit=0x10, exit=0, condition='Z=1 for Space or either fire'),
                release_policy='Preserve the original level-triggered final input and unchanged incoming jump; no new release guard',
                preserved=['X', 'Y', 'SP', 'C', 'V', 'D', 'I', 'CIA1 PRA/PRB/DDRA/DDRB',
                           'CIA timers/ICRs', 'ending IRQ', 'VIC', 'SID', 'original final SEI',
                           'v0.4 cached-menu return', 'NTSC helper'],
                helper_bytes=len(POLL_BYTES), release_guard_bytes=0,
                changed_poll_bytes=len(HOOK), poll_extra_cycles=20,
                cia_handoff=dict(pra=0x7f, prb=0, ddra=0xff, ddrb=0,
                    meaning='Existing row7 selection makes Space share PB4 with port1 fire; PA4 detects port2 fire'),
                limitation='Normal C64 keyboard/joystick electrical matrix ghost combinations remain hardware behavior; no arbitrary simultaneous-key ghost suppression is claimed',
                baseline_snapshot='analysis/startup-v04-final/original-ending-final-fire.vsf')
