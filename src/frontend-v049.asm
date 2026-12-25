.encoding "petscii_upper"
// Original-derived Katakis v0.4.6 frontend, menu replaced by the shared
// TrainerMenuKit screen (kit binary at TM_BASE, built from TrainerMenu/).
// All menu keyboard input is polled with IRQs off. No external crack code.
                #import "game-symbols.asm"
                #import "trainer-menu-symbols.asm"
.label Master = $65f2
.label StartLevel = $65f7
.label ExtraOptions = $65fb
.label SaveResult = $65fc
.label ForceKernal = $65fd
.label SkipIntro = $65fe
.label MenuMemDepack = $ceb0
.label ApplyOptions = $cc00
.label LoaderReady = $6703
.label InitAvailable = $6704
.label ScoresLoaded = $6705
.label InstalledPolicy = $6706
.label PendingAction = $6707
.label WarmScores = $d000
.label WarmOptions = $d0f3
.label WarmBootDevice = $d100
.label WarmScoresLoaded = $d101
.label WarmAction = $d102
.label BackupScores = $8f00
.label DocsEntry = $2000        // guide, src/docs-v046.asm
                * = $c000
FrontendEntry:  jmp FrontendCold
FrontendReenter: jmp FrontendReenterActual
FrontendWarmEntry: jmp FrontendWarmActual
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
                sei
                jsr MenuScreen
                jsr TM_COLD
                jmp KitDispatch

// A warm SFX reload patches its own embedded exit target to this third fixed
// entry. No random-RAM cookie is interpreted on a normal cold boot.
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
// A warm bootstrap is loaded only after the requested policy changed.
// New AUTO therefore follows KERNAL (no native reset to wait for); new KERNAL
// follows AUTO (possibly native, including its uninstall/drive reset).
// Values 1/2 both mean installer available; only 2 enables the reset poll.
                lda ForceKernal
                clc
                adc #1
                sta InitAvailable
                lda #$36
                sta $01
// The ending's old IRQ vector points inside its now-replaced RAM. Re-running
// IOINIT/CINT here would enable IRQs and jump into that dead handler. Keep the
// masked sources from MenuLock and restore text registers through MenuScreen.
                lda #0
                sta $9d
                jsr MenuScreen
                lda PendingAction
                cmp #3
                bne WarmNotMenu
// After the ending the bundled kit was gone: this reload brought it back.
// The live loader policy stays; a native drive program may still be resident.
                lda #2
                sec
                sbc ForceKernal
                sta InitAvailable
                lda #0
                sta PendingAction
                jsr ImportOptions
                jmp FrontendRender
WarmNotMenu:    jsr ShowLoading
                lda PendingAction
                cmp #2
                beq WarmResumeEnding
                jmp StartGameAction
WarmResumeEnding:
                jmp PreviewEndingAction
// The ending restored only this $C000 block from its cache.
// After a completed game, behave like the original: its final fire restarts
// the game from side A. Here: a new game with the kept options (intro as set),
// no menu. After the menu's E preview, return to the menu: reload the one
// bootstrap file (scores and options kept by the warm path) for the kit.
FrontendReenterActual:
                sei
                cld
                ldx #$ff
                txs
                jsr MenuScreen
                lda PendingAction
                cmp #2
                beq ReenterMenu
                lda #$0b
                sta $d011
                lda #1
                sta PendingAction
                jmp StartGameAction
ReenterMenu:    jsr EnsureHighscores
                lda #3
                sta PendingAction
                jmp ReloadWarmBootstrap

// Back from a dialog: the kit keeps its values and cursor.
FrontendRender: sei
                cld
                ldx #$ff
                txs
                jsr MenuScreen
                jsr TM_RESUME
KitDispatch:    cmp #1
                bne KD_NotScores
                jsr MenuScreen
                jmp ShowScores
KD_NotScores:   cmp #2
                bne KD_NotReset
                jsr MenuScreen
                jmp ResetScores
KD_NotReset:    cmp #3
                bne KD_NotEnding
                jsr MenuScreen
                jmp PreviewEnding
KD_NotEnding:   cmp #4
                bne KD_Start
                jsr MenuScreen
                jmp FrontendDocs
KD_Start:       jsr MenuScreen
                jmp FrontendStartGame

// Warm return: hand the kept options back to the kit's value bytes.
ImportOptions:  ldx #5
IO_Flags:       ldy SettingOffsets,x
                lda $6500,y
                sta TM_VAL_MASTER,x
                dex
                bpl IO_Flags
                ldx StartLevel
                inx
                stx TM_VAL_LEVEL
                lda ExtraOptions
                and #1
                sta TM_VAL_SAT
                lda ExtraOptions
                lsr
                and #1
                sta TM_VAL_BOSS
                lda ForceKernal
                sta TM_VAL_LOADER
                lda SkipIntro
                sta TM_VAL_INTRO
                rts
// Scores are the only deliberately mutable disk input. Read them on demand,
// rather than adding another serial transfer before the trainer is visible.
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

// The bootstrap already contains the initializer. Install once, on first use;
// Low02 preserves the live backend, so no second install is needed after it.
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

// R resets use the currently installed policy, as before. If no backend has
// ever been installed, the pristine bootstrap initializer is still available.
EnsureMenuLoader:
                lda LoaderReady
                beq InstallAvailableLoader
                rts

