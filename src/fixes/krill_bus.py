"""Original-derived VIC bank stores for Krill's CIA2 bus ownership contract.

Only decoded instructions with verified control-flow boundaries are patched.
Krill requires DD00 output values 0..3, whereas the original preserves bits2..7
read from the port. Both game setup sequences select bank0 (VIC RAM C000).
Changing AND's immediate mask preserves instruction size and cycle count; the
following original LDA restores A/N/Z before any subsequent original branch.
"""
from pathlib import Path
import hashlib

ROOT=Path(__file__).resolve().parents[2]
ORIGINALS={
    'game-core-high':('analysis/resource-extraction/side1-bootstrap/game-stage1.prg',
        '4a0b555a16477ed048caccf83858c3a62fea9786e9e1c121767d07fe9c17ba5c'),
    'game-core-low':('analysis/resource-extraction/side1-bootstrap/game-stage2.prg',
        'ef77bf0b4d14a34a310fe4654d23cf3ede58459b205cb9f8cbab2edb8c14a99f')}
SITES=(
    dict(role='game-core-high',address=0x6c45,context_address=0x6c41,
         context_hex='ad00dd29fc8d00dda934',after_lda=0x6c4b,
         entry='Original title initialization after $6C00 SEI and screen/state clear'),
    dict(role='game-core-low',address=0x1469,context_address=0x1465,
         context_hex='ad00dd29fc8d00dda930',after_lda=0x146f,
         entry='Original display setup entry $145A after level resources load'))


def build_patches(originals=None):
    """Return only two one-byte, original-hash-bound mask repairs."""
    originals=originals or {role:(ROOT/path).read_bytes() for role,(path,_) in ORIGINALS.items()}
    patches=[]
    for site in SITES:
        role=site['role'];raw=bytes(originals[role]);digest=hashlib.sha256(raw).hexdigest()
        if digest!=ORIGINALS[role][1]:raise ValueError('Expected authenticated original '+role)
        base=int.from_bytes(raw[:2],'little');at=site['context_address']-base+2
        if raw[at:at+10].hex()!=site['context_hex']:
            raise ValueError('Original decoded CIA2 sequence differs at '+hex(site['context_address']))
        patches.append(dict(role=role,address=site['address'],bytes=1,
            before_hex='fc',after_hex='00',source_sha256=digest,
            context_address=site['context_address'],context_hex=site['context_hex'],
            decoded='LDA $DD00; AND #$FC -> AND #$00; STA $DD00; original LDA immediate',
            reason='Select original VIC bank0 while releasing all upper CIA2 port bits as required by Krill; identical byte length and instruction cycles. Original following LDA restores A/N/Z before continuation.'))
    return dict(schema_version=1,patches=patches,extra_bytes=0,extra_cycles=0,
        contract='After Krill installation every game VIC-bank DD00 write must contain only bits0..1; no mask of read upper bits may be written back.',
        reference='benchmarks/krill/vendor/upstream/loader/README: Setting the VIC bank',
        unchanged_live_stores=[dict(role='intro',address=0xad9c,value=0),
            dict(role='intro',address=0xb306,value=3),dict(role='ending',address=0x7402,value=0)],
        removed_original_loader_stores=[0xa38e,0xa3aa,0xa3b1,0xa3be,0xa3d7,0xa3ee,0xa464],
        original_dd02_direct_writes_found=0,
        limit='DD00/DD02 static candidates are individually classified; matching bytes inside graphics/music data are not patches. Native Krill game-wide I/O ownership remains a separate integration gate.')
