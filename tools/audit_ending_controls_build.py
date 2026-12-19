"""Bound an ending-only successor to the qualified v0.4.1 implementation.

This is a static media/build comparison, not a rerun of the older native cases.
Fresh ending input qualification remains a separate gate.
"""
from pathlib import Path
import argparse, hashlib, json
from audit_release import audit

ROOT=Path(__file__).resolve().parents[1]
BASE_SHA='bb21428d5214c927272d5277bc292e42bee4770a15cd5251bb8825b34767916d'

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def hashes(value,path=''):
    result={}
    if isinstance(value,dict):
        for k,v in value.items():
            at=path+'/'+k
            if 'sha256' in k: result[at]=v
            elif isinstance(v,(dict,list)): result.update(hashes(v,at))
    elif isinstance(value,list):
        for i,v in enumerate(value): result.update(hashes(v,path+'/'+str(i)))
    return result

def chains(disk):
    def sector(t,s):
        n=lambda x:21 if x<=17 else 19 if x<=24 else 18 if x<=30 else 17
        at=256*(sum(n(x) for x in range(1,t))+s)
        return disk[at:at+256]
    result={};t,s=sector(18,0)[:2]
    while t:
        block=sector(t,s);t,s=block[:2]
        for offset in range(0,256,32):
            entry=block[offset:offset+32]
            if not entry[2]: continue
            name=entry[5:21].rstrip(b'\xa0').decode('ascii');a,b=entry[3:5];chain=[]
            while a:
                chain.append((a,b));a,b=sector(a,b)[:2]
            result[name]=chain
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--build',type=Path,required=True)
    p.add_argument('--baseline',type=Path,default=ROOT/'build/frozen-intro-controls-v041-final')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();current=a.build.resolve();baseline=a.baseline.resolve()
    old=json.loads((baseline/'manifest-auto.json').read_text());new=json.loads((current/'manifest-auto.json').read_text())
    assert sha(baseline/'katakis-auto.d64')==old['disk_sha256']==BASE_SHA
    assert new['version']=='0.4.2'
    audits=[audit(folder/'katakis-auto.d64',folder/'manifest-auto.json') for folder in (baseline,current)]
    resources=[];low_changes=[];ending_changes=[]
    for previous,now in zip(old['resources'],new['resources']):
        assert previous['role']==now['role'] and previous['id']==now['id']
        assert previous['original_prg_sha256']==now['original_prg_sha256']
        same=all(previous[k]==now[k] for k in ('patched_prg_sha256','packed_sha256','destination','raw_bytes'))
        if now['role']=='ending':
            assert not same
            before=(ROOT/previous['source']).read_bytes();after=(ROOT/now['source']).read_bytes()
            assert before[:2]==after[:2] and len(before)==len(after)
            base=int.from_bytes(after[:2],'little')
            ending_changes=[base+i for i,(x,y) in enumerate(zip(before[2:],after[2:])) if x!=y]
            allowed=set(range(0x83ab,0x83b0))|set(range(0x83e7,0x83f0))
            assert set(ending_changes)<=allowed,('Unexpected ending code/data change',ending_changes)
            wire_before=(ROOT/previous['wire_source']).read_bytes();wire_after=(ROOT/now['wire_source']).read_bytes()
            assert wire_before[:2]==wire_after[:2] and len(wire_before)==len(wire_after)
            assert wire_before[:2+0x73f9-0x6800]==wire_after[:2+0x73f9-0x6800],'Cached menu/padding changed'
        elif now['role']=='game-core-low':
            before=(ROOT/previous['source']).read_bytes();after=(ROOT/now['source']).read_bytes()
            assert before[:2]==after[:2] and len(before)==len(after)
            base=int.from_bytes(after[:2],'little')
            low_changes=[base+i for i,(x,y) in enumerate(zip(before[2:],after[2:])) if x!=y]
            assert set(low_changes)<=set((0x0ad7,0x0af8)),('Unexpected low-core code change',low_changes)
            assert previous['destination']==now['destination'] and previous['raw_bytes']==now['raw_bytes']
        else: assert same,now['role']
        resources.append(dict(role=now['role'],original_sha256=now['original_prg_sha256'],logical_and_packed_unchanged=same))
    assert len(resources)==28
    components={}
    for name in ('backend','frontend','trainer','saver','stream'):
        before,after=hashes(old[name]),hashes(new[name]);containers={}
        if name=='saver':
            # Compare the linked PRG, sources, configuration and symbols.
            # Object-file containers can differ without changing emitted code.
            for key in ('/resident_object_sha256','/install_object_sha256'):
                containers[key]=dict(previous=before.pop(key),current=after.pop(key))
            assert old[name]['symbols']==new[name]['symbols']
        assert before==after,name
        components[name]=dict(unchanged=True,hashes=after)
        if containers:components[name]['non_runtime_object_containers']=containers
    assert old['options']==new['options']
    assert old['combined_ending_menu']==new['combined_ending_menu']
    assert old['intro_controls']==new['intro_controls']
    previous=(baseline/'boot-unpacked.prg').read_bytes();now=(current/'boot-unpacked.prg').read_bytes()
    assert previous[:2]==now[:2] and len(previous)==len(now)
    boot_base=int.from_bytes(now[:2],'little')
    boot_changes=[boot_base+i for i,(a,b) in enumerate(zip(previous[2:],now[2:])) if a!=b]
    assert set(boot_changes)<=set((0x0ad7,0x0af8)),('Unexpected bootstrap change',boot_changes)
    assert len(old['auxiliary_resources'])==len(new['auxiliary_resources'])
    for before,after in zip(old['auxiliary_resources'],new['auxiliary_resources']):
        assert before['role']==after['role'] and hashes(before)==hashes(after)
    def normalized_patch(row):
        row=dict(row)
        if row['role']=='game-core-low' and row['address']=='$0abc':
            data=bytearray.fromhex(row['after_hex'])
            assert len(data)==66
            data[27]=data[60]=0
            row['after_hex']=data.hex()
        return row
    previous_patches=[normalized_patch(row) for row in old['patches']]
    position=0;added=[]
    for row in new['patches']:
        if position<len(previous_patches) and normalized_patch(row)==previous_patches[position]: position+=1
        else: added.append(row)
    assert position==len(old['patches']),'Original ordered patch log changed'
    assert added and all(r['role']=='ending' for r in added)
    oldfiles={r['name']:r for r in audits[0]['directory']};newfiles={r['name']:r for r in audits[1]['directory']}
    assert oldfiles.keys()==newfiles.keys()
    changed=[name for name in oldfiles if oldfiles[name]['sha256']!=newfiles[name]['sha256']]
    assert set(changed)<=set(('1B','02','1C')) and '1B' in changed,changed
    before,after=(chains((folder/'katakis-auto.d64').read_bytes()) for folder in (baseline,current))
    allocation=dict(all_file_chains_identical=before==after,changed_file_chains=[name for name in before if before[name]!=after[name]])
    report=dict(status='pass',scope=__doc__,image_sha256=new['disk_sha256'],manifest_sha256=sha(current/'manifest-auto.json'),
        baseline_image_sha256=BASE_SHA,baseline_manifest_sha256=sha(baseline/'manifest-auto.json'),
        source_image_unchanged=True,original_resource_hashes_retained=28,
        unchanged_non_ending_resources=sum(row['logical_and_packed_unchanged'] for row in resources if row['role']!='ending'),
        resources=resources,components=components,all_auxiliary_payloads_unchanged=True,options_unchanged=True,
        low_core_code_unchanged_except_ending_source_address=True,low_core_changed_addresses=low_changes,
        bootstrap_code_unchanged_except_ending_source_address=True,bootstrap_changed_addresses=boot_changes,
        cached_menu_unchanged=True,intro_controls_unchanged=True,ending_changed_addresses=ending_changes,
        original_ending_content_and_cleanup_unchanged_except_input_check=True,
        added_patches=added,changed_dos_files=changed,allocation=allocation,
        inherited_qualification=dict(summary='tests/intro-controls-v041-final/SUMMARY.json',image_sha256=BASE_SHA,
            native_cases_rerun_on_current_image=False),disk_audit=audits[1])
    a.output.parent.mkdir(parents=True,exist_ok=True);assert not a.output.exists()
    a.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status='pass',image_sha256=new['disk_sha256'],changed_dos_files=changed,allocation=allocation),indent=2))

if __name__=='__main__':main()
