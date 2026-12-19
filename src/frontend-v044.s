; Original-derived Katakis v0.4.4 menu with keyboard/joystick start controls.
; All menu keyboard input is polled with IRQs off. No external crack code.
                processor 6502
                include "game-symbols.inc"
Master          = $65f2
StartLevel      = $65f7
ExtraOptions    = $65fb
SaveResult      = $65fc
ForceKernal     = $65fd
SkipIntro       = $65fe
MenuMemDepack   = $ceb0
ApplyOptions    = $cc00
LoaderReady     = $6703
InitAvailable   = $6704
ScoresLoaded    = $6705
InstalledPolicy = $6706
PendingAction   = $6707
WarmScores      = $d000
WarmOptions     = $d0f3
WarmBootDevice  = $d100
WarmScoresLoaded= $d101
WarmAction      = $d102
BackupScores    = $8f00
                ifnconst WarmSfxExitOperand
WarmSfxExitOperand = $090d
                endif
                org $c000
FrontendEntry:  jmp FrontendCold
FrontendReenter:jmp FrontendReenterActual
FrontendWarmEntry:jmp FrontendWarmActual
FrontendCold:   sei
                cld
                ldx #$ff
                txs
                lda $ba
                sta GameBootDevice
                jsr $ff84
                lda #$36
                sta $01
                jsr $ff81
                lda #0
                ldx #12
FE_Defaults:    sta Master,x
                dex
                bpl FE_Defaults
                sta $9d
                sta LoaderReady
                sta ScoresLoaded
                sta PendingAction
                lda #1
                sta InitAvailable
                jmp FrontendReenterActual

; A warm SFX reload patches its own embedded exit target to this third fixed
; entry. No random-RAM cookie is interpreted on a normal cold boot.
FrontendWarmActual:
                sei
                cld
                ldx #$ff
                txs
                lda #$34
                sta $01
                ldx #0
WarmRestoreScores:
                lda WarmScores,x
                sta $670d,x
                inx
                cpx #$f3
                bne WarmRestoreScores
                ldx #12
WarmRestoreOptions:
                lda WarmOptions,x
                sta Master,x
                dex
                bpl WarmRestoreOptions
                lda WarmBootDevice
                sta GameBootDevice
                lda WarmScoresLoaded
                sta ScoresLoaded
                lda WarmAction
                sta PendingAction
                lda #0
                sta LoaderReady
; A warm bootstrap is loaded only after the requested policy changed.
; New AUTO therefore follows KERNAL (no native reset to wait for); new KERNAL
; follows AUTO (possibly native, including its uninstall/drive reset).
; Values 1/2 both mean installer available; only 2 enables the reset poll.
                lda ForceKernal
                clc
                adc #1
                sta InitAvailable
                lda #$36
                sta $01
; The ending's old IRQ vector points inside its now-replaced RAM. Re-running
; IOINIT/CINT here would enable IRQs and jump into that dead handler. Keep the
; masked sources from MenuLock and restore text registers through MenuScreen.
                lda #0
                sta $9d
                jsr MenuScreen
                jsr DrawMenu
                jsr ShowLoading
                lda PendingAction
                cmp #2
                beq WarmResumeEnding
                jmp StartGameAction
WarmResumeEnding:
                jmp PreviewEndingAction
FrontendReenterActual:
                sei
                cld
                ldx #$ff
                txs
                jsr MenuScreen
FrontendRender: jsr DrawMenu
                jsr WaitRelease
FrontendWait:   jsr ReadMenuKey
                beq FrontendWait
                and #$7f
                cmp #13
                bne FE_NotStart
                jmp FrontendStartGame
DrawMenu:       lda #<MainText
                ldy #>MainText
                jsr PrintString
                jsr DrawValues
                ldx #20
                ldy #0
                clc
                jsr $fff0
                lda Master
                beq FE_OffStatus
                lda #<MasterOnText
                ldy #>MasterOnText
                bne FE_Status
FE_OffStatus:   lda #<MasterOffText
                ldy #>MasterOffText
FE_Status:      jsr PrintString
                rts
FE_NotStart:    cmp #$48
                bne FE_NotHelp
                jmp FrontendHelp
FE_NotHelp:     cmp #$56
                bne FE_NotView
                jmp ShowScores
FE_NotView:     cmp #$52
                bne FE_NotReset
                jmp ResetScores
FE_NotReset:    cmp #$45
                bne FE_NotEnding
                jmp PreviewEnding
FE_NotEnding:   cmp #$53
                beq ToggleSatellite
                cmp #$42
                beq ToggleBoss
                cmp #$31
                bcc FrontendWait
                cmp #$3a
                bcs FrontendWait
                sec
                sbc #$31
                tax
                cpx #6
                beq FE_Level
                ldy SettingOffsets,x
                lda $6500,y
                eor #1
                sta $6500,y
                jmp FrontendRender
FE_Level:       inc StartLevel
                lda StartLevel
                cmp #12
                bcc FE_LevelDone
                lda #0
                sta StartLevel
FE_LevelDone:   jmp FrontendRender
ToggleSatellite:lda ExtraOptions
                eor #1
                sta ExtraOptions
                jmp FrontendRender
ToggleBoss:     lda ExtraOptions
                eor #2
                sta ExtraOptions
                jmp FrontendRender

; Scores are the only deliberately mutable disk input. Read them on demand,
; rather than adding another serial transfer before the trainer is visible.
EnsureHighscores:
                lda ScoresLoaded
                bne ScoresAlreadyLoaded
                jsr ShowLoading
                jsr MenuLock
                lda #0
                sta $9d
                lda #$35
                sta $01
                lda #$1f
                jsr BackendLoadRaw
                sei
                bcc ScoresLoadedNow
                jmp GameLoaderFailure
ScoresLoadedNow:
                lda #1
                sta ScoresLoaded
ScoresAlreadyLoaded:
                lda #$36
                sta $01
                rts

; The bootstrap already contains the initializer. Install once, on first use;
; Low02 preserves the live backend, so no second install is needed after it.
EnsureLoader:
                lda LoaderReady
                beq InstallAvailableLoader
                lda InstalledPolicy
                cmp ForceKernal
                beq LoaderAlreadyReady
                lda InitAvailable
                beq ReloadWarmBootstrap
InstallAvailableLoader:
                jsr ShowLoading
                jsr MenuLock
                lda ForceKernal
                lsr
                jsr InitLoader
                lda ForceKernal
                sta InstalledPolicy
                lda #1
                sta LoaderReady
                lda #0
                sta InitAvailable
LoaderAlreadyReady:
                lda #$36
                sta $01
                rts

; R resets use the currently installed policy, as before. If no backend has
; ever been installed, the pristine bootstrap initializer is still available.
EnsureMenuLoader:
                lda LoaderReady
                beq InstallAvailableLoader
                rts

; Reuse the one physical bootstrap file for a later policy change. The raw
; SFX load must end below the permanent backend/font (asserted by the builder).
; State is stashed in RAM under I/O; both the output ending before $D000 and
; the relocated compressed source starting at/above $D200 are build gates.
ReloadWarmBootstrap:
                jsr ShowLoading
                jsr MenuLock
                lda #0
                sta $9d
                lda #$34
                sta $01
                ldx #0
WarmSaveScores:  lda $670d,x
                sta WarmScores,x
                inx
                cpx #$f3
                bne WarmSaveScores
                ldx #12
WarmSaveOptions: lda Master,x
                sta WarmOptions,x
                dex
                bpl WarmSaveOptions
                lda GameBootDevice
                sta WarmBootDevice
                lda ScoresLoaded
                sta WarmScoresLoaded
                lda PendingAction
                sta WarmAction
                lda #$35
                sta $01
                lda #$1c
                jsr BackendLoadRaw
                bcc WarmBootstrapLoaded
                jmp GameLoaderFailure
WarmBootstrapLoaded:
                lda #<FrontendWarmEntry
                sta WarmSfxExitOperand
                lda #>FrontendWarmEntry
                sta WarmSfxExitOperand+1
                jmp $080d

