"""CPU fixtures for emitted original-derived trainer bytes, not native timing."""
from pathlib import Path
import hashlib,json,sys
from py65.devices.mpu6502 import MPU

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_trainers import build

SOURCE=ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg'
OUT=ROOT/'analysis/trainers'

class CiaMemory(list):
    def __init__(self,data,keys=0,joy=255):
        super().__init__(data);self.keys=keys;self.joy=joy;self.cia_reads=[]
    def __getitem__(self,address):
        if address==0xdc01:
            pa=super().__getitem__(0xdc00)
            value=self.joy & (255^self.keys if not pa&1 else 255)
            self.cia_reads.append(dict(pa=pa,pb=value))
            return value
        return super().__getitem__(address)

def advance(m,stop,limit=20000):
    for steps in range(limit):
        if m.pc==stop:return steps
        m.step()
    raise AssertionError(f'CPU fixture timeout at ${m.pc:04x}')

def call(m,entry,stop=0x7000):
    m.stPushWord(stop-1);m.pc=entry;return advance(m,stop)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    original=SOURCE.read_bytes();base=int.from_bytes(original[:2],'little');plain=[0]*65536
    plain[base:base+len(original)-2]=original[2:]
    report=build();syms=report['symbols']
    assert bytes(plain[0x12a3:0x12ad])==bytes.fromhex('a9418d1403a90f8d1503')
    assert bytes(plain[0xf61:0xf64])==bytes.fromhex('8d21d0')
    for segment in report['segments']:
        data=Path(segment['path']).read_bytes();load=int.from_bytes(data[:2],'little')
        assert load==segment['start'];plain[load:load+len(data)-2]=data[2:]
    plain[0xf61:0xf64]=[0x20,syms['TrainerIRQ']&255,syms['TrainerIRQ']>>8]

    def irq(keys=0,joy=255,last=0,pa=0x7f,level=0,mode=0,done=(0,0),boss=(0,0),slots=None):
        ram=CiaMemory(plain,keys,joy);ram[0xdc00]=pa;ram[0x65f9]=last;ram[0x65fa]=0
        ram[0x200]=level;ram[0x2ea3]=mode;ram[0x40d3],ram[0x40d4]=done
        ram[0x24c],ram[0x249]=boss
        ram[0x242]=0x73;ram[0x220]=0x52;ram[0x232]=0x10;ram[0x310]=0x20
        ram[0x233]=0x2a;ram[0x234]=0x2b;ram[0xc770:0xc790]=list(range(1,33))
        for x in range(15):
            active,sprite=(slots[x] if slots else (0,0))
            ram[0x56e+x]=active;ram[0xaf+x]=sprite;ram[0xbe+x]=0x0b;ram[0x66d+x]=0x19
        m=MPU(memory=ram);m.a=0;m.x=0xb2;m.y=0xc3;m.p=0x25;m.sp=0xf9
        # Exact KERNAL/hardware saved frame at software IRQ-vector entry.
        frame=bytes.fromhex('c3b2a16512e0')
        ram[0x1fa:0x200]=frame
        m.pc=0xf61;cycles=m.processorCycles;steps=advance(m,0xf64)
        assert m.sp==0xf9 and bytes(ram[0x1fa:0x200])==frame
        assert ram[0xdc00]==pa and ram[0x5f54:0x5f57]==[0x4c,0x85,0x5e]
        assert ram[0xd021]==0
        assert [v['pa']for v in ram.cia_reads]==[0xff,0xfe]
        # Existing original IRQ epilogue must restore all interrupted CPU state.
        m.pc=0x10b6;advance(m,0xe012)
        assert (m.a,m.x,m.y,m.p,m.sp)==(0xa1,0xb2,0xc3,0x75,0xff)
        return ram,steps,m.processorCycles-cycles

    counts={};max_steps=0;max_cycles=0
    # All previous/current key masks; each fresh combination executes once.
    keys=[0,0x10,0x20,0x30,0x40,0x50,0x60,0x70]
    count=0
    for old in keys:
        for new in keys:
            for pa in (0,0x7f,0xfe,0xff):
                ram,steps,cycles=irq(keys=new,last=old,pa=pa,boss=(1,0))
                edge=new & (255^old);action='nuke'if edge&0x40 else'boss'if edge&0x20 else'skip'if edge&0x10 else'none'
                assert ram[0x65f9]==new and bool(ram[0x65fa])==bool(edge)
                assert ram[0x200]==(1 if action=='skip' else 0)
                assert ram[0x249]==(1 if action=='boss' else 0)
                count+=1;max_steps=max(max_steps,steps);max_cycles=max(max_cycles,cycles)
    counts['edge_and_pa_cases']=count
    count=0
    for joystick in range(32):
        joy=0xe0|joystick
        for key in keys:
            ram,_,_=irq(keys=key,joy=joy,boss=(1,0))
            seen=key&joy&0x70
            assert ram[0x65f9]==seen and bool(ram[0x65fa])==bool(seen)
            if key==0:assert ram[0x200]==0 and ram[0x249]==0
            count+=1
    counts['joystick_keyboard_cases']=count
    # F7 is outside the trainer mask; original pause code remains the consumer.
    for joy in (0xff,0xef):
        ram,_,_=irq(keys=8,joy=joy,boss=(1,0));assert ram[0x65f9]==0 and ram[0x65fa]==0 and ram[0x200]==0 and ram[0x249]==0
    counts['f7_passthrough_cases']=2
    count=0
    for active in (0,1,0x80):
        for dying in (0,1,0x80,0xff):
            ram,_,_=irq(keys=0x20,boss=(active,dying))
            assert ram[0x249]==(1 if active and not dying else dying) and ram[0x24c]==active
            count+=1
    counts['boss_context_cases']=count
    count=0
    for offset in range(15):
        for active in (0,1,0x7f,0x80,0xff):
            for sprite in (0x6e,0x6f,0x70,0x71,0x72,0x5e):
                slots=[((x+offset)%5 and 1 or 0,0x6f+(x%3))for x in range(15)]
                slots[offset]=(active,sprite)
                ram,steps,cycles=irq(keys=0x40,boss=(1,0x80),slots=slots)
                for x,(state,appearance)in enumerate(slots):
                    killed=0<state<128 and appearance not in (0x6f,0x70,0x71)
                    assert (ram[0x56e+x],ram[0xaf+x],ram[0xbe+x],ram[0x66d+x])==((0x80,0x5e,7,2)if killed else(state,appearance,0x0b,0x19))
                assert ram[0x24c]==1 and ram[0x249]==0x80
                count+=1;max_steps=max(max_steps,steps);max_cycles=max(max_cycles,cycles)
    counts['pickup_safe_nuke_cases']=count
    count=0
    for level in range(12):
        for mode in (0,1,0x80):
            for flags in ((0,0),(0,1),(1,0),(1,1)):
                ram,_,_=irq(keys=0x10,level=level,mode=mode,done=flags,boss=(1,0x80))
                target=level+1
                if target==12 and (mode!=1 or all(flags)):target=0xd3
                assert ram[0x200]==target and ram[0x249]==0 and ram[0x24c]==0 and ram[0x242]==0 and ram[0x220]==0
                assert ram[0x233]==0 and ram[0x234]==0x41 and ram[0x232]==0x11 and ram[0x310]==0x21
                assert ram[0xc770:0xc790]==[0]*32 and ram[0x60bd]==5
                count+=1
    counts['normal_completion_cases']=count
    timings={}
    for name,key,slots in [('idle',0,None),('level-skip',0x10,None),('boss-request',0x20,None),
                           ('fifteen-enemy-clear',0x40,[(1,0x5e)]*15)]:
        ram,steps,cycles=irq(keys=key,boss=(1,0),slots=slots)
        if slots:assert ram[0x56e:0x57d]==[0x80]*15
        timings[name]=dict(instructions_through_hook=steps,cpu_cycles_through_hook=cycles-24,
                           added_cycles_vs_original_sta=cycles-24-4)
        max_steps=max(max_steps,steps);max_cycles=max(max_cycles,cycles)
    counts['worst_case_action_timing_cases']=len(timings)
    for level in range(12):
        ram=list(plain)
        for x in range(256):ram[x]=(x*37+11)&255
        before=ram[:256];ram[0x65f7]=level;m=MPU(memory=ram);m.sp=0xff;call(m,syms['SeedZpCache'])
        assert ram[:256]==before and m.x==0 and m.y==level and m.sp==0xff
        assert ram[0x799:0x819]==[before[(0x10+x)&255]for x in range(0x80,0x100)]
    counts['cache_seed_cases']=12
    for level in range(12):
        ram=list(plain)
        assert bytes(ram[0x8db:0x8e3])==bytes.fromhex('b5029d9907e8d0f8')
        assert bytes(ram[0x8e5:0x8e8])==bytes.fromhex('8e0002')
        ram[0x8db:0x8e3]=bytes.fromhex('201908eaeaeaeaea');ram[0x8e5]=0x8c
        ram[0x65f7]=level;ram[0x9d]=0xff;ram[0x310]=0xff;ram[0x200]=0xff
        m=MPU(memory=ram);m.x=0x7b;m.pc=0x8db;advance(m,0x8eb)
        assert ram[0x200]==level and ram[0x310]==0 and ram[0x9d]==0 and m.x==0 and m.y==level
    counts['seed_and_sty_startlevel_integration_cases']=12
    assert SOURCE.read_bytes()==original
    result=dict(status='CPU fixtures passed; native timing pending',cases=counts,total_cases=sum(counts.values()),
                controller_bytes=report['controller_bytes'],source_sha256=hashlib.sha256(original).hexdigest(),source_unchanged=True,
                irq_saved_frame_exact=True,cia_pa_restored=True,scan_pa_values=['$ff','$fe'],
                key_priority=['F5 enemy clear','F3 boss defeat','F1 level skip'],
                cache_source_wrapped='$90-$ff, $00-$0f',cache_destination='$0799-$0818',
                seed_x_return=0,seed_y_return='GameStartLevel',skip_opcode_restored=True,
                observed_max_controller_steps=max_steps,observed_max_cpu_cycles_including_epilogue=max_cycles,
                action_cpu_timings=timings,
                caveats=['The CIA model covers keyboard row0 and joystick1 PB lines only; real CIA/VIC/nested IRQ timing requires VICE/hardware qualification.',
                         'F1 cannot be distinguished while joystick1 already grounds PB4; filtering suppresses that ambiguous press.',
                         'Master-off behavior is a parent-build call-site patch decision, not a flag checked inside this size-limited controller.'])
    (OUT/'runtime-cpu-proof.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

if __name__=='__main__':main()
