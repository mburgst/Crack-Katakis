; In-game trainer switches (v0.4.5): 2 lives, 3 immunity, 4 shield. This scan
; also reads the left arrow key (level skip) for the F3/F5 code at $0827.
; Included by src/frontend-v045.s. ApplyOptions calls InstallKeys only while
; the master switch is on, so an untrained game keeps every original byte.
;
; Runtime home: $0799-$0826, up to v0.4.4 the resident zero-page cache. Since
; v0.4.5 that cache only lives in the stack page while a level loads (see
; build_game_v045.py). The bottom of the stack page itself is not free: level 8
; keeps the tiles behind its animations in $0100-$01bf.
; Call site: $108b, the game's own F7 poll, once per frame below the play
; field. The displaced LDA $2ea3 is repeated last, its N/Z flags are used.
KeyLives        = $65f3
KeyCheated      = $65fa
KeysTarget      = $0799
KeysArrow       = $0b1d         ; resident helper, see build_game_v045.py

InstallKeys:    ldx #KeysSize
InstallKeysLoop:lda KeysImage-1,x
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
                rorg KeysTarget
KeysEntry:      ldy #$7f                ; the game's own idle row select, never a joystick reading
; With no row selected any low column is a joystick, or a key in a row that
; the port-2 stick grounds. Skip the frame: the last state stays valid, so a
; held key can never toggle twice.
                lda #$ff
                sta $dc00
                lda $dc01
                and #$0b                ; bit 1 is left arrow's column
                cmp #$0b
                bne KeysRestore
                sty $dc00
                lda $dc01
                jsr KeysArrow           ; stores left arrow, A unchanged
                and #$08
                asl
                sta KeysRow7+1
                lda #$fd
                sta $dc00
                lda $dc01
                and #$09
KeysRow7:       ora #0
                eor #$19                ; bit 4 = key 2, bit 0 = key 3, bit 3 = key 4
                tax
                bne KeysHeld
                stx $d020               ; released: border back to black
KeysHeld:       eor KeysLast
                stx KeysLast
                and KeysLast
                beq KeysRestore
                sty $dc00
                sta KeyCheated
                ldx #1
                lsr
                bcs KeysToggle
                inx
                and #$04
                bne KeysToggle
                ldx #0
KeysToggle:     lda KeyLives,x
                eor #1
                sta KeyLives,x
                ora #$0c                ; border while held: light green = on, grey = off
                sta $d020
                dex
                beq KeysImmunity
                bpl KeysShield
                lda $36af               ; DEC <-> LDA on the three life counters
                eor #$63
                sta $36af
                sta $36d7
                sta $3717
                bne KeysDone
KeysImmunity:   lda $3499               ; LDA # <-> RTS before the lethal collision
                eor #$c9
                sta $3499
                bne KeysDone
KeysShield:     lda $2cd9               ; DEC <-> LDA on the shield timer
                eor #$63
                sta $2cd9
                bne KeysDone
KeysRestore:    sty $dc00
KeysDone:       lda $2ea3
                rts
KeysLast:       dc.b 0
KeysEnd:
                rend
KeysSize        = KeysEnd-KeysEntry
                if KeysEnd > $0827
                err
                endif
InstallKeysEnd:
                if InstallKeysEnd > $cc00
                err
                endif
