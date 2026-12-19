"""Build the matching Dali shipped with pristine Krill r194.

The release's integrated ZX0/Dali decoder predates Dali035. Never feed its
streams to the other decoder. Sources remain pristine; only a generated work
copy and compiler outputs are written. The built tool is static for handoff.
"""
from pathlib import Path
import hashlib,json,os,re,shutil,subprocess

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'benchmarks/krill/vendor/upstream/loader/tools/dali'
BUILD=ROOT/'build/krill-dali-tool'
GCC=Path(r'C:\msys64\ucrt64\bin\gcc.exe')
ACME=Path(r'C:\C64\Tools\acme\acme.exe')

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(command,cwd):
    environment=os.environ.copy();environment['PATH']=str(GCC.parent)+os.pathsep+environment.get('PATH','')
    r=subprocess.run(list(map(str,command)),cwd=cwd,env=environment,capture_output=True,text=True,timeout=180)
    if r.returncode:raise RuntimeError(f'Compiler command failed ({r.returncode}): {command}\n'+r.stdout+r.stderr)
    return r.stdout+r.stderr

def build():
    BUILD.mkdir(parents=True,exist_ok=True)
    work=BUILD/'work';shutil.copytree(SOURCE,work,dirs_exist_ok=True)
    before=[dict(path=p.relative_to(SOURCE).as_posix(),sha256=sha(p)) for p in sorted(SOURCE.rglob('*')) if p.is_file()]
    commands=[];logs=[]
    for variant,array in (('small','decruncher_small'),('fast','decruncher')):
        command=[ACME,'-f','cbm','-l',f'sfx_{variant}.labels','-o',f'sfx_{variant}.prg']
        if variant=='fast':command+=['-DSFX_FAST=1']
        command+=['sfx.asm'];commands.append(list(map(str,command)));logs.append(run(command,work))
        labels=(work/f'sfx_{variant}.labels').read_text()
        constants=re.findall(r'(?m)^\s*(DALI\w+)\s*=\s*\$([0-9a-fA-F]+)',labels)
        assert constants,(variant,labels[:1000])
        header=''.join(f'#define {k} 0x{v}\n' for k,v in constants)
        header+=f'static const char {array}[] = {{\n'
        data=(work/f'sfx_{variant}.prg').read_bytes()
        header+='\n'.join('  '+','.join(f'0x{x:02x}' for x in data[i:i+16])+',' for i in range(0,len(data),16))+'\n};\n'
        (work/f'sfx_{variant}.h').write_text(header)
    salvador=work/'salvador';objects=[]
    paths=['src/salvador.c','src/expand.c','src/matchfinder.c','src/shrink.c',
           'src/libdivsufsort/lib/divsufsort.c','src/libdivsufsort/lib/divsufsort_utils.c',
           'src/libdivsufsort/lib/sssort.c','src/libdivsufsort/lib/trsort.c']
    for index,path in enumerate(paths):
        obj=work/f'salvador-{index}.o'
        command=[GCC,'-std=gnu99','-O3','-fomit-frame-pointer','-I',salvador/'src/libdivsufsort/include','-I',salvador/'src']
        if index==0:command+=['-Dmain=salvador_main']
        command+=['-c',salvador/path,'-o',obj];commands.append(list(map(str,command)));logs.append(run(command,work));objects.append(obj)
    target=BUILD/'dali-krill-r194.exe'
    command=[GCC,'-std=gnu99','-Os','-static','-static-libgcc','-o',target,work/'dali.c',*objects]
    commands.append(list(map(str,command)));logs.append(run(command,work))
    (BUILD/'build.log').write_text('\n'.join(logs))
    for row in before:assert sha(SOURCE/row['path'])==row['sha256']
    result=dict(codec='Matching Dali from Krill r194 archive; not Dali035',
        source_archive_sha256=sha(ROOT/'benchmarks/krill/vendor/loader-v194.zip'),
        tool=str(target.relative_to(ROOT)),tool_sha256=sha(target),source_files=before,
        source_edits=[],compiler_defines=['main=salvador_main for salvador.c only; equivalent to upstream objcopy rename'],
        gcc_sha256=sha(GCC),acme_sha256=sha(ACME),commands=commands,pristine_sources_unchanged=True)
    (BUILD/'provenance.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('source_files','commands')},indent=2))
    return result

if __name__=='__main__':build()
