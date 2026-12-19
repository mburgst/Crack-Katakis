"""Build the disposable native C64 frontend and a BASIC preview probe."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'src/frontend-v02.s'
BUILD=ROOT/'build/frontend'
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
    if game_symbols is None:game_symbols=ROOT/'build/game/game-symbols.inc'
    (BUILD/'game-symbols.inc').write_bytes(Path(game_symbols).read_bytes())
    original=(ROOT/'analysis/vice-original-side1/files/01-HI.prg').read_bytes()
    assert len(original)==243 and original[:2]==b'\x0f\x67'
    (BUILD/'default-hi.bin').write_bytes(original[2:])
    resident=(ROOT/'build/game-backend/resident.bin').read_bytes()
    assert len(resident)==256
    # Preserve GameBootDevice=$65EB and all option flags while restoring the
    # complete fast runtime, including sprite-range methods, after KERNAL mode.
    (BUILD/'menu-fast-resident.bin').write_bytes(resident[:0xeb])
    decoder=(ROOT/'tools/vendor/dali-035/dzx0_dali.asm').read_text()
    decoder,count=re.subn(r'(?m)^INPLACE\s*=\s*1\s*$','INPLACE = 0',decoder)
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
    assert names['FastResidentTemplate']==0xcda0 and names['GameBootDevice']==0x65eb
    assert raw[0xda0:0xda0+0xeb]==resident[:0xeb]
    assert names['FrontendCodeEnd']<=0xcc00 and names['FrontendEnd']<=0xd000
    assert len(raw)==names['FrontendEnd']-0xc000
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
    report={'scope':'Disposable native C64 text frontend only; no game trainer hooks applied',
            'entry':0xc000,'end_exclusive':names['FrontendEnd'],'bytes':len(raw),
            'source_sha256':sha(SOURCE.read_bytes()),'binary_sha256':sha(raw),
            'assembler_sha256':sha(DASM.read_bytes()),'command':command,'symbols':names,
            'fast_runtime_restore':dict(template=0xcda0,bytes=0xeb,destination=0x6500,
                end_exclusive=0x65eb,sha256=sha(resident[:0xeb]),preserved_boot_device=0x65eb),
            'settings_range':'65f2-65fe','defaults':'all flags off, level1, AUTO loader, SHOW original intro',
            'main_text_layout':text_layout(raw,names['MainText']),
            'help_text_layout':text_layout(raw,names['HelpText']),
            'preview_path':str((BUILD/'preview.prg').relative_to(ROOT)),
            'preview_return':0x2003,'preview_done':done}
    (BUILD/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    report=build()
    print(json.dumps({key:value for key,value in report.items() if key!='symbols'},indent=2))