ShowLoading:    lda #$36
                sta $01
                ldx #23
                ldy #0
                clc
                jsr $fff0
                lda #<LoadingText
                ldy #>LoadingText
                jmp PrintString

MenuScreen:     lda #$36
                sta $01
; FF81 also reinitializes CIA/IEC. After installing a fastloader, restore the
; text display through public CHROUT clear-screen without resetting the bus.
                lda #3
                sta $9a
                lda #0
                sta $99
                lda #4
                sta $0288
                lda #$15
                sta $d018
                lda #$1b
                sta $d011
                lda #$c8
                sta $d016
                lda #14
                sta $0286
                lda #3
                sta $dd00
                lda #0
                sta $d020
                sta $d021
                sta $d015
                sta $d01a
                sta $d010
                sta $d017
                sta $d01d
                sta $c6
                sta $dc03
                lda #$ff
                sta $dc02
                lda #$7f
                sta $dc00
                lda #1
                sta $cc
                lda #147
                jsr $ffd2
                rts
; ROM screen output can re-enable IRQs. A nested ROM UDTIM while SCNKEY
; selects all keyboard rows can latch V/N as false STOP ($91=$7F). Protect
; both manual scan entries; the following disk operation keeps its real STOP.
ReadKey:        sei
                jsr $ff9f
                jmp $ffe4
WaitRelease:    sei
                jsr $ff9f
                jsr ReadFire
                beq WaitRelease
                lda $cb
                cmp #$40
                bne WaitRelease
                lda #0
                sta $c6
                rts
WaitReturn:     jsr WaitRelease
FE_ReturnWait:  jsr ReadKey
                cmp #13
                bne FE_ReturnWait
                jmp FrontendRender
FrontendHelp:   lda #<HelpText
                ldy #>HelpText
                jsr PrintString
                jmp WaitReturn

; Display the original ten 24-byte records in a native text panel.
ShowScores:     jsr EnsureHighscores
                lda #<ScoreText
                ldy #>ScoreText
                jsr PrintString
                lda #$0f
                sta $fd
                lda #$67
                sta $fe
                ldx #0
ScoreRow:       stx MenuIndex
                txa
                clc
                adc #3
                tax
                ldy #0
                clc
                jsr $fff0
                ldx MenuIndex
                cpx #9
                bne ScoreOneDigit
                lda #$31
                jsr $ffd2
                lda #$30
                bne ScoreRank
ScoreOneDigit:  txa
                clc
                adc #$31
ScoreRank:      jsr $ffd2
                lda #$20
                jsr $ffd2
                ldy #4
ScoreName:      lda ($fd),y
                cmp #32
                bcs ScorePunctuation
                clc
                adc #64
ScorePunctuation:
                cmp #$2c
                bne ScoreCharacter
                lda #$2d
ScoreCharacter: jsr $ffd2
                iny
                cpy #14
                bne ScoreName
                lda #$20
                jsr $ffd2
                ldy #15
ScoreDigits:    lda ($fd),y
                jsr $ffd2
                iny
                cpy #21
                bne ScoreDigits
                lda #$20
                jsr $ffd2
                ldy #22
                lda ($fd),y
                jsr $ffd2
                iny
                lda ($fd),y
                jsr $ffd2
                clc
                lda $fd
                adc #24
                sta $fd
                bcc ScorePointer
                inc $fe
ScorePointer:   ldx MenuIndex
                inx
                cpx #10
                bne ScoreRow
                ldx #16
                ldy #0
                clc
                jsr $fff0
                lda #<ReturnText
                ldy #>ReturnText
                jsr PrintString
ScoreWait:      jmp WaitReturn

ResetScores:    jsr EnsureHighscores
                lda #<ResetText
                ldy #>ResetText
                jsr PrintString
                jsr WaitRelease
ResetConfirm:   jsr ReadKey
                and #$7f
                cmp #$4e
                beq ResetCancelled
                cmp #$59
                bne ResetConfirm
                jsr EnsureMenuLoader
                ldx #$f0
                lda #0
                sta SaveResult
