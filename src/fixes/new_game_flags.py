"""Original-derived reset of stale alternating-player completion flags.

The caller owns $0bb9-$0bbf after replacing the original track/sector loader.
Apply after the qualified mode dispatcher and compact pair-file setup.
"""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[2]
HELPER=bytes.fromhex('8ed3408ed44060')

def build_patches(core_low_bytes=None,core_high_bytes=None):
    if core_low_bytes is None:core_low_bytes=(ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg').read_bytes()
    if core_high_bytes is None:core_high_bytes=(ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage1.prg').read_bytes()
    images={'game-core-low':core_low_bytes,'game-core-high':core_high_bytes};patches=[]
    def add(role,address,original,qualified,after,reason):
        raw=images[role];base=int.from_bytes(raw[:2],'little');expected=bytes.fromhex(original)
        assert raw[address-base+2:address-base+2+len(expected)]==expected,(role,hex(address))
        replacement=bytes.fromhex(after)if isinstance(after,str)else after
        assert len(replacement)==len(expected)
        patches.append(dict(role=role,address=address,original_hex=expected.hex(),before_hex=qualified,
                            after_hex=replacement.hex(),reason=reason))
    add('game-core-low',0xbb9,'00414180004141','00414180004141',HELPER,
        'Clear both previous-game completion flags with original initializer X=0; obsolete sector/third-command fields are reserved.')
    add('game-core-low',0xaad,'8db90b','8db90b','eaeaea',
        'Remove obsolete ending-sector write that would overwrite the new reset helper; retain A for following ending-state stores.')
    add('game-core-low',0x64ef,'8eb90b','8eb90b','eaeaea',
        'Remove obsolete high-core reload-sector write that would overwrite the reset helper before title selection.')
    add('game-core-high',0x6f56,'2e20df','eaeaea','20b90b',
        'After original 2ADF returns X=0, reset completion flags for every newly selected F1/F3/F5 game.')
    return dict(status='Original-derived patch manifest; qualification evidence recorded separately',patches=patches,
                phase='After qualified mode dispatcher and modern pair-loader installation',
                original_sources={role:hashlib.sha256(raw).hexdigest()for role,raw in images.items()},
                required_removed_old_writes=[0x091d,0x0b24,0x0aad,0x64ef],helper_range='$0bb9-$0bbf',
                scope='Reset previous-game completion/dead-player flags; does not independently diagnose same-level checkpoint inheritance.')

if __name__=='__main__':
    result=build_patches();out=ROOT/'analysis/new-game-flags/patch-manifest.json';out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
