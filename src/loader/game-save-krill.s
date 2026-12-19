; Replacement for the original scratch/open/byte-write high-score path.
; A transient Krill/KERNAL saver writes and verifies the original score file.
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
                lda #$20
                jsr GameLoadPacked
                lda #$1f
                jsr $8000
                bcc SaveStatus
                lda #1
SaveStatus:    sta $65fc
; The disposable saver overwrote part of the high core. Reload the identical
; patched code before returning to its original title/name-entry continuation.
                lda #1
                jsr GameLoadPacked
                lda $65fc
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
