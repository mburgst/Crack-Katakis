; Original Katakis Ultimate frontend. Disposable after return.
; Native C64 text and keyboard API only; no game patches are applied here.
                processor 6502

Master          = $65f2
Lives           = $65f3
Immune          = $65f4
Shield          = $65f5
KeepUpgrades    = $65f6
StartLevel      = $65f7
MaxWeapons      = $65f8
LastHotkey      = $65f9
SessionCheated  = $65fa
ForceKernal     = $65fd
SkipIntro       = $65fe
StringPointer   = $fb
ChrOut          = $ffd2
GetIn           = $ffe4
Plot            = $fff0

                org $c000
FrontendEntry:
                cld
                sei
                jsr $ff84               ;Normal keyboard timer/IEC setup.
                lda #$36
                sta $01
                jsr $ff81               ;Normal 40-column text screen.
                jsr $ffe7               ;Default keyboard/screen channels.
                lda #0
                sta $d020
                sta $d021
                sta $c6                 ;Discard pre-menu keyboard leftovers.
                ldx #12
FE_Defaults:    sta Master,x
                dex
                bpl FE_Defaults
                lda #1
                sta $cc                 ;No blinking input cursor.
                cli

FrontendRender:
                lda #<MainText
                ldy #>MainText
                jsr PrintString
                jsr DrawValues
                ldx #14
                ldy #0
                clc
                jsr Plot
                lda Master
                beq FE_MasterOff
                lda #<MasterOnText
                ldy #>MasterOnText
                bne FE_MasterText
FE_MasterOff:   lda #<MasterOffText
                ldy #>MasterOffText
FE_MasterText:  jsr PrintString
FrontendWait:
                jsr GetIn
                beq FrontendWait
                and #$7f
                cmp #13
                beq FrontendStartGame
                cmp #$48
                beq FrontendHelp
                cmp #$31
                bcc FrontendWait
                cmp #$3a
                bcs FrontendWait
                sec
                sbc #$31
                tax
                cpx #6
                beq FE_CycleLevel
                ldy SettingOffsets,x
                lda $6500,y
                eor #1
                sta $6500,y
                jmp FrontendRender
FE_CycleLevel:  inc StartLevel
                lda StartLevel
                cmp #12
                bcc FrontendRender
                lda #0
                sta StartLevel
                jmp FrontendRender

FrontendHelp:   lda #<HelpText
                ldy #>HelpText
                jsr PrintString
FrontendHelpWait:
                jsr GetIn
                beq FrontendHelpWait
                and #$7f
                cmp #13
                beq FrontendRender
                cmp #$48
                bne FrontendHelpWait
                jmp FrontendRender

FrontendStartGame:
                cld
                clv
                cli
                clc
                ldx #0
                ldy #0
                lda #$36
                sta $01
                rts

PrintString:    sta StringPointer
                sty StringPointer+1
                ldy #0
FE_PrintLoop:   lda (StringPointer),y
                beq FE_PrintDone
                jsr ChrOut
                inc StringPointer
                bne FE_PrintLoop
                inc StringPointer+1
                jmp FE_PrintLoop
FE_PrintDone:   rts

DrawValues:     ldx #0
FE_ValueLoop:   stx MenuIndex
                lda SettingRows,x
                tax
                ldy #30
                clc
                jsr Plot
                ldx MenuIndex
                ldy SettingOffsets,x
                lda $6500,y
                cpx #6
                beq FE_LevelValue
                cpx #7
                beq FE_LoaderValue
                cpx #8
                beq FE_IntroValue
                cmp #0
                beq FE_OffValue
                lda #<OnText
                ldy #>OnText
                jsr PrintString
                jmp FE_ValueNext
FE_OffValue:    lda #<OffText
                ldy #>OffText
                jsr PrintString
                jmp FE_ValueNext
FE_LevelValue:  clc
                adc #1
                sta ValueTemp
                cmp #10
                bcc FE_OneDigit
                lda #$31
                jsr ChrOut
                lda ValueTemp
                sec
                sbc #10
                jmp FE_LevelUnits
FE_OneDigit:    lda #$30
                jsr ChrOut
                lda ValueTemp
