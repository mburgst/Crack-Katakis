; Modern loading replaces the original three-command drive wrapper.
; The original $0ba2 zero-page swap and $0799-$0898 cache remain intact.
                processor 6502
                include "game-symbols.inc"
                org $0b60
LoadPair:       lda $0bb4
                jsr GameLoadPacked
                jmp LoadCompanion
LivesSelector: incbin "lives-helper.bin"
StableNmi:      rti
                dc.b $ea,$ea
                org $0b77
LoadCompanion:  lda $0bb8
                jmp GameLoadPacked
WrapperEnd:
                if WrapperEnd != $0b7d
                err
                endif
NmiLock:        lda #$7f
                sta $dc0d
                lda $dc0d
                lda #0
                sta $d01a
                lda #1
                sta $dd04
                ldx #0
                stx $dd05
                lda #$81
                sta $dd0d
                lda #$19
                sta $dd0e
                nop
                rts
NmiLockEnd:
                ds.b $0ba2-*, $ea
RuntimeGapEnd:
                if RuntimeGapEnd != $0ba2
                err
                endif
                org $647a
GameLoadPacked: php
                sei
                tay
                jsr NmiLock
                lda $01
                pha
                lda $d015
                pha
                ldx #0
                stx $d015
                ldx GameBootDevice
                stx $ba
                ldx #$35
                stx $01
                tya
                jsr OpenFile
                lda fileOpen
                bne GLP_Opened
                jmp GameLoaderFailure
GLP_Opened:     jsr GetByte
                sta $f1
                jsr GetByte
                sta $f2
                jsr StreamDepack
                pla
                sta $d015
                pla
                sta $01
                plp
                rts
LoadPackedEnd:
                if LoadPackedEnd > $64c4
                err
                endif
