# Katakis release notes and trainer research

Updated survey: `LATEST-KATAKIS-SURVEY.md` now contains the live catalogue refresh and three visually verified trainer menus. The older inspection limits below describe the first research pass; use the new report for current feature coverage.

Research date: 2026-10-26. These are comparison targets for independent work from the acquired original. No external release code, patches, assets or trainer implementations are accepted as build inputs.

## Releases actually found

| Release | Verified source | What the source establishes |
| --- | --- | --- |
| Hokuto Force, Katakis +6DFI, 2017-04-20 | [CSDb release 155627](https://csdb.dk/release/?id=155627) | Arcane credited for crack, trainers, original supply, NTSC work and bug fixes; one disk side; six trainers advertised. Its downloadable filename says +6DHFI. |
| Hokuto Force, Katakis +6DFI AR Fix, 2024-07-22 | [CSDb release 244464](https://csdb.dk/release/?id=244464) | Later Action Replay fix; one disk side; LightSide also credited for bug fixes. Its embedded visible BASIC note says AR is disabled automatically because it interfered with high-score saving. |
| Excess / Hokuto Force, Katakis +5HDF, 2020-12-19 | [CSDb release 198267](https://csdb.dk/release/?id=198267) | A separate EasyFlash adaptation, with five advertised trainers. It is not an original disk source. |
| Remember | [Live CSDb Katakis search](https://csdb.dk/search/?seinsel=releases&search=Katakis&all=1), [Denaris search](https://csdb.dk/search/?seinsel=releases&search=Denaris&all=1) | No Katakis or Denaris release by Remember was returned in these searches. This is a bounded negative search result, not proof that no such release ever existed. |
| Nostalgia | Same live CSDb searches | No Katakis or Denaris release by Nostalgia was returned. The contemporary group websites were not usable during this research. |

The live CSDb searches returned 92 Katakis matches and 15 Denaris matches, including music, editors and unrelated description matches. Do not invent Remember/Nostalgia feature lists from other games.

## Primary notes verified in the HF reference

The 2024 reference disk was downloaded unchanged into `references/hokuto-force/`, with its 2017 predecessor, source URLs and SHA-256 values recorded in `provenance.json`. They are reference materials only. The unchanged first PRG was extracted only to execute its visible intro, documents and menu. No reference code disassembly or implementation reuse was performed for this report.

The HF document viewer's second fix page was read through native VICE execution. Evidence: `references/hokuto-force/release-notes-visible-page-2.png` and the corresponding visible-screen text. Its claims, paraphrased:

- RESTORE and high-score saving previously caused failures.
- The alternating-player sequence and spurious next-level loading were corrected.
- The scoreboard now distinguishes whose turn it is.
- Player 2 retains upgrades and missiles across the specified transitions.
- Player 2 can enter the high-score table.

These are the other release's claims. They identify cases to reproduce against our original and do not prove that this project's build fixes them.

The 2024 disk contains a short `KATAKIS FIX INFO` BASIC note. Its stated change is automatic Action Replay disablement to avoid interference with the high-score saver. This is stronger evidence than inferring the change from its filename alone.

## Remaining issues and qualification targets

[CSDb's 2017 release comments](https://csdb.dk/release/?id=155627) include an alternating-player report: after player 1 finishes a level without losing a ship, player 2 can appear to inherit a checkpoint. Another comment questions completeness of the NTSC fix. These are user reports requiring reproduction, not established diagnoses. A comment reports successful SD2IEC use, which does not certify every SD2IEC firmware or multi-device setup.

The [2017 contemporary feature report](https://www.vintageisthenewold.com/hokuto-force-releases-katakis-6dhfi-for-the-commodore-64) additionally attributes fixes for the player-2 ship display, level-2 walker bullets and level-4 chips. Those cases should be tested independently from the original; the contemporary article is secondary evidence until the relevant native HF document page is captured.

Keep Katakis v1, Katakis v2 and Denaris separately labelled in all comparisons. The HF release page includes questions about its v2-style graphics. A title alone does not establish byte-level edition identity.

## Exact HF trainer menu

Both disk releases advertise six trainers. The bounded native captures reached the intro and HF document viewer, including a primary fix-list page, but did not produce a reliable visible trainer menu. Exact trainer names and controls therefore remain unverified. No guesses are promoted to verified HF features. The reference capture is not a game-playthrough or compatibility test.

## Proposed original-only Ultimate controls

These are design proposals for our own implementation, not claims about Remember, Nostalgia or HF. Default every aid off and retain an ordinary-game start. Trainer input must preserve timing or be checked for unintended raster and gameplay effects.

| Proposed option | Proposed control | Intended scope |
| --- | --- | --- |
| Trainer master switch | Frontend YES/NO | NO disables every trainer hook and hotkey and gives ordinary untrained play. |
| Unlimited lives | Frontend toggle | Track the two players independently. |
| Collision immunity | Frontend toggle | Qualify enemy, projectile and scenery interactions separately. |
| Keep collected upgrades after death | Frontend toggle | Preserve each player's own inventory. |
| Unlimited shield | Frontend toggle, if the original timer/state can be mapped | Preserve meaningful shield behaviour and verify normal expiration with the option off. |
| Weapon / upgrade preservation | Individual frontend options where meaningful | Keep the original weapon types and per-player state; do not assume one byte controls every upgrade. |
| Start level | Frontend selector, 1-12 | Load the original level and initialise all required state. |
| Level skip | F1, only when enabled | Use the game's transition path; do not bypass cleanup or boss state. |
| Defeat current boss | F3, only when enabled | Use the original boss death/completion path, including reward, cleanup and transition; merely erasing its sprites must not count as a defeat. |
| Clear current enemies | F5, only when enabled | Use the original enemy death/removal path so enemy slots, spawn sequence, counters and exit conditions remain coherent; preserve pickups and scenery. Define explicitly whether bosses are excluded and keep boss defeat a separate action. |
| Pause / resume | P, if compatible with original controls | Freeze gameplay and sound consistently. |
| Return to frontend | Explicit key chord | Avoid accidental exits and do not write high scores silently. |

Do not promise these controls until they are implemented and native-tested. Boot device selection, fast-loader fallback and safe high-score saving are core compatibility features, not trainer options.
