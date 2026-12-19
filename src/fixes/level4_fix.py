"""Independent original-code restart fix for surviving homing entities.

This module does not write any file. The caller owns integration and release
qualification. The one-byte change is derived from the original restart loop,
not from any external crack or fix implementation.
"""

LOAD_ADDRESS = 0x0899
ADDRESS = 0x15B8
EXPECTED = bytes.fromhex('9d1805')
REPLACEMENT = bytes.fromhex('9d2505')
PATCHES = [{'address': ADDRESS, 'expected': EXPECTED, 'replacement': REPLACEMENT,
            'reason': 'Restart clear must include every entity-active slot through $057C'}]


def apply_level4_fix(payload, load_address=LOAD_ADDRESS):
    """Return a patched copy of a raw loaded payload, after exact byte checks."""
    result = bytearray(payload)
    offset = ADDRESS - load_address
    if offset < 0 or offset + len(EXPECTED) > len(result):
        raise ValueError('Restart clear site is outside the supplied payload')
    if result[offset:offset + len(EXPECTED)] != EXPECTED:
        raise ValueError('Unexpected original restart-clear instruction at $15B8')
    result[offset:offset + len(REPLACEMENT)] = REPLACEMENT
    return bytes(result)
