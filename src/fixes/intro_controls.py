"""Original Katakis presentation exits: Space and either joystick fire.

The existing intro polls PB4 at runtime $C77A. The accepted handoff leaves
CIA1 PRA=$7F, DDRA=$FF and DDRB=$00, so PB4 already represents both port-1
fire and Space (keyboard row7/column4). Adding PA4 detects port-2 fire.

There are deliberately no CIA, IRQ, VIC, SID or zero-page writes here. Reading
6526 peripheral registers returns pin levels, so saving/restoring a port by
reading it could corrupt its output latch while a joystick is held. Keeping
the existing configuration avoids that problem entirely.

The nine-byte helper occupies the independently removed old loader at its
ORIGINAL address $A2E2, not a relocated screen/charset address. The original
intro copy reads these bytes, but the obsolete STA $6500/$6600 instructions
are already NOPs. Candidate pads $C7C0 and $CC03 are NOT safe: the original
intro clears/uses those locations for sprite and screen data.

Only the original five-byte LDA/AND poll body changes. Its BNE loop and
original raster-aligned teardown from $C781 remain byte-for-byte unchanged.
"""
import hashlib

ORIGINAL_SHA256 = 'f844400aa618728feac33fd15366c2f855b695c4df58e0eabdbd84cc07057c9b'
SOURCE_BASE = 0xa28c
COPY_SOURCE = 0xa4e2
COPY_DESTINATION = 0xb993
POLL_SOURCE = 0xb2c9
POLL_RUNTIME = 0xc77a
HELPER_SOURCE = HELPER_RUNTIME = 0xa2e2
HELPER = bytes.fromhex('ad00dc2d01dc291060')
HOOK = bytes.fromhex('20e2a2eaea')


def build_patches(original_intro_prg, current_intro_prg):
    """Return recipes to apply after the v0.4 old-loader removal patches."""
    original, current = bytes(original_intro_prg), bytes(current_intro_prg)
    if hashlib.sha256(original).hexdigest() != ORIGINAL_SHA256:
        raise ValueError('Expected authenticated original Rainbow Arts Katakis presentation')
    if len(current) != len(original) or current[:2] != original[:2] or int.from_bytes(original[:2], 'little') != SOURCE_BASE:
        raise ValueError('Intro length/load address changed')

    def read(raw, address, length):
        at = 2 + address - SOURCE_BASE
        return raw[at:at+length]

    # Bind the source/runtime correspondence to the decoded original copy.
    copy = bytes.fromhex('bde2a49d93b99d0080bde2a29d0065bde2a39d0066')
    if read(original, 0xa28f, len(copy)) != copy:
        raise ValueError('Original intro relocation differs')
    assert POLL_SOURCE - COPY_SOURCE + COPY_DESTINATION == POLL_RUNTIME
    if read(original, POLL_SOURCE, 7) != bytes.fromhex('ad01dc2910d0f9') or read(current, POLL_SOURCE, 7) != bytes.fromhex('ad01dc2910d0f9'):
        raise ValueError('Original poll/branch differs')
    if read(current, HELPER_SOURCE, 0x200) != bytes(0x200):
        raise ValueError('Old loader must already be independently removed before reusing its dead bytes')
    for address in (0xa29b, 0xa2a1, 0xa2c6, 0xa2cc):
        if read(current, address, 3) != b'\xea' * 3:
            raise ValueError('Obsolete loader operation is still active at ' + hex(address))

    rows = []
    for address, after, reason in (
        (HELPER_SOURCE, HELPER,
         'Presentation-only input helper in the removed original loader: read PA4/PB4 without changing CIA latches, DDRs, interrupt state, X or Y.'),
        (POLL_SOURCE, HOOK,
         'Keep the original PB4/Space/port1 exit and add port2 PA4; preserve the original BNE poll and raster-aligned cleanup addresses.')):
        rows.append(dict(role='intro', address=address, bytes=len(after),
                         before_hex=read(current, address, len(after)).hex(), after_hex=after.hex(),
                         original_before_hex=read(original, address, len(after)).hex(), reason=reason))
    return dict(schema_version=1, source_sha256=ORIGINAL_SHA256,
                input_intro_sha256=hashlib.sha256(current).hexdigest(), patches=rows,
                source_base=SOURCE_BASE, source_poll=POLL_SOURCE, runtime_poll=POLL_RUNTIME,
                helper_address=HELPER_RUNTIME, helper_end_exclusive=HELPER_RUNTIME+len(HELPER),
                helper_return_address=HELPER_RUNTIME+len(HELPER)-1,
                poll_after_jsr=0xc77d, original_branch=0xc77f, original_exit=0xc781,
                helper_assembly=['LDA $DC00', 'AND $DC01', 'AND #$10', 'RTS'],
                helper_return=dict(no_exit=0x10, exit=0, condition='Z=1 for Space or either fire'),
                preserved=['X', 'Y', 'C', 'V', 'D', 'I', 'CIA1 PRA/PRB/DDRA/DDRB', 'all CIA timers/ICRs', 'VIC', 'SID'],
                extra_memory_bytes=0, helper_bytes=len(HELPER), changed_poll_bytes=len(HOOK),
                poll_extra_cycles=20,
                cia_handoff=dict(pra=0x7f, prb=0, ddra=0xff, ddrb=0,
                    meaning='Existing keyboard row7 selection makes Space share PB4 with original port1 fire; PA4 stays high unless port2 fire is grounded'),
                limitation='Normal C64 keyboard/joystick electrical matrix ghost combinations remain hardware behavior; no claim of arbitrary simultaneous-key ghost suppression',
                references=[
                    'https://bitsavers.org/components/mosTechnology/_dataBooks/1982_MOS_Technology_Data_Catalog.pdf',
                    'Authenticated original copy/poll bytes and five native v0.4 CIA1 snapshot module observations'])
