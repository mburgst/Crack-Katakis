"""v0.4.5: the IRQ hooks and in-game keys are installed by InstallKeys at $CB00.
Compact disposable patch tables for independently derived trainer choices."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/trainers'))
from gear_options import build_options as gear_options
from missing_options import build_options as missing_options

def source():
    gear=gear_options();missing=missing_options();records=[];tables=[]
    out=[' processor 6502',' org $cc00','ApplyOptions:',
         ' lda #0',' sta $65f9',' sta $65fa',' lda $65f2',' bne OptionsEnabled',
         ' ldx #5',' lda #0','ClearDisabled: sta $65f3,x',' dex',' bpl ClearDisabled',
         ' sta $65fb',' rts','OptionsEnabled:']
    def group(flag,label,items,mask=None,pokes=()):
        out.append(f' lda ${flag:04x}')
        if mask is not None:out.append(f' and #${mask:02x}')
        out.extend([f' beq {label}Done',f' lda #<{label}Table',f' ldy #>{label}Table',' jsr ApplyTable'])
        for row in pokes:out.extend([f" lda #${row['value']:02x}",f" sta ${row['address']:04x}"])
        out.append(label+'Done:');tables.append((label,items));records.extend(items)
    group(0x65f3,'Lives',[dict(address=a,before_hex='ce',after_hex='ad',reason='Keep original player life counter.') for a in (0x36af,0x36d7,0x3717)])
    group(0x65f4,'Immunity',[dict(address=0x3499,before_hex='a9',after_hex='60',reason='Return before original lethal collision dispatch.')])
    group(0x65f5,'Shield',[dict(address=0x2cd9,before_hex='ce132d',after_hex='ad132d',reason='Freeze active shield duration after pickup.')])
    group(0x65f6,'Keep',gear['keep_patches'])
    group(0x65fb,'Satellite',missing['satellite_patches'],mask=1)
    group(0x65fb,'OneHit',missing['one_hit_boss_patches'],mask=2)
    group(0x65f8,'Maximum',gear['max_patches'],pokes=gear['max_frontend_pokes'])
    out+=[' jsr $cb00',
          ' lda $65f7',' asl',' clc',' adc #3',' sta $0bc0',' rts',
          'ApplyTable: sta PatchRead+1',' sty PatchRead+2',
          'PatchRecord: jsr PatchRead',' sta $fd',' jsr PatchRead',' sta $fe',' jsr PatchRead',' tax',' beq PatchDone',
          ' ldy #0','PatchByte: jsr PatchRead',' sta ($fd),y',' iny',' dex',' bne PatchByte',' jmp PatchRecord',
          'PatchDone: rts','PatchRead: lda $ffff',' inc PatchRead+1',' bne PatchReadDone',' inc PatchRead+2','PatchReadDone: rts']
    for label,items in tables:
        out.append(label+'Table:')
        for row in items:
            data=bytes.fromhex(row['after_hex']);address=row['address']
            out.append(' dc.b '+','.join(f'${v:02x}' for v in [address&255,address>>8,len(data),*data]))
        out.append(' dc.b 0,0,0')
    out+=['ApplyOptionsEnd:',' if ApplyOptionsEnd > $cda0',' err',' endif']
    return '\n'.join(out)+'\n',dict(gear=gear,missing=missing,patches=records,
        master_off='No trainer opcode or IRQ hook changes; both new options and start level reset.',
        flag65fb=dict(satellite_mask=1,one_hit_boss_mask=2),
        precedence='Keep, Satellite, OneHit, then Maximum; satellite fallback composes with Keep, Maximum bypasses it.',
        hotkeys='F1 skip, F3 direct boss defeat, F5 clear ordinary enemies; F7 original pause; 2 lives, 3 immunity, 4 shield on/off.')
