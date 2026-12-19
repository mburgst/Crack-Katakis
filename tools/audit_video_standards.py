"""Read-only native PAL/NTSC gameplay cadence audit with original controls.

Every game RAM observation is read-only. Keyboard-module input and original
joystick input select ordinary play. Snapshot MAINCPU CLOCK64 gives emulated
buscycles, including VIC DMA; no host-wall-time speed claims are made.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,struct,sys
from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys
from build_loader_probe import symbols
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'benchmarks'))
from timing import take_clock
VICE=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--machine',choices=['pal','ntsc'],required=True)
    p.add_argument('--image',type=Path,default=ROOT/'build/frozen-v02/katakis-auto.d64')
    p.add_argument('--folder',type=Path,required=True);p.add_argument('--samples',type=int,default=120)
    p.add_argument('--mode',choices=['F1','F3','F5'],default='F1');args=p.parse_args()
    image=args.image.resolve();folder=args.folder.resolve();folder.mkdir(parents=True,exist_ok=False)
    manifest=json.loads((image.parent/'manifest-auto.json').read_text());assert sha(image)==manifest['disk_sha256']
    highrow=next(r for r in manifest['resources']if r['role']=='game-core-high')
    high=(ROOT/highrow['source']).read_bytes();assert hashlib.sha256(high).hexdigest()==highrow['patched_prg_sha256']
    build=(ROOT/highrow['source']).parent.parent;boot=symbols(build/'boot-code.sym');front=manifest['frontend']['symbols']
    media=folder/'working-copy.d64';shutil.copyfile(image,media)
    cli=['-drive8type','1541','-drive8truedrive','-8',str(media),'+autostart-handle-tde']
    v=HiddenViceBinary(VICE,folder/'vice.log',machine=args.machine,extra_cli=cli)
    report=dict(scope=__doc__,machine=args.machine,image_sha256=sha(image),mode=args.mode,status='running',
                game_ram_writes=False,game_register_writes=False,inputs=[],events=[],samples=[])
    def save():(folder/'proof.json').write_text(json.dumps(report,indent=2)+'\n')
    def capture(label):
        state=v.memory(0,65535,'ram');regs=v.registers();(folder/(label+'.bin')).write_bytes(state)
        v.screenshot(folder/(label+'.png'));v.snapshot(folder/(label+'.vsf'))
        report['events'].append(dict(label=label,registers=regs,ram_sha256=hashlib.sha256(state).hexdigest(),
                pal_flag_02a6=state[0x2a6],level=state[0x200],mode=state[0x2ea3],flags=list(state[0x65f2:0x65ff])))
        save();print(args.machine,label,hex(regs['PC']),flush=True);return state
    def until(pc,label,timeout=120):v.resume_until(pc,timeout);return capture(label)
    def resource(name,value):
        key=name.encode();v.request(0x52,bytes([1,len(key)])+key+b'\4'+struct.pack('<I',value))
    try:
        v.__enter__();v.resume_until(0xa474,30)
        v.key_buffer(b'LOAD"*",8,1\rRUN\r')
        until(front['FrontendWait'],'frontend')
        report['inputs'].append(set_keys(v,folder,'frontend-start',['RETURN']))
        until(front['FrontendStartGame'],'frontend-accepted')
        report['inputs'].append(set_keys(v,folder,'frontend-release'))
        until(0xc77a,'intro-wait')
        resource('JoyPort1Device',37);v.joystick(0,239)
        until(boot['BootAfterIntro'],'intro-return');v.joystick(0,255);resource('JoyPort1Device',0)
        entry=until(0x899,'game-entry');base=int.from_bytes(high[:2],'little')
        assert entry[base:base+len(high)-2]==high[2:]
        until(0x6d1d,'title');report['inputs'].append(set_keys(v,folder,'mode-down',[args.mode]))
        until(0x8f0,'mode-selected');report['inputs'].append(set_keys(v,folder,'mode-up'))
        state=until(0x923,'level01-loaded')
        source=json.loads((ROOT/'analysis/resource-extraction/catalog.json').read_text())['resources']
        report['resource_checks']=[]
        for role in ('level01-main','level01-companion'):
            row=next(r for r in source if r['role']==role);prg=Path(row['output']).read_bytes();at=int.from_bytes(prg[:2],'little')
            ok=state[at:at+len(prg)-2]==prg[2:];report['resource_checks'].append(dict(role=role,exact=ok));assert ok
        for n in range(2000):
            v.resume_until(0xf41,30);state=v.memory(0,65535,'ram')
            if state[0x1319]==0x80 and state[0x232]==state[0x236]==state[0xbf0]==0:break
        else:raise AssertionError('No live ordinary gameplay reached')
        capture('gameplay-ready')
        clocks=[]
        for n in range(args.samples+1):
            if n:v.resume_until(0xf41,30)
            clock=take_clock(v,folder/f'field-{n:03}.vsf');clocks.append(clock)
            state=v.memory(0,65535,'ram');regs=v.registers()
            report['samples'].append(dict(field=n,clock=clock,line=regs['LIN'],cycle=regs['CYC'],
                level=state[0x200],scroll_pointer=state[0x201]+256*state[0x202],scroll_pixels=state[0x203],
                game_phase=state[0x1319],dead=state[0x236],transition=state[0x232],lives=state[0x40d6],
                actor_active=list(state[0x56e:0x57d])))
            if n%30==0:save()
        capture('gameplay-after-fields')
        deltas=[b-a for a,b in zip(clocks,clocks[1:])]
        from collections import Counter
        report['cadence']=dict(intervals=len(deltas),total_buscycles=sum(deltas),min=min(deltas),max=max(deltas),
                               histogram=dict(Counter(deltas)),median=sorted(deltas)[len(deltas)//2])
        report['status']='pass';report['scope_limit']='Startup and sampled ordinary gameplay only; all-level/boss/full natural NTSC qualification remains separate.'
    except BaseException as error:
        report['status']='fail';report['error']=repr(error)
        if v.sock:
            try:capture('failure')
            except BaseException:pass
        raise
    finally:
        report['closure']=v.close();report['source_image_unchanged']=sha(image)==report['image_sha256']
        report['working_copy_unchanged']=media.read_bytes()==image.read_bytes();save()
    print(json.dumps({k:v for k,v in report.items()if k in('machine','status','cadence','source_image_unchanged','scope_limit')},indent=2))
if __name__=='__main__':main()
