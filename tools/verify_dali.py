"""Qualify all 28 ORIGINAL resource Dali035 roundtrips, including native 6510.

This is a codec and memory-write-bound fixture, not a loader/gameplay test.
Vendor sources and all original/packed resources remain unchanged.
"""
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import time

from py65.devices.mpu6502 import MPU

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT/'tools/vendor/dali-035'
BUILD = ROOT/'build/dali-depacker'
OUT = ROOT/'analysis/dali-roundtrip'
ACME = Path(r'C:\C64\Tools\acme\acme.exe')
VICE = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')
ENTRY = 0x0200
SENTINEL = 0xffff


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(report):
    (OUT/'roundtrip.json').write_text(json.dumps(report,indent=2)+'\n')


def assemble():
    provenance=json.loads((VENDOR/'upstream-provenance.json').read_text())
    for entry in provenance['files']:
        actual=sha((VENDOR/entry['path']).read_bytes())
        assert actual==entry['sha256'],('Vendor input changed',entry['path'],actual)
    source=(VENDOR/'dzx0_dali.asm').read_text()
    configured,count=re.subn(r'(?m)^INPLACE\s*=\s*1\s*$',
                            'INPLACE = 0',source)
    assert count==1,'Expected one pinned INPLACE setting'
    (BUILD/'dzx0_dali-no-inplace.asm').write_text(configured)
    (BUILD/'wrapper.asm').write_text('* = $0200\n!src "dzx0_dali-no-inplace.asm"\n')
    command=[str(ACME),'-f','plain','-o','depacker.bin','-l','labels.txt','wrapper.asm']
    result=subprocess.run(command,cwd=BUILD,capture_output=True,text=True,timeout=30)
    (BUILD/'assembly.log').write_text(result.stdout+result.stderr)
    if result.returncode:
        raise RuntimeError('Depacker assembly failed: '+result.stdout+result.stderr)
    code=(BUILD/'depacker.bin').read_bytes()
    assert 0 < len(code) < 0x500
    # The pinned decoder uses exactly this stable undocumented opcode form.
    lax=[ENTRY+i for i in range(len(code)-1) if code[i:i+2]==b'\xa7\xf2']
    assert len(lax)==1,lax
    return code,{'upstream':provenance,'config_changes':['INPLACE=0 in build copy only'],
                 'configured_source_sha256':sha(configured.encode()),
                 'assembler':str(ACME),'assembler_sha256':sha(ACME.read_bytes()),
                 'command':command,'entry':ENTRY,'code_bytes':len(code),
                 'code_sha256':sha(code),'lax_zp_site':lax[0]}


def prepare(record,code):
    source=ROOT/record['source']
    packed_file=ROOT/record['packed_path']
    original=source.read_bytes()
    packed=packed_file.read_bytes()
    assert sha(original)==record['source_sha256']
    assert sha(packed)==record['packed_sha256']
    destination=int.from_bytes(original[:2],'little')
    assert int.from_bytes(packed[2:4],'little')==destination
    expected=original[2:]
    stream=packed[4:]
    input_address=0x1000 if destination>=0x6500 else 0x8000
    end=destination+len(expected)
    assert end<=SENTINEL
    assert input_address+len(stream)<=destination or end<=input_address
    assert ENTRY+len(code)<=destination
    baseline=bytearray([0xa5]*65536)
    baseline[ENTRY:ENTRY+len(code)]=code
    baseline[input_address:input_address+len(stream)]=stream
    # Every destination byte starts different from its expected result.
    baseline[destination:end]=bytes(value^255 for value in expected)
    baseline[0xf1:0xf3]=destination.to_bytes(2,'little')
    baseline[0x1fc:0x1fe]=(SENTINEL-1).to_bytes(2,'little')
    allowed=set(range(destination,end))|set(range(0xf0,0xf6))|set(range(0x100,0x200))|set(range(ENTRY,ENTRY+len(code)))
    return baseline,allowed,input_address,destination,expected,stream


class WriteBoundMemory(list):
    def __init__(self,baseline,allowed):
        super().__init__(baseline)
        self.allowed=allowed
        self.writes=Counter()

    def __setitem__(self,address,value):
        if not isinstance(address,int) or address not in self.allowed:
            raise RuntimeError(f'Depacker wrote outside permitted memory: {address!r}')
        self.writes[address]+=1
        super().__setitem__(address,value)


