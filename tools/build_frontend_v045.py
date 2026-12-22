"""Build the v0.4.5 frontend with the TrainerMenuKit menu (kit binary at $B000)."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'src/frontend-v045.s'
KIT=Path(r'C:\C64\Source\TrainerMenuKit')
BUILD=ROOT/'build/frontend-v045'
DASM=ROOT/'tests/probe-loader/toolchain/dasm.exe'
ACME=Path(r'C:\C64\Tools\acme\acme.exe')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def symbols(path):
    result={}
    for line in path.read_text().splitlines():
        match=re.match(r'^(\w+)\s+([0-9a-fA-F]{4})\s',line)
        if match:result[match[1]]=int(match[2],16)
    return result


def text_layout(raw,address):
    start=address-0xc000;stop=raw.index(0,start);payload=raw[start:stop]
    rows=[];column=0;row=0;maximum=0
    for value in payload:
        if value==147:
            row=column=0
        elif value==13:
            maximum=max(maximum,column);rows.append(column);row+=1;column=0
        elif value>=32:
            column+=1
    rows.append(column);maximum=max(maximum,column)
    assert maximum<40 and row<24,(maximum,row)
    return {'rows_used':row+1,'maximum_printable_columns':maximum,'row_widths':rows}


def build(game_symbols=None):
    BUILD.mkdir(parents=True,exist_ok=True)
    if game_symbols is None:game_symbols=ROOT/'build/game-v044/game-symbols.inc'
    (BUILD/'game-symbols.inc').write_bytes(Path(game_symbols).read_bytes())
    built=subprocess.run(['python',str(KIT/'tools/build_menu.py'),str(ROOT/'TrainerMenu/katakis_menu_v045.json'),str(BUILD/'kit')],capture_output=True,text=True)
    if built.returncode:raise RuntimeError(built.stdout+built.stderr)
    (BUILD/'trainer-menu.inc').write_bytes((BUILD/'kit/trainer-menu.inc').read_bytes())
    (BUILD/'ingame_keys.s').write_bytes((ROOT/'src/trainers/ingame_keys.s').read_bytes())
    original=(ROOT/'analysis/vice-original-side1/files/01-HI.prg').read_bytes()
    assert len(original)==243 and original[:2]==b'\x0f\x67'
    (BUILD/'default-hi.bin').write_bytes(original[2:])
    decoder=(ROOT/'benchmarks/krill/vendor/upstream/loader/tools/dali/dzx0_dali.asm').read_text()
    decoder,count=re.subn(r'(?m)^INPLACE\s*=\s*\d+\s*$','INPLACE = 0',decoder)
    assert count==1
    decoder,count=re.subn(r'(?m)^SETUP_LZ_DST\s*=\s*\d+\s*$','SETUP_LZ_DST = 1',decoder)
    assert count==1
    (BUILD/'menu-decoder-source.asm').write_text(decoder)
    (BUILD/'menu-decoder-wrapper.asm').write_text('* = $ceb0\n!src "menu-decoder-source.asm"\n')
    assembled=subprocess.run([str(ACME),'-f','plain','-o','menu-depacker.bin','menu-decoder-wrapper.asm'],cwd=BUILD,capture_output=True,text=True)
    if assembled.returncode:raise RuntimeError(assembled.stdout+assembled.stderr)
    command=[str(DASM),str(SOURCE),'-f3',f'-o{BUILD/"frontend.bin"}',
             f'-s{BUILD/"frontend.sym"}',f'-l{BUILD/"frontend.lst"}']
    result=subprocess.run(command,cwd=BUILD,capture_output=True,text=True,timeout=30)
    (BUILD/'assembly.log').write_text(result.stdout+result.stderr)
    if result.returncode:raise RuntimeError(result.stdout+result.stderr)
    raw=(BUILD/'frontend.bin').read_bytes();names=symbols(BUILD/'frontend.sym')
    assert names['FrontendEntry']==0xc000 and names['FrontendReenter']==0xc003
    assert names['FrontendWarmEntry']==0xc006 and names['WarmSfxExitOperand']==0x090d
    assert names['BackupScores']==0x8f00
    assert names['RuntimeFontBackup']==0xcda0 and names['GameBootDevice']==0x65eb
    assert names['ReadFire']==0xce87 and names['MenuInputCodeEnd']<=0xceb0
    assert names['InstallKeys']==0xcb00 and names['InstallKeysEnd']<=0xcc00 and names['FrontendEnd']<=0xd000
    assert len(raw)==names['FrontendEnd']-0xc000
    assert names['KeysEntry']==0x0799 and names['KeysEnd']<=0x0827,'In-game switches reach into the F1/F3/F5 code'
    assert b'\x9d\x98\x07' in raw[names['InstallKeys']-0xc000:][:16],'Install copy must use absolute indexing'
    (BUILD/'frontend.prg').write_bytes(b'\x00\xc0'+raw)
    preview=bytearray(0xc000+len(raw)-0x801)
    preview[:12]=bytes.fromhex('0b080a009e38313932000000')
    # SYS8192: call frontend, preserve returned CPU state in a result area.
    code=bytes.fromhex('2000c008688df01fa5018df11f8ef21f8cf31f')
    done=0x2000+len(code)
    code+=bytes([0x4c,done&255,done>>8])
    preview[0x2000-0x801:0x2000-0x801+len(code)]=code
    preview[0xc000-0x801:]=raw
    (BUILD/'preview.prg').write_bytes(b'\x01\x08'+preview)
    report={'scope':'Isolated v0.4.5 native C64 text frontend; original game trainer hooks remain separate',
            'entry':0xc000,'end_exclusive':names['FrontendEnd'],'bytes':len(raw),
            'source_sha256':sha(SOURCE.read_bytes()),'binary_sha256':sha(raw),
            'assembler_sha256':sha(DASM.read_bytes()),'command':command,'symbols':names,
            'runtime_font_backup':dict(buffer=0xcda0,bytes=0xe7,source=0x6188,
                scope='Preserve live Krill decompressor self-modification across Low02 restore'),
            'lazy_startup':dict(menu_precedes_disk_io=True,boot_file_id=0x1c,
                loader_ready=0x6703,init_available=0x6704,init_available_values={1:'No prior native reset',2:'Possible previous native reset'},scores_loaded=0x6705,
                installed_policy=0x6706,pending_action=0x6707,
                start_action=1,ending_action=2,
                warm_exit_operand=0x090d,warm_entry=0xc006,
                warm_score_buffer=[0xd000,0xd0f3],warm_option_buffer=[0xd0f3,0xd100],
                warm_boot_device=0xd100,warm_scores_loaded=0xd101,warm_action=0xd102,
                menu_reset_backup=[0x8f00,0x8ff1]),
            'settings_range':'65f2-65fe','defaults':'all flags off, level1, AUTO loader, SHOW original intro',
            'start_controls':dict(main_menu=['Return','Space','joystick port1 fire','joystick port2 fire'],
                main_read=names['ReadMenuKey'],fire_read=names['ReadFire'],
                wait_release=names['WaitRelease'],start_release=names['FrontendStartGame'],
                policy='Release all keys and both fire buttons after menu entry/reentry and after start acceptance; start release precedes all game loads',
                dialogs='Help/scores keep Return; score reset keeps Y/N; added starts are main-menu only',
                cia='No new CIA stores; SCNKEY leaves row7 selected, combined PA4/PB4 read uses existing configuration'),
            'kit_menu':json.loads((BUILD/'kit/report.json').read_text()),
            'help_text_layout':text_layout(raw,names['HelpText']),
            'preview_path':str((BUILD/'preview.prg').relative_to(ROOT)),
            'preview_return':0x2003,'preview_done':done}
    (BUILD/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    report=build()
    print(json.dumps({key:value for key,value in report.items() if key!='symbols'},indent=2))
