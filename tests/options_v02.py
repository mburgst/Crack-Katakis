"""Execute disposable compiled option code for every valid aid/master/level case.

This is a py65 CPU fixture, not native gameplay or a loader benchmark. Each case
reloads the exact untrained low core before entering the actual compiled CC00
routine. Expected bytes come from independent original-derived trainer recipes,
not the generated option tables or their implementation.
"""
from pathlib import Path,PureWindowsPath
import argparse,hashlib,itertools,json,re,sys
from importlib.metadata import version
from py65.devices.mpu6502 import MPU

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/trainers'))
from gear_options import select_options as gear_select
from missing_options import select_options as missing_select

def sha(data):return hashlib.sha256(data).hexdigest()

class RAM(bytearray):
    """Record CPU stores so idempotent writes outside allowed scratch also fail."""
    def __setitem__(self,key,value):
        if isinstance(key,int) and hasattr(self,'writes'):self.writes.add(key)
        super().__setitem__(key,value)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,default=ROOT/'build/game-v08/manifest-auto.json')
    p.add_argument('--output',type=Path,default=ROOT/'analysis/trainers/options-v02-compiled-v08-proof.json')
    p.add_argument('--native-folder',type=Path,action='append',default=[])
    a=p.parse_args();manifest_raw=a.manifest.read_bytes();m=json.loads(manifest_raw)
    low_row=next(r for r in m['resources'] if r['role']=='game-core-low')
    low=(ROOT/low_row['source']).read_bytes();assert sha(low)==low_row['patched_prg_sha256']
    base=int.from_bytes(low[:2],'little');assert base==0x899;end=base+len(low)-2
    original=(ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg').read_bytes()
    assert sha(original)==low_row['original_prg_sha256']
    option_file=a.manifest.parent/'options.bin';options=option_file.read_bytes()
    overlay_row=next(r for r in m['auxiliary_resources'] if r['role']=='menu-overlay')
    overlay=(ROOT/overlay_row['source']).read_bytes();assert overlay[:2]==bytes.fromhex('00c0')
    assert overlay[2+0xc00:2+0xc00+len(options)]==options,'Tested code differs from the menu resource CC00 code'
    symbols={k:int(v,16) for k,v in re.findall(r'^(\w+)\s+([0-9a-fA-F]{4})\b',option_file.with_suffix('.sym').read_text(),re.M)}
    assert symbols['ApplyOptions']==0xcc00
    reader=symbols['PatchRead'];scratch={0xfd,0xfe,reader+1,reader+2,*range(0x100,0x200)}
    simple={
      'lives':[(i,b'\xad') for i in (0x36af,0x36d7,0x3717)],
      'immunity':[(0x3499,b'\x60')],
      'shield':[(0x2cd9,bytes.fromhex('ad132d'))]}
    # Explicit valid trainer instructions are checked against the authenticated
    # original, independently of generated options.s and its tables.
    for address in (0x36af,0x36d7,0x3717):assert original[2+address-base]==0xce
    assert original[2+0x3499-base]==0xa9
    assert original[2+0x2cd9-base:2+0x2cd9-base+3]==bytes.fromhex('ce132d')

    def expected(before,master,bits,level):
        result=bytearray(before);allowed={0x65f9,0x65fa};result[0x65f9:0x65fb]=b'\0\0'
        patches=[]
        if not master:
            result[0x65f3:0x65f9]=bytes(6);result[0x65fb]=0
            allowed.update(range(0x65f3,0x65f9));allowed.add(0x65fb)
        else:
            for index,name in enumerate(('lives','immunity','shield')):
                if bits[index]:patches+=simple[name]
            # Keep first; Maximum is applied last at every shared patch site.
            keep=gear_select(True,bool(bits[3]),False,original)
            missing=missing_select(True,bool(bits[5]),bool(bits[6]),original)
            maximum=gear_select(True,False,bool(bits[4]),original)
            for group in (keep,missing,maximum):
                patches += [(r['address'],bytes.fromhex(r['after_hex'])) for r in group['patches']]
            patches += [(r['address'],bytes([r['value']])) for r in maximum['pokes']]
            patches += [(0xf61,bytes.fromhex('202708')),(0xbc0,bytes([3+level*2]))]
            for address,data in patches:
                result[address:address+len(data)]=data;allowed.update(range(address,address+len(data)))
        return result,allowed,patches

    memory=RAM(bytes(((i*13+7)^(i>>8))&255 for i in range(65536)))
    report=dict(scope=__doc__,status='running',cpu='py65 MPU6502 '+version('py65'),
       manifest_sha256=sha(manifest_raw),disk_sha256=m['disk_sha256'],low_core_sha256=sha(low),
       compiled_options_sha256=sha(options),original_low_sha256=sha(original),
       compiled_code_matches_menu_overlay=True,menu_overlay_prg_sha256=sha(overlay),
       expected_recipe_sha256={name:sha((ROOT/'src/trainers'/name).read_bytes()) for name in ('gear_options.py','missing_options.py')},
       enumerated_dimensions=dict(boolean_aids=['lives','immunity','shield','keep','maximum','satellite','one_hit_boss'],
                                  aid_subsets=128,master_states=2,start_levels=12),
       baseline_reloaded_before_every_case=True,whole_low_core_compared=True,
       whole_memory_outside_declared_stack_pointer_and_selfmod_scratch_compared=True,
       cases=[],native_bindings=[])
    for master,mask,level in itertools.product((False,True),range(128),range(12)):
        bits=tuple(bool(mask&(1<<i)) for i in range(7))
        # Persistent prior-case RAM models trainer history; these are the same
        # explicit baseline/code reload boundaries used by the real frontend.
        memory[base:end]=low[2:];memory[0xcc00:0xcc00+len(options)]=options
        memory[0x65f2:0x65ff]=bytes([int(master),int(bits[0]),int(bits[1]),int(bits[2]),int(bits[3]),level,int(bits[4]),
                                   0x6c,0xa5,int(bits[5])+2*int(bits[6]),0x53,1,1])
        cpu=MPU(memory=memory,pc=0xcc00);cpu.p=0x24;cpu.sp=0xff;cpu.stPushWord(0x2fe)
        before=bytes(memory);want,allowed,patches=expected(before,master,bits,level)
        memory.writes=set();steps=0
        while cpu.pc!=0x2ff:
            cpu.step();steps+=1
            assert steps<100000,'Compiled options failed to return'
        actual=bytes(memory)
        assert actual[base:end]==want[base:end],(master,mask,level,'whole low core differs')
        unexpected_writes=memory.writes-(allowed|scratch)
        assert not unexpected_writes,(master,mask,level,'unexpected CPU stores',sorted(unexpected_writes))
        for address in scratch:want[address]=actual[address]
        assert actual==want,(master,mask,level,'unexpected memory/flag changes')
        report['cases'].append(dict(master=master,aid_mask=mask,start_level=level+1,
          instructions=steps,whole_low_core_exact=True,other_memory_exact=True,
          unexpected_stores=0,low_sha256=sha(actual[base:end]),
          flags=list(actual[0x65f2:0x65ff]),selected_patch_records=len(patches)))
    assert len(report['cases'])==3072
    assert sum(not c['master'] for c in report['cases'])==1536

    # Bind the retained real keyboard-driven S+B observation to independent
    # recipes. Its own disk digest explicitly identifies it as historical v05.
    current_native=ROOT/'analysis/native/v02-mode-final-options-sb-01'
    if not current_native.exists():current_native=ROOT/'analysis/native/v02-ui-final-options-sb-01'
    native_folders=a.native_folder or [current_native if current_native.exists() else ROOT/'analysis/native/v02-options-sb-01']
    all_sites=set()
    for group in (gear_select(True,True,True,original),missing_select(True,True,True,original)):
        for row in group['patches']:all_sites.update(range(row['address'],row['address']+len(bytes.fromhex(row['after_hex']))))
    for rows in simple.values():
        for address,data in rows:all_sites.update(range(address,address+len(data)))
    all_sites.update((0x221a,0x2d0f,0xbc0,0xf61,0xf62,0xf63))
    for folder in native_folders:
        proof=json.loads((folder/'probe.json').read_text());ram=(folder/'game-entry.bin').read_bytes()
        assert not proof['game_memory_writes'] and not proof['game_register_writes']
        assert next(e['ram_sha256'] for e in proof['events'] if e['label']=='game-entry')==sha(ram)
        # Evidence remembers its author's absolute input path. Resolve its build
        # directory name beneath this checkout so a buddy can relocate the ZIP.
        input_path=PureWindowsPath(proof['image']) if '\\' in proof['image'] else Path(proof['image'])
        native_manifest=ROOT/'build'/input_path.parent.name/'manifest-auto.json'
        nm=json.loads(native_manifest.read_text());assert nm['disk_sha256']==proof['image_sha256']
        nr=next(r for r in nm['resources'] if r['role']=='game-core-low');nl=(ROOT/nr['source']).read_bytes()
        assert sha(nl)==nr['patched_prg_sha256'];nb=int.from_bytes(nl[:2],'little')
        flags=ram[0x65f2:0x65ff];master=bool(flags[0]);bits=tuple(bool(v) for v in [flags[1],flags[2],flags[3],flags[4],flags[6],flags[9]&1,flags[9]&2])
        assert master and bits==(False,False,False,False,False,True,True),'Expected native S+B-only aid selection'
        seed=bytearray(ram);seed[nb:nb+len(nl)-2]=nl[2:]
        want,_,_=expected(seed,master,bits,flags[5])
        comparisons=[dict(address=f'${i:04x}',expected=want[i],actual=ram[i],exact=want[i]==ram[i]) for i in sorted(all_sites)]
        assert all(c['exact'] for c in comparisons),'Native option patch site differs from original-derived recipe'
        same_disk=proof['image_sha256']==m['disk_sha256']
        report['native_bindings'].append(dict(folder=str(folder),scope='Current hash-matched native S+B observation' if same_disk else 'Historical native disk observation; digest identifies its build independently of current compiled fixture',
          same_disk_as_compiled_fixture=same_disk,
          native_disk_sha256=proof['image_sha256'],native_ram_sha256=sha(ram),master=master,aid_bits=list(bits),
          start_level=flags[5]+1,patch_sites_checked=len(comparisons),all_sites_exact=True,sites=comparisons))
    report.update(status='pass',compiled_cases=3072,master_off_cases=1536,master_on_cases=1536,
                  maximum_instructions=max(c['instructions'] for c in report['cases']))
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(report,indent=2)+'\n')
    print('PASS 3072 compiled CPU cases; whole low core and all outside-scratch memory/stores exact; native recipe binding exact')

if __name__=='__main__':main()