ResetCompare:   lda $670f,x
                cmp DefaultScores,x
                beq ResetSameByte
                inc SaveResult
ResetSameByte:  dex
                cpx #$ff
                bne ResetCompare
                lda SaveResult
                beq ResetAlreadyDefault
                ldx #$f0
ResetCopy:      lda $670f,x
                sta BackupScores,x
                lda DefaultScores,x
                sta $670f,x
                dex
                cpx #$ff
                bne ResetCopy
                jsr MenuSaveScores
                beq ResetSaved
                ldx #$f0
ResetRollback:  lda BackupScores,x
                sta $670f,x
                dex
                cpx #$ff
                bne ResetRollback
                lda #<ResetFailedText
                ldy #>ResetFailedText
                bne ResetMessage
ResetSaved:     lda #<ResetSavedText
                ldy #>ResetSavedText
                bne ResetMessage
ResetAlreadyDefault:
                lda #<AlreadyDefaultText
                ldy #>AlreadyDefaultText
ResetMessage:   jsr PrintString
ResetStatusWait:jmp WaitReturn
ResetCancelled: jmp FrontendRender

; A preallocated save and exact readback, before any game is launched.
MenuSaveScores: jsr MenuLock
                lda #$35
                sta $01
                lda GameBootDevice
                sta $ba
                lda #$0f
                sta $670d
                lda #$67
                sta $670e
                lda #$20
                jsr BackendLoadPacked
                bcs MenuSaveError
                lda #$1f
                jsr $8000
                bcs MenuSaveError
; The saver returns success only after poisoned-buffer exact readback and
; restores all game/menu ZP and pages2/3. Retain a local factory-table guard.
                ldx #0
                ldy #0
MenuVerify:     lda $670f,y
                cmp DefaultScores,y
                beq MenuEqual
                inx
MenuEqual:      iny
                cpy #$f1
                bne MenuVerify
MenuVerified:   stx SaveResult
                lda #$36
                sta $01
                txa
                rts
MenuSaveError:  lda #1
                sta SaveResult
                lda #$36
                sta $01
                lda #1
                rts

; Restore the patched, untrained low core using a decoder outside its range.
; The compressed source is buffered above the destination ($6800+).
LoadBaselineLow:
                jsr MenuLock
                lda #$35
                sta $01
                lda GameBootDevice
                sta $ba
                lda #2
                jsr BackendLoadRaw
                bcc MenuBufferDone
MenuLoadFailure:jmp GameLoaderFailure
MenuBufferDone: ldx #0
MenuSaveFont:   lda $6188,x
                sta RuntimeFontBackup,x
                inx
                cpx #$e7
                bne MenuSaveFont
                lda #$68
                ldx #0
                jsr MenuMemDepack
; Exact untrained low-core checkpoint, before live decoder self-modification
; from the preceding request is restored for loading the fresh initializer.
FrontendBaselineRestored:
                ldx #0
MenuRestoreFont:
                lda RuntimeFontBackup,x
                sta $6188,x
                inx
                cpx #$e7
                bne MenuRestoreFont
                lda #$36
                sta $01
                lda #$74
                sta $0318
                lda #$0b
                sta $0319
                rts

PreviewEnding:  lda #2
                sta PendingAction
                jsr ShowLoading
PreviewEndingAction:
                jsr EnsureLoader
                lda #0
                sta InitAvailable
                lda #$1b
                jsr GameLoadPacked
                jmp $73f9
FrontendStartGame:
; A held menu-start key must not immediately dismiss the original intro.
; Render/reentry also uses this combined release wait before accepting input.
                jsr WaitRelease
                lda #1
                sta PendingAction
                jsr ShowLoading
StartGameAction:
                jsr EnsureHighscores
                jsr EnsureLoader
                jsr LoadBaselineLow
                lda #0
                sta InitAvailable
                lda #$36
                sta $01
                lda #$74
                sta $0318
                lda #$0b
                sta $0319
                jsr ApplyOptions
                lda SkipIntro
                beq FE_ShowIntro
                jmp $64c7
