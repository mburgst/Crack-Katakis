from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from hidden_vice import HiddenViceBinary

source=ROOT/'tests/streamline-v04-02-history-kernal-auto8'
out=ROOT/'analysis/v04-warm-trace-02';out.mkdir(exist_ok=False)
m=json.loads((ROOT/'build/streamline-v04-02/manifest-auto.json').read_text());s=m['frontend']['symbols']
v=HiddenViceBinary(Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe'),out/'vice.log',extra_cli=['-drive8type','1541','-drive8truedrive','-8',str(source/'working.d64'),'+autostart-handle-tde'])
targets={s[k]:k for k in ['EnsureLoader','ReloadWarmBootstrap','WarmBootstrapLoaded','FrontendWarmEntry','FrontendWarmActual','StartGameAction','FrontendBaselineRestored']}
targets.update({0x65e3:'BackendLoadRaw',0x080d:'SfxStart',0xff84:'IOINIT',0xff81:'CINT',0x9000:'InitLoader',0xa474:'BASICReady',0xe5d4:'ROMKeyboard',0xff48:'IRQ-entry',0x7e7e:'stale-ending-IRQ'})
report=dict(scope='Declared snapshot replay diagnostic; no game RAM or register edits',events=[])
def capture(label):
    ram=v.memory(0,65535,'ram');(out/(label+'.bin')).write_bytes(ram);v.snapshot(out/(label+'.vsf'))
    r=dict(label=label,registers=v.registers(),meta=ram[0x65e9:0x6708].hex(),sfx_operand=ram[0x90d:0x90f].hex(),warm=ram[0xd000:0xd103].hex())
    report['events'].append(r);(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(label,r['registers'],flush=True)
try:
    v.__enter__();v.restore(source/'auto-second-session-start-release-keys.vsf');capture('restored')
    for step in range(20):
        pc=v.resume_until_any(list(targets),120);label=f'{step:02d}-'+targets[pc];capture(label)
        if pc in (0xa474,0xe5d4,s['FrontendBaselineRestored']):break
        v.run_instructions(1)
except BaseException as error:
    report['error']=repr(error);capture('failure');raise
finally:
    report['closure']=v.close();(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
