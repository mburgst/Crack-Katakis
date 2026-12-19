; Disposable reinstall adapter. Restores every native code fragment before
; selecting AUTO or plain KERNAL. Metadata/options and actual boot drive survive.
.setcpu "6502"
.import install,BackendLoadRaw,BackendLoadPacked,loaderMode,ntscFlag,GameBootDevice
.import NativePackedAID,NativeRawAID,KernalPackedAID,KernalRawAID
.export InitLoader,GameInitEnd

.segment "K_INIT"
.org $9000
InitLoader:
    php
    sei
    lda #$35
    sta $01
    ldx #0
:   lda TemplateNative,x
    sta $6600,x
    inx
    cpx #255
    bne :-
    ldx #0
:   lda TemplateFont,x
    sta $6188,x
    inx
    cpx #231
    bne :-
    ldx #0
:   lda TemplateMemory,x
    sta $6500,x
    inx
    cpx #18
    bne :-
    ldx #0
:   lda TemplateTail,x
    sta $6512,x
    inx
    cpx #37
    bne :-
    ldx #0
:   lda TemplateAdapter,x
    sta $6537,x
    inx
    cpx #178
    bne :-
    jsr ReleaseBus
    jsr DetectVideo
    lda GameBootDevice
    sta $ba
    plp
    sei
    bcs UseKernal
    lda #$36                 ; Installer extends into $A000: BASIC must stay off.
    sta $01
    jsr install
    bcs UseKernal
    lda #<NativeRawAID
    sta BackendLoadRaw+1
    lda #>NativeRawAID
    sta BackendLoadRaw+2
    lda #<NativePackedAID
    sta BackendLoadPacked+1
    lda #>NativePackedAID
    sta BackendLoadPacked+2
    lda #$ff
    bne SetMode
UseKernal:
    lda #<KernalRawAID
    sta BackendLoadRaw+1
    lda #>KernalRawAID
    sta BackendLoadRaw+2
    lda #<KernalPackedAID
    sta BackendLoadPacked+1
    lda #>KernalPackedAID
    sta BackendLoadPacked+2
    lda #0
SetMode:
    sta loaderMode
    lda #$35
    sta $01
    clc
    rts
; InitAvailable is owned by the frontend: 1 means a pristine installer with
; no previous native drive program; 2 means a warm AUTO-to-KERNAL change may
; have left our native drive program resetting. Both retain public carry ABI.
; Normalise IEC outputs in either case, but do not wait for idle levels from
; a cartridge fastloader parked after an otherwise completed cold LOAD.
ReleaseBus:
    lda #16                 ; 1541 uninstall includes track18 seek/fade/reset.
    sta BusRounds
    lda $dd00
    and #3
    sta $dd00
    lda #$3f
    sta $dd02
    lda $6704               ; Frontend InitAvailable / previous-native policy.
    cmp #2
    bne BusReleased         ; Cold and KERNAL-to-AUTO need no reset poll.
BusWaitRound:
    ldx #0
    ldy #0
:   bit $dd00
    bpl :+
    bvs BusReleased
:   dex
    bne :--
    dey
    bne :--
    dec BusRounds
    bne BusWaitRound
BusReleased:
    rts
DetectVideo:
    lda #0
    sta ntscFlag
    sta MaxRaster
:   bit $d011
    bpl :-
:   lda $d012
    cmp MaxRaster
    bcc :+
    sta MaxRaster
:   bit $d011
    bmi :--
    lda MaxRaster
    cmp #$20
    bcs :+
    inc ntscFlag
:   rts
MaxRaster: .byte 0
BusRounds: .byte 0
.assert * <= $9100,error,"Init adapter exceeds native install boundary"

.segment "K_TEMPLATES"
.org $ad00
TemplateNative: .incbin "resident.prg",2
TemplateFont: .incbin "font.bin"
TemplateMemory: .incbin "memory.bin"
TemplateTail: .incbin "tail.bin"
TemplateAdapter: .incbin "adapter.bin"
GameInitEnd:
.assert * < $b000,error,"Reinitialization image exceeds transient $B000 boundary"
