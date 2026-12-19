; Re-read the actual preallocated save file; protocol writes have no status.
; $65fc=0 only when every byte was read back exactly. No GAME state is changed.
                processor 6502
                include "game-symbols.inc"
                org $0bcc
VerifySave:     lda #$1f
                jsr OpenFile
                ldx #0
                ldy #0
VerifyNext:     lda fileOpen
                beq VerifyMissing
                jsr GetByte
                cmp $670d,y
                beq VerifyEqual
                inx
VerifyEqual:    iny
                cpy #$f3
                bne VerifyNext
VerifyResult:   txa
                sta $65fc
                rts
VerifyMissing:  inx
                bne VerifyResult
VerifySaveEnd:
                if VerifySaveEnd > $0bf0
                err
                endif
