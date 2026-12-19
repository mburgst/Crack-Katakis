"""CPU round trips for matching r194 Dali, independently of native loading."""
from pathlib import Path
import hashlib,json,re,subprocess
from py65.devices.mpu6502 import MPU

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'analysis/krill-dali-roundtrip-02'
SOURCE=ROOT/'benchmarks/krill/vendor/upstream/loader/tools/dali/dzx0_dali.asm'
DALI=ROOT/'build/krill-dali-tool/dali-krill-r194.exe'
ACME=Path(r'C:\C64\Tools\acme\acme.exe')
def sha(b):return hashlib.sha256(b).hexdigest()
def run(command):
    r=subprocess.run(list(map(str,command)),cwd=OUT,capture_output=True,text=True,timeout=180)
    if r.returncode:raise RuntimeError(r.stdout+r.stderr)
    return r.stdout+r.stderr

def step(cpu):
    # The pristine 6510 decoder uses LAX zp. py65 models official NMOS6502
    # opcodes; implement this one documented 6510 operation for the fixture.
    if cpu.memory[cpu.pc]==0xa7:
        value=cpu.memory[cpu.memory[(cpu.pc+1)&65535]]
        cpu.a=cpu.x=value;cpu.p=(cpu.p&~0x82)|(0x02 if value==0 else 0)|(value&0x80)
        cpu.pc=(cpu.pc+2)&65535;cpu.processorCycles+=3
    else:cpu.step()

def main():
    OUT.mkdir(parents=True,exist_ok=False)
    decoders={}
    for inplace in (0,1):
        text=SOURCE.read_text()
        for name,value in [('INPLACE',str(inplace)),('SETUP_LZ_DST','1')]:
            text,n=re.subn(r'(?m)^'+name+r'\s*=\s*[^;\n]+',name+' = '+value+' ',text);assert n==1
        (OUT/f'decoder{inplace}.asm').write_text('* = $0200\n'+text)
        run([ACME,'-f','plain','-o',f'decoder{inplace}.bin',f'decoder{inplace}.asm'])
        decoders[inplace]=(OUT/f'decoder{inplace}.bin').read_bytes()
        assert len(decoders[inplace])<0x200
    manifest=json.loads((ROOT/'build/frozen-v05/manifest-auto.json').read_text())
    rows=[]
    for row in manifest['resources']:
        source=ROOT/row['source'];raw=source.read_bytes();target=OUT/f"{row['id']:02X}.prg"
        log=run([DALI,'-o',target,source]);target.with_suffix('.log').write_text(log)
        data=target.read_bytes();base=int.from_bytes(data[:2],'little')
        memory=bytearray(65536);memory[0x200:0x200+len(decoders[1])]=decoders[1]
        memory[base:base+len(data)-2]=data[2:]
        cpu=MPU(memory=memory);cpu.pc=0x200;cpu.a=base>>8;cpu.x=base&255;cpu.sp=0xfd
        memory[0x1fe:0x200]=bytes.fromhex('ff05')
        for steps in range(20000000):
            if cpu.pc==0x600:break
            step(cpu)
        else:raise RuntimeError(f"{row['role']}: decoder timeout at {cpu.pc:04x}")
        destination=int.from_bytes(raw[:2],'little');actual=bytes(memory[destination:destination+len(raw)-2])
        assert actual==raw[2:],(row['role'],base,destination,sha(actual),sha(raw[2:]))
        rows.append(dict(role=row['role'],source_sha256=sha(raw),packed_sha256=sha(data),
            source=str(source.relative_to(ROOT)),packed_bytes=len(data),load_address=base,
            destination=destination,output_exact=True,instructions=steps))
    raw=(ROOT/'build/frozen-v05/resources/02-game-core-low.prg').read_bytes()
    low=OUT/'low-non-inplace.prg'
    run([DALI,'--no-inplace','--relocate-packed','26624','-o',low,ROOT/'build/frozen-v05/resources/02-game-core-low.prg'])
    packed=low.read_bytes();assert packed[:2]==b'\0\x68'
    memory=bytearray(65536);memory[0x200:0x200+len(decoders[0])]=decoders[0]
    memory[0x6800:0x6800+len(packed)-2]=packed[2:]
    cpu=MPU(memory=memory);cpu.pc=0x200;cpu.a=0x68;cpu.x=0;cpu.sp=0xfd;memory[0x1fe:0x200]=bytes.fromhex('ff05')
    for steps in range(20000000):
        if cpu.pc==0x600:break
        step(cpu)
    else:raise RuntimeError('Low non-inplace decoder timeout')
    assert bytes(memory[0x899:0x6500])==raw[2:]
    report=dict(status='pass',scope='py65 CPU memory-codec fixtures; not native Krill integration',
        tool_sha256=sha(DALI.read_bytes()),vendor_decoder_sha256=sha(SOURCE.read_bytes()),
        all28_inplace_outputs_exact=True,resources=rows,
        low_non_inplace=dict(output_exact=True,load_address=0x6800,packed_bytes=len(packed),instructions=steps),
        decoder_bytes={str(k):len(v) for k,v in decoders.items()},
        cpu_extension='LAX zp (A7): A=X=RAM[zp], onlyNZ updated, 3cycles; native VICE remains the integration gate')
    (OUT/'proof.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='resources'},indent=2))

if __name__=='__main__':main()
