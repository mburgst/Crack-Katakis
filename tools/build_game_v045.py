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

from build_krill_backend_v044 import build as build_backend
from build_krill_save import build as build_saver
from build_loader_probe import DASM, C1541, symbols
from build_trainers import build as build_trainers
from build_frontend_v045 import build as build_frontend, BUILD as FRONTEND_BUILD
from build_options_v045 import source as option_source

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/fixes'))
from gameplay_fixes import build_patches,LIVES_SELECTOR
from level4_fix import PATCHES as LEVEL4_PATCHES
from ntsc_ending import build_patches as ending_adapter_patches
from krill_bus import build_patches as bus_patches
from ending_v04 import build_patches as ending_menu_patches
from intro_controls import build_patches as intro_control_patches
from ending_controls import build_patches as ending_control_patches
DALI=ROOT/'build/krill-dali-tool/dali-krill-r194.exe'
BUILD=ROOT/'build/game-v045'
CC1541=ROOT/'benchmarks/krill/toolchain/cc1541.exe'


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
    assert sha(DALI.read_bytes())=='4525c948e2c13c3c54a8583661cfd1065837b552d867f04bdbe26027a4a927f7','Pinned matching r194 Dali executable differs'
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
    patch('game-core-low',0x917,bytes.fromhex('4c03c0eaeaeaeaeaea'),
          'Retire the obsolete ending menu disk-load trampoline; the ending now restores its bundled menu locally.')
    patch('ending',0x83b2,bytes.fromhex('4c1709'),
          'Return from original ending through the reloadable menu; Krill has no Covert ZP05 timing constant.',bytes.fromhex('a2008a'))

    backend=build_backend()
    stream=dict(codec='Matching r194 Dali integrated in Krill',segments=[])
    syms=backend['symbols']
    ending_adapter=ending_adapter_patches(syms['ntscFlag'],originals['ending'])
    ending_adapter['required_companion_patch']['after_hex']='4c1709'
    ending_adapter['required_companion_patch']['reason']='Krill return reloads menu; no Covert-specific ZP05 write.'
    for p in ending_adapter['patches']:
        patch(p['role'],p['address'],bytes.fromhex(p['after_hex']),p['reason'],bytes.fromhex(p['before_hex']))
    ending_return=ending_menu_patches(syms['MemoryOnlyDecomp'],originals['ending'])
    for p in ending_return['patches']:
        patch(p['role'],p['address'],bytes.fromhex(p['after_hex']),p['reason'],bytes.fromhex(p['before_hex']))
    symbols_text='\n'.join(f'{key} = ${syms[key]:04x}' for key in
        ['GameBootDevice','GameLoaderFailure','InitLoader','BackendLoadRaw','BackendLoadPacked','MemoryOnlyDecomp'])
    symbols_text+='\nGameLoadPacked = $647a\nPackedAddressLo = $0abc\nPackedAddressHi = $0add\n'
    # Pinned r194 FAST SFX exit-JMP operand is at PRG offset $10e, hence
    # memory $0801+$010e-2=$090d. Warm reload selects C006 explicitly.
    symbols_text+='WarmSfxExitOperand = $090d\n'
    (BUILD/'game-symbols.inc').write_text(symbols_text)
    (BUILD/'lives-helper.bin').write_bytes(LIVES_SELECTOR)
    runtime,rs=assemble('src/loader/game-runtime-krill.s',BUILD/'runtime-flat.bin')
    assert rs['LivesSelector']==0xb69 and rs['GameLoadPacked']==0x647a
    patch('game-core-low',0xb60,runtime[:rs['WrapperEnd']-0xb60],
          'Install two-file Krill wrapper and independently derived player-lives selector.')
    assert rs['StableNmi']==0xb74
    patch('game-core-low',0xb7d,runtime[0xb7d-0xb60:0xba2-0xb60],
          'Replace obsolete third-command sequence with stable NMI locking during ROM-off loading; keep ZP swap at 0BA2.')
    patch('game-core-low',0x647a,bytes(0x64c4-0x647a),'Remove obsolete side-A prompt code.')
    patch('game-core-low',0x647a,runtime[0x647a-0xb60:rs['LoadPackedEnd']-0xb60],
          'Install packed loading with IRQ, sprite-enable and CPU-port preservation.')
    for segment in backend['segments']:
        if segment['start']>=0x6500:continue
        data=(ROOT/segment['path']).read_bytes()
        patch('game-core-low',segment['start'],data[2:],
              'Matching r194 Dali streaming decoder in the proved unused one-side prompt font.')
    for p in bus_patches(originals)['patches']:
        patch(p['role'],p['address'],bytes.fromhex(p['after_hex']),p['reason'],bytes.fromhex(p['before_hex']))
    for p in fixes['patches']:
        if p['address'] in (0xb04,0x64b9):
            patch(p['role'],p['address'],bytes.fromhex(p['after_hex']),p['reason'])
    trainer=build_trainers()
    # v0.4.5 fix: the F3/F5 scan saved $dc00 by reading it, which includes the
    # port-2 stick, and wrote it back. In team mode nothing rewrites $dc00, so a
    # direction stayed stuck after its release. Restore the game's idle $7f.
    for segment in trainer['segments']:
        if segment['start']<0x899:
            path=BUILD/'trainer-low-v045.prg';data=Path(segment['path']).read_bytes()
            # Left arrow instead of F1 skips the level: the key scan at $0799 reads row 7
            # once per frame and leaves its bit 1 in the operand of ORA # below.
            assert data[:2]==b'\x19\x08' and data[16:19]==bytes.fromhex('8d21d0')
            seed,scan=data[2:16],data[16:]
            head=scan[:0x856-0x827];tail=scan[0x871-0x827:]
            fixed=bytes.fromhex('8d21d0 a07f a9ff 8d00dc ad01dc 8d4008 a9fe 8d00dc ad01dc 4900 2960 0900 8c00dc'
                                'aa 4df965 8ef965 2df965 f043 8dfa65 0a0a b015 0ab003 4cfd0b')
            assert head==bytes.fromhex('8d21d0 ac00dc a9ff 8d00dc ad01dc 8d4108 a9fe 8d00dc ad01dc 4900 2970 8c00dc'
                                       'aa 4df965 8ef965 2df965 f045 8dfa65')
            boss=scan[0x862-0x827:0x871-0x827]
            new=fixed+boss+tail
            assert len(new)==len(scan)-1
            arrow_operand=0x827+fixed.index(b'\x09\x00')+1
            assert fixed[0x840-0x827-1:0x840-0x827+1]==b'\x49\x00'
            path.write_bytes(data[:2]+seed+new+b'\xea')
            segment['path']=str(path)
    for segment in trainer['segments']:
        if segment['start']>=0x899:
            patch('game-core-low',segment['start'],Path(segment['path']).read_bytes()[2:],
                  'Original-derived level-completion adapter for the optional level-skip hotkey.')
    patch('game-core-low',0xb1b,bytes.fromhex('d00a')+bytes.fromhex('aa290249028d')+arrow_operand.to_bytes(2,'little')+bytes.fromhex('8a60'),
          'Skip former padding (file ID+1 is never 0); it now holds the helper that hands the left arrow key to the level skip.',b'\xea'*12)
    patch('game-core-low',0xbcc,bytes.fromhex('adfc6560'),
          'Return the status from the transient saver and its exact readback verification.')
    # v0.4.5: no resident zero-page cache. The game's $90-$ff are parked in the
    # bottom of the stack page only while a level loads; the loader side starts
    # from zeros. This frees $0799-$0826 for the in-game trainer switches.
    patch('game-core-low',0x8db,bytes.fromhex('a200acf765eaeaea'),
          'No zero-page cache to seed; X=0 and the selected start level in Y as before.',
          bytes.fromhex('b5029d9907e8d0f8'))
    patch('game-core-low',0x8c4,bytes.fromhex('9d9906'),
          'Startup clear ends at $0798, the last byte of the game state; $0799-$0898 is resident trainer code.',
          bytes.fromhex('9d0007'))
    patch('game-core-low',0x8e5,bytes.fromhex('8c0002'),
          'Use selected original start level after cache seed.',bytes.fromhex('8e0002'))
    patch('game-core-low',0xba2,bytes.fromhex('a290b5009d8000a9009500e8d0f4e6cc60ea'),
          'Before loading: park $90-$ff at $0110-$017f, clear them for the loader and KERNAL; $cc=1 keeps the KERNAL cursor off, whose blinking would write $ce under the title code.',
          bytes.fromhex('a200b50248bd99079502689d9907e8d0f160'))
    assert rs['LoadPackedEnd']<=0x64a7 and not any(current['game-core-low'][0x64a7-bases['game-core-low']:0x64b9-bases['game-core-low']])
    patch('game-core-low',0x64a7,bytes.fromhex('a290bd80009500e8d0f860'),
          'After loading: bring the game zero page back from $0110-$017f.',bytes(11))
    patch('game-core-low',0xb57,bytes.fromhex('20a764'),'Restore instead of swap after a level load.',bytes.fromhex('20a20b'))
    saving,ss=assemble('src/loader/game-save-krill.s',BUILD/'save.bin')
    patch('game-core-high',0x7271,bytes(0x72d2-0x7271),'Remove obsolete scratch/open bytewise saver.')
    patch('game-core-high',0x7271,saving,
          'Use the transient official Krill/KERNAL saver, reload overwritten high core and retain failure UI.')

    # The original intro remains available, with its old loader and physical
    # check removed independently. Its original visual routines are retained.
    for address,expected in [(0xa29b,'9d0065'),(0xa2a1,'9d0066'),
                             (0xa2c6,'207092'),(0xa2cc,'204565')]:
        patch('intro',address,b'\xea'*3,'Bypass original loader/protection operation inside the presentation.',bytes.fromhex(expected))
    patch('intro',0xa2cf,bytes.fromhex('60eaea'),'Return from original presentation to the new boot program.',bytes.fromhex('4ca903'))
    patch('intro',0xa2e2,bytes(0x200),'Remove the unused embedded original fastloader.')
    patch('intro',0xb752,bytes(bases['intro']+len(current['intro'])-0xb752),
          'Remove unreachable copied physical-protection host code and drive payload.')

    intro_controls=intro_control_patches(originals['intro'], bases['intro'].to_bytes(2,'little')+bytes(current['intro']))
    for p in intro_controls['patches']:
        patch('intro',p['address'],bytes.fromhex(p['after_hex']),p['reason'],bytes.fromhex(p['before_hex']))

    resources=[]
    auxiliary=[]
    packed_addresses=[0]*33
    (BUILD/'resources').mkdir(exist_ok=True)
    (BUILD/'files').mkdir(exist_ok=True)

    def pack(file_id,role,prg,original_hash=None,low=False,wire_prg=None):
        target=BUILD/'resources'/f'{file_id:02X}-{role}.prg';target.write_bytes(prg)
        wire_target=target
        if wire_prg is not None:
            wire_target=target.with_name(target.stem+'-container.prg')
            wire_target.write_bytes(wire_prg)
        else:wire_prg=prg
        packed=BUILD/'files'/f'{file_id:02X}.prg'
        command=[DALI]
        if low:command+=['--no-inplace','--relocate-packed','26624']
        command+=['-o',packed,wire_target]
        packed.with_suffix('.log').write_text(run(command))
        data=packed.read_bytes();destination=int.from_bytes(prg[:2],'little')
        wire_destination=int.from_bytes(wire_prg[:2],'little')
        assert int.from_bytes(data[2:4],'big')==wire_destination,(role,data[:6].hex(),wire_destination)
        address=int.from_bytes(data[:2],'little');packed_addresses[file_id]=address
        record=dict(id=file_id,role=role,destination=f'${destination:04x}',raw_bytes=len(prg),
            source=str(target.relative_to(ROOT)),embedded=False,packed=str(packed.relative_to(ROOT)),
            packed_bytes=len(data),packed_sha256=sha(data),dos_blocks=math.ceil(len(data)/254),
            packed_load_address=address,packed_format='PRG placement LE + destination BE + matching r194 Dali stream')
        if original_hash:record.update(original_prg_sha256=original_hash,patched_prg_sha256=sha(prg))
        if wire_target!=target:
            record.update(wire_source=str(wire_target.relative_to(ROOT)),wire_destination=f'${wire_destination:04x}',
                wire_raw_bytes=len(wire_prg),wire_prg_sha256=sha(wire_prg),
                scope='Logical original-derived ending remains independently reconstructed; physical file also contains its menu cache.')
        return record

    # Every resource except the low core can be packed before the source-address
    # table is installed. Low02 is packed last to break the table dependency.
    for index,row in enumerate(rows):
        if index in (2,27):continue
        role=row['role'];prg=bases[role].to_bytes(2,'little')+current[role]
        resources.append(pack(index,role,prg,sha(originals[role])))

    error_data,error_symbols=assemble('src/loader/save-error.s',BUILD/'save-error.bin')
    er=pack(0x1e,'save-error-overlay',b'\x46\x73'+error_data);er['symbols']=error_symbols;auxiliary.append(er)
    frontend=build_frontend(BUILD/'game-symbols.inc')
    options_asm,options=option_source();(BUILD/'options.s').write_text(options_asm)
    options_bin,os=assemble(BUILD/'options.s',BUILD/'options.bin')
    boot,bs=assemble('src/boot.s',BUILD/'boot-code.bin',[f'-DFORCE_KERNAL={int(force_kernal)}'])
    assert bs['BootStart']==0x80d and bs['BootCodeEnd']<=0x819
    assert syms['InitLoader']==0x9000 and syms['GameInitEnd']<0xb900
    assert frontend['symbols']['FrontendCodeEnd']<=0xcc00
    assert os['ApplyOptions']==0xcc00 and os['ApplyOptionsEnd']<=0xcda0
    overlay=bytearray((FRONTEND_BUILD/'frontend.bin').read_bytes())
    overlay[0xcc00-0xc000:0xcc00-0xc000+len(options_bin)]=options_bin
    init=(ROOT/backend['init_path']).read_bytes()
    init_source=BUILD/'resources/1C-loader-init.prg';init_source.write_bytes(b'\x00\x90'+init)
    auxiliary.append(dict(id=0x1c,role='loader-init',destination='$9000',raw_bytes=len(init)+2,
        source=str(init_source.relative_to(ROOT)),embedded=True,storage='Single bootstrap SFX file1C; no separate installer file'))
    menu=pack(0x1d,'menu-overlay',b'\x00\xc0'+overlay,low=True)
    menu.update(embedded=True,storage='Bootstrap SFX and compressed cache inside ending1B; no separate menu DOS file')
    auxiliary.append(menu)
    cache=(ROOT/menu['packed']).read_bytes()[2:]
    assert len(cache)<=0x73f9-0x6800,('Ending menu cache exceeds audited free range',len(cache))
    ending_controls=ending_control_patches(originals['ending'], bases['ending'].to_bytes(2,'little')+bytes(current['ending']))
    for p in ending_controls['patches']:
        patch('ending',p['address'],bytes.fromhex(p['after_hex']),p['reason'],bytes.fromhex(p['before_hex']))
    ending_logical=bases['ending'].to_bytes(2,'little')+current['ending']
    ending_container=bytearray(0xbced-0x6800)
    assert bases['ending']+len(current['ending'])==0xbced
    ending_container[:len(cache)]=cache
    ending_container[0x73f9-0x6800:]=current['ending']
    resources.append(pack(0x1b,'ending',ending_logical,sha(originals['ending']),
        wire_prg=b'\x00\x68'+ending_container))
    saver=build_saver(ROOT/'build/krill-game-backend-v044',BUILD/'save-overlay')
    assert saver['end_exclusive']<=0x8f00,'Menu reset rollback buffer overlaps saver'
    auxiliary.append(pack(0x20,'save-overlay',(BUILD/'save-overlay/save.prg').read_bytes()))
    highscore=ROOT/'analysis/vice-original-side1/files/01-HI.prg'
    hi=highscore.read_bytes();assert len(hi)==243 and hi[:2]==b'\x0f\x67'
    (BUILD/'files/1F.prg').write_bytes(hi);packed_addresses[0x1f]=0x670f
    packed_addresses[2]=0x6800
    packed_addresses[0x1c]=0x0801  # Raw bootstrap reload, never packed API.
    table=bytes(a&255 for a in packed_addresses)+bytes(a>>8 for a in packed_addresses)
    assert len(table)==66 and backend['packed_address_table']['lo']==0xabc and backend['packed_address_table']['hi']==0xadd
    patch('game-core-low',0xabc,table,'Source addresses for standard ROM LOAD plus matching in-place memory decompression; includes save overlay20.')
    low=bases['game-core-low'].to_bytes(2,'little')+current['game-core-low']
    resources.append(pack(2,'game-core-low',low,sha(originals['game-core-low']),low=True))
    resources.sort(key=lambda r:r['id'])
    end=frontend['end_exclusive'];image=bytearray(end-0x801)
    def put(address,data):
        assert 0x801<=address and address+len(data)<=end
        image[address-0x801:address-0x801+len(data)]=data
    put(0x801,boot)
    for segment in trainer['segments']:
        if segment['start']<0x899:put(segment['start'],Path(segment['path']).read_bytes()[2:])
    for segment in backend['segments']:put(segment['start'],(ROOT/segment['path']).read_bytes()[2:])
    # Before the deferred native install, the already-resident adapters can
    # read persistent scores through the active ROM/cartridge hook. There is
    # no drive program yet. InitLoader restores its pristine dispatch templates.
    for public,target in (('BackendLoadRaw','KernalRawAID'),('BackendLoadPacked','KernalPackedAID')):
        put(syms[public],b'\x4c'+syms[target].to_bytes(2,'little'))
    # Initial RUN reaches the trainer using this one file. The installer is
    # consumed only when an action needs it; Low02 then reuses the active mode.
    # A warm policy change raw-loads this same SFX, preserving settings/scores.
    put(0xabc,table);put(0x670d,hi);put(0xc000,overlay)
    put(0x9000,init)
    kit=(FRONTEND_BUILD/'kit/trainer-menu.bin').read_bytes()
    assert 0x9000+len(init)<=0xb000 and 0xb000+len(kit)<=0xc000,'Kit menu overlaps the loader initializer or frontend'
    put(0xb000,kit)
    put(0xb60,runtime[:0xba2-0xb60])
    put(0x647a,runtime[0x647a-0xb60:rs['LoadPackedEnd']-0xb60])
    base=BUILD/'boot-unpacked.prg';base.write_bytes(b'\x01\x08'+image)
    boot_packed=BUILD/'katakis.prg'
    (BUILD/'boot-pack.log').write_text(run([DALI,'--sfx','49152','--01','54','-o',boot_packed,base]))
    sfx=boot_packed.read_bytes()
    assert sfx[0x10d:0x110]==bytes.fromhex('4c00c0'),'Pinned FAST SFX exit encoding changed'
    assert 0x801+len(sfx)-2<0x6188,'Warm raw bootstrap would overwrite active decoder'
    relocated_sfx_start=(sfx[0x34]+1)<<8
    assert relocated_sfx_start>=0xd200,'Relocated SFX stream would overwrite warm state under I/O'
    disk=BUILD/('katakis-kernal.d64' if force_kernal else 'katakis-auto.d64')
    if disk.exists():disk.unlink()
    command=[CC1541,'-n','katakis','-i','ka','-S','4','-f','1c','-w',boot_packed]
    for r in resources+auxiliary:
        if not r.get('embedded'):command+=['-f',f"{r['id']:02x}",'-w',ROOT/r['packed']]
    command+=['-f','1f','-w',BUILD/'files/1F.prg',disk]
    (BUILD/'disk-build.log').write_text(run(command))
    assert disk.stat().st_size==174848
    blocks=sum(r.get('dos_blocks',0) for r in resources+auxiliary if not r.get('embedded'))+math.ceil(boot_packed.stat().st_size/254)+1
    assert blocks<=664,blocks
    report=dict(status='Krill integration candidate; native game and save qualification pending',
        version='0.4.5',force_kernal=force_kernal,disk=str(disk.relative_to(ROOT)),disk_sha256=sha(disk.read_bytes()),
        d64_bytes=disk.stat().st_size,occupied_file_blocks=blocks,free_file_blocks=664-blocks,
        disk_layout='cc1541 modulo interleave4; ordinary DOS files',embedded_low_core=False,
        buffered_low_core_restore=True,boot_prg_bytes=boot_packed.stat().st_size,
        boot_unpacked_sha256=sha(base.read_bytes()),boot_prg_sha256=sha(boot_packed.read_bytes()),
        boot_filename='1C',boot_sfx_exit_operand=0x90d,boot_sfx_cold_target=0xc000,
        boot_sfx_relocated_stream_start=relocated_sfx_start,
        warm_state_buffer=dict(start=0xd000,end_exclusive=0xd103,visibility='RAM under I/O; copied with CPU port34'),
        cold_dispatch='KERNAL adapters, no drive install; native setup deferred until an action needs it',
        lazy_highscore_load=True,lazy_loader_initialization=True,onefile_startup=True,
        combined_ending_menu=dict(file_id=0x1b,wire_destination=0x6800,original_ending_entry=0x73f9,
            menu_destination=0xc000,cache_bytes=len(cache),cache_capacity=3065,return_disk_reads=0,
            menu_prg_sha256=sha(b'\x00\xc0'+overlay),cache_sha256=sha(cache)),
        resources=resources,auxiliary_resources=auxiliary,patches=patches,backend=backend,stream=stream,
        intro_controls=intro_controls,ending_controls=ending_controls,gameplay_fixes=fixes,ntsc_ending_adapter=ending_adapter,ending_menu_return=ending_return,trainer=trainer,frontend=frontend,options=options,
        saver=saver,runtime_symbols=rs,gameplay_tested=False,sd2iec_hardware_tested=False)
    output=BUILD/('manifest-kernal.json' if force_kernal else 'manifest-auto.json')
    output.write_text(json.dumps(report,indent=2)+'\n')
    for r in rows:assert Path(r['output']).read_bytes()==originals[r['role']]
    print(json.dumps({k:report[k] for k in ('status','version','disk','disk_sha256','occupied_file_blocks','free_file_blocks','boot_prg_bytes')},indent=2))
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kernal',action='store_true')
    parser.add_argument('--catalog',type=Path,help='Catalog from a fresh original NBZ extraction.')
    parser.add_argument('--out',type=Path,default=BUILD)
    args=parser.parse_args();build(args.kernal,args.catalog,args.out)