def cpu_roundtrip(record,code):
    baseline,allowed,input_address,destination,expected,stream=prepare(record,code)
    memory=WriteBoundMemory(baseline,allowed)
    cpu=MPU(memory=memory)
    cpu.pc=ENTRY
    cpu.sp=0xfb
    cpu.a=input_address>>8
    cpu.x=input_address&255
    cpu.y=0
    cpu.p=0x24
    instructions=lax_count=0
    while cpu.pc!=SENTINEL:
        if instructions>=5000000:
            raise RuntimeError('CPU depacker exceeded instruction bound: '+record['source'])
        opcode=memory[cpu.pc]
        if opcode==0xa7:
            # Stable 6510 LAX zero-page: load identical byte into A and X,
            # set N/Z, preserve other flags; 2 bytes / 3 cycles.
            assert memory[cpu.pc+1]==0xf2
            value=memory[memory[cpu.pc+1]]
            cpu.a=cpu.x=value
            cpu.p=(cpu.p&~(cpu.NEGATIVE|cpu.ZERO))|(value&128)|(cpu.ZERO if value==0 else 0)
            cpu.pc=(cpu.pc+2)&65535
            cpu.processorCycles+=3
            lax_count+=1
        else:
            if cpu.disassemble[opcode][0]=='???':
                raise RuntimeError(f'Unsupported opcode ${opcode:02x} at ${cpu.pc:04x}')
            cpu.step()
        instructions+=1
    actual=bytes(memory[destination:destination+len(expected)])
    assert actual==expected,('CPU roundtrip differs',record['source'])
    assert bytes(memory[input_address:input_address+len(stream)])==stream
    assert all(memory.writes[address] for address in range(destination,destination+len(expected)))
    return {'pass':True,'instructions':instructions,'cycles_flat_cpu':cpu.processorCycles,
            'lax_zp_executions':lax_count,'output_sha256':sha(actual),
            'all_destination_bytes_written':True,'input_unchanged':True,
            'write_bound_checked_each_store':True,
            'distinct_written_addresses':len(memory.writes),
            'return_registers':{'PC':cpu.pc,'A':cpu.a,'X':cpu.x,'Y':cpu.y,'SP':cpu.sp,'FL':cpu.p}}


