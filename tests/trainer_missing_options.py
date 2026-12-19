"""Original-only CPU proofs for base-satellite and actual-hit boss trainers."""
from pathlib import Path
import hashlib,itertools,json,sys
from py65.devices.mpu6502 import MPU
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/trainers'))
from missing_options import build_options,select_options
from gear_options import select_options as gear_select
RAW=(ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg').read_bytes()
QUAL=(ROOT/'build/game-v02/resources/02-game-core-low.prg').read_bytes()
CAT=json.loads((ROOT/'analysis/resource-extraction/catalog.json').read_text())['resources']
OPTIONS=build_options(RAW)
OUT=ROOT/'analysis/trainers'

def memory(qualified=True):
    raw=QUAL if qualified else RAW
    b=int.from_bytes(raw[:2],'little');ram=[0]*65536;ram[b:b+len(raw)-2]=raw[2:];return ram
def load(ram,prg):
    b=int.from_bytes(prg[:2],'little');ram[b:b+len(prg)-2]=prg[2:]
def patches(ram,rows):
    for r in rows:
        a=r['address'];old=bytes(ram[a:a+r.get('bytes',len(bytes.fromhex(r['after_hex'])))])
        assert old.hex() in r.get('current_expected_variants',[r['before_hex']]),(hex(a),old.hex(),r)
        ram[a:a+len(old)]=bytes.fromhex(r['after_hex'])
def execute(m,stops,limit=20000):
    for n in range(limit):
        if m.pc in stops:return n
        m.step()
    raise AssertionError(f'CPU failed to stop: ${m.pc:04x}')
def call(m,address):
    m.pc=address;m.sp=0xfd;m.memory[0x1fe:0x200]=[0xff,5]
    execute(m,{0x0600})
def state(ram):
    return {f'{a:04x}':ram[a] for a in (0x24,0x32,0x33,0x4273,0x4274,0x4275,0x4276,0x4277,
        0x2d0f,0x2d15,0x221a,0x221b,0x221f)}

def gate_cases():
    cases=0
    for master,satellite,boss in itertools.product((False,True),repeat=3):
        r=select_options(master,satellite,boss,RAW)
        assert len(r['patches'])==(int(master and satellite)+3*int(master and boss))
        ram=memory();before=ram.copy();patches(ram,r['patches'])
        if not master or not(satellite or boss):assert ram==before
        cases+=1
    return dict(cases=cases,failures=0,master_off_entire_ram_unchanged=True)

def satellite_origin():
    ram=memory(False);m=MPU(memory=ram);m.pc=0x1c40;m.x=0;ram[0x33]=ram[0x32]=0
    execute(m,{0x1e7a})
    assert ram[0x33]==1 and ram[0x32]==0x80
    assert ram[0x361e:0x3624]==[ram[a+1] for a in (0x3600,0x3605,0x360a,0x360f,0x3614,0x3619)]
    return dict(original_first_pickup_type=ram[0x33],first_pickup_presence=ram[0x32],original_cache_exact=True)

def satellite_cases():
    count=0;restored_exact=0;fallback_exact=0;rows=[]
    for level,mode,player,keep,maximum,pod,phase in itertools.product(range(12),(0,1,0x80),(0,1),(False,True),(False,True),range(5),
                 ('new-game','own-death','level','swap')):
        if mode!=1 and player:continue
        if phase=='swap' and mode!=1:continue
        ram=memory();ram[0x200]=level;ram[0x2ea3]=mode;ram[0x40d2]=player
        gear=gear_select(True,keep,maximum,RAW);patches(ram,gear['patches'])
        for poke in gear['pokes']:ram[poke['address']]=poke['value']
        patches(ram,OPTIONS['satellite_patches'])
        ram[0x33]=pod;ram[0x32]=int(pod!=0)
        ram[0x31]=0x5a;ram[0x34]=0x80
        ram[0x4273:0x4278]=[0xc7,0xc7,7,2,3]
        ram[0x2d0f]=2;ram[0x2d15]=4;ram[0x221a]=1;ram[0x221b]=3;ram[0x221f]=3
        if phase=='new-game':ram[0x40d5]=ram[0x0310]=0;ram[0x32]=0
        elif phase=='own-death':ram[0x40d5]=1;ram[0x0310]=0;ram[0x32]=0
        elif phase=='level':ram[0x40d5]=0;ram[0x0310]=1
        else:ram[0x40d5]=0x80;ram[0x0310]=0
        before=ram.copy();oracle=ram.copy()
        # Check actual path at the option's fallback. The original oracle gets
        # an already legitimate, newly attached type1 pod only for that path.
        m=MPU(memory=ram);m.pc=0x14d2;m.sp=0xfd;ram[0x1fe:0x200]=[0xff,5]
        execute(m,{0x1566,0x0600})
        used_fallback=m.pc==0x1566
        if used_fallback:execute(m,{0x0600})
        a=0x1566;old=bytes.fromhex(OPTIONS['satellite_patches'][0]['before_hex'])
        oracle[a:a+len(old)]=old
        if used_fallback:
            oracle[0x32]=oracle[0x33]=1;oracle[0x40d5]=before[0x40d5] or 1;oracle[0x31]=oracle[0x34]=0
            oracle[0x24]=ram[0x24] # Keep's flag-based speed restoration is independent of this pod oracle.
        om=MPU(memory=oracle);call(om,0x14d2)
        # Ignore only unused stack byte residue from different JSR locations.
        normalized=ram.copy();normalized[a:a+len(old)]=old
        normalized[0x100:0x200]=oracle[0x100:0x200]
        assert normalized==oracle,(level,mode,player,keep,maximum,pod,phase,used_fallback,
            [(hex(i),x,y)for i,(x,y)in enumerate(zip(normalized,oracle))if x!=y][:8])
        assert ram[0x32]==1 and ram[0x33]==(4 if maximum else (1 if used_fallback else (2 if pod==3 else pod)))
        assert ram[0x361e:0x3624]==[ram[x+ram[0x33]]for x in (0x3600,0x3605,0x360a,0x360f,0x3614,0x3619)]
        assert ram[0x40d5]==ram[0x0310]==0
        assert (m.x,m.y,m.sp)==(om.x,om.y,om.sp)
        assert all(ram[x]==before[x] for x in (0x4273,0x4274,0x4275,0x4276,0x4277,0x2d0f,0x2d15,0x221a,0x221b,0x221f))
        count+=1;fallback_exact+=int(used_fallback);restored_exact+=int(not used_fallback)
        if level==0:rows.append(dict(mode=mode,player=player,keep=keep,max=maximum,pod_before=pod,phase=phase,fallback=used_fallback,pod_after=ram[0x33]))
    return dict(cases=count,failures=0,base_fallback_cases=fallback_exact,existing_restore_or_max_cases=restored_exact,
                original_valid_pod_oracle_ram_exact_except_unused_stack_residue=True,other_upgrades_unchanged=True,level01_examples=rows)

def boss_cases():
    rows=[];count=0;accepted=0;misses=0;descriptor_count=0
    levels=[r for r in CAT if r['role'].startswith('level') and r['role'].endswith('-main')]
    for row in levels:
        main=Path(row['output']).read_bytes();base=memory(False);load(base,main)
        for descriptor in range(3):
            if base[0x7e09+descriptor]==0:continue
            descriptor_count+=1
            for enabled,kind,contact,player in itertools.product((False,True),('normal','power','missile'),('weak','wrong-row','miss','nonprojectile'),(0,1)):
                ram=base.copy();m=MPU(memory=ram);m.a=descriptor;m.pc=0x59b5
                execute(m,{0x59d9})
                hp=ram[0x5b98]+256*ram[0x5b99];weak=ram[0x5b96];lines=ram[0x5b9b]
                patches(ram,select_options(True,False,enabled,RAW)['patches'])
                ram[0x40d2]=player;ram[0x2ea3]=1;ram[0x24c]=1;ram[0x249]=0
                ram[0x4276]=1;ram[0x4979]=0
                ram[0x75]=0;ram[0x76]=0xc0;ram[0x79]=0
                ram[0xc000:0xc400]=[0]*0x400
                for i in range(lines):ram[0x5b9d+i]=0xd3;ram[0x5baf+i]=0
                active=weak if weak<lines else 0
                if contact=='wrong-row':active=(active+1)%lines
                ram[0x5b9d+active]=5
                char={'normal':0xc4,'power':0xd4,'missile':0xe5}[kind]
                if contact=='nonprojectile':char=0x80
                elif contact=='miss':char=0
                ram[0xc000+40*active+5]=char
                m.pc=0x5c0e;m.sp=0xff;execute(m,{0x5b3f})
                legal=contact=='weak' and weak<lines
                expected=bool(enabled and legal)
                # Original damage may kill only when its amount underflows HP;
                # all source HP values here exceed the chosen minimal damage.
                if not enabled:assert hp>={'normal':1,'power':16,'missile':8}[kind] or not legal
                assert ram[0x249]==int(expected),(row['role'],descriptor,enabled,kind,contact,player,weak,lines,hp,ram[0x249])
                if expected:
                    assert ram[0x5b98]+256*ram[0x5b99]==hp
                    m.pc=0x5e47;execute(m,{0x5e63})
                    assert ram[0x249]==0x80 and ram[0x24d]==0xc8 and ram[0x240]==0
                    accepted+=1
                else:misses+=1
                count+=1
                if player==0 and enabled and contact=='weak':rows.append(dict(level=row['role'],descriptor=descriptor,rows=lines,weak_row=weak,hp=hp,weapon=kind,accepted_hit=legal,defeat_requested=expected))
    return dict(cases=count,failures=0,all12_levels=True,descriptor_count=descriptor_count,
                accepted_hit_defeats=accepted,nonkills=misses,all_source_hp_and_weak_rows_read_via_original_initializer=True,
                no_contact_wrong_row_and_nonprojectile_do_not_kill=True,original_defeat_initialization_reached=True,rows=rows)

def main():
    report=dict(status='CPU fixtures passed',source_sha256=hashlib.sha256(RAW).hexdigest(),
        qualified_base_sha256=hashlib.sha256(QUAL).hexdigest(),options=OPTIONS,
        gates=gate_cases(),satellite_original_first_pickup=satellite_origin(),satellite=satellite_cases(),bosses=boss_cases(),
        original_files_unchanged=(ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg').read_bytes()==RAW,
        limits=['Stopped CPU state/routine fixtures; physical hardware and integrated native gameplay remain separate gates.',
                'The boss option retains original weak-row/invulnerable-body rules; it requires an accepted projectile hit.'])
    OUT.mkdir(exist_ok=True);(OUT/'missing-options-proof.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items()if k not in ('options',)},indent=2)[:2500])

if __name__=='__main__':main()
