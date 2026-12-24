// Katakis v0.4.8 one-shot trainers: left arrow level skip, C= boss, RETURN enemies
// (up to v0.4.7: F3 boss, F5 enemies).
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

// No CIA access here (since v0.4.8): the in-game key scan in ingame_keys_v048.asm
// reads rows 0 and 7 once per frame, only when no joystick line is low, and
// stores them in the two operands below. Row 7: C= bit 5, left arrow bit 1.
// Row 0: RETURN bit 1, moved into carry by LSR LSR; AND/EOR/ORA keep carry.
// SPACE stays the game's satellite key.
TrainerIRQ:     sta $d021
ReturnRaw:      lda #$ff
                lsr
                lsr
Row7Raw:        lda #$ff
                eor #$ff
                and #$22
                bcs NoReturn
                ora #$40                // RETURN = bit 6
NoReturn:
                tax
                eor GameLastKey
                stx GameLastKey
                and GameLastKey
                beq TrainerDone
                sta GameSessionCheated
                asl
                asl
                bcs NukeEnemies         // RETURN
                asl
                bcs DefeatBoss          // C=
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
                .errorif ReturnRaw != $082a || Row7Raw != $082e, "operands moved: update ingame_keys_v048.asm"
                .errorif TrainerEnd > $0899, "TrainerEnd > $0899"

// Padding inside the level loader (up to v0.4.7 the left arrow helper).
                * = $0b1d
KeysArrow:      rts                     // unused since v0.4.8, kept so the layout stays
                .fill 9, $ea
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
