"""Compile disposable option application from original-derived patch manifests."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/trainers'))
from gear_options import build_options

def source():
    gear=build_options();out=[' processor 6502',' org $c600','ApplyOptions:',
        ' lda #0',' sta $65f9',' sta $65fa',' lda $65f2',' bne OptionsEnabled',
        ' ldx #5',' lda #0','ClearDisabled: sta $65f3,x',' dex',' bpl ClearDisabled',' rts',
        'OptionsEnabled:']
    records=[]
    def writes(address,values):
        last=None
        for offset,value in enumerate(values):
            if last!=value:out.append(f' lda #${value:02x}');last=value
            out.append(f' sta ${address+offset:04x}')
    def conditional(flag,label,items,pokes=()):
        out.extend([f' lda ${flag:04x}',f' bne {label}',f' jmp {label}End',label+':'])
        for item in items:
            records.append(item);writes(item['address'],bytes.fromhex(item['after_hex']))
        for item in pokes:writes(item['address'],bytes([item['value']]))
        out.append(label+'End:')
    conditional(0x65f3,'UnlimitedLives',[
        dict(address=a,after_hex='ad',before_hex='ce',reason='Preserve both original life counters.') for a in (0x36af,0x36d7,0x3717)])
    conditional(0x65f4,'CollisionImmunity',[dict(address=0x3499,after_hex='60',before_hex='a9',reason='Return before original lethal collision handler.')])
    conditional(0x65f5,'UnlimitedShield',[dict(address=0x2cd9,after_hex='ad132d',before_hex='ce132d',reason='Freeze active shield duration; pickup still required.')])
    conditional(0x65f6,'KeepGear',gear['keep_patches'])
    conditional(0x65f8,'MaximumGear',gear['max_patches'],gear['max_frontend_pokes'])
    out+=[' lda #$20',' sta $0f61',' lda #$27',' sta $0f62',' lda #$08',' sta $0f63',
          ' lda $65f7',' asl',' clc',' adc #3',' sta $0bc0',' rts','ApplyOptionsEnd:']
    out+=[' if ApplyOptionsEnd > $d000',' err',' endif']
    return '\n'.join(out)+'\n',dict(gear=gear,patches=records,
            master_off='No trainer opcode or IRQ-vector changes; start level forced to one.',
            start_level='Initial main file ID (companion is main+1) and shared original level counter.',
            hotkeys='F1 skip; F3 active boss defeat; F5 current ordinary enemies; F7 original pause.')

if __name__=='__main__':
    text,manifest=source();print(text)
