"""Build a hash-pinned Krill production candidate in an independent directory.

Pristine generic upstream is never modified. Changes are generated work copies.
"""
from pathlib import Path
import argparse,hashlib,json,re,shutil,subprocess,zipfile

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'benchmarks/krill'
VENDOR=HERE/'vendor/upstream'
CC=HERE/'toolchain/cc65/bin'
SOURCE_ARCHIVE_SHA256='c273980bb81eb5b16e6163869cec147fc76e27bdba6d03e8a3438b8251aa00f1'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(cmd,cwd):
    r=subprocess.run(list(map(str,cmd)),cwd=cwd,capture_output=True,text=True,timeout=120)
    if r.returncode:raise RuntimeError(r.stdout+r.stderr)
    return r.stdout+r.stderr

def verify_vendor():
    """The pinned archive must also be the actual bytes being assembled."""
    archive=HERE/'vendor/loader-v194.zip'
    assert sha(archive)==SOURCE_ARCHIVE_SHA256,'Pinned Krill source archive changed'
    checked=0
    with zipfile.ZipFile(archive) as source:
        for entry in source.infolist():
            if entry.is_dir():continue
            target=VENDOR/entry.filename
            assert target.is_file() and target.read_bytes()==source.read(entry),'Pristine vendor differs from archive: '+entry.filename
            checked+=1
    return checked

def build_profile(output=None,*,compressed=True,raw=True,fallback=True,split=False,memory=False):
    verified_sources=verify_vendor()
    build=Path(output or ROOT/'build/krill-production-profile-v044').resolve();build.mkdir(parents=True,exist_ok=True)
    work=build/'work';shutil.copytree(VENDOR,work,dirs_exist_ok=True)
    edits=[]
    def change(path,before,after,reason):
        p=work/path;text=p.read_text();assert text.count(before)==1,(path,before)
        p.write_text(text.replace(before,after));edits.append(dict(path=path,before=before,after=after,reason=reason))
    change('loader/src/drives/drivecode1541.s','TEMP                   = LINKSECTOR41','TEMP                   = .lobyte(checksum + 1)','Author 2024 block-cache fix')
    change('loader/src/drives/drivecode1541.s','beq nostepwait; stepping to adjacent track:','beq initlinktb; stepping to adjacent track:','Author 2024 adjacent-track fix')
    config=(VENDOR/'loader/include/config.inc').read_text()
    settings={'DECOMPRESSOR':'DECOMPRESSORS::ZX0' if compressed else 'DECOMPRESSORS::NONE',
              'LOAD_COMPD_API':str(int(compressed)),'LOAD_RAW_API':str(int(raw)),
              'NTSC_COMPATIBILITY':'1','LOAD_VIA_KERNAL_FALLBACK':str(int(fallback)),
              'FILENAME_MAXLENGTH':'2','MEM_DECOMP_API':str(int(memory))}
    for name,value in settings.items():
        pattern=r'(?m)^'+(r'DECOMPRESSOR\s*=\s*' if name=='DECOMPRESSOR' else r'\.define '+name+r'\s+')+r'[^;\n]+'
        replacement=f'DECOMPRESSOR = {value} ' if name=='DECOMPRESSOR' else f'.define {name} {value} '
        config,n=re.subn(pattern,replacement,config);assert n==1,name
    (build/'loaderconfig.inc').write_text(config)
    if split:
        change('loader/src/resident.s','    .include "decompress/zx0decomp.s"',
               '    .segment "DISKIO_DEPACK"\n    .org $6188\n    .include "decompress/zx0decomp.s"',
               'Place matching integrated Dali decompressor in proved dead one-side prompt font')
    src=work/'loader/src'
    common=[CC/'ca65.exe','--cpu','6502X','-g','-t','c64','-D','PLATFORM=64',
            '-I',src,'-I',work/'shared','-I',work/'loader/include','-D','EXTCONFIGPATH','-I',build]
    logs=[]
    for name,define in [('install','INSTADDR=0x9000'),('resident','RESIADDR=0x6500')]:
        logs.append(run(common+['-D',define,'-o',build/(name+'.o'),src/(name+'.s')],src))
    link='''MEMORY {
 ZPRAM: start=$e0, size=$20;
 INSTALLRAM: start=$8ffe, size=$4002, file="install.prg";
 RESIDENTRAM: start=$64fe, size=$1002, file="resident.prg";
 DEPACKRAM: start=$6188, size=$400, file="depack.bin";
}
SEGMENTS {
 DISKIO_ZP: load=ZPRAM, type=zp;
 DISKIO: load=RESIDENTRAM;
 DISKIO_INSTALL: load=INSTALLRAM;
'''+(' DISKIO_DEPACK: load=DEPACKRAM;\n' if split else '')+'}\n'
    (build/'link.cfg').write_text(link)
    logs.append(run([CC/'ld65.exe','-C','link.cfg','-m','backend.map','-Ln','backend.lbl','resident.o','install.o'],build))
    symbols={name:int(value,16) for value,name in re.findall(r'^al\s+([0-9a-fA-F]+)\s+\.(\S+)',(build/'backend.lbl').read_text(),re.M)}
    install=(build/'install.prg').read_bytes();resident=(build/'resident.prg').read_bytes()
    report=dict(loader='Krill r194 production profile + author 2024 drive fixes',
       configuration=settings,source_edits=edits,symbols=symbols,
       source_archive_sha256=sha(HERE/'vendor/loader-v194.zip'),
       archive_files_verified=verified_sources,
       installer_bytes=len(install)-2,resident_bytes=len(resident)-2,
       depack_bytes=(build/'depack.bin').stat().st_size if split else 0,
       ca65_sha256=sha(CC/'ca65.exe'),ld65_sha256=sha(CC/'ld65.exe'))
    (build/'assembly.log').write_text('\n'.join(logs));(build/'backend.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

def build(output=None):
    """Build the production split native+Dali backend and standard ROM fallback.

    All returned segment PRGs must be installed. Never load flat inter-segment
    gaps wholesale. The source/table ABI is documented in the manifest.
    """
    folder=Path(output or ROOT/'build/krill-game-backend-v044').resolve()
    profile=build_profile(folder,compressed=True,raw=True,fallback=False,split=True,memory=True)
    assert profile['source_archive_sha256']==SOURCE_ARCHIVE_SHA256
    work=folder/'work';src=work/'loader/src';edits=profile['source_edits']
    p=src/'resident.s';text=p.read_text()
    text=text.replace('.include "kernal.inc"','.include "kernal.inc"\n.export pollblock',1)
    text=text.replace('memdecomp:\n',' .segment "K_MEMORY"\n .org $6500\nmemdecomp:\n',1)
    text=text.replace('.segment "DISKIO_DEPACK"','.segment "K_FONT"',1)
    p.write_text(text)
    edits.append(dict(path='loader/src/resident.s',reason='Export pollblock for bounded memory-only decoding; relocate memory entry and matching Dali font segment',after_sha256=sha(p)))
    p=src/'decompress/zx0decomp.s';text=p.read_text()
    before='\t\t\tbcc .lz_eof';assert text.count(before)==1
    text=text.replace(before,'\t\t\tbcs :+\n\t\t\tjmp .lz_eof\n:\n',1)
    before='\n.lz_refill_bits\n';at=text.rfind(before);assert at>=0
    text=text[:at]+text[at:].replace(before,'\n.segment "K_TAIL"\n.org $6512\n.lz_refill_bits\n',1)
    p.write_text(text)
    edits.append(dict(path='loader/src/decompress/zx0decomp.s',reason='Move compact Elias helper outside low-core output; make cross-segment EOF branch absolute',after_sha256=sha(p)))
    common=[CC/'ca65.exe','--cpu','6502X','-g','-t','c64','-D','PLATFORM=64',
            '-I',src,'-I',work/'shared','-I',work/'loader/include','-D','EXTCONFIGPATH','-I',folder]
    logs=[]
    for name,define in [('install','INSTADDR=0x9100'),('resident','RESIADDR=0x6600')]:
        logs.append(run(common+['-D',define,'-o',folder/(name+'.o'),src/(name+'.s')],src))
    logs.append(run(common+['-o',folder/'adapter.o',ROOT/'src/loader/krill-adapter.s'],folder))
    link='''MEMORY {
 ZPRAM: start=$e0, size=$20;
 INSTALLRAM: start=$90fe, size=$1c02, file="install.prg";
 RESIDENTRAM: start=$65fe, size=$101, file="resident.prg";
 FONT: start=$6188, size=$100, file="font.bin";
 MEMORY: start=$6500, size=$12, file="memory.bin";
 TAIL: start=$6512, size=$25, file="tail.bin";
 ADAPTER: start=$6537, size=$b2, file="adapter.bin";
 META: start=$65e9, size=$17, file="meta.bin";
 INIT: start=$9000, size=$100, file="init-adapter.bin";
 TEMPLATES: start=$ad00, size=$300, file="templates.bin";
}
SEGMENTS {
 DISKIO_ZP: load=ZPRAM, type=zp;
 DISKIO: load=RESIDENTRAM;
 DISKIO_INSTALL: load=INSTALLRAM;
 K_FONT: load=FONT;
 K_MEMORY: load=MEMORY;
 K_TAIL: load=TAIL;
 K_ADAPTER: load=ADAPTER;
 K_META: load=META;
 K_INIT: load=INIT, optional=yes;
 K_TEMPLATES: load=TEMPLATES, optional=yes;
}
'''
    (folder/'link.cfg').write_text(link)
    objects=['resident.o','install.o','adapter.o']
    linkcmd=[CC/'ld65.exe','-C','link.cfg','-m','backend.map','-Ln','backend.lbl',*objects]
    logs.append(run(linkcmd,folder))
    paths=['resident.prg','font.bin','memory.bin','tail.bin','adapter.bin']
    first={n:sha(folder/n) for n in paths}
    assert (folder/'resident.prg').stat().st_size==257
    assert (folder/'font.bin').stat().st_size==231
    assert (folder/'memory.bin').stat().st_size==18
    assert (folder/'tail.bin').stat().st_size==37
    assert (folder/'adapter.bin').stat().st_size==178
    logs.append(run(common+['-o',folder/'init-adapter.o',ROOT/'src/loader/krill-init-v044.s'],folder))
    logs.append(run(linkcmd+['init-adapter.o'],folder))
    assert first=={n:sha(folder/n) for n in paths},'Template inclusion changed installed runtime bytes'
    symbols={name:int(value,16) for value,name in re.findall(r'^al\s+([0-9a-fA-F]+)\s+\.(\S+)',(folder/'backend.lbl').read_text(),re.M)}
    assert symbols['loadraw']==0x6600 and symbols['memdecomp']==0x6500
    assert symbols['BackendLoadRaw']==0x65e3 and symbols['BackendLoadPacked']==0x65e6
    assert symbols['loaderMode']==0x65e9 and symbols['GameBootDevice']==0x65eb
    assert symbols['loader_zp_first']==0xe0 and symbols['loader_zp_last']==0xef
    native=(folder/'resident.prg').read_bytes()[2:]
    poll=symbols['pollblock']-0x6600;assert native[poll:poll+2]==bytes.fromhex('a903')
    descriptions=[('native',0x6600,native,True),('memory',0x6500,(folder/'memory.bin').read_bytes(),True),
                  ('tail',0x6512,(folder/'tail.bin').read_bytes(),True),('font',0x6188,(folder/'font.bin').read_bytes(),True),
                  ('adapter',0x6537,(folder/'adapter.bin').read_bytes(),True),('metadata',0x65e9,(folder/'meta.bin').read_bytes(),False)]
    segments=[]
    for name,address,payload,restore in descriptions:
        filename=folder/f'{name}-segment.prg';filename.write_bytes(address.to_bytes(2,'little')+payload)
        segments.append(dict(name=name,start=address,end_exclusive=address+len(payload),bytes=len(payload),
                             path=str(filename.relative_to(ROOT)),prg_sha256=sha(filename),restore_on_install=restore))
    init_bytes=bytearray(symbols['GameInitEnd']-0x9000)
    for address,payload in [(0x9000,(folder/'init-adapter.bin').read_bytes()),(0x9100,(folder/'install.prg').read_bytes()[2:]),
                            (0xad00,(folder/'templates.bin').read_bytes())]:
        init_bytes[address-0x9000:address-0x9000+len(payload)]=payload
    (folder/'init.bin').write_bytes(init_bytes);(folder/'init.prg').write_bytes(b'\0\x90'+init_bytes)
    def vector(addr,target):return dict(address=addr,bytes_hex=(b'\x4c'+symbols[target].to_bytes(2,'little')).hex(),reason='Actual AID dispatch target')
    report=dict(schema_version=1,kind='krill',name='Krill r194 + matching bundled Dali, NTSC native + standard KERNAL fallback',
        configuration=profile['configuration'],source_edits=edits,symbols=symbols,segments=segments,
        init_base=0x9000,init_bytes=len(init_bytes),init_path=str((folder/'init.bin').relative_to(ROOT)),init_sha256=sha(folder/'init.bin'),
        installer_base=0x9100,installer_bytes=(folder/'install.prg').stat().st_size-2,
        resident_bytes=sum(r['bytes'] for r in segments),buffer=None,codec='Krill r194 bundled Dali/ZX0; not Dali035',
        mode_values=dict(fast=255,kernal=0),
        runtime_signatures=dict(fast=[vector(0x65e3,'NativeRawAID'),vector(0x65e6,'NativePackedAID')],
                                kernal=[vector(0x65e3,'KernalRawAID'),vector(0x65e6,'KernalPackedAID')]),
        packed_address_table=dict(lo=0xabc,hi=0xadd,entries=33),
        file_id_range=[0,32],filename=dict(address=0x66ff,bytes=3,encoding='Two uppercase ASCII hex digits plus zero'),
        zero_page=dict(first=0xe0,last=0xef,bytes=16,caller_preserves_game=True,
                       kernel_fallback='Standard ROM LOAD additionally owns normal KERNAL scratch and $0200..$03FF; caller must guard live game state'),
        low_restore_font_backup=dict(start=0x6188,bytes=231,reason='Preserve exact active self-modified font segment around independent low-core memory decode'),
        adapter_source_sha256=sha(ROOT/'src/loader/krill-adapter.s'),init_source_sha256=sha(ROOT/'src/loader/krill-init-v044.s'),
        abi=dict(InitLoader='C0 AUTO/C1 forced KERNAL; InitAvailable=$6704:1 no prior native reset,2 possible prior native reset; copies pristine runtime; returns C0, port35, IRQ disabled',
                 BackendLoadRaw='A=fileID; normal address-tagged PRG; C0 success/C1 error; AX/Y clobbered',
                 BackendLoadPacked='A=fileID; paired old-Dali PRG; C0 success/C1 error; AX/Y clobbered'),
        source_archive_sha256=profile['source_archive_sha256'],archive_files_verified=profile['archive_files_verified'],
        ca65_sha256=profile['ca65_sha256'],ld65_sha256=profile['ld65_sha256'])
    (folder/'assembly-production.log').write_text('\n'.join(logs));(folder/'backend.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path);p.add_argument('--profile',action='store_true');p.add_argument('--no-raw',action='store_true');p.add_argument('--no-fallback',action='store_true');p.add_argument('--split',action='store_true');p.add_argument('--no-compressed',action='store_true');p.add_argument('--memory',action='store_true');a=p.parse_args()
    r=build_profile(a.out,compressed=not a.no_compressed,raw=not a.no_raw,fallback=not a.no_fallback,split=a.split,memory=a.memory) if a.profile else build(a.out)
    print(json.dumps({k:v for k,v in r.items() if k not in ('symbols','source_edits')},indent=2))
