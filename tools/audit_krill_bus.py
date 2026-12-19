"""Audit original CIA2 bank-write instructions and their Krill-specific repair.

CPU tests execute authenticated original bytes with every DD00 input and status
byte. Optional native guards replay retained actual game/title states, changing
only the declared patch operand; this is a routine fixture, not Krill hardware
qualification or a full-game claim. No original or frozen image is modified.
"""
from pathlib import Path
import argparse,hashlib,json,sys
from py65.devices.mpu6502 import MPU
from py65.disassembler import Disassembler
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/fixes'))
from krill_bus import build_patches,SITES,ORIGINALS

def sha(data):return hashlib.sha256(data).hexdigest()

def static_audit():
    cat=json.loads((ROOT/'analysis/resource-extraction/catalog.json').read_text())['resources']
    store_ops={0x8d,0x8e,0x8c,0x9d,0x99,0x0e,0x2e,0x4e,0x6e,0xce,0xee,0x1e,0x3e,0x5e,0x7e,0xde,0xfe}
    rows=[]
    for r in cat:
        raw=Path(r['output']).read_bytes();assert sha(raw)==r['prg_sha256'];base=int.from_bytes(raw[:2],'little')
        payload=raw[2:];hits=[]
        for i in range(len(payload)-2):
            if payload[i] in store_ops and payload[i+1] in (0,2) and payload[i+2]==0xdd:
                address=base+i;kind='needs explicit instruction-context classification'
                if address in (0x6c46,0x146a):kind='decoded live game setup; AND-mask repair'
                elif r['role']=='intro' and 0xa2e2<=address<0xa4e2:kind='decoded original serial-loader code already removed from generated game'
                elif (r['role'],address) in (('intro',0xad9c),('intro',0xb306),('ending',0x7402)):kind='decoded live literal bank store; already canonical0..3'
                hits.append(dict(address=address,bytes_hex=payload[i:i+3].hex(),classification=kind))
        rows.append(dict(role=r['role'],source_sha256=sha(raw),candidate_writes=hits))
    assert sum(len(r['candidate_writes']) for r in rows)==12
    assert all('needs explicit' not in h['classification'] for r in rows for h in r['candidate_writes'])
    assert not any(h['bytes_hex'][2:4]=='02' for r in rows for h in r['candidate_writes'])
    # Existing original-only removal proves the seven obsolete serial writes
    # cannot survive in the candidate; they are not blindly converted.
    m=json.loads((ROOT/'build/frozen-v05/manifest-auto.json').read_text())
    intro=next(r for r in m['resources'] if r['role']=='intro');raw=(ROOT/intro['source']).read_bytes();base=int.from_bytes(raw[:2],'little')
    assert raw[2+0xa2e2-base:2+0xa4e2-base]==bytes(0x200)
    return dict(original_resources=len(rows),rows=rows,all12_dd00_candidates_classified=True,
        direct_dd02_write_candidates=0,removed_serial_span_exactly_zero=True,
        scope='Static candidate discovery followed by decoded known instruction contexts; not a claim that arbitrary data bytes execute.')

