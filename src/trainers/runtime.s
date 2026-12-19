; Independently derived from the acquired original Katakis core.
; The KERNAL IRQ entry has already saved interrupted A/X/Y and hardware P/PC.
; Entry replaces original STA $d021 at $0f61, shared by scrolling and bosses.
; Original $0f64 defines A, $0fdc defines X, and $0fdd defines C before use.
; Y and V are dead on qualified paths. RTS returns before the original TSX.
; See analysis/trainers/irq-input-liveness-proof.json (4320 original RAM traces).
                processor 6502
GameStartLevel = $65f7
GameLastKey = $65f9
GameSessionCheated = $65fa

                org $0819
SeedZpCache:    ldx #$80
SeedLoop:       lda $10,x
                sta $0719,x
                inx
                bne SeedLoop
                ldy GameStartLevel
                rts
SeedEnd:

TrainerIRQ:     sta $d021
                ldy $dc00
                lda #$ff
                sta $dc00
                lda $dc01
                sta KeyboardXor+1
                lda #$fe
                sta $dc00
                lda $dc01
KeyboardXor:    eor #0
                and #$70
                sty $dc00
                tax
                eor GameLastKey
                stx GameLastKey
                and GameLastKey
                beq TrainerDone
                sta GameSessionCheated
                asl
                asl
                bcs NukeEnemies
                asl
                bcs DefeatBoss
; Edge is nonzero and restricted to F1/F3/F5. With F5/F3 absent, F1 remains.
                jsr SkipLevel
                bne TrainerDone ; SkipLevel restores entry Z=0 using PLP.
DefeatBoss:     lda $024c
                beq TrainerDone
                lda $0249
                bne TrainerDone
                inc $0249
                bne TrainerDone
NukeEnemies:    ldx #$0e
NukeLoop:       lda $056e,x
                beq NukeNext
                bmi NukeNext
                lda $af,x
                sec
                sbc #$6f
                cmp #3
                bcc NukeNext
                lda #$80
                sta $056e,x
                lda #7
                sta $be,x
                lda #$5e
                sta $af,x
                lda #2
                sta $066d,x
NukeNext:       dex
                bpl NukeLoop
TrainerDone:    rts
TrainerEnd:
                if TrainerEnd > $0899
                err
                endif

                org $0bfd
SkipLevel:      php
                sei
                lda #$60
                sta $5f54
                jsr $5f0b
                lda #$4c
                sta $5f54
                plp
                rts
SkipEnd:
