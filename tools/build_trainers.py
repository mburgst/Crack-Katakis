"""Assemble the original-derived trainer; reject unallocated runtime bytes."""
from pathlib import Path
import argparse,hashlib,json,subprocess
from build_loader_probe import DASM,symbols

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'build/trainers'

def build(allow_oversize=False):
    BUILD.mkdir(parents=True,exist_ok=True)
    if hashlib.sha256(DASM.read_bytes()).hexdigest()!='a4d9b93ba4404fd90da7630255d2b9bf9e8304bb8e7fc65bf07e307234e7effe':
        raise ValueError('Pinned DASM executable hash differs')
    output=BUILD/'runtime-flat.bin';sym=BUILD/'runtime.sym'
    result=subprocess.run([str(DASM),str(ROOT/'src/trainers/runtime.s'),'-f3',f'-o{output}',
                           f'-s{sym}',f'-l{BUILD/"runtime.lst"}'],cwd=BUILD,capture_output=True,text=True)
    (BUILD/'assembly.log').write_text(result.stdout+result.stderr)
    if result.returncode:raise RuntimeError(result.stdout+result.stderr)
    syms=symbols(sym);raw=output.read_bytes();seed_start=syms['SeedZpCache'];controller_end=syms['TrainerEnd']
    assert seed_start==0x819 and syms['SeedEnd']==0x827 and syms['TrainerIRQ']==0x827
    assert syms['SkipLevel']==0xbfd and syms['SkipEnd']<=0xc11
    segments=[]
    for name,start,end in [('resident',seed_start,controller_end),('level-skip',syms['SkipLevel'],syms['SkipEnd'])]:
        data=raw[start-seed_start:end-seed_start];path=BUILD/(name+'.prg');path.write_bytes(start.to_bytes(2,'little')+data)
        segments.append(dict(name=name,start=start,end_exclusive=end,bytes=len(data),path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    report=dict(status='allocation fits'if controller_end<=0x899 else'OVERSIZE: not safe for integration',
                symbols=syms,seed_bytes=syms['SeedEnd']-seed_start,controller_bytes=controller_end-syms['TrainerIRQ'],
                controller_budget=0x899-syms['TrainerIRQ'],additional_bytes_required=max(0,controller_end-0x899),
                skip_bytes=syms['SkipEnd']-syms['SkipLevel'],segments=segments,
                source_sha256=hashlib.sha256((ROOT/'src/trainers/runtime.s').read_bytes()).hexdigest(),
                irq_hook=dict(address=0xf61,target=syms['TrainerIRQ'],original_hex='8d21d0',
                              replacement_hex=bytes([0x20,syms['TrainerIRQ']&255,syms['TrainerIRQ']>>8]).hex(),
                              shared_original_paths=[0xf41,0xf5f],return_address=0xf64,
                              irq_vector_fields_unchanged=[0x12a4,0x12a9,0x5a89,0x5a8e]),
                caveats=['Native IRQ timing and integrated gameplay qualification pending.'])
    (BUILD/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    if report['additional_bytes_required'] and not allow_oversize:
        raise ValueError(f"Controller requires {report['controller_bytes']} bytes; only {report['controller_budget']} allocated")
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--allow-oversize',action='store_true');a=p.parse_args()
    print(json.dumps(build(a.allow_oversize),indent=2))