FE_LevelUnits:  clc
                adc #$30
                jsr ChrOut
                jmp FE_ValueNext
FE_LoaderValue: cmp #0
                beq FE_AutoValue
                lda #<KernalText
                ldy #>KernalText
                jsr PrintString
                jmp FE_ValueNext
FE_AutoValue:   lda #<AutoText
                ldy #>AutoText
                jsr PrintString
                jmp FE_ValueNext
FE_IntroValue:  cmp #0
                beq FE_ShowValue
                lda #<SkipText
                ldy #>SkipText
                jsr PrintString
                jmp FE_ValueNext
FE_ShowValue:   lda #<ShowText
                ldy #>ShowText
                jsr PrintString
FE_ValueNext:   ldx MenuIndex
                inx
                cpx #9
                beq FE_ValuesDone
                jmp FE_ValueLoop
FE_ValuesDone:  rts

SettingOffsets: dc.b $f2,$f3,$f4,$f5,$f6,$f8,$f7,$fd,$fe
SettingRows:    dc.b 3,4,5,6,7,8,9,11,12
MenuIndex:      dc.b 0
ValueTemp:      dc.b 0
OnText:         dc.b "ON",0
OffText:        dc.b "OFF",0
AutoText:       dc.b "AUTO",0
KernalText:     dc.b "KERNAL",0
ShowText:       dc.b "SHOW",0
SkipText:       dc.b "SKIP",0
MasterOffText:  dc.b "MASTER OFF: ORDINARY PLAY + BUG FIXES",0
MasterOnText:   dc.b "MASTER ON: SELECTED AIDS ARE ACTIVE",0

MainText:       dc.b 147,159,"KATAKIS - ULTIMATE",13
                dc.b 5,"ORIGINAL KATAKIS / RAINBOW ARTS",13
                dc.b 13
                dc.b "1  TRAINERS MASTER",13
                dc.b "2  UNLIMITED LIVES",13
                dc.b "3  COLLISION IMMUNITY",13
                dc.b "4  UNLIMITED SHIELD",13
                dc.b "5  KEEP UPGRADES",13
                dc.b "6  MAXIMUM GEAR",13
                dc.b "7  START LEVEL",13
                dc.b 13
                dc.b "8  LOADER",13
                dc.b "9  ORIGINAL INTRO",13
                dc.b 13
                dc.b 13
                dc.b "OPTIONS 2-7 NEED MASTER ON.",13
                dc.b 13
                dc.b 159,"RETURN  START GAME",13
                dc.b 5,"H       HELP / CONTROLS",13
                dc.b 13
                dc.b "AUTO SELECTS A COMPATIBLE LOADER.",13
                dc.b "TRY KERNAL IF LOADING HAS TROUBLE.",13
                dc.b 13
                dc.b "1-9 CHANGE OPTIONS",0

HelpText:       dc.b 147,159,"KATAKIS - CONTROLS",13
                dc.b 5,"--------------------------------------",13
                dc.b 13
                dc.b "F1  SKIP TO THE NEXT LEVEL",13
                dc.b "F3  DEFEAT THE CURRENT BOSS",13
                dc.b "F5  CLEAR CURRENT ENEMIES",13
                dc.b "F7  ORIGINAL GAME PAUSE",13
                dc.b 13
                dc.b "F1/F3/F5 WORK ONLY WITH MASTER ON.",13
                dc.b "MASTER OFF USES ORDINARY GAME RULES",13
                dc.b "WITH THE GAME BUG FIXES ENABLED.",13
                dc.b 13
                dc.b "START LEVEL: 1-12 (MASTER ON)",13
                dc.b "DEFAULTS: NO AIDS, LEVEL 1,",13
                dc.b "AUTO LOADER, ORIGINAL INTRO SHOWN.",13
                dc.b 13
                dc.b "LOADER: AUTO OR KERNAL",13
                dc.b "AUTO: PICK THE AVAILABLE FAST OPTION.",13
                dc.b "KERNAL: USE THE STANDARD DISK ROUTINES.",13
                dc.b 13
                dc.b 159,"RETURN OR H  BACK TO OPTIONS",0
FrontendEnd:
                if FrontendEnd > $c800
                err
                endif
