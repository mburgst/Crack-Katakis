"""Build the independently adapted Dali035 streaming decoder into two holes.

Only the explicit segment PRGs belong in a game build; the assembler's flat
diagnostic image includes the address gap and must never be loaded wholesale.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'src/loader/dali-stream.asm'
VENDOR=ROOT/'tools/vendor/dali-035'
ACME=Path(r'C:\C64\Tools\acme\acme.exe')
BUILD=ROOT/'build/dali-stream'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(fixture_layout=False,get_byte=0x6503):
    provenance=json.loads((VENDOR/'upstream-provenance.json').read_text())
    for item in provenance['files']:
        assert sha((VENDOR/item['path']).read_bytes())==item['sha256']
    original=SOURCE.read_bytes()
    text=SOURCE.read_text()
    assert 0<=get_byte<=0xffff
    base_folder=BUILD if get_byte==0x6503 else BUILD/f'getbyte-{get_byte:04x}'
    folder=base_folder/'fixture-0200' if fixture_layout else base_folder
    folder.mkdir(parents=True,exist_ok=True)
    if fixture_layout:
        text=text.replace('* = $6188','* = $0200',1)
        text=text.replace('DaliMainEnd > $6238','DaliMainEnd > $02b0',1)
        text=text.replace('* = $0abc','* = $0300',1)
        text=text.replace('DaliTailEnd > $0b0a','DaliTailEnd > $034e',1)
    text,count=re.subn(r'(?m)^Dali_GetByte\s*=\s*\$6503\s*$',
                       f'Dali_GetByte = ${get_byte:04x}',text)
    assert count==1
    (folder/'dali-stream-configured.asm').write_text(text)
    command=[str(ACME),'-f','plain','-o','flat-diagnostic.bin','-l','labels.txt','dali-stream-configured.asm']
    result=subprocess.run(command,cwd=folder,capture_output=True,text=True,timeout=30)
    (folder/'assembly.log').write_text(result.stdout+result.stderr)
    if result.returncode:
        raise RuntimeError('Stream decoder assembly failed:\n'+result.stdout+result.stderr)
    symbols={name:int(value,16) for name,value in re.findall(r'^\s*(\w+)\s*=\s*\$([0-9a-fA-F]+)',
                       (folder/'labels.txt').read_text(),re.M)}
    raw=(folder/'flat-diagnostic.bin').read_bytes()
    regions=[('main',symbols['DaliMainStart'],symbols['DaliMainEnd']),
             ('tail',symbols['DaliTailStart'],symbols['DaliTailEnd'])]
    base=min(start for _,start,_ in regions)
    assert len(raw)==max(end for _,_,end in regions)-base
    segments=[]
    for name,start,end in regions:
        payload=raw[start-base:end-base]
        filename=folder/f'dali-stream-{name}.prg'
        filename.write_bytes(start.to_bytes(2,'little')+payload)
        segments.append({'name':name,'start':start,'end_exclusive':end,'bytes':len(payload),
                         'path':str(filename.relative_to(ROOT)),
                         'prg_sha256':sha(filename.read_bytes()),'payload_sha256':sha(payload)})
    if not fixture_layout:
        assert segments[0]['start']==0x6188 and segments[0]['end_exclusive']<=0x6238
        assert segments[1]['start']==0xabc and segments[1]['end_exclusive']<=0xb0a
    report={'scope':'Dali035 streaming decoder only; not a standalone game or loader',
            'source':str(SOURCE.relative_to(ROOT)),'source_sha256':sha(original),
            'upstream_revision':provenance['revision'],
            'upstream_decoder_sha256':next(x['sha256'] for x in provenance['files'] if x['path']=='dzx0_dali.asm'),
            'configured_source_sha256':sha((folder/'dali-stream-configured.asm').read_bytes()),
            'assembler_sha256':sha(ACME.read_bytes()),'command':command,
            'entry':symbols['DaliStream'],'get_byte':symbols['Dali_GetByte'],
            'get_byte_preserves_required':['carry','X','Y'],
            'caller_initialises_destination_zero_page':['f1','f2'],
            'decoder_zero_page_written':['f0','f1','f2','f5'],
            'caller_preserves_game_zero_page':True,
            'fixture_layout':fixture_layout,'segments':segments,
            'occupied_bytes':sum(segment['bytes'] for segment in segments),
            'reserved_bytes':254,'gap_must_not_be_loaded':True,
            'vendor_inputs_unchanged':True,'game_code_or_resources_modified':False}
    assert SOURCE.read_bytes()==original
    (folder/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture-layout',action='store_true')
    parser.add_argument('--getbyte',type=lambda value:int(value,16),default=0x6503,
                        help='Hex address of Covert GetByte; 6506 when SaveFile is included')
    args=parser.parse_args()
    print(json.dumps(build(args.fixture_layout,args.getbyte),indent=2))
