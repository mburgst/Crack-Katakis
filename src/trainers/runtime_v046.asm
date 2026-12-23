// Katakis v0.4.6 one-shot trainers: left arrow level skip, F3 boss, F5 enemies.
// Independently derived from the acquired original Katakis core.
// The KERNAL IRQ entry has already saved interrupted A/X/Y and hardware P/PC.
// Entry replaces original STA $d021 at $0f61, shared by scrolling and bosses.
// Original $0f64 defines A, $0fdc defines X, and $0fdd defines C before use.
// Y and V are dead on qualified paths. RTS returns before the original TSX.
// See analysis/trainers/irq-input-liveness-proof.json (4320 original RAM traces).
.label GameStartLevel = $65f7
.label GameLastKey = $65f9
.label GameSessionCheated = $65fa

                * = $0819
// Former zero-page cache seed, not called since v0.4.5. The in-game keys are copied
// over it ($0799-$0826); the bytes only keep the start program unchanged.
SeedZpCache:    ldx #$80
SeedLoop:       lda $10,x
                sta $0719,x
                inx
                bne SeedLoop
                ldy GameStartLevel
                rts
SeedEnd:

// F3 and F5 are read here. Left arrow comes from the key scan in ingame_keys.asm,
// which reads its matrix row anyway and stores the key through KeysArrow.
TrainerIRQ:     sta $d021
                ldy #$7f                // the game's idle row; reading $dc00 would add the port 2 stick
                lda #$ff
                sta $dc00
                lda $dc01
                sta KeyboardXor+1
                lda #$fe
                sta $dc00
                lda $dc01
KeyboardXor:    eor #0
                and #$60                // F3 = bit 5, F5 = bit 6
ArrowKey:       ora #0                  // left arrow = bit 1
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
                jmp SkipLevel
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
                nop
TrainerEnd:
                .errorif TrainerEnd > $0899, "TrainerEnd > $0899"

// Padding inside the level loader. A = $dc01 with row 7 selected; kept for the caller.
                * = $0b1d
KeysArrow:      tax
                and #$02
                eor #$02
                sta ArrowKey+1
                txa
                rts
KeysArrowEnd:

                * = $0bfd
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
