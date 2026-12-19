"""Original causal histories for stale alternating-player flags across games."""
from pathlib import Path
import argparse,hashlib,json,sys
from py65.devices.mpu6502 import MPU
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/fixes'))
from gameplay_fixes import MODE_DISPATCH
from new_game_flags import build_patches
CAT=json.loads((ROOT/'analysis/resource-extraction/catalog.json').read_text())['resources']
OUT=ROOT/'analysis/new-game-flags'
COMPILED=None
COMPILED_BINDING=None

def run(m,stops,limit=30000):
    for steps in range(limit):
        if m.pc in stops:return m.pc
        m.step()
    raise AssertionError(f'No fixture boundary reached at ${m.pc:04x}')

def call(m,entry,stops=(0x600,)):
    m.sp=0xfd;m.memory[0x1fe:0x200]=[0xff,5];m.pc=entry;return run(m,set(stops))

def resource(role):
    row=next(r for r in CAT if r['role']==role);raw=Path(row['output']).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==row['prg_sha256'];return raw

LOW=resource('game-core-low');HIGH=resource('game-core-high')
HI=(ROOT/'analysis/raw-captures/side1-verified/files/01-HI.prg').read_bytes()

def put(ram,raw):
    base=int.from_bytes(raw[:2],'little');ram[base:base+len(raw)-2]=raw[2:]

def machine(fixed=False):
    ram=[0]*65536
    cores=(COMPILED['game-core-low'],COMPILED['game-core-high'])if fixed and COMPILED else(LOW,HIGH)
    for raw in (*cores,HI):put(ram,raw)
    m=MPU(memory=ram);m.p=0x24;ram[0x202]=0x9a;ram[0x2ea3]=1
    if fixed and not COMPILED:
        ram[0x6f41:0x6f5a]=MODE_DISPATCH
        for patch in build_patches(LOW,HIGH)['patches']:
            a=patch['address'];old=bytes.fromhex(patch['before_hex']);assert bytes(ram[a:a+len(old)])==old
            ram[a:a+len(old)]=bytes.fromhex(patch['after_hex'])
    return m

def state(ram):
    return dict(player=ram[0x40d2],lives=[ram[0x40d6],ram[0x2905]],completion_flags=list(ram[0x40d3:0x40d5]),
                gameover_flag=ram[0x40d7],level=ram[0x200],position=list(ram[0x201:0x203]),
                saved_checkpoint_classes=list(ram[0x2b19:0x2b1b]),mode=ram[0x2ea3])

def previous_game(m,history):
    r=m.memory;call(m,0x2adf);r[0x2ea3]=1;r[0x40d3]=r[0x40d4]=r[0x40d7]=0
    r[0x40d6]=1 if history=='p1-exhausts-first'else 2;r[0x2905]=1
    turns=[]
    for death in range(3):
        stop=call(m,0x3697,(0x600,0x63f8));turns.append(state(r))
        if stop==0x63f8:break
        # Original next spawn clears transient death/level flags.
        call(m,0x14d2)
    assert stop==0x63f8 and r[0x40d6]==r[0x2905]==0
    expected=[0,1]if history=='p1-exhausts-first'else[1,0]
    assert list(r[0x40d3:0x40d5])==expected
    return turns

def start_new_game(m,key=5):
    r=m.memory
    # The relevant original title initialization, eligibility and key paths;
    # bitmap/music/menu drawing waits do not mutate these ownership fields.
    m.pc=0x6c00;run(m,{0x6c41})
    m.pc=0x7083;run(m,{0x70e9});assert r[0x40d7]==0
    r[0xcb]=key;m.pc=0x6f41;run(m,{0x6f5a})
    m.pc=0x89f;run(m,{0x8db})
    r[0x200]=0;r[0x310]=0;put(r,resource('level01-main'));put(r,resource('level01-companion'))
    call(m,0x158f);call(m,0x14d2)
    return state(r)

def finish_level(m,level,finisher=0,incoming_page=0x9a,outgoing_page=0x9b):
    r=m.memory;r[0x200]=level;r[0x40d2]=finisher;r[0x202]=outgoing_page;r[0x201]=0xd0
    incoming_slot=0x2b19 if finisher==0 else 0x2b1a
    r[incoming_slot]=incoming_page
    m.pc=0x5f0b;run(m,{0x5f54});after_commit=state(r)
    m.pc=0x9ef;boundary=run(m,{0xa2b,0xa37});after_turn=state(r)
    return dict(commit=after_commit,turn=after_turn,boundary=f'${boundary:04x}')

