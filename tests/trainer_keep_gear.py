"""Original CPU-path fixtures for keep-upgrades frontend patches."""
from pathlib import Path
import hashlib,json,sys
from py65.devices.mpu6502 import MPU
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/trainers'));sys.path.insert(0,str(ROOT/'src/fixes'))
from gear_options import build_options
from gameplay_fixes import build_patches

SOURCE=ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg'
OUT=ROOT/'analysis/trainers'

def advance(m,stop,limit=10000):
    for _ in range(limit):
        if m.pc==stop:return
        m.step()
    raise AssertionError(f'Fixture timed out at ${m.pc:04x}')

def call(m,entry):
    m.sp=0xfd;m.memory[0x1fe:0x200]=[0xff,0x05];m.pc=entry;advance(m,0x600)

def main():
    original=SOURCE.read_bytes();base=int.from_bytes(original[:2],'little');plain=[0]*65536
    plain[base:base+len(original)-2]=original[2:]
    qualified=build_patches(lives_helper_address=0xb69,speed_marker_address=0xb04,speed_setter_address=0x64b9)
    for p in qualified['patches']:
        if p['role']=='game-core-low':plain[p['address']:p['address']+len(bytes.fromhex(p['after_hex']))]=bytes.fromhex(p['after_hex'])
    options=build_options(original);kept=plain[:]
    for p in options['keep_patches']:
        before=bytes.fromhex(p['before_hex']);after=bytes.fromhex(p['after_hex']);a=p['address']
        assert bytes(kept[a:a+len(before)])==before;kept[a:a+len(after)]=after
    def machine(keep):
        ram=(kept if keep else plain)[:];m=MPU(memory=ram);m.p=0x24;ram[0x202]=0x8f
        ram[0x40d6]=3;ram[0x2905]=3;return m
    def gear(m,number,speed,pod):
        r=m.memory;r[0x24]=speed;r[0x32]=1 if pod else 0;r[0x33]=pod
        r[0x4277]=number;r[0x4278]=((number-1)%6)+1 if number else 0
        for dest,table in ((0x4273,0x4279),(0x4275,0x428c),(0x4276,0x429f)):r[dest]=r[table+number]
        r[0x4274]=r[0x4273];r[0x2d0f]=(number//5)%4;r[0x2d15]=number%7
        r[0x221a]=(number//7)%3;r[0x221b]=number%6;r[0x221f]=0x17
        r[0x2d16]=1;r[0x2d13]=0x42
        if pod:call(m,0x3561)
    def saved(r):
        return dict(speed=r[0x24],pod_type=r[0x33],main=r[0x4273:0x4279],
                    shield=[r[0x2d0f],r[0x2d15]],missile=[r[0x221a],r[0x221b],r[0x221f]])
    counts={};count=0;original_losses=0
    for number in range(19):
        for speed in (2,3,4):
            for pod in range(5):
                for mode in (0,0x80):
                    m=machine(True);r=m.memory;gear(m,number,speed,pod);r[0x2ea3]=mode;r[0x40d5]=0
                    before=saved(r);m.pc=0x3499;advance(m,0x355c)
                    assert saved(r)==before and r[0x32]==0 and r[0x2d16]==0 and r[0x236]==1 and r[0x239]==3
                    # Original already retains gear at all three caps. Run
                    # that original branch path as an oracle, then restore the
                    # three test-only cap inputs and align inactive patch data.
                    oracle=machine(False);gear(oracle,number,speed,pod);s=oracle.memory;s[0x2ea3]=mode;s[0x40d5]=0
                    caps={a:s[a]for a in (0x4277,0x2d0f,0x221a)}
                    s[0x4277]=0x12;s[0x2d0f]=3;s[0x221a]=2;oracle.pc=0x3499;advance(oracle,0x355c)
                    for a,value in caps.items():s[a]=value
                    for p in options['keep_patches']:
                        a=p['address'];s[a:a+p['bytes']]=r[a:a+p['bytes']]
                    assert s==r and (oracle.a,oracle.x,oracle.y,oracle.p,oracle.sp)==(m.a,m.x,m.y,m.p,m.sp)
                    call(m,0x3697);assert r[0x40d6]==2 and r[0x40d5]==1
                    call(m,0x14d2)
                    expected=before.copy();expected['pod_type']=2 if pod==3 else pod
                    assert saved(r)==expected and r[0x32]==bool(pod) and r[0x40d5]==0
                    if pod:assert r[0x361e:0x3624]==[r[a+expected['pod_type']]for a in (0x3600,0x3605,0x360a,0x360f,0x3614,0x3619)]
                    assert r[0x232]==1 and r[0x234]==0x41 and r[0x24c]==0
                    # Positive control with qualified bugfixes but trainer off.
                    o=machine(False);gear(o,number,speed,pod);o.memory[0x2ea3]=mode;o.memory[0x40d5]=0
                    o.pc=0x3499;advance(o,0x355c);call(o,0x3697);call(o,0x14d2)
                    original_losses+=saved(o.memory)!=expected
                    count+=1
    counts['own_death_retention_cases']=count
    # First setup must not inherit a previous game's stale pod or speed.
    count=0
    for pod in range(5):
        for speed in (2,3,4):
            m=machine(True);r=m.memory;r[0x33]=pod;r[0x32]=0;r[0x24]=speed;r[0x40d5]=0;r[0x310]=0
            call(m,0x14d2);assert r[0x33]==0 and r[0x32]==0 and r[0x24]==2
            count+=1
    counts['new_game_stale_state_cases']=count
    # Level transition retains a pod using original $0310 without a death flag.
    count=0
    for pod in range(5):
        for speed in (2,3,4):
            m=machine(True);r=m.memory;gear(m,7,speed,pod);r[0x40d5]=0;r[0x310]=1
            call(m,0x14d2);assert r[0x33]==(2 if pod==3 else pod) and r[0x32]==bool(pod)
            # Original no-death same-player setup still chooses speed2; this
            # option specifically retains speed across actual death/swap flags.
            assert r[0x24]==2
            count+=1
    counts['same_player_level_pod_cases']=count
    # Actual original alternating deaths save each outgoing inventory and load
    # the other player, including a second death returning to the first player.
    count=0
    for p1pod in range(5):
        for p2pod in range(5):
            for p1speed,p2speed in ((2,4),(3,2),(4,3)):
                m=machine(True);r=m.memory;call(m,0x2adf);r[0x2ea3]=1
                gear(m,11,p1speed,p1pod);r[0x40d2]=1;call(m,0x2915)
                gear(m,16,p2speed,p2pod);p2=saved(r);r[0x40d2]=0;call(m,0x2915);p1=saved(r);r[0x40d5]=0
                for player,expected in ((1,p2),(0,p1)):
                    m.pc=0x3499;advance(m,0x355c);call(m,0x3697);call(m,0x14d2)
                    target=expected.copy();target['pod_type']=2 if expected['pod_type']==3 else expected['pod_type']
                    assert r[0x40d2]==player and saved(r)==target and r[0x32]==bool(target['pod_type'])
                assert r[0x40d6]==2 and r[0x2905]==2
                count+=1
    counts['two_player_two_death_roundtrips']=count
    assert SOURCE.read_bytes()==original
    result=dict(status='CPU fixtures passed; native pending',cases=counts,total_cases=sum(counts.values()),
                qualified_original_loss_cases=original_losses,failures=0,source_sha256=hashlib.sha256(original).hexdigest(),
                source_unchanged=True,extra_resident_bytes=0,patches=options['keep_patches'],
                death_commit_full_memory_and_registers_match_original_retained_gear_oracle=True,
                scope='Retain collected gear across deaths and pod across level setup; active timed shield still ends on death.',
                caveats=['Speed on a same-player level setup with zero $40d5 still resets2, as original; a stronger always-retain policy needs a broader speed-setter edit.',
                         'Native death animation, both-player HUD and all-level timing qualification pending.'])
    OUT.mkdir(parents=True,exist_ok=True);(OUT/'keep-gear-proof.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items()if k!='patches'},indent=2))

if __name__=='__main__':main()
