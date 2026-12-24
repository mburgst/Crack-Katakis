// Katakis: high scores count only for untrained games.
//
// The title calls the original eligibility check $7083 at $6EBB after a game.
// This gate runs first. If any menu trainer was chosen ($65F3-$65F8 lives,
// immunity, shield, keep, start level, maximum gear; $65FB satellite and
// one-hit bosses) or an in-game trainer key was pressed during the game
// ($65FA, set by left arrow/F3/F5 and keys 2/3/4), it takes the original
// "no qualifying score" exit $70E4 (clears $40D7, no name entry, no save).
// $65F9 is cleared by every start and is zero here.
// Lives in the rest of the former prompt sprite block, behind
// player_prompt.asm ($626F-$6300).

* = $6301
ScoreGate:
                ldx #8
                lda #0
any:            ora $65f3,x
                dex
                bpl any
                cmp #0                  // Z from the OR result, not from DEX
                bne trained
                jmp $7083               // original eligibility and name entry
trained:        jmp $70e4               // original "not eligible": $40D7 = 0
End:
.assert "score gate ends below $6338", End <= $6338, true
