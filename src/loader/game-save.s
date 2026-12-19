; Replacement for the original scratch/open/byte-write high-score path.
; Covert writes the preallocated 1F file, including its PRG load address.
                processor 6502
                include "game-symbols.inc"
                org $7271
SaveHighscore:  jsr $8013
                php
                sei
                lda $01
                pha
                lda $d015
                pha
                lda $d01a
                pha
                lda #0
                sta $d015
                jsr $0b7d
                lda #$35
                sta $01
                lda GameBootDevice
                sta $ba
                lda #$0f
                sta $670d
                lda #$67
                sta $670e
                sta zpSrcHi
                lda #$0d
                sta zpSrcLo
                lda #$f3
                sta zpBitsLo
                lda #0
                sta zpBitsHi
                lda #$1f
                jsr SaveFile
                jsr $0bcc
                beq SaveReady
                lda #$1e
                jsr GameLoadPacked
SaveReady:
                pla
                tax
                pla
                tay
                pla
                sta $01
                sty $d015
                stx $d01a
                plp
                lda $65fc
                beq SaveVerified
                jmp $7346
SaveVerified:
                jmp $72d2
SaveHighscoreEnd:
                if SaveHighscoreEnd > $72d2
                err
                endif
