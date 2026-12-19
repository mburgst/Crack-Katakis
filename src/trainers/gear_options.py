"""Original-derived frontend patch data; no extra resident helper allocation.

Apply enabled sets after the qualified gameplay patches. The disposable frontend
owns the master/option checks. Max gear takes priority over keep gear at shared
respawn sites; all options off yields no frontend patches.
"""
from pathlib import Path
import hashlib,json

ROOT=Path(__file__).resolve().parents[2]
KEEP_POD_GATE=bytes.fromhex('add5400d1003f03aa533f036eaea')
KEEP_SPEED_SETTER=bytes.fromhex('add540d004a902852460')
QUALIFIED_SPEED_SETTER=bytes.fromhex('2cd5403004a902852460')

def build_options(core_low_bytes=None):
    if core_low_bytes is None:
        core_low_bytes=(ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg').read_bytes()
    if int.from_bytes(core_low_bytes[:2],'little')!=0x899:raise ValueError('Original low core must load at $0899')
    payload=core_low_bytes[2:]
    def item(address,expected_original,after,reason,expected_qualified=None,additional_variants=()):
        before=bytes.fromhex(expected_original);after=bytes.fromhex(after)if isinstance(after,str)else after
        if payload[address-0x899:address-0x899+len(before)]!=before:
            raise ValueError(f'Original bytes differ at ${address:04x}')
        if len(before)!=len(after):raise ValueError('Frontend patch must preserve length')
        qualified=before if expected_qualified is None else bytes.fromhex(expected_qualified)
        return dict(role='game-core-low',address=address,original_hex=before.hex(),before_hex=qualified.hex(),
                    current_expected_variants=list(dict.fromkeys([qualified.hex(),before.hex(),*additional_variants])),
                    after_hex=after.hex(),bytes=len(after),reason=reason)
    keep=[item(0x34a3,'ad7742','4c0235','Retain collected weapon/shield/missile progress while original death and transition continue.'),
          item(0x1524,'a532f03eadd540d005ad1003f034',KEEP_POD_GATE,
               'Restore a collected pod after death or level transition; clear stale pod state on a new game.'),
          item(0x64b9,'cea213a9009d9acdca10',KEEP_SPEED_SETTER,
               'Retain speed on any death/swap while initial setup keeps the normal default.',QUALIFIED_SPEED_SETTER.hex())]
    maximum=[item(0x08cd,'8d1a22','ad1a22','Retain frontend-initialized maximum missile level.'),
             item(0x08d0,'8d152d','8e152d','Clear shield progress using the original zero X.'),
             item(0x08d3,'8d0f2d','ad0f2d','Retain frontend-initialized maximum shield upgrade level.'),
             item(0x08d7,'d3','01','Initialize the original level-2 missile control value.'),
             item(0x1507,'a9028524','a9048524','Select speed4 on every spawn.',expected_qualified='20b964ea'),
             item(0x1524,'a532f03eadd540d005ad','a90485332061354c3d15','Select pod4 and rebuild its cache on every spawn.',
                  additional_variants=(KEEP_POD_GATE[:10].hex(),)),
             item(0x1c30,'c624','a524','Prevent slowdown pickups reducing maximum speed.'),
             item(0x42b2,'c4c407010000','d3d301281200','Initialize the main weapon to original maximum sprite/colour/damage/level.'),
             item(0x4059,'00000000020200000000c4c4c4c4070701010000000000000000d3d39a9a4c4c3a3a',
                  '01010404040412120000d3d3d3d301012828030300000202000001019a9a4c4c3a3a',
                  'Initialize both original player records with maximum gear while retaining checkpoint/callback defaults.')]
    return dict(schema_version=1,source_sha256=hashlib.sha256(core_low_bytes).hexdigest(),
                phase='frontend after qualified gameplay/loader installation',
                option_flags=dict(master=0x65f2,keep_upgrades=0x65f6,max_gear=0x65f8),
                keep_patches=keep,max_patches=maximum,
                max_frontend_pokes=[dict(address=0x221a,value=2,reason='Maximum missile level before new-game startup.'),
                                    dict(address=0x2d0f,value=3,reason='Maximum shield upgrade before new-game startup.')],
                overlap_policy='Apply keep first, max second; only selected options under master may apply.',
                all_options_off_patches=[],status='Original-derived; Keep and Max isolated CPU fixtures passed; native pending',
                caveats=['Native alternating-player and level-transition qualification pending.',
                         'Keep preserves upgrade levels/progress and pod/speed, not the temporary active shield after death.',
                         'The speed patch expects the qualified helper at $64b9 already installed.'])

def select_options(master=False,keep=False,maximum=False,core_low_bytes=None):
    """Return ordered selected patches; false master guarantees an empty set."""
    options=build_options(core_low_bytes);patches=[];pokes=[]
    if master:
        if keep:patches.extend(options['keep_patches'])
        if maximum:
            patches.extend(options['max_patches']);pokes.extend(options['max_frontend_pokes'])
    return dict(patches=patches,pokes=pokes,master=bool(master),keep=bool(master and keep),
                maximum=bool(master and maximum),order='keep then maximum')

if __name__=='__main__':
    result=build_options();out=ROOT/'analysis/trainers/gear-options.json';out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
