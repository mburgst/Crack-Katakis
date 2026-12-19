; Katakis high-score overlay. Generic native save code follows this adapter.
; Entry A=$1F. mode=$FF uses Krill's official preallocated-file plugin;
; mode=$00 uses the installed KERNAL SAVE vector, preserving cartridge hooks.
; All game ZP $02..$FF and pages $0200/$0300 are restored exactly. Caller owns
; IRQ/NMI source masking, sprites, and reloading overwritten high core. Exact
; readback preserves pending scores even on failed writes/reads.
        .setcpu "6502"
        .segment "DISKIO_PLUGIN"
        .org SAVETRANSIENT-2
        .word *+2
        .import save
        .export KatakisSaveFile, KatakisSaveNativeParams
        .export SaveReturnA, SaveReturnP, SaveKernalST
        .export SaveZpBackup, SavePage2Backup, SavePage3Backup, SaveAdapterEnd,SaveErrorCode

KatakisSaveFile:
        cmp #$1f
        beq SaveAccepted
        lda #$ff
        sta SAVERESULT
        sec
        rts
SaveAccepted:
        sei
        lda $01
        sta SaveReturnPort
        ldx #2
SaveCopyZp:
        lda $00,x
        sta SaveZpBackup,x
        inx
        bne SaveCopyZp
        ldx #0
SaveCopyPages:
        lda $0200,x
        sta SavePage2Backup,x
        lda $0300,x
        sta SavePage3Backup,x
        inx
        bne SaveCopyPages
        lda #0
        sta SaveKernalST
        sta SaveErrorCode
        lda SAVELOADERMODE
        beq SaveThroughKernal
        ldx #<KatakisSaveNativeParams
        ldy #>KatakisSaveNativeParams
        jsr save
        jmp SaveCaptureStatus

SaveThroughKernal:
        lda #$36
        sta $01
        ; Original Katakis leaves STOP at $F6E1, inside RDTIM operands.
        ; ROM SAVE polls STOP per byte: that bad entry executes LDY #$78
        ; and shifts each payload read. Repair only this known bad vector;
        ; page-$03 restoration below reinstates the exact game state.
        ; Keep every other installed STOP hook, including cartridge hooks.
        lda $0328
        cmp #$e1
        bne SaveStopReady
        lda $0329
        cmp #$f6
        bne SaveStopReady
        lda #$ed
        sta $0328
SaveStopReady:
        lda #0
        sta $98                 ; no inherited game byte as file-table count
        lda #4
        ldx #<KernalSaveName
        ldy #>KernalSaveName
        jsr $ffbd
        lda #1
        ldx SAVEBOOTDEVICE
        ldy #1
        jsr $ffba
        lda #$0f
        sta $fb
        lda #$67
        sta $fc
        ldx #$00
        ldy #$68
        lda #$fb
        jsr $ffd8               ; follows the active cartridge/KERNAL SAVE hook
        sei                     ; KERNAL routines may return with IRQ enabled
SaveCaptureStatus:
        sta SaveReturnA
        php
        pla
        sta SaveReturnP
        lda $90
        sta SaveKernalST
        lda SaveReturnP
        and #1
        beq SaveReadback
        lda SaveReturnA
        bne SaveKeepError
        lda #$fd
SaveKeepError:
        sta SaveErrorCode
SaveReadback:
        ldx #0
SaveWanted:
        lda $670f,x
        sta SAVEBACKUP,x        ; native plugin has now restored drive code
        eor #$ff
        sta $670f,x             ; prove fresh bytes arrived from the device
        inx
        cpx #$f1
        bne SaveWanted
        lda #$36
        sta $01
        lda #$1f
        jsr SAVEREADRAW
        sei
        bcc SaveCompareReadback
        lda SaveErrorCode
        bne SaveCompareReadback
        lda #$fd
        sta SaveErrorCode
SaveCompareReadback:
        ldx #0
SaveCompareLoop:
        lda SAVEBACKUP,x
        cmp $670f,x
        beq SaveRestoreWanted
        lda SaveErrorCode
        bne SaveRestoreWanted
        lda #$fd
        sta SaveErrorCode
SaveRestoreWanted:
        lda SAVEBACKUP,x
        sta $670f,x
        inx
        cpx #$f1
        bne SaveCompareLoop
SaveRestorePages:
        ldx #0
SaveRestorePageLoop:
        lda SavePage2Backup,x
        sta $0200,x
        lda SavePage3Backup,x
        sta $0300,x
        inx
        bne SaveRestorePageLoop
        ldx #2
SaveRestoreZp:
        lda SaveZpBackup,x
        sta $00,x
        inx
        bne SaveRestoreZp
        lda SaveReturnPort
        sta $01
        lda SaveErrorCode
        sta SAVERESULT
        sei
        beq SaveVerified
        sec
        rts
SaveVerified:
        clc                     ; A=0/Z=1/C=0 only for exact successful readback
        rts

KernalSaveName:
        .byte $40,$3a,$31,$46   ; exact disk PETSCII; ca65 -t c64 maps "F" to $C6
NativeSaveName:
        .byte $31,$46,0
KatakisSaveNativeParams:
        .word NativeSaveName,$670f,$00f1,$670f,SAVEBACKUP
SaveReturnA:    .byte 0
SaveReturnP:    .byte 0
SaveReturnPort: .byte 0
SaveKernalST:   .byte 0
SaveErrorCode:  .byte 0
SaveZpBackup:   .res 256,0
SavePage2Backup:.res 256,0
SavePage3Backup:.res 256,0
SaveAdapterEnd:
