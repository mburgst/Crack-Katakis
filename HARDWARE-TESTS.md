# Katakis Ultimate v0.4.9: Testliste für echte Hardware

Dateien: `release/v0.4.9/Katakis_Ultimate_v0.4.9.d64` (1541) und `.d81` (1581).
Start: `LOAD"*",8,1` und `RUN`.

## Vor dem Test bitte notieren

- C64-Modell und Board (z. B. Brotkasten 250407, C64C 250469), PAL oder NTSC
- SID: 6581 oder 8580
- Laufwerk: 1541, 1541-II, 1571, 1581, SD2IEC, Pi1541, Ultimate/1541U, Kung Fu Flash o. ä., mit Firmware
- Steckmodule oder Speeder (JiffyDOS, Action Replay, Final Cartridge): besser ohne testen, sonst angeben
- Joystick in Port 2

Jede Zeile: **OK**, **Fehler** (was genau, ab welchem Bildschirm) oder **nicht getestet**.
Bei Fehlern hilft ein Handyfoto vom Bildschirm und die Angabe, ob ein Neustart mit
ausgeschaltetem Laufwerk hilft. Zum Speichern eine **beschreibbare Kopie** der Diskette nehmen,
nie das einzige Exemplar.

## 1. Laden und Menü

- [ ] Kaltstart lädt bis zum Trainermenü, Bild ruhig, kein Flackern
- [ ] Menütasten T, 1 bis 8, L, I, V, D reagieren je einmal pro Druck
- [ ] D zeigt die Anleitung, alle sechs Seiten lesbar, Rücksprung mit RETURN und Feuer
- [ ] V zeigt die Highscores, E zeigt das Ende (mit Feuer zurück)

## 2. Spiel mit dem schnellen Lader (L = AUTO)

- [ ] F1 startet, Intro läuft (I an), Level 1 spielbar, Musik und Effekte normal
- [ ] Level 1 bis 3 normal spielen, dazwischen lädt jedes Level ohne Hänger
- [ ] Mit Trainer an: F1, F3, F5 schalten (Rahmen grün/rot), C= besiegt den Boss,
      RETURN räumt die Gegner ab, ← springt ins nächste Level
- [ ] Mit ← bis Level 12 springen, alle Level laden, danach kommt das Ende
- [ ] Zwei-Spieler-Modus kurz anspielen, Spieler 2 kommt an die Reihe

## 3. Highscore auf Diskette (beschreibbare Kopie)

- [ ] Trainer aus (T), ein Spiel mit Punkten bis Game Over, Namen eintragen
- [ ] Laufwerk und C64 aus, wieder an, neu laden: Eintrag ist unter V noch da
- [ ] Mit einem Trainer gespielt: kein Highscore-Eintrag (so gewollt)
- [ ] R setzt die Highscores nach Y zurück

## 4. Sonderfälle

- [ ] L = KERNAL: Spiel läuft auch so (langsamer laden), wichtig für SD2IEC und Module
- [ ] SD2IEC oder Pi1541: mit AUTO und mit KERNAL
- [ ] Laufwerk als Gerät 9 (falls umstellbar): Spiel lädt und speichert dort
- [ ] D81 auf einer echten 1581: Punkte 1 bis 3
- [ ] NTSC-C64: Laden, Spiel und das Ende nach Level 12
