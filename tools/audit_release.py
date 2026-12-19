"""Audit every D64 chain, file byte, allocation and free-block count."""
import hashlib,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def audit(image,manifest_path):
    image=Path(image);manifest=json.loads(Path(manifest_path).read_text());disk=image.read_bytes()
    assert len(disk)==174848
    assert hashlib.sha256(disk).hexdigest()==manifest['disk_sha256']
    def sectors(t):return 21 if t<=17 else 19 if t<=24 else 18 if t<=30 else 17
    def read(t,s):
        assert 1<=t<=35 and 0<=s<sectors(t)
        at=256*(sum(sectors(k) for k in range(1,t))+s)
        return disk[at:at+256]
    bam=read(18,0);allocated={(18,0)};directory=[];files={};t,s=bam[:2]
    while t:
        assert (t,s) not in allocated
        allocated.add((t,s));directory.append((t,s));block=read(t,s);t,s=block[:2]
        for offset in range(0,256,32):
            entry=block[offset:offset+32]
            if not entry[2]:continue
            assert entry[2]==0x82,'Only closed PRG files expected'
            name=entry[5:21].rstrip(b'\xa0').decode('ascii');track,sector=entry[3:5]
            assert name not in files
            payload=bytearray();chain=[]
            while track:
                assert (track,sector) not in allocated,'Duplicate/looping allocation'
                allocated.add((track,sector));chain.append((track,sector))
                chunk=read(track,sector);track,sector=chunk[:2]
                payload+=chunk[2:] if track else chunk[2:sector+1]
            assert len(chain)==int.from_bytes(entry[30:32],'little')==math.ceil(len(payload)/254)
            files[name]=dict(payload=bytes(payload),blocks=len(chain),chain=chain)
    expected={manifest.get('boot_filename','KATAKIS'):(ROOT/manifest['disk']).parent/'katakis.prg',
              '1F':ROOT/'analysis/vice-original-side1/files/01-HI.prg'}
    for row in manifest['resources']+manifest['auxiliary_resources']:
        if not row.get('embedded'):expected[f"{row['id']:02X}"]=ROOT/row['packed']
    assert set(files)==set(expected)
    for name,path in expected.items():assert files[name]['payload']==path.read_bytes(),name
    for t,s in allocated:
        bits=bam[t*4+1:t*4+4]
        assert not(bits[s//8]&(1<<(s%8))),'Allocated sector marked free'
    free=sum(bam[t*4] for t in range(1,36) if t!=18)
    used=sum(row['blocks'] for row in files.values())
    assert used==manifest['occupied_file_blocks']
    assert free==manifest['free_file_blocks'] and used+free==664
    return dict(status='pass',image_sha256=manifest['disk_sha256'],bytes=len(disk),
                files=len(files),occupied_file_blocks=used,free_file_blocks=free,
                directory_sectors=len(directory),all_files_exact=True,no_overlapping_chains=True,
                bam_consistent=True,
                directory=[dict(name=name,bytes=len(row['payload']),blocks=row['blocks'],
                                sha256=hashlib.sha256(row['payload']).hexdigest()) for name,row in files.items()])

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--image',type=Path,default=ROOT/'build/frozen-v02/katakis-auto.d64')
    p.add_argument('--manifest',type=Path,default=ROOT/'build/frozen-v02/manifest-auto.json')
    p.add_argument('--out',type=Path,default=ROOT/'analysis/release-audit.json');a=p.parse_args()
    result=audit(a.image,a.manifest);a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='directory'},indent=2))
