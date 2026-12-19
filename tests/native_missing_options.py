"""Native6510 validation of original-valid trainer state/routine fixtures.

This is explicitly an injected state/routine fixture, not a natural playthrough.
No disk image is attached. It executes the original projectile collision scan
and original satellite setup with only the independent trainer patches added.
"""
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'));sys.path.insert(0,str(ROOT/'tests'))
from hidden_vice import HiddenViceBinary
from trainer_missing_options import RAW,QUAL,CAT,OPTIONS,memory,load,patches
from gear_options import select_options as gear_select
VICE=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')

def main():
    folder=ROOT/'analysis/trainers/native-missing-options-01';folder.mkdir(parents=True,exist_ok=False)
    report=dict(scope=__doc__,status='running',original_low_sha256=hashlib.sha256(RAW).hexdigest(),
                qualified_low_base_sha256=hashlib.sha256(QUAL).hexdigest(),disk_attached=False,
                game_ram_and_register_fixture_writes=True,source_files_modified=False,boss_cases=[],satellite_cases=[])
    v=HiddenViceBinary(VICE,folder/'vice.log')
    def save():(folder/'proof.json').write_text(json.dumps(report,indent=2)+'\n')
    try:
        v.__enter__();v.resume_until(0xa474,30)
        # Run CPU instructions to establish real6510 banking and disable IRQ/NMI.
        pre=bytes.fromhex('78a9368501a97f8d0ddc8d0dddad0ddcad0ddda9008d1ad04c2008')
        v.write(0x800,pre);v.set_registers(PC=0x800);v.resume_until(0x820,30)
        levels=[r for r in CAT if r['role'].startswith('level') and r['role'].endswith('-main')]
        for row in levels:
            main=Path(row['output']).read_bytes();base=memory(False);load(base,main)
            for descriptor in range(3):
                if base[0x7e09+descriptor]==0:continue
                for enabled,kind,contact in [(e,k,'weak')for e in(False,True)for k in('normal','power','missile')]+[(True,'normal',c)for c in('miss','wrong-row','nonprojectile')]:
                    ram=base.copy()
                    if enabled:patches(ram,OPTIONS['one_hit_boss_patches'])
                    v.write(0,ram);v.set_registers(PC=0x59b5,A=descriptor,SP=0xff,FL=0x24)
                    v.resume_until(0x59d9,30)
                    state=v.memory(0,65535,'ram');hp=state[0x5b98]+256*state[0x5b99];weak=state[0x5b96];lines=state[0x5b9b]
                    v.write(0x0249,b'\0');v.write(0x024c,b'\1');v.write(0x4276,b'\1');v.write(0x4979,b'\0')
                    v.write(0x75,bytes([0,0xc0]));v.write(0x79,b'\0');v.write(0xc000,bytes(0x400))
                    v.write(0x5b9d,bytes([0xd3]*lines));v.write(0x5baf,bytes(lines))
                    active=weak if weak<lines else 0
                    if contact=='wrong-row':active=(active+1)%lines
                    v.write(0x5b9d+active,b'\5')
                    char={'normal':0xc4,'power':0xd4,'missile':0xe5}[kind]
                    if contact=='miss':char=0
                    elif contact=='nonprojectile':char=0x80
                    v.write(0xc000+40*active+5,bytes([char]));v.set_registers(PC=0x5c0e,SP=0xff,FL=0x24)
                    v.resume_until(0x5b3f,30)
                    result=v.memory(0x249,0x249,'ram')[0];expected=int(enabled and contact=='weak' and weak<lines)
                    assert result==expected,(row['role'],descriptor,enabled,kind,contact,result,expected)
                    if expected:assert v.memory(0x5b98,0x5b99,'ram')==hp.to_bytes(2,'little')
                    report['boss_cases'].append(dict(level=row['role'],descriptor=descriptor,enabled=enabled,weapon=kind,contact=contact,
                        original_hp=hp,weak_row=weak,row_count=lines,defeat_request=result,expected=expected,pass_=True))
            print(row['role'],'native boss cases pass',flush=True)
        for level in range(12):
            for player,keep,maximum,pod in [(0,False,False,4),(1,True,False,2),(1,False,True,0)]:
                ram=memory();ram[0x200]=level;ram[0x2ea3]=1;ram[0x40d2]=player
                gear=gear_select(True,keep,maximum,RAW);patches(ram,gear['patches'])
                for poke in gear['pokes']:ram[poke['address']]=poke['value']
                patches(ram,OPTIONS['satellite_patches'])
                ram[0x32]=0;ram[0x33]=pod;ram[0x31]=0x5a;ram[0x34]=0x80;ram[0x40d5]=1;ram[0x0310]=0
                ram[0x1fe:0x200]=[0x31,8]
                v.write(0,ram);v.set_registers(PC=0x14d2,SP=0xfd,FL=0x24)
                v.resume_until(0x832,30);state=v.memory(0,65535,'ram')
                expected=4 if maximum else pod if keep else 1
                assert state[0x32]==1 and state[0x33]==expected
                assert state[0x361e:0x3624]==bytes(state[x+expected] for x in(0x3600,0x3605,0x360a,0x360f,0x3614,0x3619))
                if not keep and not maximum:assert state[0x31]==state[0x34]==0
                report['satellite_cases'].append(dict(level=level+1,player=player+1,keep=keep,maximum=maximum,pod=state[0x33],expected=expected,pass_=True))
        report['status']='pass';report['boss_case_count']=len(report['boss_cases']);report['satellite_case_count']=len(report['satellite_cases'])
        report['original_sources_unchanged']=(ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg').read_bytes()==RAW
    except BaseException as error:
        report['status']='fail';report['error']=repr(error)
        if v.sock:
            try:(folder/'failure-ram.bin').write_bytes(v.memory(0,65535,'ram'));report['failure_registers']=v.registers()
            except BaseException:pass
        raise
    finally:report['closure']=v.close();save()
    print(json.dumps({k:v for k,v in report.items()if k not in('boss_cases','satellite_cases')},indent=2))
if __name__=='__main__':main()
