; Failure-only overlay, loaded after name entry and save have finished.
; The original cursor code at $7346 is restored by the next high-core reload.
; No normal presentation or name-entry animation is changed.
                processor 6502
                org $7346
SaveError:      ldx #21
CopyError:      lda ErrorText,x
                sta $cca9,x
                dex
                bpl CopyError
ErrorRelease:  lda $dc00
                and #$10
                beq ErrorRelease
ErrorPress:    lda $dc00
                and #$10
                bne ErrorPress
                jmp $72d2
ErrorText:      dc.b $13,$01,$16,$05,$20,$06,$01,$09,$0c,$05,$04,$20
                dc.b $10,$12,$05,$13,$13,$20,$06,$09,$12,$05
; Dali rejects an expanding 50-byte stream. These zero bytes occupy only the
; already disposable cursor code/frame range and make this tiny stream shrink.
                ds.b 32,0
SaveErrorEnd:
