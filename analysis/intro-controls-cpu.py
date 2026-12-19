"""CPU proof of the emitted original-derived intro input helper.

This does not emulate raster IRQ timing or replace native intro qualification.
"""
from pathlib import Path
import hashlib,json,sys
from py65.devices.mpu6502 import MPU

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/fixes'))
import intro_controls as patch


class Memory(list):
    def __init__(self):
        super().__init__([0]*65536)
        self.pa=self.pb=255
        self.writes=[]
        self.track=False

    def __getitem__(self,address):
        if address==0xdc00:return self.pa
        if address==0xdc01:return self.pb
        return list.__getitem__(self,address)

    def __setitem__(self,address,value):
        if self.track and isinstance(address,int):self.writes.append((address,value))
        list.__setitem__(self,address,value)


def physical_ports(key=None, joy1=0, joy2=0):
    # CIA handoff PRA7F/PRB00/DDRAFF/DDRB00; low dominates the keyboard's
    # passive switch network. Joystick masks use five active-high buttons.
    low={7}
    low.update(8+bit for bit in range(5) if joy1&(1<<bit))
    low.update(bit for bit in range(5) if joy2&(1<<bit))
    if key:
        a,b=key[0],8+key[1]
        if a in low or b in low:low.update((a,b))
    pa=sum(1<<bit for bit in range(8) if bit not in low)
    pb=sum(1<<bit for bit in range(8) if 8+bit not in low)
    return pa,pb


original=(ROOT/'analysis/resource-extraction/side1-all/resource-t04-s02.prg').read_bytes()
accepted=(ROOT/'build/frozen-streamline-v04-final/resources/00-intro.prg').read_bytes()
recipe=patch.build_patches(original,accepted)
changed=bytearray(accepted)
for row in recipe['patches']:
    at=2+row['address']-patch.SOURCE_BASE
    assert changed[at:at+row['bytes']].hex()==row['before_hex']
    changed[at:at+row['bytes']]=bytes.fromhex(row['after_hex'])
mem=Memory()
mem[patch.SOURCE_BASE:patch.SOURCE_BASE+len(changed)-2]=changed[2:]
at=2+patch.COPY_SOURCE-patch.SOURCE_BASE
mem[patch.COPY_DESTINATION:patch.COPY_DESTINATION+len(changed)-at]=changed[at:]
mem[0xdc02:0xdc04]=[255,0]
cpu=MPU(memory=mem)
mem.track=True
cases=0
cycles=set()
flags_mask=cpu.CARRY|cpu.INTERRUPT|cpu.DECIMAL|cpu.OVERFLOW


def run(pa,pb,status=0x21):
    global cases
    mem.pa,mem.pb=pa,pb
    cpu.pc=patch.POLL_RUNTIME;cpu.a=0xa5;cpu.x=pa;cpu.y=pb;cpu.sp=0xf9;cpu.p=status
    mem.writes.clear();start=cpu.processorCycles
    for step in range(30):
        cpu.step()
        if cpu.pc in (patch.POLL_RUNTIME,0xc781):break
    else:raise AssertionError('Poll never returned')
    expected=not(pa&pb&16)
    assert (cpu.pc==0xc781)==expected
    assert cpu.a==(0 if expected else 16) and bool(cpu.p&cpu.ZERO)==expected
    assert cpu.x==pa and cpu.y==pb and cpu.sp==0xf9
    assert cpu.p&flags_mask==status&flags_mask
    assert all(0x100<=a<0x200 for a,v in mem.writes),mem.writes
    assert mem[0xdc02:0xdc04]==[255,0]
    cycles.add(cpu.processorCycles-start);cases+=1
    return expected


# Exhaust every possible pair of port-pin bytes, varying X/Y with them.
for pa in range(256):
    for pb in range(256):run(pa,pb)

# Exercise every C/I/D/V combination with positive/negative return paths.
for bits in range(16):
    status=0x20|sum(mask for index,mask in enumerate((1,4,8,64)) if bits&(1<<index))
    for pa,pb in ((127,255),(111,255),(127,239),(111,239)):run(pa,pb,status)

single_keys=[]
for row in range(8):
    for column in range(8):
        pa,pb=physical_ports((row,column))
        result=run(pa,pb)
        assert result==((row,column)==(7,4))
        single_keys.append(dict(row=row,column=column,exit=result))
directions=[]
for port in (1,2):
    for mask in range(16):
        pa,pb=physical_ports(joy1=mask if port==1 else 0,joy2=mask if port==2 else 0)
        assert not run(pa,pb)
        directions.append(dict(port=port,mask=mask,exit=False))
for joy1,joy2 in ((16,0),(0,16),(16,16)):
    assert run(*physical_ports(joy1=joy1,joy2=joy2))

out=ROOT/'analysis/intro-controls-cpu'
out.mkdir(exist_ok=True)
proof=dict(status='pass',scope=__doc__,original_intro_sha256=hashlib.sha256(original).hexdigest(),
           accepted_v04_intro_sha256=hashlib.sha256(accepted).hexdigest(),patched_intro_sha256=hashlib.sha256(changed).hexdigest(),
           helper_sha256=hashlib.sha256(patch.HELPER).hexdigest(),cpu_cases=cases,
           exhaustive_pin_pairs=65536,flag_combinations=16,poll_cycles=sorted(cycles),
           all_X_Y_SP_and_C_I_D_V_preserved=True,no_CIA_VIC_SID_or_ZP_writes=True,
           single_keys=single_keys,joystick_directions=directions,
           physical_scope='Single keyboard keys and bare joystick direction combinations use canonical CIA state; arbitrary simultaneous switch-network ghost combinations are hardware behavior',
           patch_recipe=recipe)
(out/'proof.json').write_text(json.dumps(proof,indent=2)+'\n')
print(json.dumps({k:proof[k] for k in ('status','cpu_cases','exhaustive_pin_pairs','poll_cycles','patched_intro_sha256')},indent=2))