FE_ShowIntro:   lda #0
                jsr GameLoadPacked
                lda #$64
                pha
                lda #$c6
                pha
                jmp $a28c

MenuLock:       sei
                lda #<MenuNmi
                sta $0318
                lda #>MenuNmi
                sta $0319
                lda #$7f
                sta $dc0d
                lda $dc0d
                lda #0
                sta $d01a
                lda #1
                sta $dd04
                ldx #0
                stx $dd05
                lda #$81
                sta $dd0d
                lda #$19
                sta $dd0e
                nop
                rts
MenuNmi:        rti

PrintString:    sta $fb
                sty $fc
                ldy #0
FE_Print:       lda ($fb),y
                beq FE_PrintDone
                jsr $ffd2
                inc $fb
                bne FE_Print
                inc $fc
                jmp FE_Print
FE_PrintDone:   rts
DrawValues:     ldx #0
FE_Value:       stx MenuIndex
                lda SettingRows,x
                tax
                ldy #30
                clc
                jsr $fff0
                ldx MenuIndex
                ldy SettingOffsets,x
                lda $6500,y
                cpx #6
                beq FE_DrawLevel
                cpx #7
                beq FE_DrawLoader
                cpx #8
                beq FE_DrawIntro
                jsr PrintBoolean
                jmp FE_NextValue
FE_DrawLevel:   clc
                adc #1
                pha
                cmp #10
                bcc FE_LevelSingle
                lda #$31
                jsr $ffd2
                pla
                sec
                sbc #10
                bcs FE_LevelDigit
FE_LevelSingle: lda #$30
                jsr $ffd2
                pla
FE_LevelDigit:  clc
                adc #$30
                jsr $ffd2
                jmp FE_NextValue
FE_DrawLoader:  cmp #0
                beq FE_Auto
                lda #<KernalText
                ldy #>KernalText
                bne FE_DrawString
FE_Auto:        lda #<AutoText
                ldy #>AutoText
                bne FE_DrawString
FE_DrawIntro:   cmp #0
                beq FE_Show
                lda #<SkipText
                ldy #>SkipText
                bne FE_DrawString
FE_Show:        lda #<ShowText
                ldy #>ShowText
FE_DrawString:  jsr PrintString
FE_NextValue:   ldx MenuIndex
                inx
                cpx #9
                bne FE_Value
                ldx #10
                ldy #30
                clc
                jsr $fff0
                lda ExtraOptions
                and #1
                jsr PrintBoolean
                ldx #11
                ldy #30
                clc
                jsr $fff0
                lda ExtraOptions
                and #2
PrintBoolean:   cmp #0
                beq FE_Off
                lda #<OnText
                ldy #>OnText
                jmp PrintString
FE_Off:        lda #<OffText
                ldy #>OffText
                jmp PrintString

SettingOffsets:dc.b $f2,$f3,$f4,$f5,$f6,$f8,$f7,$fd,$fe
SettingRows:    dc.b 3,4,5,6,7,8,9,12,13
MenuIndex:      dc.b 0
HighscoreName:  dc.b $31,$46
LoadingText:    dc.b 159,"LOADING - PLEASE WAIT...",0
OnText:         dc.b "ON ",0
OffText:        dc.b "OFF",0
AutoText:       dc.b "AUTO  ",0
KernalText:     dc.b "KERNAL",0
ShowText:       dc.b "SHOW",0
SkipText:       dc.b "SKIP",0
MasterOffText:  dc.b "MASTER OFF: ORDINARY PLAY + BUG FIXES",0
MasterOnText:   dc.b "MASTER ON: SELECTED AIDS ACTIVE",0
MainText:       dc.b 147,159,"KATAKIS - ULTIMATE V0.4.4",13
                dc.b 5,"ORIGINAL KATAKIS / RAINBOW ARTS",13,13
                dc.b "1 TRAINERS MASTER",13,"2 UNLIMITED LIVES",13
                dc.b "3 COLLISION IMMUNITY",13,"4 UNLIMITED ACTIVE SHIELD",13
                dc.b "5 KEEP UPGRADES",13,"6 MAXIMUM GEAR",13
                dc.b "7 START LEVEL",13,"S START WITH SATELLITE",13
                dc.b "B ONE-HIT BOSSES",13,"8 GAME LOADER",13,"9 ORIGINAL INTRO",13,13
                dc.b "V SHOW SCORES    R RESET SCORES",13
                dc.b "E SEE ORIGINAL ENDING",13,"H HELP / CONTROLS",13
                dc.b 159,"RETURN/SPACE/FIRE1/FIRE2: START",13,13,13
                dc.b 5,"TRAINERS NEED MASTER ON.",0
