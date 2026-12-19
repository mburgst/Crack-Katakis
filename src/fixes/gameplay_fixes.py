"""Original-derived gameplay patches; production placement is owned by the build.

Only original file bytes and independently derived changes are accepted. This
module writes only a manifest, never source originals or live game RAM.
Every helper address MUST be reserved by the caller's memory map.
Isolated fixture confirmation is not a native release qualification.
"""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
LIVES_SELECTOR=bytes.fromhex('add640e000f003ad052960')
MODE_DISPATCH=bytes.fromhex('a5cb38e904c903b0f2c9029002a9808da32e20df2aeaeaeaea')
SWAP_MARKER=bytes.fromhex('a9808dd54060')
SWAP_SPEED_SETTER=bytes.fromhex('2cd5403004a902852460')

def _payload(prg,expected_base):
    if int.from_bytes(prg[:2],'little')!=expected_base:
        raise ValueError(f'Expected original PRG load address ${expected_base:04x}')
    return prg[2:]

def build_patches(core_low_bytes=None,core_high_bytes=None,lives_helper_address=0x0b69,
                  speed_marker_address=None,speed_setter_address=None):
    """Return reviewed patch dictionaries; helper installation is explicit.

    Inputs are full original PRGs including their two-byte load address.
    The parent build reserves $0b69-$0b73 for the lives selector. If the explicit
    value None is provided, the two HUD call patches are deferred and
    the exact required selector bytes are returned under ``lives_helper``.
    Speed retention is deferred unless BOTH helper addresses are supplied.
    The parent allocation is $0b04-$0b09 and $64b9-$64c2; the module does not
    presume those dead-prompt ranges are free in another loader layout.
    """
    if core_low_bytes is None:
        core_low_bytes=(ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg').read_bytes()
    if core_high_bytes is None:
        core_high_bytes=(ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage1.prg').read_bytes()
    images={'game-core-low':(0x899,_payload(core_low_bytes,0x899)),
            'game-core-high':(0x6c00,_payload(core_high_bytes,0x6c00))}
    patches=[]
    def add(role,address,before,after,reason):
        before=bytes.fromhex(before) if isinstance(before,str) else bytes(before)
        after=bytes(after)
        base,payload=images[role];offset=address-base
        if offset<0 or payload[offset:offset+len(before)]!=before:
            raise ValueError(f'Original bytes differ at {role} ${address:04x}')
        if len(before)!=len(after):raise ValueError('Patch must preserve resource length')
        if any(patch['role']==role and address<patch['address']+len(bytes.fromhex(patch['after_hex'])) and patch['address']<address+len(after)for patch in patches):
            raise ValueError('Gameplay patches overlap')
        patches.append(dict(role=role,address=address,before_hex=before.hex(),after_hex=after.hex(),reason=reason))
    add('game-core-high',0x6c3e,'8da32e',bytes([0xea]*3),
        'Preserve the just-played mode until both alternating players have had highscore eligibility evaluated.')
    add('game-core-high',0x6f41,'a5cbc904f013c905f007c906d0eda9802ca9018da32e20df2a',MODE_DISPATCH,
        'Set F1/F3/F5 mode explicitly and run original per-player initializer, resetting current player after highscore evaluation.')
    add('game-core-low',0x1536,'d005',bytes.fromhex('d002'),
        'Refresh derived satellite sprite/offset cache after restoring another player pod type; retain original detached-type normalization.')
    helper=dict(name='alternating_lives_selector',bytes_hex=LIVES_SELECTOR.hex(),bytes=len(LIVES_SELECTOR),
                preserves='X, Y and stack depth; A is selected player life count; renderer overwrites arithmetic flags',
                address=lives_helper_address,
                callsites=[dict(role='game-core-low',address=address,before_hex='bdd640')for address in (0x291b,0x370e)],
                deferred=lives_helper_address is None)
    if lives_helper_address is not None:
        if not 0<=lives_helper_address<=65536-len(LIVES_SELECTOR):raise ValueError('Helper out of range')
        if 0xb60<=lives_helper_address<0xbc0 and lives_helper_address!=0xb69:
            raise ValueError('Only parent-reserved $0b69 is available inside the loader wrapper')
        owners=[role for role,(base,payload)in images.items()if base<=lives_helper_address and lives_helper_address+len(LIVES_SELECTOR)<=base+len(payload)]
        if len(owners)!=1:raise ValueError('Helper address must belong to one supplied original core resource')
        role=owners[0];base,payload=images[role]
        before=payload[lives_helper_address-base:lives_helper_address-base+len(LIVES_SELECTOR)]
        add(role,lives_helper_address,before,LIVES_SELECTOR,
            'Install independently derived 11-byte P1/P2 lives selector in caller-reserved space.')
        call=bytes([0x20,lives_helper_address&255,lives_helper_address>>8])
        for address in (0x291b,0x370e):
            add('game-core-low',address,'bdd640',call,
                'Original LDA $40d6,X selects the completion flag for P2; select actual P2 counter at $2905.')
    if (speed_marker_address is None)!=(speed_setter_address is None):
        raise ValueError('Speed marker and setter allocations must be supplied together')
    speed_helper=dict(name='alternating_speed_retention',deferred=speed_marker_address is None,
                      marker=dict(address=speed_marker_address,bytes_hex=SWAP_MARKER.hex(),bytes=len(SWAP_MARKER)),
                      setter=dict(address=speed_setter_address,bytes_hex=SWAP_SPEED_SETTER.hex(),bytes=len(SWAP_SPEED_SETTER)),
                      callsites=[dict(role='game-core-low',address=0x2915,before_hex='eed540'),
                                 dict(role='game-core-low',address=0x1507,before_hex='a9028524')])
    if speed_marker_address is not None:
        for address,code,name in ((speed_marker_address,SWAP_MARKER,'turn-swap marker'),
                                  (speed_setter_address,SWAP_SPEED_SETTER,'incoming-speed setter')):
            if not 0<=address<=65536-len(code):raise ValueError('Speed helper out of range')
            owners=[role for role,(base,payload)in images.items()if base<=address and address+len(code)<=base+len(payload)]
            if len(owners)!=1:raise ValueError('Speed helper must belong to one supplied original core resource')
            if any(address<patch['address']+len(bytes.fromhex(patch['after_hex'])) and patch['address']<address+len(code)for patch in patches):
                raise ValueError('Speed helper overlaps another gameplay patch')
            role=owners[0];base,payload=images[role]
            add(role,address,payload[address-base:address-base+len(code)],code,
                'Install independently derived '+name+' in caller-reserved former disk-prompt bytes.')
        add('game-core-low',0x2915,'eed540',bytes([0x20,speed_marker_address&255,speed_marker_address>>8]),
            'Mark an alternating player swap distinctly from an own-player death; original code later clears the flag.')
        add('game-core-low',0x1507,'a9028524',bytes([0x20,speed_setter_address&255,speed_setter_address>>8,0xea]),
            'Keep the incoming player saved speed during a turn swap; retain original default speed on own-player death.')
    return dict(schema_version=1,status='original-derived; isolated fixtures passed; native integration pending',
                patches=patches,lives_helper=helper,speed_helper=speed_helper,
                unchanged_scopes=['loader-owned entrypoints $0b60/$0b77 and implementation $0b7d-$0bbf','ordinary score arithmetic','game physics','level graphics'],
                unresolved=['broader alternating inventory/checkpoint transitions','level-4 stale homing-chip state','all-level native qualification'])

if __name__=='__main__':
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--helper-address',type=lambda value:int(value,16),default=0xb69)
    parser.add_argument('--speed-marker-address',type=lambda value:int(value,16))
    parser.add_argument('--speed-setter-address',type=lambda value:int(value,16))
    parser.add_argument('--out',type=Path,default=ROOT/'analysis/gameplay-fixes/patch-manifest.json')
    args=parser.parse_args();result=build_patches(lives_helper_address=args.helper_address,
            speed_marker_address=args.speed_marker_address,speed_setter_address=args.speed_setter_address)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
