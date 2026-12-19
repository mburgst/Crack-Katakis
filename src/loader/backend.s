; Covert Bitops v3.06 adapter. Include upstream config.s before this file,
; upstream loader.s/loadunpacked.s/loaderinit.s after it. DASM syntax.
; No Katakis game memory, assets, or existing loader are modified here.
;
; BackendInit: A=boot device (8..11), C=1 force KERNAL, C=0 autodetect.
; BackendLoadPrg: A=two-hex-digit file ID, destination in file header.
; BackendLoadRaw: A=file ID, X=destination low, Y=destination high.
; Both load calls return C=0 success / C=1 file not found.
; Upstream routines and variables retain their documented clobbers.
; Caller owns game-state preservation of configured ZP and $0200-$02ff.

BackendInit:    php
                cmp #8
                bcc BackendDefaultDevice
                cmp #12
                bcc BackendAcceptDevice
BackendDefaultDevice:
                lda #8
BackendAcceptDevice:
                sta BackendDevice
                sta $ba
                plp
                jmp InitLoader

BackendLoadPrg: pha
                lda BackendDevice
                sta $ba
                pla
                jmp LoadUnpacked

BackendLoadRaw: pha
                lda BackendDevice
                sta $ba
                pla
                jmp LoadUnpackedRaw

BackendDevice: dc.b 8
