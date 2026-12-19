"""Build Krill's official transient preallocated-file saver.

The backend configuration and linked resident/install objects are supplied by
build_krill_backend. Pristine generic upstream files remain unmodified. The
plugin is disposable; it is not a permanent addition to Katakis RAM.
"""
from pathlib import Path
import argparse,hashlib,json,re,subprocess

ROOT=Path(__file__).resolve().parents[1]
CC=ROOT/'benchmarks/krill/toolchain/cc65/bin'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def run(args,cwd):
    r=subprocess.run([str(x) for x in args],cwd=cwd,capture_output=True,text=True,timeout=120)
    if r.returncode:raise RuntimeError(r.stdout+r.stderr)
    return r.stdout+r.stderr

def build(backend_dir,output_dir=None,transient=0x8000,zp=0xe0,source_root=None,
          loader_mode=0x65e9,boot_device=0x65eb,backup=0x9000,bridge=True,read_raw=0x65e3,save_result=0x65fc):
    backend=Path(backend_dir).resolve()
    out=Path(output_dir or ROOT/'build/krill-save').resolve();out.mkdir(parents=True,exist_ok=True)
    source=Path(source_root).resolve() if source_root else backend/'work'
    src=source/'loader/src'
    if not src.is_dir():raise FileNotFoundError('Expected generated generic loader source under '+str(source))
    config=backend/'loaderconfig.inc'
    assert config.is_file()
    common=[CC/'ca65.exe','--cpu','6502X','-g','-t','c64','-D','PLATFORM=64',
            '-I',src,'-I',source/'shared','-I',source/'loader/include',
            '-D','EXTCONFIGPATH','-I',backend]
    logs=[];edits=[]
    native_symbols={name:int(value,16) for value,name in re.findall(r'^al\s+([0-9a-fA-F]+)\s+\.(\S+)',(backend/'backend.lbl').read_text(),re.M)}
    saver=(src/'save.s').read_text()
    # Upstream literals describe one drive-code configuration. Bind them to
    # the actual configured entry labels rather than assuming those offsets.
    for family in (41,71,81):
        name=f'loadfile{family}'
        if name not in native_symbols:continue
        pattern=rf'(?m)^(\s*\.org )\$([0-9a-fA-F]+)(; {name})\s*$'
        old=re.search(pattern,saver);assert old,name
        target=native_symbols[name]
        before=old[0];after=old[1]+f'${target:04x}'+old[3]
        saver,count=re.subn(pattern,lambda m:after,saver);assert count==1
        if int(old[2],16)!=target:edits.append(dict(name='configured-'+name+'-origin',before=before,after=after,
            reason='Match the generic saver drive overlay origin to the installed drive code exported by this exact backend configuration.'))
    (out/'save-source.s').write_text(saver)
    modules=[]
    if bridge:
        defines=['-D',f'SAVETRANSIENT={transient}','-D',f'SAVELOADERMODE={loader_mode}',
                 '-D',f'SAVEBOOTDEVICE={boot_device}','-D',f'SAVEBACKUP={backup}',
                 '-D',f'SAVEREADRAW={read_raw}','-D',f'SAVERESULT={save_result}']
        logs.append(run(common+defines+['-o',out/'adapter.o',ROOT/'src/loader/krill-save.s'],src))
        modules.append(out/'adapter.o')
    for name,defines,source_file in [('save',[] if bridge else ['-D',f'TRNSADDR={transient}'],out/'save-source.s'),('customdrivecode',[],src/'customdrivecode.s')]:
        logs.append(run(common+defines+['-o',out/(name+'.o'),source_file],src))
    link=(backend/'link.cfg').read_text()
    # All generated outputs stay in this plugin's own build directory.
    link=re.sub(r'file\s*=\s*"([^\"]+)"',lambda m:'file="'+Path(m[1]).name+'"',link)
    if 'DISKIO_PLUGIN_ZP' not in link:
        link=re.sub(r'(MEMORY\s*\{)',lambda m:m[1]+f'\n PLUGINZP: start=${zp:02x}, size=${256-zp:02x};\n PLUGINRAM: start=${transient-2:04x}, size=${65538-transient:04x}, file="save.prg";',link,count=1)
        link=re.sub(r'(SEGMENTS\s*\{)',r'\1\n DISKIO_PLUGIN_ZP: load=PLUGINZP, type=zp;\n DISKIO_PLUGIN: load=PLUGINRAM;',link,count=1)
    else:
        raise ValueError('Base linker already has plugin segments; pass a backend-only link.cfg')
    (out/'save-link.cfg').write_text(link)
    objects=modules+[out/'save.o',out/'customdrivecode.o',backend/'resident.o',backend/'install.o']
    for obj in objects:assert obj.is_file(),obj
    logs.append(run([CC/'ld65.exe','-C',out/'save-link.cfg','-m',out/'save.map','-Ln',out/'save.lbl',*objects],out))
    symbols={name:int(value,16) for value,name in re.findall(r'^al\s+([0-9a-fA-F]+)\s+\.(\S+)',(out/'save.lbl').read_text(),re.M)}
    raw=(out/'save.prg').read_bytes()
    assert int.from_bytes(raw[:2],'little')==transient
    assert symbols['KatakisSaveFile' if bridge else 'save']==transient
    assert not bridge or transient+len(raw)-2<=backup,'Save overlay overlaps its own drive backup'
    if bridge:
        for name,expected in (('NativeSaveName',b'1F\0'),('KernalSaveName',b'@:1F')):
            at=2+symbols[name]-transient
            assert raw[at:at+len(expected)]==expected,'Disk filename PETSCII differs'
    report=dict(component='Krill r194 official save+customdrivecode plugin',
        scope='Transient generic saver; integration and hardware qualification remain separate',
        transient_base=transient,transient_bytes=len(raw)-2,end_exclusive=transient+len(raw)-2,
        drive_backup_bytes=0x800,save_prg_sha256=sha(out/'save.prg'),
        entry=symbols['KatakisSaveFile' if bridge else 'save'],native_entry=symbols['save'],
        wrapper=dict(enabled=bridge,loader_mode=loader_mode,boot_device=boot_device,drive_backup=backup,
            preserved_zp='$02-$ff',preserved_game_ram='$0200-$03ff',kernal_save_vector='$ffd8',
            read_raw=read_raw,save_result=save_result,exact_readback=True,restore_pending_ram_on_failure=True,
            source_sha256=sha(ROOT/'src/loader/krill-save.s')),
        backend_config_sha256=sha(config),resident_object_sha256=sha(backend/'resident.o'),
        install_object_sha256=sha(backend/'install.o'),symbols=symbols,
        sources=[dict(path=str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p),sha256=sha(p))
                 for p in (src/'save.s',src/'customdrivecode.s')],
        source_edits=edits,parameters=dict(filename='1F',from_address=0x670f,payload_bytes=241,load_address=0x670f,
            expected_file_bytes=243,preallocated_blocks=1),
        ca65_sha256=sha(CC/'ca65.exe'),ld65_sha256=sha(CC/'ld65.exe'))
    (out/'assembly.log').write_text('\n'.join(logs))
    (out/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--backend',type=Path,default=ROOT/'build/krill-game-backend')
    p.add_argument('--out',type=Path,default=ROOT/'build/krill-save')
    p.add_argument('--transient',type=lambda x:int(x,0),default=0x8000)
    p.add_argument('--zp',type=lambda x:int(x,0),default=0xe0)
    p.add_argument('--source-root',type=Path)
    p.add_argument('--no-bridge',action='store_true')
    a=p.parse_args();r=build(a.backend,a.out,a.transient,a.zp,a.source_root,bridge=not a.no_bridge)
    print(json.dumps({k:v for k,v in r.items() if k!='symbols'},indent=2))