def native_roundtrips(records,code,report):
    from hidden_vice import HiddenViceBinary
    vice=HiddenViceBinary(VICE,OUT/'vice.log',machine='pal')
    result=report['native']={'status':'running','scope':'Native VICE6510 codec fixture, no gameplay or loader claim',
         'exe':str(VICE),'exe_sha256':sha(VICE.read_bytes()),'resources':[]}
    save(report)
    try:
        with vice:
            # Disable VIC/CIA interrupt sources before selecting all RAM.
            for address,value in [(0xd01a,0),(0xd011,0x0b),(0xdc0d,0x7f),(0xdd0d,0x7f)]:
                vice.write(address,bytes([value]),bank='io')
            lax_site=report['depacker']['lax_zp_site']
            lax_checkpoint=vice.checkpoint(lax_site,stop=False)
            for index,record in enumerate(records):
                baseline,allowed,input_address,destination,expected,stream=prepare(record,code)
                # Execute ordinary 6510 stores to the actual CPU port. The
                # binary monitor's 00/01 register entries are read-only.
                setup=bytes.fromhex('78a92f8500a9348501')+bytes([0xa9,input_address>>8,
                    0xa2,input_address&255,0x4c,ENTRY&255,ENTRY>>8])
                baseline[0x400:0x400+len(setup)]=setup
                vice.write(0,baseline,bank='ram')
                vice.set_registers(PC=0x400,SP=0xfb,A=input_address>>8,
                                   X=input_address&255,Y=0,FL=0x24)
                vice.resume_until(ENTRY,timeout=20)
                before=vice.memory(0,65535,'ram')
                entered=vice.registers()
                assert entered['00']==0x2f and entered['01']==0x34
                hits_before=vice.checkpoint_info(lax_checkpoint)['hits']
                start=time.monotonic()
                vice.resume_until(SENTINEL,timeout=20)
                elapsed=time.monotonic()-start
                returned=vice.registers()
                after=vice.memory(0,65535,'ram')
                actual=after[destination:destination+len(expected)]
                assert actual==expected,('Native roundtrip differs',record['source'])
                assert after[input_address:input_address+len(stream)]==stream
                assert returned['00']==0x2f and returned['01']==0x34
                assert returned['SP']==0xfd
                # Bank-RAM port shadows are monitor artefacts, separately
                # checked against the actual DDR/port registers above.
                forbidden=[address for address in range(2,65536)
                           if address not in allowed and before[address]!=after[address]]
                assert not forbidden,('Native out-of-bounds RAM changes',forbidden[:20])
                lax_count=vice.checkpoint_info(lax_checkpoint)['hits']-hits_before
                cpu=report['cpu']['resources'][index]
                assert lax_count==cpu['result']['lax_zp_executions']
                expected_regs=cpu['result']['return_registers']
                assert all(returned[key]==value for key,value in expected_regs.items()),(returned,expected_regs)
                item={'source':record['source'],'packed_path':record['packed_path'],
                      'pass':True,'destination':destination,'payload_bytes':len(expected),
                      'source_stream_address':input_address,'source_stream_bytes':len(stream),
                      'output_sha256':sha(actual),'output_equals_original':True,
                      'all_output_bytes_changed_from_complement_fixture':True,
                      'input_unchanged':True,'out_of_bounds_ram_changes':forbidden,
                      'actual_cpu_ddr':returned['00'],'actual_cpu_port':returned['01'],
                      'ram_port_shadow_delta_hex':{'before':before[:2].hex(),'after':after[:2].hex()},
                      'lax_zp_executions':lax_count,'cpu_model_return_registers_match':True,
                      'return_registers':returned,'wall_seconds_for_native_call':elapsed}
                result['resources'].append(item)
                save(report)
                print('native',index+1,record['source'],'PASS',flush=True)
            vice.delete_checkpoint(lax_checkpoint)
            result['status']='pass'
            result['all_28_payloads_equal_original']=len(result['resources'])==28
    except BaseException as error:
        result['status']='fail'
        result['error']=repr(error)
        try:result['failure_registers']=vice.registers()
        except BaseException:pass
        raise
    finally:
        result['closure']=vice.close()
        save(report)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cpu-only',action='store_true',help='Diagnostic mode; never qualifies native codec execution')
    parser.add_argument('--native-only',action='store_true',help='Reuse successful CPU evidence with the same pinned inputs/code, and rerun native fixtures')
    args=parser.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    OUT.mkdir(parents=True,exist_ok=True)
    study_path=ROOT/'analysis/packing-study.json'
    study_bytes=study_path.read_bytes()
    study=json.loads(study_bytes)
    records=study['resources']
    assert len(records)==28
    code,depacker=assemble()
    if args.native_only:
        previous=json.loads((OUT/'roundtrip.json').read_text())
        assert previous['cpu']['status']=='pass' and len(previous['cpu']['resources'])==28
        assert previous['packing_study_sha256']==sha(study_bytes)
        assert previous['depacker']['code_sha256']==sha(code)
    report={'scope':'All-original resource codec roundtrips and bounded RAM writes; not gameplay/loader/hardware certification',
            'packing_study_sha256':sha(study_bytes),'verifier_sha256':sha(Path(__file__).read_bytes()),
            'depacker':depacker,'status':'running','cpu':{'status':'running','resources':[]},
            'native':{'status':'not_run'},'original_or_packed_files_modified':False}
    save(report)
    if args.native_only:
        report['cpu']=previous['cpu']
        report['cpu_evidence_reused_from_same_code_and_packing_inputs']=True
    else:
        for index,record in enumerate(records):
            result=cpu_roundtrip(record,code)
            report['cpu']['resources'].append({'source':record['source'],'result':result})
            save(report)
            print('cpu',index+1,record['source'],'PASS',flush=True)
    report['cpu']['status']='pass'
    if not args.cpu_only:
        native_roundtrips(records,code,report)
    for record in records:
        assert sha((ROOT/record['source']).read_bytes())==record['source_sha256']
        assert sha((ROOT/record['packed_path']).read_bytes())==record['packed_sha256']
    for entry in depacker['upstream']['files']:
        assert sha((VENDOR/entry['path']).read_bytes())==entry['sha256']
    assert study_path.read_bytes()==study_bytes
    report['inputs_unchanged']=True
    report['payload_bytes_verified']=sum(record['payload_bytes'] for record in records)
    report['packed_bytes_verified']=sum(record['packed_bytes'] for record in records)
    report['depacker_roundtrip_verified']=not args.cpu_only and report['native']['status']=='pass'
    report['status']='pass' if report['depacker_roundtrip_verified'] else 'cpu_only_pass_native_unqualified'
    save(report)
    print(json.dumps({key:value for key,value in report.items() if key not in ['cpu','native','depacker']},indent=2))


if __name__=='__main__':
    main()
