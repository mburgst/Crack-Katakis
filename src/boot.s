; Source-first boot; early stub ends below resident trainer at $0819.
                processor 6502
                include "game-symbols.inc"
                org $0801
                dc.b $0b,$08,$0a,$00,$9e,$32,$30,$36,$31,$00,$00,$00
BootStart:      sei
                lda #$36
                sta $01
                jmp $c000
BootStubEnd:
                if BootStubEnd > $0819
                err
                endif
BootCodeEnd:
                if BootCodeEnd > $0819
                err
                endif
