"""Missing trainer options derived independently from original Katakis code.

These are disposable-frontend patches, with no additional resident code/data.
The master and option-bit checks belong to the caller. No reference release
bytes or implementations are accepted as inputs.
"""
from pathlib import Path
import hashlib,json

ROOT=Path(__file__).resolve().parents[2]
SATELLITE_FALLBACK=bytes.fromhex('a90085318534a90185332061354c3d15ea')

def build_options(core_low_bytes=None):
    raw=core_low_bytes or (ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg').read_bytes()
    if int.from_bytes(raw[:2],'little')!=0x0899:raise ValueError('Original low core must load at $0899')
    payload=raw[2:]
    def item(address,before,after,reason):
        expected=bytes.fromhex(before);replacement=bytes.fromhex(after)if isinstance(after,str)else bytes(after)
        if payload[address-0x899:address-0x899+len(expected)]!=expected:
            raise ValueError(f'Original bytes differ at ${address:04x}')
        if len(expected)!=len(replacement):raise ValueError('Patch must retain resource length')
        return dict(role='game-core-low',address=address,original_hex=expected.hex(),
                    before_hex=expected.hex(),after_hex=replacement.hex(),bytes=len(expected),reason=reason)
    satellite=[item(0x1566,'a9008529852a8d00d08531853285338534',SATELLITE_FALLBACK,
        'At the ordinary no-pod respawn fallback, reset the original fallback direction scratch/pod-flight latch, grant original base satellite type1, rebuild its original cache, and continue original attached-pod setup. Existing legitimate restored pod types keep their ordinary path; Keep and Maximum Gear compose without overlap.')]
    boss=[item(0x5cb2,'38ad98','4cc35c',
               'After original collision and weak-row guards accept a normal player shot, use the original boss-defeat request rather than subtracting HP.'),
          item(0x5d0b,'ad7949','4c285d',
               'After original power-shot collision and weak-row guards, request the original boss defeat.'),
          item(0x5d3b,'38ad98','4c4b5d',
               'After original missile collision and weak-row guards, request the original boss defeat; retain its preceding missile-impact effect.')]
    return dict(schema_version=1,source_sha256=hashlib.sha256(raw).hexdigest(),
        phase='disposable frontend; apply only when master and corresponding option bit are on',
        proposed_flags=dict(address=0x65fb,always_start_satellite_mask=1,one_hit_bosses_mask=2),
        satellite_patches=satellite,one_hit_boss_patches=boss,
        extra_resident_bytes=0,extra_resident_state_bytes=0,
        semantics=dict(satellite='Base original type1 at every otherwise empty spawn. Ordinary retained pods still restore; Keep preserves collected types when selected, Maximum Gear remains dominant. Other gear/speed/missile/shield defaults are unchanged.',
                       bosses='One actual player projectile contact accepted by the original damage/weak-row logic requests the original defeat. No hit, invulnerable/wrong row, empty space and scenery do not trigger it. F3 immediate defeat remains a separate hotkey.'),
        precedence='No byte overlap with Keep or Maximum Gear. Maximum Gear bypasses the fallback entirely and selects type4; Keep selects whether stronger collected pods survive death.',
        status='Original-derived; see analysis/trainers/missing-options-proof.json and MISSING-OPTIONS.md for qualification')

def select_options(master=False,satellite=False,one_hit=False,core_low_bytes=None):
    options=build_options(core_low_bytes);patches=[]
    if master:
        if satellite:patches+=options['satellite_patches']
        if one_hit:patches+=options['one_hit_boss_patches']
    return dict(master=bool(master),satellite=bool(master and satellite),
                one_hit_bosses=bool(master and one_hit),patches=patches)

if __name__=='__main__':
    result=build_options();out=ROOT/'analysis/trainers/missing-options.json'
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
