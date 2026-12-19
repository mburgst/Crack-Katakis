"""Explicit saved-state replay; private media and optional STOP-vector mutation."""
from pathlib import Path
import argparse,json,shutil,time
from hidden_vice import HiddenViceBinary

VICE=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fixture',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--correct-stop',action='store_true');p.add_argument('--timeout',type=float,default=120)
    a=p.parse_args();source=a.fixture.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    media=out/'working-copy.d64';shutil.copy2(source/'working-copy.d64',media)
    report=dict(scope=__doc__,correct_stop=a.correct_stop,timeout=a.timeout)
    v=HiddenViceBinary(VICE,out/'vice.log',extra_cli=['-drive8type','1541','-drive9type','1541','-drive9truedrive','-9',str(media)])
    try:
        v.__enter__();v.restore(source/'failure.vsf')
        report['before_registers']=v.registers();report['before_stop']=v.memory(0x328,0x329,'ram').hex()
        before=v.memory(0,65535,'ram');(out/'before.bin').write_bytes(before)
        if a.correct_stop:v.write(0x328,b'\xed\xf6')
        started=time.monotonic();v.resume_until(0x72d2,a.timeout)
        report['additional_host_seconds_for_progress_only']=time.monotonic()-started
        after=v.memory(0,65535,'ram');(out/'after.bin').write_bytes(after)
        report['after_registers']=v.registers();report['after_stop']=after[0x328:0x32a].hex()
        report['save_result']=after[0x65fc];report['score_ram_retained']=after[0x670d:0x6800]==before[0x670d:0x6800]
        high=Path(json.loads((source/'result.json').read_text())['high_core_source']).read_bytes()
        start=int.from_bytes(high[:2],'little');report['high_core_exact']=after[start:start+len(high)-2]==high[2:]
        assert report['save_result']==0 and report['score_ram_retained'] and report['high_core_exact']
        report['status']='pass'
    except BaseException as e:
        report['status']='fail';report['error']=repr(e);raise
    finally:
        report['closure']=v.close();(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
