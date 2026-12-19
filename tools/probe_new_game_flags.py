"""Native 6510 state-boundary proof of stale previous-game completion flags.

This is an injected original-valid state/routine fixture, not natural free play.
It executes original death dispatch, title initialization, eligibility, mode
selection, startup and completion code. It never attaches a disk image.
"""
from pathlib import Path
import argparse,hashlib,json,struct
from hidden_vice import HiddenViceBinary

ROOT=Path(__file__).resolve().parents[1]
VICE=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')

def sha(data):return hashlib.sha256(data).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--folder',type=Path,required=True);a=p.parse_args();folder=a.folder.resolve();folder.mkdir(parents=True,exist_ok=False)
    manifest=json.loads(a.manifest.read_text());catalog=json.loads((ROOT/'analysis/resource-extraction/catalog.json').read_text())['resources']
    def source(role):
        row=next(r for r in catalog if r['role']==role);raw=Path(row['output']).read_bytes();assert sha(raw)==row['prg_sha256'];return raw
    original={role:source(role)for role in ('game-core-low','game-core-high')};compiled={}
    for role in original:
        row=next(r for r in manifest['resources']if r['role']==role);raw=(ROOT/row['source']).read_bytes();assert sha(raw)==row['patched_prg_sha256'];compiled[role]=raw
    hi=(ROOT/'analysis/raw-captures/side1-verified/files/01-HI.prg').read_bytes()
    report=dict(scope=__doc__,frozen_disk_sha256=manifest['disk_sha256'],manifest_sha256=sha(a.manifest.read_bytes()),
                original_sources={r:sha(d)for r,d in original.items()},compiled_sources={r:sha(d)for r,d in compiled.items()},
                game_state_writes=True,game_register_writes=True,no_disk_image_attached=True,cases=[],status='running')
    v=HiddenViceBinary(VICE,folder/'vice.log',extra_cli=['-drive8type','0','-drive9type','0'])
    def save():(folder/'proof.json').write_text(json.dumps(report,indent=2)+'\n')
    def resource(name,value):
        key=name.encode();v.request(0x52,bytes([1,len(key)])+key+b'\4'+struct.pack('<I',value))
    def write(address,data):v.write(address,bytes(data),'ram')
    def load(raw):write(int.from_bytes(raw[:2],'little'),raw[2:])
    def state():
        ram=v.memory(0,65535,'ram')
        return dict(player=ram[0x40d2],lives=[ram[0x40d6],ram[0x2905]],completion_flags=list(ram[0x40d3:0x40d5]),
                    gameover_flag=ram[0x40d7],level=ram[0x200],position=list(ram[0x201:0x203]),
                    saved_checkpoint_classes=list(ram[0x2b19:0x2b1b]),mode=ram[0x2ea3])
    def event(row,label):
        ram=v.memory(0,65535,'ram');(folder/(label+'.bin')).write_bytes(ram);v.snapshot(folder/(label+'.vsf'))
        result=state();result['label']=label;result['registers']=v.registers();result['ram_sha256']=sha(ram)
        row['events'].append(result);save();return result
    def until(pc):v.resume_until(pc,30)
    def run(entry,stop):v.set_registers(PC=entry);until(stop)
    def call(entry,gameover=False):
        v.begin_call(entry,sentinel=0x2ff)
        return v.resume_until_any([0x2ff,0x63f8]if gameover else[0x2ff],30)
    try:
        v.__enter__();resource('Speed',0);v.resume_until(0xa474,30)
        for fixed in (False,True):
            for history in ('p1-exhausts-first','p2-exhausts-first'):
                tag=('fixed'if fixed else'original')+'-'+history
                row=dict(variant='frozen-v02'if fixed else'acquired-original',history=history,events=[]);report['cases'].append(row)
                v.set_registers(FL=0x24,SP=0xff)
                write(2,bytes(0x8fd))
                for raw in ((compiled if fixed else original).values()):load(raw)
                load(hi)
                # Real 6510 stores set CPU mapping and mask every IRQ/NMI source.
                # Workpad is outside all source resources and the title clear.
                write(0x300,bytes.fromhex('78d8a97f8d0ddc8d0dddad0ddcad0ddda9008d1ad0a936850160'))
                call(0x300);call(0x2adf)
                write(0x202,[0x9a]);write(0x2ea3,[1]);write(0x40d2,[0,0,0]);write(0x40d7,[0])
                write(0x40d6,[1 if history=='p1-exhausts-first'else 2]);write(0x2905,[1])
                for death in range(3):
                    stopped=call(0x3697,True);event(row,tag+f'-prior-death-{death}')
                    if stopped==0x63f8:break
                    call(0x14d2)
                previous=state();assert previous['lives']==[0,0]
                expected_old=[0,1]if history=='p1-exhausts-first'else[1,0]
                assert previous['completion_flags']==expected_old
                v.set_registers(SP=0xff)
                run(0x6c00,0x6c41);run(0x7083,0x70e9)
                write(0xcb,[5]);run(0x6f41,0x6f5a);run(0x89f,0x8db)
                write(0x200,[0]);write(0x310,[0]);load(source('level01-main'));load(source('level01-companion'))
                call(0x158f);call(0x14d2)
                new=event(row,tag+'-new-game')
                assert new['player']==0 and new['lives']==[3,3]and new['mode']==1
                assert new['completion_flags']==([0,0]if fixed else expected_old)
                # Valid end-of-level state; original commit+main-loop turn logic.
                write(0x201,[0xd0,0x9b]);run(0x5f0b,0x5f54)
                v.set_registers(PC=0x9ef);stopped=v.resume_until_any([0xa2b,0xa37],30)
                final=event(row,tag+'-completion-route')
                if not fixed and history=='p1-exhausts-first':
                    assert stopped==0xa37 and final['player']==0 and final['level']==1
                    row['causal_failure']='Previous-game flag skips P2 first turn and advances P1 to level2.'
                else:
                    assert stopped==0xa2b and final['player']==1 and final['level']==0 and final['position'][1]==0x9a
                row['pass']=True;save();print(tag,'PASS',flush=True)
        report['status']='pass';report['all_cases_pass']=all(c['pass']for c in report['cases'])
        report['literal_fresh_game_checkpoint_inheritance_reproduced']=False
        report['original_sources_unchanged']=all(source(r)==d for r,d in original.items())
    except BaseException as error:
        report['status']='incomplete';report['error']=repr(error);raise
    finally:
        report['closure']=v.close();save()

if __name__=='__main__':main()
