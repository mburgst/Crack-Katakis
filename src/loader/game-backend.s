; Original-only Katakis integration backend, assembled with DASM.
; Covert Bitops upstream is kept unchanged in tools/vendor; generated config
; relocates the sector buffer and SD2IEC helper to $6600.
                processor 6502
                include config.s
                org $6500
                include loader.s
GameLoadPacked: stx GLP_RestoreX+1
                ldx $01
                stx GLP_RestorePort+1
                ldx #$35
                stx $01
                ldx GameBootDevice
                stx $ba
                jsr OpenFile
                lda fileOpen
                beq GLP_Error
                jsr GetByte
                sta $f1
                jsr GetByte
                sta $f2
                jsr StreamDepack
GLP_RestorePort:lda #$36
                sta $01
GLP_RestoreX:   ldx #0
                clc
                rts
GLP_Error:      lda #2
                sta $d020
                jmp GLP_Error
GameBootDevice: dc.b 8
GameResidentEnd:
                if GameResidentEnd > $65ff
                err
                endif
                org $65ff
StopIrqStub:    rts
                org $9000
                include loaderinit.s
GameInitEnd:
