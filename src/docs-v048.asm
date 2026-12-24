// Katakis v0.4.8 game guide, file 1D on the disk. The menu's D key loads it to $2000
// (free while the menu is up) on first use and calls DocsEntry. Text written for this
// edition. RTS returns to the menu, which keeps its values and cursor.
.encoding "petscii_upper"
#import "frontend-symbols.asm"

.macro Line(text) {
                .text text
                .byte 13
}
.macro Title(text) {
                .byte 159
                Line(text)
                .byte 13, 5
}

.const PAGES = 6
                * = $2000
DocsEntry:      lda #0
                sta DocsPage
DocsDraw:       lda #147
                jsr $ffd2
                ldx DocsPage
                lda PageLo,x
                ldy PageHi,x
                jsr PrintString
                ldx #23
                ldy #0
                clc
                jsr $fff0
                lda #<Footer
                ldy #>Footer
                jsr PrintString
                lda DocsPage
                clc
                adc #'1'
                jsr $ffd2
                lda #'/'
                jsr $ffd2
                lda #'0'+PAGES
                jsr $ffd2
                jsr WaitRelease
DocsStick:      lda $dc00               // a held direction turns one page
                and #$0c
                cmp #$0c
                bne DocsStick
DocsWait:       jsr ReadKey
                cmp #13
                beq DocsDone
                cmp #'D'
                beq DocsDone
                cmp #' '
                beq DocsNext
                cmp #29
                beq DocsNext
                cmp #157
                beq DocsBack
                cmp #'B'
                beq DocsBack
                jsr ReadFire
                beq DocsDone
                lda $dc00               // row 7 is selected, bits 2 and 3 are the port 2 stick
                and #$04
                beq DocsBack
                lda $dc00
                and #$08
                bne DocsWait
DocsNext:       ldx DocsPage
                inx
                cpx #PAGES
                bcc DocsTurn
                ldx #0
DocsTurn:       stx DocsPage
                jmp DocsDraw
DocsBack:       ldx DocsPage
                dex
                bpl DocsTurn
                ldx #PAGES-1
                bne DocsTurn
DocsDone:       rts

DocsPage:       .byte 0
PageLo:         .byte <Page1, <Page2, <Page3, <Page4, <Page5, <Page6
PageHi:         .byte >Page1, >Page2, >Page3, >Page4, >Page5, >Page6
Footer:         .byte 159
                .text "LEFT/RIGHT: PAGE  RETURN: MENU  "
                .byte 0

Page1:          Title("KATAKIS - THE MISSION")
                Line("THE MACHINES BUILT TO SERVE THE PLANET")
                Line("KATAKIS TURNED AGAINST ITS PEOPLE.")
                Line("FLY YOUR SHIP THROUGH THEIR CITY AND")
                Line("DESTROY THEM.")
                Line("")
                Line("THERE ARE 12 LEVELS. EACH ONE ENDS")
                Line("WITH A BOSS. HIT ITS WEAK POINT: IT")
                Line("FLASHES WHEN YOUR SHOTS COUNT.")
                Line("")
                Line("YOU START WITH 3 SHIPS. A LOST SHIP")
                Line("RETURNS AT THE LAST CHECKPOINT OF THE")
                Line("LEVEL, WITH LESS EQUIPMENT.")
                .byte 0

Page2:          Title("KATAKIS - CONTROLS")
                Line("ON THE TITLE SCREEN:")
                Line("F1  ONE PLAYER")
                Line("F3  TWO PLAYERS, TAKING TURNS")
                Line("F5  TEAM: PLAYER 1 FLIES THE SHIP,")
                Line("    PLAYER 2 THE SATELLITE (PORT 1)")
                Line("")
                Line("JOYSTICK PORT 2:")
                Line("MOVE        FLY IN 8 DIRECTIONS")
                Line("FIRE        SHOOT")
                Line("HOLD FIRE   CHARGE, RELEASE FOR A")
                Line("            STRONG BEAM")
                Line("")
                Line("SPACE       DOCK OR RELEASE SATELLITE")
                Line("F7          PAUSE, FIRE GOES ON")
                .byte 0

Page3:          Title("KATAKIS - THINGS TO COLLECT")
                Line("SHOOT WHOLE FORMATIONS AND CONTAINERS.")
                Line("BALLS FILL THE BARS AT THE BOTTOM. A")
                Line("FULL BAR UPGRADES THAT ITEM.")
                Line("")
                Line("RED BALL     STRONGER SHOTS")
                Line("GREEN BALL   MISSILES")
                Line("BLUE BALL    SHIELD FOR A SHORT TIME")
                Line("YELLOW BALL  DESTROYS ALL IN SIGHT")
                Line("GREY BALL    1000 POINTS")
                Line("")
                Line("RED STAR     FASTER SHIP")
                Line("GREY STAR    SLOWER SHIP")
                Line("")
                Line("LOSING A SHIP COSTS COLLECTED BALLS.")
                .byte 0

Page4:          Title("KATAKIS - THE SATELLITE")
                Line("CRYSTALS BUILD A SATELLITE. MORE")
                Line("CRYSTALS MAKE IT BIGGER.")
                Line("")
                Line("BLUE   REFLECTING LASERS")
                Line("GREEN  MINES THAT RUN ON THE GROUND")
                Line("RED    MOAI SHOTS")
                Line("")
                Line("DOCKED, IT GUARDS THE SHIP. RELEASED,")
                Line("IT FIGHTS ON ITS OWN.")
                Line("")
                Line("TAKE THE CRYSTAL A CONTAINER OFFERS:")
                Line("IT OFTEN SUITS THE NEXT SECTION.")
                Line("USE THE MINES IN LEVEL 2.")
                .byte 0

Page5:          Title("KATAKIS - TRAINER KEYS IN THE GAME")
                Line("THEY WORK WHEN TRAINERS (1) IS ON.")
                Line("")
                Line("F1  UNLIMITED LIVES ON/OFF")
                Line("F3  COLLISION IMMUNITY ON/OFF")
                Line("F5  UNLIMITED SHIELD ON/OFF")
                Line("C=  DEFEAT THE BOSS")
                Line("RETURN  DESTROY ORDINARY ENEMIES")
                .byte 95
                Line("   SKIP LEVEL (TOP LEFT KEY)")
                Line("F7  PAUSE, FIRE TO GO ON")
                Line("")
                Line("BORDER WHILE HELD: GREEN ON, GREY OFF.")
                .byte 0

Page6:          Title("KATAKIS - LOADING AND SAVING")
                Line(@"LOAD\"*\",8,1  THEN RUN. ANY DRIVE.")
                Line("")
                Line("AUTO USES THE FAST LOADER BY KRILL.")
                Line("CHOOSE KERNAL FOR SD2IEC DRIVES.")
                Line("")
                Line("HIGH SCORES ARE SAVED ON THIS DISK")
                Line("AFTER YOUR NAME, BUT NOT IN GAMES")
                Line("WITH TRAINERS. KEEP IT WRITABLE.")
                Line("")
                Line("MENU: V SHOWS THE SCORES, R RESETS.")
                .byte 0
DocsEnd:
                .errorif DocsEnd > $6000, "guide reaches the resident game code"