def cpu_audit():
    rows=[]
    for site in SITES:
        original=bytes.fromhex(site['context_hex']);patched=bytearray(original);patched[4]=0
        count=0;cycles=set()
        for port in range(256):
            for flags in range(256):
                states=[]
                for code in (original,patched):
                    m=MPU();m.memory[site['context_address']:site['context_address']+len(code)]=code
                    m.memory[0xdd00]=port;m.pc=site['context_address'];m.a=0xa5;m.x=0x59;m.y=0xc3;m.sp=0x07;m.p=flags
                    start=m.processorCycles
                    for _ in range(4):m.step()
                    assert m.pc==site['after_lda']
                    states.append(dict(A=m.a,X=m.x,Y=m.y,SP=m.sp,P=m.p,PC=m.pc,
                        cycles=m.processorCycles-start,dd00=m.memory[0xdd00]))
                old,new=states
                assert old['dd00']&3==new['dd00']&3==0 and new['dd00']==0
                assert {k:v for k,v in old.items() if k!='dd00'}=={k:v for k,v in new.items() if k!='dd00'}
                assert new['X']==0x59 and new['Y']==0xc3 and new['SP']==0x07
                count+=1;cycles.add(new['cycles'])
        rows.append(dict(role=site['role'],context_address=site['context_address'],cases=count,
            port_inputs=256,status_inputs=256,cycles=sorted(cycles),all_cpu_state_matches_after_original_following_LDA=True,
            vic_bank0_unchanged=True,all_upper_port_output_bits_zero=True))
    return dict(status='pass',cases=sum(r['cases'] for r in rows),rows=rows,
        scope='py65 CPU instruction fixture; every port input/status byte; unchanged A/X/Y/SP/P/PC and cycles at original continuation.')

def native_audit(folder):
    from hidden_vice import HiddenViceBinary
    vice=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')
    snapshots=[ROOT/'analysis/native/v02-mode-final-ar6-save-01/game-entry.vsf',
               ROOT/'analysis/native/v02-mode-final-ar6-save-01/level01-loaded.vsf']
    v=HiddenViceBinary(vice,folder/'vice.log',extra_cli=['-drive8type','1541','-drive8truedrive'])
    report=dict(status='running',scope='Native original-sequence routine fixture from retained input-driven v0.2 states; one declared opcode-operand edit, no PC/register fixtures; not native Krill integration.',cases=[])
    try:
        v.__enter__()
        for site,snapshot in zip(SITES,snapshots):
            digest=sha(snapshot.read_bytes());v.restore(snapshot)
            v.resume_until(site['context_address'],90)
            before=v.memory(0,65535,'ram');at=site['context_address']
            assert before[at:at+10].hex()==site['context_hex']
            base=folder/(site['role']+'-entry.vsf');v.snapshot(base)
            results=[]
            for patched in (False,True):
                v.restore(base)
                if patched:v.write(site['address'],b'\0','ram')
                v.resume_until(at+5,30) # STA DD00 before execution; A is exact written value.
                at_store=v.registers();assert at_store['PC']==at+5
                v.resume_until(site['after_lda'],30)
                regs=v.registers();ram=v.memory(0,65535,'ram')
                name=site['role']+('-patched' if patched else '-original')
                (folder/(name+'.bin')).write_bytes(ram);v.snapshot(folder/(name+'.vsf'))
                results.append(dict(patched=patched,write_A=at_store['A'],registers=regs,
                    cia2_dd00_read=v.memory(0xdd00,0xdd00,'io')[0],cia2_ddra=v.memory(0xdd02,0xdd02,'io')[0],ram_sha256=sha(ram)))
            old,new=results;assert old['write_A']&3==new['write_A']==0
            keys=('A','X','Y','SP','FL','PC','00','01','LIN','CYC')
            assert {k:old['registers'][k] for k in keys}=={k:new['registers'][k] for k in keys}
            assert sha(snapshot.read_bytes())==digest
            report['cases'].append(dict(role=site['role'],snapshot=str(snapshot.relative_to(ROOT)),snapshot_sha256=digest,
                original_and_patch=results,after_continuation_CPU_state_and_raster_identical=True,canonical_written_value=0,
                original_snapshot_unchanged=True))
        report['status']='pass'
    finally:
        report['closure']=v.close();(folder/'native-proof.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--native',action='store_true');p.add_argument('--out',type=Path,default=ROOT/'analysis/krill-bus-audit-01');a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    recipe=build_patches();report=dict(status='pass',recipe=recipe,static=static_audit(),cpu=cpu_audit())
    if a.native:report['native']=native_audit(a.out)
    (a.out/'proof.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(status=report['status'],cpu_cases=report['cpu']['cases'],native=report.get('native',{}).get('status'),out=str(a.out)),indent=2))

if __name__=='__main__':main()