def main():
    global COMPILED,COMPILED_BINDING
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--compiled-manifest',type=Path);args=parser.parse_args()
    if args.compiled_manifest:
        manifest=json.loads(args.compiled_manifest.read_text());COMPILED={};COMPILED_BINDING={}
        for role in ('game-core-low','game-core-high'):
            row=next(r for r in manifest['resources']if r['role']==role);path=ROOT/row['source'];raw=path.read_bytes()
            assert hashlib.sha256(raw).hexdigest()==row['patched_prg_sha256'];COMPILED[role]=raw
            COMPILED_BINDING[role]=dict(path=str(path),sha256=hashlib.sha256(raw).hexdigest())
        test=machine(True).memory
        assert bytes(test[0xbb9:0xbc0])==bytes.fromhex('8ed3408ed44060')
        assert bytes(test[0x6f56:0x6f59])==bytes.fromhex('20b90b')
        for at in (0x91d,0xb24,0xaad,0x64ef):assert bytes(test[at:at+3])==bytes.fromhex('eaeaea')
        # Actual compiled ending and reload-sector setup must not clobber it.
        m=machine(True);r=m.memory;m.pc=0x64c7;run(m,{0x64f2});assert bytes(r[0xbb9:0xbc0])==bytes.fromhex('8ed3408ed44060')
        m.pc=0xaa6;run(m,{0xab6});assert bytes(r[0xbb9:0xbc0])==bytes.fromhex('8ed3408ed44060')
    OUT.mkdir(parents=True,exist_ok=True);histories=[]
    for history in ('p1-exhausts-first','p2-exhausts-first'):
        variants=[]
        for fixed in (False,True):
            m=machine(fixed);prior=previous_game(m,history);new=start_new_game(m)
            outcome=finish_level(m,0)
            expected_new=[0,0]if fixed else([0,1]if history=='p1-exhausts-first'else[1,0])
            assert new['completion_flags']==expected_new
            if fixed or history=='p2-exhausts-first':
                assert outcome['boundary']=='$0a2b'and outcome['turn']['player']==1 and outcome['turn']['level']==0
            else:
                assert outcome['boundary']=='$0a37'and outcome['turn']['player']==0 and outcome['turn']['level']==1
            variants.append(dict(fixed=fixed,previous_deaths=prior,new_game=new,p1_first_completion=outcome))
        histories.append(dict(history=history,variants=variants))
    # Fresh original games already route each player to their own checkpoint;
    # compare all levels/directions with the new clear while flags start zero.
    rows=[]
    for level in range(12):
        for player in (0,1):
            for outgoing in (0x9a,0x9b,0x9c):
                for incoming in (0x9a,0x9b,0x9c):
                    pair=[]
                    for fixed in (False,True):
                        m=machine(fixed);call(m,0x2adf);r=m.memory;r[0x2ea3]=1;r[0x40d6]=r[0x2905]=3
                        r[0x40d3]=r[0x40d4]=r[0x40d7]=0
                        put(r,resource(f'level{level+1:02d}-main'));put(r,resource(f'level{level+1:02d}-companion'))
                        result=finish_level(m,level,player,incoming,outgoing)
                        assert result['boundary']=='$0a2b'and r[0x200]==level and r[0x40d2]==1-player and r[0x202]==incoming
                        # Original ready exit and checkpoint reconstruction;
                        # stop before per-level rendering routines, not patching them.
                        m.pc=0xccd;run(m,{0x980})
                        expected=[0x27,0x9a]if incoming==0x9a else[r[0xbf1+level],0x9b]
                        assert list(r[0x201:0x203])==expected,(level,player,outgoing,incoming,list(r[0x201:0x203]),expected)
                        pair.append(state(r))
                    assert pair[0]==pair[1]
                    rows.append(dict(level=level+1,finishing_player=player+1,outgoing=outgoing,incoming=incoming,spawn=pair[0]))
    report=dict(status='Original stale-new-game flags reproduced; minimal reset CPU proof passed',
                original_sources=dict(low_sha256=hashlib.sha256(LOW).hexdigest(),high_sha256=hashlib.sha256(HIGH).hexdigest()),
                histories=histories,fresh_zero_flag_completion_checkpoint_cases=len(rows),fresh_cases=rows,
                repeated_history_cases=4,failures=0,
                compiled_binding=COMPILED_BINDING,
                original_source_files_unchanged=resource('game-core-low')==LOW and resource('game-core-high')==HIGH,
                conclusion='Stale previous-game completion flags are causal. Literal checkpoint inheritance in a fresh zero-flag game is not reproduced.',
                limitations=['CPU state-boundary fixtures skip bitmap/music input waits and actual disk I/O; native causal validation remains required.',
                             'The helper is valid only after modern loader removes old BB9 sector writes; direct references require separate integration audit.'])
    (OUT/'proof.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items()if k not in ('histories','fresh_cases')},indent=2))

if __name__=='__main__':main()
