# Live Katakis release/menu survey — 26 October 2026

This refresh uses the live CSDb catalogue. The [Katakis search](https://csdb.dk/search/?seinsel=releases&search=Katakis&all=1) returned **92 records**, including music/tools/description matches. The [Denaris search](https://csdb.dk/search/?seinsel=releases&search=Denaris&all=1) returned **15**. Denaris was checked only for edition identity; no Denaris content enters this project.

The latest **explicitly dated standalone Katakis crack found** remains HF's 22 July 2024 AR fix. No 2025/2026-dated Katakis crack appeared in these live results. High-numbered undated records can be recovered vintage disks: catalogue IDs and recent comments are not release dates. This is a bounded search result, not proof that an unlisted version cannot exist.

Fetched pages, query rows, downloads and hashes are under `research/references/new-survey/`. Reference executables remain separate from implementation and handoff game/build inputs. Only visible menus/docs were inspected; no reference game code, patches or trainers were disassembled or copied.

## Relevant releases and observation scope

| Date shown | Release / primary page | Metadata or advertised features | Actual observation |
|---|---|---|---|
| 22 Jul 2024 | [Katakis +6DFI — HF, 244464](https://csdb.dk/release/?id=244464) | AR-fix AKA; one side; six trainers; any-video/101% claims | **Main and trainer menus executed and visually read.** Fresh download matches the earlier reference byte-for-byte. Trainer actions/full reference gameplay not tested. |
| 19 Dec 2020 | [Katakis +5HDF — Excess/HF, 198267](https://csdb.dk/release/?id=198267) | EasyFlash, five trainers, docs/high-score features | **Native cartridge selection and trainer menus executed and visually read.** Selection offers intro, trainer, title, main game, EZ Transfer and instructions. Transfer/save actions not tested. |
| 14 Mar 2018 | [Katakis — The Coop, 162905](https://csdb.dk/release/?id=162905) | Recrack; AKA claims HF version playable on each device number; D81 | Live page/download verified only. A comment reports a VICE jam; that is an outside report, not our diagnosis. |
| 20 Apr 2017 | [Katakis +6DFI — HF, 155627](https://csdb.dk/release/?id=155627) | One side; six trainers; NTSC-fix/101%/bug-fix claims and docs | **Main and trainer menus executed and visually read.** Same visible trainer list as 2024; actions/reference gameplay not certified. |
| 11 Jul 2014 | [Onslaught Shooter Collection, 131844](https://csdb.dk/release/?id=131844) | EasyFlash collection listing both Katakis and Denaris | Bundled ReadMe read: trainers were removed and trainer menus not implemented. Hold CBM while selecting Denaris to select Katakis. No collection game run or used as source. |
| 10 Aug 2004 | [Katakis IDE64 fix, 13962](https://csdb.dk/release/?id=13962) | Arcane training/bug-fix credits | Bundled info read: patch dated 6 Aug 2004; trainer, new loading, IDE64 score fix and HDD/CD/floppy support. Exact trainer options unobserved. |
| 6 Feb 2000 | [Katakis — TAC, 164704](https://csdb.dk/release/?id=164704) | SuperCPU/RAMCard edition | Metadata/download only; not a stock-64-KB compatibility proof. |
| 1996 | [Katakis +4 — Emulators, 33417](https://csdb.dk/release/?id=33417) | Four trainers; The Ignorance credited | Metadata/download only; exact options unverified. |
| 1995 | [Katakis +5 — CyberpunX, 73915](https://csdb.dk/release/?id=73915) | Five trainers; L'Trimm credited | Metadata/download only; exact options unverified. |
| Undated | [Katakis +6 — CyberpunX, 229005](https://csdb.dk/release/?id=229005) | Six trainers; Count Zero and L'Trimm credited | Download verified. Bounded native LOAD attempt remained at LOADING; no menu observed and no claim that the release is broken. |
| Undated vintage recovery | [Katakis +3, 246145](https://csdb.dk/release/?id=246145) | Recrack; Capt'n Crunch credit; side A marked corrupted | Metadata only. Sep 2024 recovery comments do not date original creation. |
| Undated vintage recovery | [Katakis, 246379](https://csdb.dk/release/?id=246379) | Capt'n Crunch credit; comments identify M.C.S./Mr.Bad and recovered side A | Metadata only. Oct 2024 comments do not make this a new 2024 crack. |

**Not all 92 executables were run.** Three trainer menus were actually reached: HF 2017, HF 2024 and Excess/HF 2020. Other rows retain their narrower stated scope. The complete search rows are in `search-inventory.json`.

No Remember or Nostalgia **released-by group** appears in these 92 Katakis or 15 Denaris result rows. L'Trimm's current CPX-page affiliations include Remember; that does not make CPX a Remember release. Emulators is likewise not relabelled Nostalgia from a person's later associations.

## Menus actually observed

HF 2017/2024 show five options plus the sixth in-game trainer:

1. Unlimited lives for both players.
2. Invincibility for both players.
3. Always start with satellite.
4. One hit to kill bosses.
5. Start at level, initially 01.
6. CBM key to skip level, stated below the menu.

HF's main menu visibly offers F1 trainers, F3 ordinary start, F5 show high scores, F6 reset high scores, F7 see ending and F8 fastloader enabled/toggle. These are the **reference menu's** keys, not this preview's controls. Menu claims were read visually; each action was not tested.

The 2020 EasyFlash page shows five entries: Unlimited Lives, Invincibility, Start With Satellite, One Shot Kill Bosses and C= To Level Skip. **No start-level selector is on that observed page.** It advertises keyboard or joystick-port-2 navigation, Space/Fire to quit and RUN/STOP to reset. Its selection menu has six entries including EZ Transfer. CSDb author comments say Transfer's Reset clears scores in memory and Quit returns to selection; those operations were not exercised here.

HF uses a custom font. Earlier screen-code decoding that said `HF DOCVIEWER` was misleading: the actual PNG shows the main/trainer menu. Screenshots, not that text conversion, are the evidence:

- `references/new-survey/hf2024-menu/main-stable.png`
- `references/new-survey/hf2024-menu/trainer-stable.png`
- `references/new-survey/hf2017-menu/main-stable.png`
- `references/new-survey/hf2017-menu/trainers-stable.png`
- `references/new-survey/excess2020-menu/initial.png`
- `references/new-survey/excess2020-trainers/trainers-visible.png`

HF 2017's first DOS PRG was extracted unchanged and executed through native KERNAL RUN in an observer fixture. HF 2024 resumed the earlier input-only menu snapshot; its source disk matches the fresh download. EasyFlash started as a native cartridge. No reference instruction/trainer patch was inspected. Observer reports record source integrity and owned-process closure.

## Comparison with the original-derived preview

This is a feature comparison, not permission to copy reference implementations.

| Feature | Observed reference | v0.2 implementation | Remaining qualification |
|---|---|---|---|
| Lives / collision immunity | HF both-player labels; EF plain labels | Implemented, master gated | Broaden natural hardware/player coverage. |
| Independent always-start-satellite option | HF and EF | S grants the original base satellite at each spawn; independently master gated | CPU and native original-state fixtures pass; broaden hardware play. |
| One-hit boss toggle | HF and EF | B makes an accepted projectile hit at the original weak point lethal; F3 remains distinct | All12 original boss descriptors and three weapon paths exercised in fixtures. |
| Start level | HF 2017/2024 | Implemented 1–12 | Continue native initialization coverage. |
| Skip hotkey | CBM/C= in references | F1 via original completion | Deliberately different key; no implementation borrowed. |
| Clear current ordinary enemies | Not on observed HF/EF pages | F5, pickup safe | Preview addition, not a claim about every historical release. |
| Unlimited shield / Keep / Maximum Gear | Not on observed pages | Separate preview options | Additions with documented pickup/death semantics. |
| Direct score show/reset selectors | HF F5/F6; EF score transfer | V shows ten scores; R/Y restores and verifies original defaults on the actual boot device | Native writable/protected rollback and drive9 cases; physical media pending. |
| Direct ending preview | HF F7 | E plays the original ending; final port2 fire reloads the menu | Native PAL/NTSC return and clean untrained restart checked in current receipts. |
| Fast/standard selection | HF F8; 2018 all-device claim | AUTO/KERNAL and boot-device retention | Physical SD2IEC/drive/cart qualification remains. |
| NTSC | HF 2017 claims fixed; 2024 CSDb says any | Original unreachable raster283 ending wait independently corrected; original faster gameplay cadence retained | Bounded emulator evidence; audio/physical equivalence not certified. |
| Action Replay | HF 2024 visible BASIC note says AR is disabled for saving | AR6 hooks retained; native load/save/reload/error tests pass | Other revisions, physical hardware and freeze/resume unqualified. |

The named gaps from the three observed trainer menus are implemented independently in v0.2. This does **not** establish that every historical feature is incorporated: metadata-only releases were not all executed, and cartridge distribution tools such as EasyFlash transfer are outside this disk edition. Outside bug-fix claims are not promoted to proved repairs; original-derived proofs and unresolved walker/checkpoint cases retain separate bounds. `QUALIFICATION.json` and the current native receipts define the final tested image.
