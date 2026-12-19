"""Review compact seed/swap semantics; optional binding to an integrated PRG."""
from pathlib import Path
import argparse,hashlib,json
from py65.devices.mpu6502 import MPU
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'analysis/resource-extraction/side1-bootstrap/game-stage2.prg'
ORIGINAL_SWAP=bytes.fromhex('a200b50248bd99079502689d9907e8d0f160')
COMPACT_SWAP=bytes.fromhex('a280b51048bd19079510689d1907e8d0f160')
SEED=bytes.fromhex('a280b5109d1907e8d0f8acf76560')

def call(m,entry):
    m.pc=entry;m.sp=0xfd;m.memory[0x1fe:0x200]=[0xff,5]
    for _ in range(5000):
        if m.pc==0x600:return
        m.step()
    raise AssertionError(f'Fixture did not return from ${entry:04x}')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--low-core',type=Path);p.add_argument('--boot-prg',type=Path);a=p.parse_args()
    raw=SOURCE.read_bytes();base=int.from_bytes(raw[:2],'little');plain=[0]*65536;plain[base:base+len(raw)-2]=raw[2:]
    assert bytes(plain[0xba2:0xbb4])==ORIGINAL_SWAP
    assert bytes(plain[0x8db:0x8e3])==bytes.fromhex('b5029d9907e8d0f8')
    binding=None
    if a.low_core:
        current=a.low_core.read_bytes();load=int.from_bytes(current[:2],'little')
        assert current[0xba2-load+2:0xbb4-load+2]==COMPACT_SWAP
        assert current[0x8db-load+2:0x8e3-load+2]==bytes.fromhex('201908eaeaeaeaea')
        assert current[0x8e5-load+2:0x8e8-load+2]==bytes.fromhex('8c0002')
        binding=dict(path=str(a.low_core.resolve()),sha256=hashlib.sha256(current).hexdigest(),exact_compact_bytes=True)
    boot_binding=None
    if a.boot_prg:
        boot=a.boot_prg.read_bytes();load=int.from_bytes(boot[:2],'little')
        assert boot[0x819-load+2:0x827-load+2]==SEED
        boot_binding=dict(path=str(a.boot_prg.resolve()),sha256=hashlib.sha256(boot).hexdigest(),exact_seed_bytes=True)
    cases=0
    for pattern in range(16):
        for status in (0x24,0x25,0x64,0x65):
            new=plain[:];old=plain[:]
            new[0xba2:0xbb4]=COMPACT_SWAP;new[0x819:0x827]=SEED
            initial=[((i*37+pattern*29)^(i>>2))&255 for i in range(256)]
            initial[0]=0x2f;initial[1]=0x36
            new[:256]=initial;old[:256]=initial
            old[0x799:0x899]=[initial[(2+x)&255]for x in range(256)]
            new[0x65f7]=pattern%12;m=MPU(memory=new);m.p=status;call(m,0x819)
            assert new[:256]==initial and new[0x799:0x819]==[initial[(0x10+x)&255]for x in range(0x80,0x100)]
            assert m.x==0 and m.y==pattern%12 and m.a==initial[15]
            assert m.p&0x45==status&0x45
            resident=bytes(new[0x819:0x899])
            game=[(v+83+i*3)&255 for i,v in enumerate(initial)];game[0]=0x2f;game[1]=0x36
            new[:256]=game;old[:256]=game
            m=MPU(memory=new);m.p=status;m.y=0x63;call(m,0xba2)
            o=MPU(memory=old);o.p=status;o.y=0x63;call(o,0xba2)
            assert new[0x10:0x90]==game[0x10:0x90]
            assert [new[(0x90+x)&255]for x in range(128)]==[initial[(0x90+x)&255]for x in range(128)]
            assert new[0x799:0x819]==[game[(0x90+x)&255]for x in range(128)]
            assert (m.x,m.y,m.sp)==(0,0x63,0xff) and m.p==o.p and m.a==game[15] and o.a==game[1]
            # Simulated backend clobbers only the cached half, as separately
            # qualified by four native Covert/Dali modes. Uncached values differ
            # between old/new during I/O but remain untouched in each path.
            for x in range(128):
                address=(0x90+x)&255;value=(x*61+pattern+7)&255
                if address==0:value=0x2f
                if address==1:value=0x35
                new[address]=old[address]=value
            call(m,0xba2);call(o,0xba2)
            assert new[:256]==old[:256]==game
            assert bytes(new[0x819:0x899])==resident and (m.x,m.y,m.sp)==(0,0x63,0xff)
            assert m.p==o.p and (m.p&0x45)==(status&0x45)
            cases+=1
    result=dict(cases=cases,failures=0,source_sha256=hashlib.sha256(raw).hexdigest(),source_unchanged=SOURCE.read_bytes()==raw,
                original_swap_hex=ORIGINAL_SWAP.hex(),compact_swap_hex=COMPACT_SWAP.hex(),seed_hex=SEED.hex(),
                cached_zero_page='$90-$ff,$00-$0f',uncached_zero_page='$10-$8f',cache_range='$0799-$0818',
                resident_start='$0819',original_and_compact_final_zero_page_exact=True,
                return_x_y_sp_flags_exact=True,a_return_difference='Original returns old$01; compact returns old$0f. All three original callers overwrite A before consuming it.',
                current_integrated_prg_binding=binding,boot_seed_binding=boot_binding,
                caveats=['Logical CPU proof models $00/$01 as memory values; actual DDR/banking/timing is covered only by separate native backend/game tests.',
                         'No game-playthrough or arbitrary backend-change certification.'])
    out=ROOT/'analysis/trainers/compact-zp-review-proof.json';out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
