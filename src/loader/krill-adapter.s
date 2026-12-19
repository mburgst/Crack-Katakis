; Original Katakis adapter for generic Krill r194 + matching Dali.
; A=fileID ($00..$20), C clear success/set error; AX/Y clobbered.
.setcpu "6502"
.import loadraw,loadcompd,memdecomp,pollblock
.export BackendLoadRaw,BackendLoadPacked,loaderMode,ntscFlag,GameBootDevice
.export GameLoaderFailure,StopIrqStub,FileName,FileID,NativePackedAID,NativeRawAID
.export KernalPackedAID,KernalRawAID,MemoryOnlyDecomp

PackedAddressLo=$0abc
PackedAddressHi=$0add
FileName=$66ff
FileID=$6702

.segment "K_ADAPTER"
.org $6537
NativePackedAID:
    jsr MakeName
    jmp loadcompd
NativeRawAID:
    jsr MakeName
    jmp loadraw
KernalRawAID:
    jsr MakeName
    jmp KernalLoadFile
KernalPackedAID:
    jsr MakeName
    ldx FileID
    lda PackedAddressLo,x
    pha
    lda PackedAddressHi,x
    pha
    jsr KernalLoadFile
    bcs KernalPackedError
    pla
    tay
    pla
    tax
    jsr MemoryOnlyDecomp
    clc
    rts
KernalPackedError:
    tax
    pla
    pla
    txa
    sec
    rts
MakeName:
    sta FileID
    pha
    and #$0f
    jsr HexDigit
    sta FileName+1
    pla
    lsr
    lsr
    lsr
    lsr
    ora #$30                 ; IDs are bounded to $00..$20 by the build.
    sta FileName
    lda #0
    sta FileName+2
    ldx #<FileName
    ldy #>FileName
    rts
HexDigit:
    cmp #10
    bcc :+
    adc #6
:   adc #$30
    rts
KernalLoadFile:
    lda $01
    pha
    lda #$37
    sta $01
    lda #$3f
    sta $dd02
    lda #2
    ldx #<FileName
    ldy #>FileName
    jsr $ffbd
    lda #1
    ldx GameBootDevice
    ldy #1
    jsr $ffba
    lda #0
    jsr $ffd5                ; Retain the installed KERNAL/cartridge LOAD hook.
    tax
    php
    pla
    tay
    pla
    sta $01
    tya
    pha
    plp
    txa
    rts
MemoryOnlyDecomp:
    sei
    lda #$38                 ; pollblock -> SEC/RTS: all file bytes already exist.
    sta pollblock
    lda #$60
    sta pollblock+1
    jsr memdecomp
    lda #$a9                 ; Exact native POLL_BLOCK prefix (asserted by build).
    sta pollblock
    lda #$03
    sta pollblock+1
    clc
    rts
.assert * <= $65e3,error,"Krill adapters exceed vector boundary"
.res $65e3-*,0
BackendLoadRaw: jmp NativeRawAID
BackendLoadPacked: jmp NativePackedAID

.segment "K_META"
.org $65e9
loaderMode: .byte 0
ntscFlag: .byte 0
GameBootDevice: .byte 8
GameLoaderFailure:
    inc $d020
    jmp GameLoaderFailure
.res $65ff-*,0               ; Original frontend/trainer flags $65F2..$65FE.
StopIrqStub: rts