HelpText:       dc.b 147,159,"KATAKIS - CONTROLS",13,13
                dc.b 5,"F1 SKIP LEVEL  F3 DEFEAT BOSS",13
                dc.b "F5 CLEAR ENEMIES   F7 ORIGINAL PAUSE",13,13
                dc.b "F1/F3/F5 NEED MASTER ON.",13
                dc.b "SATELLITE: BASE POD AT EACH SPAWN.",13
                dc.b "ONE-HIT: HIT THE ORIGINAL WEAK POINT.",13
                dc.b "SHIELD: PICKUP FIRST, NO TIME LIMIT.",13
                dc.b "MAXIMUM GEAR TAKES PRIORITY OVER POD.",13,13
                dc.b "SCORES RESET ONLY AFTER Y CONFIRM.",13
                dc.b "RESET WRITES THE CURRENT BOOT DEVICE.",13
                dc.b "ENDING: SPACE OR EITHER FIRE TO MENU",13
                dc.b "AFTER THE ORIGINAL ENDING FINISHES.",13,13
                dc.b "LOADER BY KRILL. AUTO OR KERNAL.",13
                dc.b "DEFAULTS: NO AIDS, LEVEL 1, SHOW INTRO.",13,13
ReturnText:     dc.b 159,"RETURN: BACK TO OPTIONS",0
ScoreText:      dc.b 147,159,"KATAKIS - CURRENT HIGH SCORES",13,0
ResetText:      dc.b 147,159,"RESET HIGH SCORES?",13,13
                dc.b 5,"RESTORE ORIGINAL DEFAULT TABLE AND SAVE",13
                dc.b "ON THE CURRENT BOOT DEVICE?",13,13
                dc.b "Y CONFIRM    N CANCEL",0
ResetSavedText: dc.b 147,159,"ORIGINAL HIGH SCORES RESTORED AND SAVED",13,13
                dc.b "RETURN: BACK TO OPTIONS",0
ResetFailedText:dc.b 147,28,"SAVE FAILED - OLD SCORES RETAINED",13,13
                dc.b "RETURN: BACK TO OPTIONS",0
AlreadyDefaultText:
                dc.b 147,159,"HIGH SCORES ALREADY AT ORIGINAL DEFAULT",13,13
                dc.b "NO DISK WRITE NEEDED.",13,13,"RETURN: BACK TO OPTIONS",0
DefaultScores:  incbin "default-hi.bin"
FrontendCodeEnd:
                if FrontendCodeEnd > $cc00
                err
                endif
                org $cda0
RuntimeFontBackup:
                ds.b $e7,0
; The font backup ends at $CE87. Input code fits in its existing 41-byte gap
; before the fixed decoder. Keep it outside ApplyOptions and the backup.
ReadFire:       lda $dc00
                and $dc01
                and #$10
                rts
; Only the main menu maps Space/fire to Return. SCNKEY runs first and leaves
; row7 selected, so PB4 is Space/port1 and PA4 is port2. Mapping after SCNKEY
; also prevents port1 fire's phantom F1 from reaching the option dispatcher.
ReadMenuKey:    jsr ReadKey
                cmp #$20
                beq FE_MenuStart
                tax
                jsr ReadFire
                beq FE_MenuStart
                txa
                rts
FE_MenuStart:   lda #13
                rts
MenuInputCodeEnd:
                if * > $ceb0
                err
                endif
                org $ceb0
MemoryDepacker: incbin "menu-depacker.bin"
FrontendEnd:
                if FrontendEnd > $d000
                err
                endif
