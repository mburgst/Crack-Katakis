// In-game trainer switches (since v0.4.8 on the F keys): F1 lives, F3 immunity,
// F5 shield (v0.4.5-v0.4.7: 2, 3, 4). F7 stays the game's own pause. This scan also
// reads the left arrow key (level skip) for the one-shot code at $0827 (C=, SPACE).
// Included by src/frontend-v048.asm. ApplyOptions calls InstallKeys only while
// the master switch is on, so an untrained game keeps every original byte.
//
// Runtime home: $0799-$0826, up to v0.4.4 the resident zero-page cache. Since
// v0.4.5 that cache only lives in the stack page while a level loads (see
// build_game_v046.py). The bottom of the stack page itself is not free: level 8
// keeps the tiles behind its animations in $0100-$01bf.
// Call site: $108b, the game's own F7 poll, once per frame below the play
// field. The displaced LDA $2ea3 is repeated last, its N/Z flags are used.
.label KeyLives = $65f3
.label KeyCheated = $65fa
.label KeysTarget = $0799
.label KeysReturn = $082b       // operand of ReturnRaw in runtime_v048.asm
.label KeysRow7 = $082f         // operand of Row7Raw in runtime_v048.asm

InstallKeys:    ldx #KeysSize
InstallKeysLoop: lda KeysImage-1,x
                sta KeysTarget-1,x
                dex
                bne InstallKeysLoop
                lda #$20
                sta $0f61
                sta $108b
                lda #$27
                sta $0f62
                lda #$08
                sta $0f63
                lda #<KeysTarget
                sta $108c
                lda #>KeysTarget
                sta $108d
                rts

KeysImage:
                .pseudopc KeysTarget {
KeysEntry:      ldy #$7f                // the game's own idle row select, never a joystick reading
// With no row selected any low column is a joystick, or a key in a row that
// the port-2 stick grounds. Skip the frame: the last state stays valid, so a
// held key can never toggle twice.
                lda #$ff
                sta $dc00
                lda $dc01
                and #$72                // columns of F1, F3, F5 (4-6) and left arrow (1)
                cmp #$72
                bne KeysRestore
                sty $dc00
                lda $dc01
                sta KeysRow7            // C= and left arrow for the one-shot code at $0827
                lda #$fe                // row 0: F1 = bit 4, F3 = bit 5, F5 = bit 6
                sta $dc00
                lda $dc01
                sta KeysReturn          // RETURN (bit 1) for the one-shot code at $0827
                and #$70
                eor #$70
                tax
                bne KeysHeld
                stx $d020               // released: border back to black
KeysHeld:       eor KeysLast
                stx KeysLast
                and KeysLast
                beq KeysRestore
                sty $dc00
                sta KeyCheated
                ldx #0                  // F1: lives
                lsr
                lsr
                lsr
                lsr
                lsr
                bcs KeysToggle
                inx                     // F3: immunity
                lsr
                bcs KeysToggle
                inx                     // F5: shield
KeysToggle:     lda KeyLives,x
                eor #1
                sta KeyLives,x
                ora #$0c                // border while held: light green = on, grey = off
                sta $d020
                dex
                beq KeysImmunity
                bpl KeysShield
                lda $36af               // DEC <-> LDA on the three life counters
                eor #$63
                sta $36af
                sta $36d7
                sta $3717
                bne KeysDone
KeysImmunity:   lda $3499               // LDA # <-> RTS before the lethal collision
                eor #$c9
                sta $3499
                bne KeysDone
KeysShield:     lda $2cd9               // DEC <-> LDA on the shield timer
                eor #$63
                sta $2cd9
                bne KeysDone
KeysRestore:    sty $dc00
KeysDone:       lda $2ea3
                rts
KeysLast:       .byte 0
KeysEnd:
                }
.label KeysSize = KeysEnd-KeysEntry
                .errorif KeysEnd > $0827, "in-game keys reach the F3/F5 code"
InstallKeysEnd:
                .errorif InstallKeysEnd > $cc00, "installer reaches ApplyOptions"