// Reuse the one physical bootstrap file for a later policy change. The raw
// SFX load must end below the permanent backend/font (asserted by the builder).
// State is stashed in RAM under I/O; both the output ending before $D000 and
// the relocated compressed source starting at/above $D200 are build gates.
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
// FF81 also reinitializes CIA/IEC. After installing a fastloader, restore the
// text display through public CHROUT clear-screen without resetting the bus.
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
// ROM screen output can re-enable IRQs. A nested ROM UDTIM while SCNKEY
// selects all keyboard rows can latch V/N as false STOP ($91=$7F). Protect
// both manual scan entries; the following disk operation keeps its real STOP.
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
// The guide is file 1D. It is loaded once; the boot program clears its first byte.
FrontendDocs:   lda DocsEntry
                bne DocsLoaded
                jsr ShowLoading
                jsr MenuLock
                lda #0
                sta $9d
                lda #$35
                sta $01
                lda GameBootDevice
                sta $ba
                lda #$1d
                jsr BackendLoadPacked
                sei
                bcc DocsLoaded
                jmp GameLoaderFailure
DocsLoaded:     jsr MenuScreen
                jsr DocsEntry
                jmp FrontendRender

// Display the original ten 24-byte records in a native text panel.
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
ResetStatusWait: jmp WaitReturn
ResetCancelled: jmp FrontendRender

// A preallocated save and exact readback, before any game is launched.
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
// The saver returns success only after poisoned-buffer exact readback and
// restores all game/menu ZP and pages2/3. Retain a local factory-table guard.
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

// Restore the patched, untrained low core using a decoder outside its range.
// The compressed source is buffered above the destination ($6800+).
LoadBaselineLow:
                jsr MenuLock
                lda #$35
                sta $01
                lda GameBootDevice
                sta $ba
                lda #2
                jsr BackendLoadRaw
                bcc MenuBufferDone
MenuLoadFailure: jmp GameLoaderFailure
MenuBufferDone: ldx #0
MenuSaveFont:   lda $6188,x
                sta RuntimeFontBackup,x
                inx
                cpx #$e7
                bne MenuSaveFont
                lda #$68
                ldx #0
                jsr MenuMemDepack
// Exact untrained low-core checkpoint, before live decoder self-modification
// from the preceding request is restored for loading the fresh initializer.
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
// A held menu-start key must not immediately dismiss the original intro.
// Render/reentry also uses this combined release wait before accepting input.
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
SettingOffsets: .byte $f2, $f3, $f4, $f5, $f6, $f8
MenuIndex:      .byte 0
HighscoreName:  .byte $31, $46
LoadingText:    .byte 159
                .text "LOADING - PLEASE WAIT..."
                .byte 0
ReturnText:     .byte 159
                .text "RETURN: BACK TO THE MENU"
                .byte 0
ScoreText:      .byte 147, 159
                .text "KATAKIS - CURRENT HIGH SCORES"
                .byte 13, 0
ResetText:      .byte 147, 159
                .text "RESET HIGH SCORES?"
                .byte 13, 13
                .byte 5
                .text "RESTORE ORIGINAL DEFAULT TABLE AND SAVE"
                .byte 13
                .text "ON THE CURRENT BOOT DEVICE?"
                .byte 13, 13
                .text "Y CONFIRM    N CANCEL"
                .byte 0
ResetSavedText: .byte 147, 159
                .text "ORIGINAL HIGH SCORES RESTORED AND SAVED"
                .byte 13, 13
                .text "RETURN: BACK TO OPTIONS"
                .byte 0
ResetFailedText: .byte 147, 28
                .text "SAVE FAILED - OLD SCORES RETAINED"
                .byte 13, 13
                .text "RETURN: BACK TO OPTIONS"
                .byte 0
AlreadyDefaultText:
                .byte 147, 159
                .text "HIGH SCORES ALREADY AT ORIGINAL DEFAULT"
                .byte 13, 13
                .text "NO DISK WRITE NEEDED."
                .byte 13, 13
                .text "RETURN: BACK TO OPTIONS"
                .byte 0
DefaultScores:  .import binary "default-hi.bin"
FrontendCodeEnd:
                .errorif FrontendCodeEnd > $cb00, "frontend reaches the in-game keys"
                .fill $cb00-*, $ff
                #import "ingame_keys_v049.asm"
                .fill $cda0-*, $ff
RuntimeFontBackup:
                .fill $e7, 0
// The font backup ends at $CE87. Input code fits in its existing 41-byte gap
// before the fixed decoder. Keep it outside ApplyOptions and the backup.
ReadFire:       lda $dc00
                and $dc01
                and #$10
                rts
// Only the main menu maps Space/fire to Return. SCNKEY runs first and leaves
// row7 selected, so PB4 is Space/port1 and PA4 is port2. Mapping after SCNKEY
// also prevents port1 fire's phantom F1 from reaching the option dispatcher.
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
                .errorif * > $ceb0, "input code reaches the decoder"
                .fill $ceb0-*, $ff
MemoryDepacker: .import binary "menu-depacker.bin"
FrontendEnd:
                .errorif FrontendEnd > $d000, "frontend reaches the I/O area"
