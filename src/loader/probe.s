                processor 6502
                org $0801
                dc.b $0b,$08
                dc.w 10
                dc.b $9e,$38,$31,$39,$32,$00,$00,$00

                include config.s

ProbeStatus    = $1ff0
ProbeDevice    = $1ff1
ProbeMode      = $1ff2

                org $2000
ProbeStart:     cld
                sei
                ldx #$ff
                txs
                lda #0
                sta $d015
                sta $d020
                sta ProbeStatus
                lda $ba
                sta ProbeDevice
                if FORCE_KERNAL > 0
                sec
                else
                clc
                endif
                jsr BackendInit
                lda loaderMode
                sta ProbeMode
                lda #$00
                jsr BackendLoadPrg
                bcs ProbeFailed
                lda #$01
                ldx #$00
                ldy #$60
                jsr BackendLoadRaw
                bcs ProbeFailed
                lda #$7f
                jsr BackendLoadPrg
                bcc ProbeFailed
                lda #$42
                sta ProbeStatus
                lda #5
                sta $d020
ProbeDone:      jmp ProbeDone
ProbeFailed:    lda #$e1
                sta ProbeStatus
                lda #2
                sta $d020
ProbeFailure:   jmp ProbeFailure

                include backend.s
                include loader.s
                include loadunpacked.s
ProbeResidentEnd:
                include loaderinit.s
ProbeEnd:
