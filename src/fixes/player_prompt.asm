// Katakis: "PLAYER 1/2" prompt sprites for alternating two-player mode.
//
// The original copies 256 bytes from $6238 (sprites PLA, YER, 1, 2) to $C700
// at $0C18 after saving $C700-$C7FF to $0334. Since the Krill conversion the
// Dali decoder occupies $6188-$626E and covers the first 55 bytes of "PLA",
// which showed as garbage. Every nonzero byte of the four sprites sits in an
// even row 0-12, so they are stored here as 4 x 7 rows x 3 bytes in the
// unused rest of the block ($626F-$6337) and expanded at prompt time.
// The original call site becomes JSR PromptSprites / JMP $0C29.
// Returns with X = 0 like the original loop.

.label Backup  = $0334
.label Sprites = $c700

* = $626f
PromptSprites:
                ldx #0
save:           lda Sprites,x           // original: keep the game's sprites
                sta Backup,x
                lda #0
                sta Sprites,x
                inx
                bne save
                ldy #0                  // destination offset, X = data index
row:            lda Rows,x
                sta Sprites,y
                inx
                iny
                lda Rows,x
                sta Sprites,y
                inx
                iny
                lda Rows,x
                sta Sprites,y
                inx
                tya
                clc
                adc #4                  // next even row: +6 from the row start
                tay
                and #$3f
                cmp #42                 // seven rows done: next sprite at +64
                bne row
                tya
                clc
                adc #22
                tay
                bne row                 // Y wraps to 0 after the fourth sprite
                ldx #0
                rts
Rows:           .import binary "prompt-rows.bin"
End:
.assert "prompt sprites end below $6338", End <= $6338, true
