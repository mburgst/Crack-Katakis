; Compact Covert resident with both load and preallocated high-score saving.
                processor 6502
                include config.s
                org $6500
                include loader.s
GameBootDevice: dc.b 8
GameLoaderFailure:
                inc $d020
                jmp GameLoaderFailure
GameResidentEnd:
                if GameResidentEnd > $65ff
                err
                endif
                org $65ff
StopIrqStub:    rts
                org $9000
                include loaderinit.s
GameInitEnd:
