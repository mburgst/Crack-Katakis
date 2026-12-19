"""Rebuild an original-derived, one-side Katakis integration candidate.

This is not the final Ultimate qualification. Every patch records its original
bytes, original resources stay unchanged, and reference cracks are never inputs.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

from build_game_backend import build as build_backend
from build_stream_depacker import build as build_stream
from build_loader_probe import DASM, C1541, symbols
from build_trainers import build as build_trainers
from build_frontend import build as build_frontend
from build_options_v02 import source as option_source

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/fixes'))
from gameplay_fixes import build_patches,LIVES_SELECTOR
from level4_fix import PATCHES as LEVEL4_PATCHES
from ntsc_ending import build_patches as ending_adapter_patches
DALI=Path(r'C:\C64\Tools\dali035-win_x64\dali035.exe')
BUILD=ROOT/'build/game'


def sha(data):return hashlib.sha256(data).hexdigest()


def run(command):
    result=subprocess.run([str(x) for x in command],cwd=BUILD,capture_output=True,text=True,timeout=180)
    if result.returncode:raise RuntimeError(result.stdout+result.stderr)
    return result.stdout+result.stderr


def assemble(source,output,defines=()):
    sym=output.with_suffix('.sym')
    log=run([DASM,ROOT/source,'-f3',f'-o{output}',f'-s{sym}',
             f'-l{output.with_suffix(".lst")}',f'-I{BUILD}',*defines])
    output.with_suffix('.log').write_text(log)
    return output.read_bytes(),symbols(sym)


def build(force_kernal=False,catalog_path=None,output_dir=None):
    global BUILD
    if output_dir is not None:BUILD=Path(output_dir).resolve()
    BUILD.mkdir(parents=True,exist_ok=True)
    assert sha(DALI.read_bytes())=='7845c0809abd05193f1dffab6e7ba665a39355a2946846571f955e20ac1bac4a','Pinned Dali035 executable differs'
    catalog=json.loads(Path(catalog_path or ROOT/'analysis/resource-extraction/catalog.json').read_text())
    rows=catalog['resources']
    assert len(rows)==28
    originals={r['role']:Path(r['output']).read_bytes() for r in rows}
    for r in rows:assert sha(originals[r['role']])==r['prg_sha256']
    current={key:bytearray(value[2:]) for key,value in originals.items()}
    bases={key:int.from_bytes(value[:2],'little') for key,value in originals.items()}
    patches=[]

    def patch(role,address,after,reason,expected=None):
        start=address-bases[role];after=bytes(after)
        before=bytes(current[role][start:start+len(after)])
        assert start>=0 and len(before)==len(after),(role,hex(address))
        if expected is not None:assert before==bytes(expected),(role,hex(address),before.hex())
        current[role][start:start+len(after)]=after
        patches.append(dict(role=role,address=f'${address:04x}',bytes=len(after),
                            before_hex=before.hex(),after_hex=after.hex(),reason=reason))

    fixes=build_patches(originals['game-core-low'],originals['game-core-high'],0xb69,0xb04,0x64b9)
    for p in fixes['patches']:
        if p['address'] in (0xb69,0xb04,0x64b9):continue # Helpers installed after loader placement.
        patch(p['role'],p['address'],bytes.fromhex(p['after_hex']),p['reason'],bytes.fromhex(p['before_hex']))
    for p in LEVEL4_PATCHES:
        patch('game-core-low',p['address'],p['replacement'],p['reason'],p['expected'])
    patch('game-core-high',0x6f56,bytes.fromhex('20b90b'),
          'After original per-player initialization, clear completion flags left by the previous game.',b'\xea'*3)
    patch('game-core-low',0x0aad,b'\xea'*3,
          'Remove obsolete ending sector assignment; reserve its former command fields for the new-game flag reset.',bytes.fromhex('8db90b'))
    patch('game-core-low',0x64ef,b'\xea'*3,
          'Remove obsolete high-core sector assignment; keep the resident new-game reset intact.',bytes.fromhex('8eb90b'))
    patch('game-core-low',0x0bb9,bytes.fromhex('8ed3408ed44060'),
          'Reset both player completion flags using X=0 returned by original $2adf; prevents stale warm-game turn skipping.')
    patch('game-core-high',0x6cb6,bytes.fromhex('a9a0ea'),
          'Remove original opcode-tamper sabotage while retaining its normal-path cycle cost.',bytes.fromhex('adbe2b'))
    patch('game-core-low',0x2897,bytes.fromhex('a901ea'),
          'Disable the original first-level large-life diversion; normal enemy continuation remains.',bytes.fromhex('ad0002'))
    patch('game-core-low',0xa97,b'\xea\xea','One side: remove the level-six disk-flip branch.',b'\xf0\x23')
    patch('game-core-low',0x6473,bytes.fromhex('4cc464'),
          'One side: bypass the game-over return-side-A prompt, retaining its preceding fire wait.',bytes.fromhex('ad0002'))
    patch('game-core-low',0xaa7,b'\x1b','Ending uses packed file 1B.',b'\x11')
    patch('game-core-low',0x64e9,b'\x01','Reload high core from packed file 01 after game over.',b'\x09')
    patch('game-core-low',0xbc0,bytes(range(3,27,2)),'Map all twelve main-level file IDs.')
    # Packed pairs have consecutive IDs. Remove the old track/sector tables
    # and derive the companion from the main ID, reserving $0bcc-$0bef for
    # save verification without adding resident RAM or changing $0923/$0b2a.
    for address,load in ((0x908,'adc00b'),(0xb0f,'bdc00b')):
        pair=bytes.fromhex(load+'8db40b1869018db80b')
        patch('game-core-low',address,pair+b'\xea'*(24-len(pair)),
              'Derive companion file ID from main+1; remove obsolete track/sector assignments.')
    patch('game-core-low',0x914,bytes.fromhex('4c2009'),
          'Skip the separately entered ending-to-menu reload trampoline.')
    patch('game-core-low',0x917,bytes.fromhex('78a91d207a644c03c0'),
          'After ending fire, reload the complete disposable menu overlay and reenter its fixed $c003 adapter.')
    patch('ending',0x83b2,bytes.fromhex('a90385054c1709'),
          'Restore Covert NTSC transfer-delay constant in ZP05 after original ending uses that byte, then replace obsolete side-A restart with menu return.',bytes.fromhex('a2008a9d00cc9d'))

    backend=build_backend(0x6188,1)
    stream=build_stream(False,0x6506)
    syms=backend['symbols']
    ending_adapter=ending_adapter_patches(syms['ntscFlag'],originals['ending'])
    for p in ending_adapter['patches']:
        patch(p['role'],p['address'],bytes.fromhex(p['after_hex']),p['reason'],bytes.fromhex(p['before_hex']))
    symbols_text='\n'.join(f'{key} = ${syms[key]:04x}' for key in
        ['GameBootDevice','GameLoaderFailure','InitLoader','OpenFile','GetByte','SaveFile',
         'fileOpen','zpSrcLo','zpSrcHi','zpBitsLo','zpBitsHi'])
    symbols_text+='\nStreamDepack = $6188\nGameLoadPacked = $647a\n'
    (BUILD/'game-symbols.inc').write_text(symbols_text)
    (BUILD/'lives-helper.bin').write_bytes(LIVES_SELECTOR)
    runtime,rs=assemble('src/loader/game-runtime.s',BUILD/'runtime-flat.bin')
    assert rs['LivesSelector']==0xb69 and rs['GameLoadPacked']==0x647a
    patch('game-core-low',0xb60,runtime[:rs['WrapperEnd']-0xb60],
          'Install two-file Covert wrapper and independently derived player-lives selector.')
    assert rs['StableNmi']==0xb74
    patch('game-core-low',0xb7d,runtime[0xb7d-0xb60:0xba2-0xb60],
          'Replace obsolete third-command sequence with stable NMI locking during ROM-off loading; keep ZP swap at 0BA2.')
    patch('game-core-low',0x647a,bytes(0x64c4-0x647a),'Remove obsolete side-A prompt code.')
    patch('game-core-low',0x647a,runtime[0x647a-0xb60:rs['LoadPackedEnd']-0xb60],
          'Install packed loading with IRQ, sprite-enable and CPU-port preservation.')
    for segment in stream['segments']:
        data=(ROOT/segment['path']).read_bytes()
        patch('game-core-low',segment['start'],data[2:],
              'Matching Dali035 streaming decoder in reclaimed disk-prompt code/font.')
    for p in fixes['patches']:
        if p['address'] in (0xb04,0x64b9):
            patch(p['role'],p['address'],bytes.fromhex(p['after_hex']),p['reason'])
    trainer=build_trainers()
    for segment in trainer['segments']:
        if segment['start']>=0x899:
            patch('game-core-low',segment['start'],Path(segment['path']).read_bytes()[2:],
                  'Original-derived level-completion adapter for the optional F1 hotkey.')
    verify,vs=assemble('src/loader/verify-save.s',BUILD/'verify-save.bin')
    patch('game-core-low',0xbcc,verify,
          'Replace obsolete sector/companion tables with exact preallocated-save readback verification.')
    patch('game-core-low',0x8db,bytes.fromhex('201908eaeaeaeaea'),
          'Seed the 128-byte KERNAL/loader ZP cache; free $0819-$0898 for resident trainer.',
          bytes.fromhex('b5029d9907e8d0f8'))
    patch('game-core-low',0x8e5,bytes.fromhex('8c0002'),
          'Use selected original start level after cache seed.',bytes.fromhex('8e0002'))
    patch('game-core-low',0xba2,bytes.fromhex('a280b51048bd19079510689d1907e8d0f160'),
          'Swap $90-$ff/$00-$0f only, preserving live gameplay ZP $10-$8f.',
          bytes.fromhex('a200b50248bd99079502689d9907e8d0f160'))
    saving,ss=assemble('src/loader/game-save.s',BUILD/'save.bin')
    patch('game-core-high',0x7271,bytes(0x72d2-0x7271),'Remove obsolete scratch/open bytewise saver.')
    patch('game-core-high',0x7271,saving,
          'Save the preallocated high-score file through the active Covert backend with sprites/IRQ suspended.')

    # The original intro remains available, with its old loader and physical
    # check removed independently. Its original visual routines are retained.
    for address,expected in [(0xa29b,'9d0065'),(0xa2a1,'9d0066'),
                             (0xa2c6,'207092'),(0xa2cc,'204565')]:
        patch('intro',address,b'\xea'*3,'Bypass original loader/protection operation inside the presentation.',bytes.fromhex(expected))
    patch('intro',0xa2cf,bytes.fromhex('60eaea'),'Return from original presentation to the new boot program.',bytes.fromhex('4ca903'))
    patch('intro',0xa2e2,bytes(0x200),'Remove the unused embedded original fastloader.')
    patch('intro',0xb752,bytes(bases['intro']+len(current['intro'])-0xb752),
          'Remove unreachable copied physical-protection host code and drive payload.')

    resources=[]
    for index,row in enumerate(rows):
        role=row['role'];prg=bases[role].to_bytes(2,'little')+current[role]
        target=BUILD/'resources'/f'{index:02X}-{role}.prg'
        target.parent.mkdir(exist_ok=True);target.write_bytes(prg)
        record=dict(id=index,role=role,destination=f'${bases[role]:04x}',
                    original_prg_sha256=sha(originals[role]),patched_prg_sha256=sha(prg),
                    raw_bytes=len(prg),source=str(target.relative_to(ROOT)),embedded=False)
        if True:
            packed=BUILD/'files'/f'{index:02X}.prg';packed.parent.mkdir(exist_ok=True)
            result=run([DALI,'--no-inplace','-o',packed,target])
            packed.with_suffix('.log').write_text(result)
            data=packed.read_bytes()
            assert int.from_bytes(data[2:4],'little')==bases[role]
            # Covert opens a byte stream: the destination word is followed by
            # the matching Dali stream; the packer's placement header is omitted.
            packed.write_bytes(data[2:])
            record.update(packed=str(packed.relative_to(ROOT)),packed_bytes=len(data)-2,
                          packed_sha256=sha(data[2:]),dos_blocks=math.ceil((len(data)-2)/254))
        resources.append(record)

    error_data,error_symbols=assemble('src/loader/save-error.s',BUILD/'save-error.bin')
    error_prg=BUILD/'resources/1E-save-error.prg'
    error_prg.write_bytes(b'\x46\x73'+error_data)
    error_packed=BUILD/'files/1E.prg'
    run([DALI,'--no-inplace','-o',error_packed,error_prg])
    error_stream=error_packed.read_bytes()[2:]
    assert error_stream[:2]==b'\x46\x73'
    error_packed.write_bytes(error_stream)
    auxiliary=[dict(id=0x1e,role='save-error-overlay',destination='$7346',
        source=str(error_prg.relative_to(ROOT)),packed=str(error_packed.relative_to(ROOT)),
        raw_bytes=len(error_data)+2,packed_bytes=len(error_stream),
        packed_sha256=sha(error_stream),dos_blocks=math.ceil(len(error_stream)/254),
        symbols=error_symbols)]

    frontend=build_frontend(BUILD/'game-symbols.inc')
    options_asm,options=option_source()
    (BUILD/'options.s').write_text(options_asm)
    options_bin,os=assemble(BUILD/'options.s',BUILD/'options.bin')
    boot,bs=assemble('src/boot.s',BUILD/'boot-code.bin',[f'-DFORCE_KERNAL={int(force_kernal)}'])
    assert bs['BootStart']==0x80d
    assert syms['InitLoader']==0x9000 and syms['GameInitEnd']<=0xa000
    assert bs['BootCodeEnd']<=0x819 and frontend['symbols']['FrontendCodeEnd']<=0xcc00
    assert os['ApplyOptions']==0xcc00 and os['ApplyOptionsEnd']<=0xcda0
    end=frontend['end_exclusive'];image=bytearray(end-0x801)
    def put(address,data):
        assert 0x801<=address and address+len(data)<=end
        image[address-0x801:address-0x801+len(data)]=data
    put(0x801,boot)
    for segment in trainer['segments']:
        if segment['start']<0x899:put(segment['start'],Path(segment['path']).read_bytes()[2:])
    put(0x6500,(ROOT/'build/game-backend/resident.bin').read_bytes())
    highscore=ROOT/'analysis/vice-original-side1/files/01-HI.prg'
    hi=highscore.read_bytes();assert len(hi)==243 and hi[:2]==b'\x0f\x67'
    put(0x670d,hi)
    put(0x9000,(ROOT/'build/game-backend/init.bin').read_bytes())
    overlay=bytearray((ROOT/'build/frontend/frontend.bin').read_bytes())
    overlay[0xcc00-0xc000:0xcc00-0xc000+len(options_bin)]=options_bin
    put(0xc000,overlay)
    for file_id,name,address,payload in [(0x1c,'loader-init',0x9000,(ROOT/'build/game-backend/init.bin').read_bytes()),
                                         (0x1d,'menu-overlay',0xc000,bytes(overlay))]:
        raw=BUILD/'resources'/f'{file_id:02X}-{name}.prg';raw.write_bytes(address.to_bytes(2,'little')+payload)
        packed=BUILD/'files'/f'{file_id:02X}.prg'
        run([DALI,'--no-inplace','-o',packed,raw]);stream_data=packed.read_bytes()[2:];packed.write_bytes(stream_data)
        auxiliary.append(dict(id=file_id,role=name,destination=f'${address:04x}',source=str(raw.relative_to(ROOT)),
            packed=str(packed.relative_to(ROOT)),raw_bytes=len(payload)+2,packed_bytes=len(stream_data),
            packed_sha256=sha(stream_data),dos_blocks=math.ceil(len(stream_data)/254)))
    base=BUILD/'boot-unpacked.prg';base.write_bytes(b'\x01\x08'+image)
    boot_packed=BUILD/'katakis.prg'
    (BUILD/'boot-pack.log').write_text(run([DALI,'--sfx','2061','--01','54','-o',boot_packed,base]))
    (BUILD/'files/1F.prg').write_bytes(hi)
    disk=BUILD/('katakis-kernal.d64' if force_kernal else 'katakis-auto.d64')
    if disk.exists():disk.unlink()
    command=[C1541,'-format','katakis,ka','d64',disk,'-write',boot_packed,'katakis']
    for r in resources+auxiliary:
        if not r.get('embedded'):command+=['-write',ROOT/r['packed'],f'{r["id"]:02x}']
    command+=['-write',BUILD/'files/1F.prg','1f']
    (BUILD/'disk-build.log').write_text(run(command))
    assert disk.stat().st_size==174848
    blocks=sum(r.get('dos_blocks',0) for r in resources+auxiliary)+math.ceil(boot_packed.stat().st_size/254)+1
    assert blocks<=664,blocks
    report=dict(status='integration candidate; native game and fixes qualification pending',
                force_kernal=force_kernal,disk=str(disk.relative_to(ROOT)),disk_sha256=sha(disk.read_bytes()),
                d64_bytes=disk.stat().st_size,occupied_file_blocks=blocks,free_file_blocks=664-blocks,
                embedded_low_core=False,buffered_low_core_restore=True,boot_prg_bytes=boot_packed.stat().st_size,
                boot_unpacked_sha256=sha(base.read_bytes()),boot_prg_sha256=sha(boot_packed.read_bytes()),
                resources=resources,auxiliary_resources=auxiliary,patches=patches,backend=backend,stream=stream,
                gameplay_fixes=fixes,ntsc_ending_adapter=ending_adapter,trainer=trainer,frontend=frontend,options=options,
                gameplay_tested=False,sd2iec_hardware_tested=False)
    output=BUILD/('manifest-kernal.json' if force_kernal else 'manifest-auto.json')
    output.write_text(json.dumps(report,indent=2)+'\n')
    for r in rows:assert Path(r['output']).read_bytes()==originals[r['role']]
    print(json.dumps({k:v for k,v in report.items() if k not in ('resources','patches','backend','stream','gameplay_fixes','trainer','frontend','options')},indent=2))
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kernal',action='store_true')
    parser.add_argument('--catalog',type=Path,help='Catalog from a fresh original NBZ extraction.')
    parser.add_argument('--out',type=Path,default=BUILD)
    args=parser.parse_args();build(args.kernal,args.catalog,args.out)
