## Diagnose der SYNOP-Tageszuordnung (nur lesend)

Stand 2026-12-23 · Rohmeldungen im Archiv 2026-12-07 bis 2026-12-23 (17 UTC-Tage, lückenlos).
Ausgewertet: 4940 Stationstage an 644 Stationen (Ortstage 2026-12-08 bis 2026-12-11), 19516 einzelne Extremwertmeldungen.

Abweichung = SYNOP − nationaler GHCN-Wert desselben Ortstags. „= Vortag“ und „= Folgetag“: Wert weicht vom eigenen Tag ab, trifft aber den Nachbartag (±0,5 °C). Kriterien: ≥ 90 % innerhalb ±0,5 °C, mittlere Abweichung ≤ ±0,2 °C, ≥ 100 Stationstage.

Nachbildung der Produktion: 100.0 % von 18902 veröffentlichten Werten (2026-12-20, 2026-12-21, 2026-12-22) identisch.

### Referenzdaten je Kontinent (dieser Lauf)

| Kontinent | Stationen | mit unabhängigen Werten | Median letzter Tag | mit SSOD | GHCN-Quellen (Stationen) |
|---|---|---|---|---|---|
| Afrika | 315 | 0 | – | 46 | 2: 46 |
| Antarktis | 30 | 0 | – | 26 | 2: 26 |
| Asien | 1053 | 0 | – | 299 | 2: 299 |
| Europa | 461 | 0 | – | 94 | 2: 94 |
| Nord- und Mittelamerika | 933 | 637 | 2026-12-11 | 20 | C: 618, 2: 20, D: 9, d: 6, H: 3, R: 1 |
| Ozeanien, Südwestpazifik | 325 | 5 | 2026-12-11 | 42 | 2: 42, D: 3, H: 2 |
| Südamerika | 154 | 0 | – | 13 | 2: 13 |

### Überblick: Verfahren im Vergleich mit unabhängigen Referenzwerten

Nur die Produktion ist auf der Karte; alle anderen Zeilen sind Simulationen.

| Element | Kontinent | Verfahren | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | Produktion | 2454 | 53 % | +1.56 | +0.20 | 46 % | 0 % | 1 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 2454 | 74 % | +0.64 | +0.00 | 3 % | 11 % | 12 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 2454 | 90 % | +0.25 | +0.00 | 1 % | 4 % | 5 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 2454 | 97 % | +0.07 | +0.00 | 2 % | 0 % | 1 % | erfüllt |
| tmax | Ozeanien, Südwestpazifik | Produktion | 16 | 50 % | -0.34 | -0.50 | 6 % | 0 % | 44 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 16 | 50 % | -0.41 | -0.50 | 0 % | 0 % | 50 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 16 | 56 % | -0.45 | -0.50 | 0 % | 0 % | 44 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 16 | 50 % | -0.52 | -0.55 | 0 % | 0 % | 50 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | Produktion | 2454 | 66 % | -0.70 | +0.00 | 23 % | 1 % | 10 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 2454 | 73 % | -0.69 | +0.00 | 8 % | 3 % | 15 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 2454 | 66 % | -0.70 | +0.00 | 23 % | 1 % | 10 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 2454 | 98 % | -0.03 | +0.00 | 0 % | 0 % | 1 % | erfüllt |
| tmin | Ozeanien, Südwestpazifik | Produktion | 16 | 69 % | +0.48 | +0.10 | 0 % | 0 % | 31 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 16 | 69 % | +0.45 | +0.00 | 0 % | 0 % | 31 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 16 | 69 % | +0.48 | +0.10 | 0 % | 0 % | 31 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 16 | 62 % | +0.49 | +0.10 | 6 % | 0 % | 31 % | zu wenige Daten |

Verschlechterung bisher zuverlässiger Gruppen durch „typischer Eintrittszeitpunkt“: keine.

Verschlechterung bisher zuverlässiger Gruppen durch „Morgen-Höchstwert zum Vortag“: keine.

Verschlechterung bisher zuverlässiger Gruppen durch „gelernter Zeitraum je Meldestunde“: keine.

### Plausibilität mit SSOD (nicht unabhängig, keine Abnahme)

SSOD (GHCN-Quelle 2) leitet NOAA aus denselben SYNOP-Meldungen ab, mit eigener Tagesabgrenzung. Übereinstimmung zeigt nur, dass ein Verfahren dieselbe Zuordnung trifft wie NOAA, nicht dass der Wert stimmt. Wo es in Nordamerika beides gibt, lässt sich SSOD am unabhängigen Vergleich eichen.

| Element | Kontinent | Verfahren | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Afrika | Produktion | 88 | 16 % | +2.91 | +2.20 | 6 % | 4 % | 74 % |
| tmax | Afrika | abgeleitet | 27 | 78 % | +0.43 | +0.00 | 4 % | 0 % | 18 % |
| tmax | Afrika | typischer Eintrittszeitpunkt | 88 | 16 % | +2.59 | +2.10 | 9 % | 4 % | 70 % |
| tmax | Afrika | Morgen-Höchstwert zum Vortag | 88 | 16 % | +1.99 | +1.80 | 7 % | 4 % | 73 % |
| tmax | Afrika | gelernter Zeitraum je Meldestunde | 88 | 16 % | +2.04 | +1.80 | 7 % | 6 % | 72 % |
| tmax | Antarktis | Produktion | 43 | 54 % | +0.61 | +0.40 | 16 % | 0 % | 30 % |
| tmax | Antarktis | abgeleitet | 29 | 79 % | +0.07 | +0.00 | 7 % | 0 % | 14 % |
| tmax | Antarktis | typischer Eintrittszeitpunkt | 43 | 42 % | +0.77 | +0.60 | 16 % | 2 % | 40 % |
| tmax | Antarktis | Morgen-Höchstwert zum Vortag | 43 | 42 % | +0.77 | +0.60 | 16 % | 2 % | 40 % |
| tmax | Antarktis | gelernter Zeitraum je Meldestunde | 43 | 51 % | +0.52 | +0.40 | 14 % | 0 % | 35 % |
| tmax | Asien | Produktion | 567 | 32 % | +1.19 | +0.90 | 12 % | 4 % | 53 % |
| tmax | Asien | abgeleitet | 410 | 68 % | +0.58 | +0.00 | 5 % | 1 % | 26 % |
| tmax | Asien | typischer Eintrittszeitpunkt | 567 | 33 % | +1.16 | +0.90 | 11 % | 4 % | 52 % |
| tmax | Asien | Morgen-Höchstwert zum Vortag | 567 | 33 % | +1.16 | +0.90 | 11 % | 4 % | 52 % |
| tmax | Asien | gelernter Zeitraum je Meldestunde | 555 | 35 % | +1.15 | +0.90 | 11 % | 3 % | 51 % |
| tmax | Europa | Produktion | 183 | 62 % | +0.60 | +0.40 | 9 % | 3 % | 26 % |
| tmax | Europa | abgeleitet | 114 | 80 % | +0.27 | +0.00 | 4 % | 1 % | 16 % |
| tmax | Europa | typischer Eintrittszeitpunkt | 183 | 63 % | +0.62 | +0.40 | 9 % | 2 % | 26 % |
| tmax | Europa | Morgen-Höchstwert zum Vortag | 183 | 63 % | +0.60 | +0.40 | 9 % | 3 % | 25 % |
| tmax | Europa | gelernter Zeitraum je Meldestunde | 183 | 63 % | +0.56 | +0.40 | 9 % | 3 % | 25 % |
| tmax | Nord- und Mittelamerika | Produktion | 23 | 44 % | +1.43 | +0.50 | 9 % | 0 % | 48 % |
| tmax | Nord- und Mittelamerika | abgeleitet | 23 | 61 % | -0.28 | -0.20 | 0 % | 0 % | 39 % |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 23 | 52 % | +0.40 | +0.00 | 0 % | 0 % | 48 % |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 23 | 56 % | +0.16 | +0.00 | 0 % | 0 % | 44 % |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 23 | 65 % | +0.21 | +0.00 | 0 % | 0 % | 35 % |
| tmax | Ozeanien, Südwestpazifik | Produktion | 62 | 36 % | +0.88 | +0.70 | 14 % | 5 % | 45 % |
| tmax | Ozeanien, Südwestpazifik | abgeleitet | 62 | 58 % | +0.17 | +0.00 | 8 % | 5 % | 29 % |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 62 | 31 % | +0.81 | +0.70 | 14 % | 5 % | 50 % |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 62 | 31 % | +0.81 | +0.70 | 14 % | 5 % | 50 % |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 62 | 31 % | +0.81 | +0.70 | 14 % | 5 % | 50 % |
| tmax | Südamerika | Produktion | 19 | 47 % | +0.79 | +0.60 | 16 % | 5 % | 32 % |
| tmax | Südamerika | abgeleitet | 16 | 69 % | -0.05 | +0.00 | 0 % | 0 % | 31 % |
| tmax | Südamerika | typischer Eintrittszeitpunkt | 19 | 42 % | +0.83 | +0.60 | 16 % | 5 % | 37 % |
| tmax | Südamerika | Morgen-Höchstwert zum Vortag | 19 | 37 % | +0.78 | +0.60 | 16 % | 5 % | 42 % |
| tmax | Südamerika | gelernter Zeitraum je Meldestunde | 19 | 42 % | +0.74 | +0.60 | 16 % | 5 % | 37 % |
| tmin | Afrika | Produktion | 90 | 49 % | -0.62 | -0.45 | 4 % | 3 % | 43 % |
| tmin | Afrika | abgeleitet | 27 | 52 % | -0.82 | -0.40 | 11 % | 7 % | 30 % |
| tmin | Afrika | typischer Eintrittszeitpunkt | 90 | 43 % | -0.68 | -0.60 | 4 % | 4 % | 48 % |
| tmin | Afrika | Morgen-Höchstwert zum Vortag | 90 | 49 % | -0.62 | -0.45 | 4 % | 3 % | 43 % |
| tmin | Afrika | gelernter Zeitraum je Meldestunde | 89 | 42 % | -0.05 | -0.30 | 8 % | 8 % | 43 % |
| tmin | Antarktis | Produktion | 42 | 45 % | -0.17 | -0.45 | 19 % | 2 % | 33 % |
| tmin | Antarktis | abgeleitet | 28 | 75 % | +0.58 | -0.05 | 14 % | 0 % | 11 % |
| tmin | Antarktis | typischer Eintrittszeitpunkt | 42 | 45 % | -0.17 | -0.45 | 19 % | 2 % | 33 % |
| tmin | Antarktis | Morgen-Höchstwert zum Vortag | 42 | 45 % | -0.17 | -0.45 | 19 % | 2 % | 33 % |
| tmin | Antarktis | gelernter Zeitraum je Meldestunde | 42 | 48 % | -0.02 | -0.35 | 19 % | 2 % | 31 % |
| tmin | Asien | Produktion | 569 | 33 % | -0.89 | -0.50 | 14 % | 1 % | 51 % |
| tmin | Asien | abgeleitet | 408 | 41 % | -0.46 | -0.10 | 22 % | 1 % | 36 % |
| tmin | Asien | typischer Eintrittszeitpunkt | 569 | 33 % | -0.90 | -0.50 | 14 % | 1 % | 52 % |
| tmin | Asien | Morgen-Höchstwert zum Vortag | 569 | 33 % | -0.89 | -0.50 | 14 % | 1 % | 51 % |
| tmin | Asien | gelernter Zeitraum je Meldestunde | 536 | 34 % | -0.85 | -0.40 | 13 % | 2 % | 51 % |
| tmin | Europa | Produktion | 181 | 67 % | -0.32 | -0.20 | 6 % | 1 % | 25 % |
| tmin | Europa | abgeleitet | 114 | 75 % | -0.11 | +0.00 | 5 % | 1 % | 19 % |
| tmin | Europa | typischer Eintrittszeitpunkt | 181 | 66 % | -0.33 | -0.30 | 6 % | 2 % | 26 % |
| tmin | Europa | Morgen-Höchstwert zum Vortag | 181 | 67 % | -0.32 | -0.20 | 6 % | 1 % | 25 % |
| tmin | Europa | gelernter Zeitraum je Meldestunde | 181 | 66 % | -0.31 | -0.20 | 6 % | 2 % | 26 % |
| tmin | Nord- und Mittelamerika | Produktion | 23 | 48 % | -0.99 | -0.60 | 4 % | 4 % | 44 % |
| tmin | Nord- und Mittelamerika | abgeleitet | 23 | 48 % | +0.17 | +0.00 | 0 % | 4 % | 48 % |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 23 | 44 % | -1.12 | -0.60 | 0 % | 9 % | 48 % |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 23 | 48 % | -0.99 | -0.60 | 4 % | 4 % | 44 % |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 23 | 39 % | -0.81 | -0.50 | 0 % | 4 % | 56 % |
| tmin | Ozeanien, Südwestpazifik | Produktion | 63 | 32 % | -0.95 | -0.90 | 44 % | 0 % | 24 % |
| tmin | Ozeanien, Südwestpazifik | abgeleitet | 62 | 37 % | -0.33 | -0.20 | 44 % | 2 % | 18 % |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 63 | 32 % | -0.95 | -0.90 | 44 % | 0 % | 24 % |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 63 | 32 % | -0.95 | -0.90 | 44 % | 0 % | 24 % |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 63 | 30 % | -0.92 | -0.90 | 44 % | 0 % | 25 % |
| tmin | Südamerika | Produktion | 21 | 29 % | -1.53 | -1.00 | 14 % | 10 % | 48 % |
| tmin | Südamerika | abgeleitet | 16 | 50 % | -1.21 | -0.60 | 6 % | 12 % | 31 % |
| tmin | Südamerika | typischer Eintrittszeitpunkt | 21 | 29 % | -1.53 | -1.00 | 14 % | 10 % | 48 % |
| tmin | Südamerika | Morgen-Höchstwert zum Vortag | 21 | 29 % | -1.53 | -1.00 | 14 % | 10 % | 48 % |
| tmin | Südamerika | gelernter Zeitraum je Meldestunde | 21 | 52 % | -1.03 | -0.40 | 10 % | 14 % | 24 % |

SSOD, Einzelmeldungen nach Meldestunde (ab 100 Meldungen):

| Element | Kontinent | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Asien | 12 UTC | 361 | 32 % | +1.17 | +1.00 | 10 % | 4 % | 54 % |
| tmax | Asien | 18 UTC | 175 | 43 % | +0.93 | +0.60 | 7 % | 4 % | 46 % |
| tmax | Europa | 18 UTC | 172 | 60 % | +0.41 | +0.30 | 8 % | 4 % | 28 % |
| tmin | Asien | 00 UTC | 252 | 19 % | +0.19 | +0.20 | 35 % | 1 % | 44 % |
| tmin | Asien | 03 UTC | 151 | 17 % | -1.45 | -1.60 | 11 % | 2 % | 70 % |
| tmin | Asien | 06 UTC | 179 | 38 % | -0.03 | -0.20 | 13 % | 1 % | 49 % |
| tmin | Europa | 06 UTC | 171 | 55 % | +0.19 | -0.10 | 12 % | 2 % | 32 % |

### Ohne Referenz: gemeldete Extreme gegen die eigenen Terminwerte (alle Kontinente)

Abweichung = gemeldetes Extrem − aus den Terminwerten desselben Ortstags abgeleitetes Extrem (beim Maximum systematisch positiv, weil Termine die Spitze verfehlen). Vortags- bzw. Folgetagssignatur: Der gemeldete Wert liegt um mehr als 1 °C näher am abgeleiteten Extrem des Nachbartags als am eigenen Tag. Nur gemeldete Extreme; in Nordamerika mit dem GHCN-Vergleich oben abzugleichen.

| Element | Kontinent | Verfahren | Stationstage | mittlere Abw. | Median | ±1 °C | Vortagssignatur | Folgetagssignatur |
|---|---|---|---|---|---|---|---|---|
| tmax | Afrika | Produktion | 1864 | +0.81 | +0.60 | 75 % | 4 % | 5 % |
| tmax | Afrika | typischer Eintrittszeitpunkt | 1864 | +0.80 | +0.60 | 75 % | 4 % | 5 % |
| tmax | Afrika | Morgen-Höchstwert zum Vortag | 1864 | +0.78 | +0.60 | 76 % | 4 % | 5 % |
| tmax | Afrika | gelernter Zeitraum je Meldestunde | 1840 | +0.78 | +0.60 | 76 % | 4 % | 5 % |
| tmax | Antarktis | Produktion | 134 | +0.90 | +0.60 | 69 % | 9 % | 2 % |
| tmax | Antarktis | typischer Eintrittszeitpunkt | 132 | +1.00 | +0.90 | 61 % | 7 % | 8 % |
| tmax | Antarktis | Morgen-Höchstwert zum Vortag | 134 | +0.90 | +0.70 | 67 % | 5 % | 6 % |
| tmax | Antarktis | gelernter Zeitraum je Meldestunde | 134 | +0.76 | +0.50 | 77 % | 4 % | 2 % |
| tmax | Asien | Produktion | 11513 | +0.61 | +0.40 | 82 % | 4 % | 3 % |
| tmax | Asien | typischer Eintrittszeitpunkt | 11511 | +0.56 | +0.40 | 84 % | 2 % | 3 % |
| tmax | Asien | Morgen-Höchstwert zum Vortag | 11513 | +0.56 | +0.40 | 84 % | 3 % | 2 % |
| tmax | Asien | gelernter Zeitraum je Meldestunde | 11405 | +0.54 | +0.30 | 85 % | 2 % | 2 % |
| tmax | Europa | Produktion | 5147 | +0.24 | +0.10 | 95 % | 1 % | 1 % |
| tmax | Europa | typischer Eintrittszeitpunkt | 5147 | +0.27 | +0.10 | 94 % | 1 % | 2 % |
| tmax | Europa | Morgen-Höchstwert zum Vortag | 5147 | +0.25 | +0.10 | 95 % | 1 % | 1 % |
| tmax | Europa | gelernter Zeitraum je Meldestunde | 5112 | +0.23 | +0.10 | 96 % | 0 % | 1 % |
| tmax | Nord- und Mittelamerika | Produktion | 12448 | +2.28 | +1.10 | 48 % | 40 % | 13 % |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 12432 | +1.36 | +0.70 | 60 % | 9 % | 21 % |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 12442 | +0.93 | +0.50 | 71 % | 5 % | 9 % |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 12403 | +0.66 | +0.40 | 81 % | 4 % | 2 % |
| tmax | Ozeanien, Südwestpazifik | Produktion | 3009 | +0.90 | +0.80 | 70 % | 4 % | 4 % |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 3009 | +0.88 | +0.70 | 71 % | 3 % | 4 % |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 3009 | +0.88 | +0.70 | 71 % | 3 % | 4 % |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 3006 | +0.87 | +0.70 | 72 % | 3 % | 4 % |
| tmax | Südamerika | Produktion | 1158 | +0.82 | +0.60 | 72 % | 4 % | 5 % |
| tmax | Südamerika | typischer Eintrittszeitpunkt | 1158 | +0.80 | +0.60 | 73 % | 3 % | 4 % |
| tmax | Südamerika | Morgen-Höchstwert zum Vortag | 1158 | +0.76 | +0.60 | 75 % | 3 % | 4 % |
| tmax | Südamerika | gelernter Zeitraum je Meldestunde | 1158 | +0.77 | +0.60 | 74 % | 3 % | 4 % |
| tmin | Afrika | Produktion | 1871 | -0.58 | -0.30 | 84 % | 4 % | 3 % |
| tmin | Afrika | typischer Eintrittszeitpunkt | 1872 | -0.61 | -0.30 | 82 % | 4 % | 4 % |
| tmin | Afrika | Morgen-Höchstwert zum Vortag | 1871 | -0.58 | -0.30 | 84 % | 4 % | 3 % |
| tmin | Afrika | gelernter Zeitraum je Meldestunde | 1822 | -0.52 | -0.20 | 85 % | 3 % | 3 % |
| tmin | Antarktis | Produktion | 136 | -0.72 | -0.50 | 69 % | 5 % | 2 % |
| tmin | Antarktis | typischer Eintrittszeitpunkt | 137 | -0.75 | -0.50 | 66 % | 5 % | 4 % |
| tmin | Antarktis | Morgen-Höchstwert zum Vortag | 136 | -0.72 | -0.50 | 69 % | 5 % | 2 % |
| tmin | Antarktis | gelernter Zeitraum je Meldestunde | 137 | -0.55 | -0.30 | 77 % | 3 % | 4 % |
| tmin | Asien | Produktion | 11524 | -0.72 | -0.40 | 78 % | 5 % | 3 % |
| tmin | Asien | typischer Eintrittszeitpunkt | 11524 | -0.73 | -0.40 | 77 % | 5 % | 4 % |
| tmin | Asien | Morgen-Höchstwert zum Vortag | 11524 | -0.72 | -0.40 | 78 % | 5 % | 3 % |
| tmin | Asien | gelernter Zeitraum je Meldestunde | 11468 | -0.69 | -0.30 | 79 % | 5 % | 3 % |
| tmin | Europa | Produktion | 5147 | -0.58 | -0.20 | 82 % | 6 % | 2 % |
| tmin | Europa | typischer Eintrittszeitpunkt | 5147 | -0.58 | -0.20 | 81 % | 6 % | 2 % |
| tmin | Europa | Morgen-Höchstwert zum Vortag | 5147 | -0.58 | -0.20 | 82 % | 6 % | 2 % |
| tmin | Europa | gelernter Zeitraum je Meldestunde | 5143 | -0.54 | -0.10 | 83 % | 6 % | 2 % |
| tmin | Nord- und Mittelamerika | Produktion | 12377 | -1.69 | -0.80 | 55 % | 24 % | 12 % |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 12380 | -1.54 | -1.10 | 49 % | 15 % | 15 % |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 12377 | -1.69 | -0.80 | 55 % | 24 % | 12 % |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 12370 | -0.89 | -0.60 | 67 % | 6 % | 6 % |
| tmin | Ozeanien, Südwestpazifik | Produktion | 3029 | -0.42 | -0.20 | 90 % | 2 % | 2 % |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 3029 | -0.42 | -0.20 | 90 % | 2 % | 2 % |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 3029 | -0.42 | -0.20 | 90 % | 2 % | 2 % |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 2982 | -0.42 | -0.20 | 90 % | 2 % | 2 % |
| tmin | Südamerika | Produktion | 1178 | -0.47 | -0.30 | 87 % | 3 % | 3 % |
| tmin | Südamerika | typischer Eintrittszeitpunkt | 1178 | -0.47 | -0.30 | 87 % | 3 % | 3 % |
| tmin | Südamerika | Morgen-Höchstwert zum Vortag | 1178 | -0.47 | -0.30 | 87 % | 3 % | 3 % |
| tmin | Südamerika | gelernter Zeitraum je Meldestunde | 1131 | -0.22 | +0.00 | 93 % | 2 % | 2 % |

### Produktion: gemeldete und abgeleitete Extreme

| Element | Kontinent | Quelle | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | derived | 4 | 25 % | -0.57 | -0.60 | 0 % | 25 % | 50 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | reported | 2450 | 53 % | +1.57 | +0.20 | 46 % | 0 % | 1 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | derived | 9 | 22 % | -0.78 | -0.60 | 0 % | 0 % | 78 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | reported | 7 | 86 % | +0.21 | +0.00 | 14 % | 0 % | 0 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | derived | 4 | 25 % | +1.27 | +0.90 | 25 % | 0 % | 50 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | reported | 2450 | 66 % | -0.70 | +0.00 | 23 % | 1 % | 10 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | derived | 9 | 44 % | +0.79 | +0.60 | 0 % | 0 % | 56 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | reported | 7 | 100 % | +0.09 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |

### Produktion nach GHCN-Quelle

Quellkennung des nationalen Werts laut GHCN-Daily (z. B. E = ECA&D, C = Kanada, a = Australien, 1/W = USA).

| Element | Kontinent | GHCN-Quelle | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | C | 2382 | 53 % | +1.60 | +0.30 | 47 % | 0 % | 1 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | D | 36 | 83 % | +0.21 | +0.00 | 14 % | 3 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | H | 11 | 64 % | +0.25 | +0.00 | 9 % | 9 % | 18 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | R | 4 | 75 % | +0.85 | +0.50 | 25 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | d | 21 | 62 % | +0.90 | +0.00 | 24 % | 0 % | 14 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | D | 12 | 50 % | -0.52 | -0.55 | 0 % | 0 % | 50 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | H | 4 | 50 % | +0.18 | -0.15 | 25 % | 0 % | 25 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | C | 2382 | 66 % | -0.71 | +0.00 | 23 % | 1 % | 10 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | D | 36 | 75 % | -0.29 | +0.00 | 19 % | 0 % | 6 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | H | 11 | 36 % | -0.05 | +0.00 | 18 % | 0 % | 46 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | R | 4 | 75 % | +0.07 | -0.10 | 0 % | 0 % | 25 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | d | 21 | 67 % | -0.50 | +0.00 | 24 % | 0 % | 10 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | D | 12 | 58 % | +0.63 | +0.25 | 0 % | 0 % | 42 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | H | 4 | 100 % | +0.02 | +0.10 | 0 % | 0 % | 0 % | zu wenige Daten |

### Nur aus Terminwerten abgeleitet

Alle Stationstage mit genügend Terminwerten, ohne gemeldete Extreme.

| Element | Kontinent | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 2420 | 59 % | -0.61 | -0.40 | 5 % | 4 % | 32 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 13 | 15 % | -0.93 | -0.60 | 0 % | 0 % | 85 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 2420 | 50 % | +0.80 | +0.60 | 8 % | 3 % | 39 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 13 | 46 % | +0.76 | +0.60 | 0 % | 0 % | 54 % | zu wenige Daten |

### Einzelmeldungen nach Meldestunde

Jede gemeldete Extremwertgruppe einzeln, zugeordnet wie in der Produktion zum Ortsdatum ihres Meldezeitpunkts.

| Element | Kontinent | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00 UTC | 2427 | 74 % | -0.57 | +0.00 | 2 % | 2 % | 23 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 2435 | 59 % | +0.43 | +0.00 | 40 % | 0 % | 1 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 09 UTC | 50 | 94 % | +0.06 | +0.00 | 6 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | 12 UTC | 2366 | 16 % | +0.54 | +0.30 | 84 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 2427 | 59 % | -0.97 | -0.30 | 5 % | 2 % | 33 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 00 UTC | 4 | 100 % | +0.00 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 06 UTC | 4 | 75 % | -0.27 | -0.25 | 0 % | 0 % | 25 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 12 UTC | 3 | 33 % | +0.20 | +0.10 | 67 % | 0 % | 0 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 18 UTC | 4 | 0 % | -3.65 | -3.65 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 00 UTC | 2438 | 66 % | +0.81 | +0.00 | 5 % | 1 % | 28 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 2435 | 60 % | +0.05 | +0.00 | 39 % | 0 % | 1 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 09 UTC | 50 | 94 % | +0.09 | +0.10 | 6 % | 0 % | 0 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 12 UTC | 2439 | 40 % | +1.25 | +0.40 | 15 % | 2 % | 43 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 2415 | 50 % | +0.60 | +0.00 | 15 % | 2 % | 34 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 00 UTC | 7 | 71 % | +0.40 | +0.50 | 14 % | 0 % | 14 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 06 UTC | 4 | 75 % | +0.40 | +0.50 | 25 % | 0 % | 0 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 12 UTC | 4 | 50 % | +0.67 | +0.55 | 25 % | 0 % | 25 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 18 UTC | 4 | 100 % | +0.12 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |

### Einzelmeldungen nach gelerntem Zeitraum (ab 100 Meldungen)

Zeitraum je Station und Meldestunde aus den Terminwerten des Archivs (Grundlage von „gelernter Zeitraum“).

| Element | Kontinent | Meldestunde | Zeitraum | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00 UTC | 12 h | 1984 | 72 % | -0.63 | +0.00 | 2 % | 1 % | 24 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 00 UTC | 18 h | 421 | 82 % | -0.31 | +0.00 | 0 % | 3 % | 14 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 24 h | 2385 | 59 % | +0.46 | +0.00 | 41 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 24 h | 313 | 18 % | +0.86 | +0.70 | 82 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 3 h | 105 | 20 % | +0.61 | -0.10 | 80 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | nicht bestimmbar | 1948 | 15 % | +0.48 | +0.30 | 85 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 12 h | 2259 | 59 % | -0.99 | -0.30 | 5 % | 2 % | 34 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 18 h | 164 | 62 % | -0.71 | -0.10 | 7 % | 3 % | 28 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 18 h | 1920 | 66 % | +0.81 | +0.00 | 5 % | 1 % | 28 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 24 h | 492 | 66 % | +0.76 | +0.00 | 6 % | 1 % | 28 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 24 h | 2384 | 60 % | +0.04 | +0.00 | 39 % | 0 % | 0 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 12 h | 1404 | 38 % | +1.28 | +0.50 | 17 % | 2 % | 43 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 18 h | 991 | 42 % | +1.22 | +0.30 | 13 % | 2 % | 43 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 24 h | 2371 | 51 % | +0.58 | +0.00 | 15 % | 2 % | 33 % | nicht erfüllt |

### Einzelmeldungen nach Ortszeit

| Element | Kontinent | Ortszeit | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00–05 Uhr | 2373 | 16 % | +0.53 | +0.30 | 84 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06–11 Uhr | 2414 | 31 % | -0.30 | -0.10 | 44 % | 2 % | 24 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12–17 Uhr | 2427 | 70 % | -0.62 | +0.00 | 3 % | 2 % | 25 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18–23 Uhr | 2491 | 90 % | -0.16 | +0.00 | 1 % | 1 % | 8 % | erfüllt |
| tmax | Ozeanien, Südwestpazifik | 00–05 Uhr | 3 | 33 % | +0.20 | +0.10 | 67 % | 0 % | 0 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 06–11 Uhr | 4 | 0 % | -3.65 | -3.65 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 12–17 Uhr | 4 | 100 % | +0.00 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 18–23 Uhr | 4 | 75 % | -0.27 | -0.25 | 0 % | 0 % | 25 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 00–05 Uhr | 2434 | 26 % | +0.88 | +0.60 | 47 % | 1 % | 26 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06–11 Uhr | 2417 | 48 % | +0.75 | +0.00 | 15 % | 1 % | 35 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12–17 Uhr | 2435 | 58 % | +0.75 | +0.00 | 9 % | 1 % | 32 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18–23 Uhr | 2491 | 84 % | +0.31 | +0.00 | 3 % | 0 % | 13 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 00–05 Uhr | 4 | 50 % | +0.67 | +0.55 | 25 % | 0 % | 25 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 06–11 Uhr | 4 | 100 % | +0.12 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 12–17 Uhr | 7 | 71 % | +0.40 | +0.50 | 14 % | 0 % | 14 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 18–23 Uhr | 4 | 75 % | +0.40 | +0.50 | 25 % | 0 % | 0 % | zu wenige Daten |

### Einzelmeldungen nach geschätztem Extremwertzeitraum

| Element | Kontinent | Zeitraum | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | unvereinbar schon mit 6 h | 268 | 2 % | -3.83 | -3.10 | 96 % | 0 % | 2 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 12 h, nicht 24 h | 1488 | 45 % | -1.45 | -0.80 | 1 % | 3 % | 51 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 24 h | 7940 | 56 % | +0.23 | +0.00 | 36 % | 1 % | 8 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 6 h, nicht 12 h | 9 | 11 % | -2.04 | -2.80 | 11 % | 0 % | 78 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 12 h, nicht 24 h | 4 | 0 % | -3.65 | -3.65 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 24 h | 11 | 73 % | -0.05 | +0.00 | 18 % | 0 % | 9 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | unvereinbar schon mit 6 h | 2 | 0 % | +2.25 | +2.25 | 0 % | 50 % | 50 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | vereinbar mit 12 h, nicht 24 h | 784 | 35 % | +1.48 | +0.60 | 0 % | 2 % | 62 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | vereinbar mit 24 h | 8976 | 56 % | +0.60 | +0.00 | 20 % | 1 % | 23 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | vereinbar mit 6 h, nicht 12 h | 15 | 0 % | +2.67 | +2.20 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 12 h, nicht 24 h | 2 | 50 % | +0.80 | +0.80 | 0 % | 0 % | 50 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 24 h | 16 | 75 % | +0.34 | +0.50 | 19 % | 0 % | 6 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 6 h, nicht 12 h | 1 | 100 % | +0.50 | +0.50 | 0 % | 0 % | 0 % | zu wenige Daten |

### Einzelmeldungen nach Abstand zur vorigen Meldung derselben Gruppe

| Element | Kontinent | Abstand | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 12 h | 1 | 100 % | +0.00 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | 24 h | 13 | 62 % | -0.78 | +0.00 | 8 % | 0 % | 31 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | 3 h | 48 | 94 % | +0.06 | +0.00 | 6 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | 6 h | 9570 | 52 % | -0.14 | +0.00 | 33 % | 1 % | 14 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | andere | 73 | 51 % | -0.96 | +0.00 | 10 % | 3 % | 37 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 12 h | 4 | 0 % | -3.65 | -3.65 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 24 h | 3 | 33 % | +0.20 | +0.10 | 67 % | 0 % | 0 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 6 h | 8 | 88 % | -0.14 | +0.00 | 0 % | 0 % | 12 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 12 h | 23 | 48 % | +1.16 | +0.60 | 4 % | 4 % | 44 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 24 h | 23 | 61 % | +0.61 | +0.00 | 4 % | 0 % | 35 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 3 h | 97 | 59 % | +0.98 | +0.10 | 19 % | 1 % | 22 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 6 h | 9619 | 54 % | +0.67 | +0.00 | 18 % | 1 % | 26 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | andere | 15 | 53 % | +0.33 | +0.00 | 20 % | 0 % | 27 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 24 h | 3 | 100 % | +0.03 | +0.20 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 6 h | 16 | 69 % | +0.47 | +0.50 | 19 % | 0 % | 12 % | zu wenige Daten |

### WMO-Blöcke, Produktion (ab 100 Stationstagen)

| Element | Block | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|
| tmax | 71 | 2178 | 53 % | +1.58 | +0.25 | 46 % | 0 % | 1 % | nicht erfüllt |
| tmax | 73 | 208 | 51 % | +1.81 | +0.50 | 48 % | 0 % | 0 % | nicht erfüllt |
| tmin | 71 | 2178 | 67 % | -0.68 | +0.00 | 22 % | 1 % | 10 % | nicht erfüllt |
| tmin | 73 | 208 | 56 % | -1.01 | +0.00 | 30 % | 0 % | 14 % | nicht erfüllt |

### WMO-Blöcke nach Meldestunde (ab 100 Meldungen)

| Element | Block | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | 71 | 00 UTC | 2171 | 74 % | -0.57 | +0.00 | 2 % | 2 % | 22 % | nicht erfüllt |
| tmax | 71 | 06 UTC | 2166 | 60 % | +0.43 | +0.00 | 40 % | 0 % | 0 % | nicht erfüllt |
| tmax | 71 | 12 UTC | 2145 | 15 % | +0.52 | +0.30 | 85 % | 0 % | 0 % | nicht erfüllt |
| tmax | 71 | 18 UTC | 2171 | 59 % | -0.97 | -0.30 | 5 % | 2 % | 33 % | nicht erfüllt |
| tmax | 73 | 00 UTC | 208 | 75 % | -0.57 | +0.00 | 0 % | 2 % | 22 % | nicht erfüllt |
| tmax | 73 | 06 UTC | 207 | 42 % | +0.67 | +0.00 | 58 % | 0 % | 0 % | nicht erfüllt |
| tmax | 73 | 12 UTC | 207 | 18 % | +0.74 | +0.50 | 82 % | 0 % | 0 % | nicht erfüllt |
| tmax | 73 | 18 UTC | 208 | 64 % | -0.84 | -0.10 | 3 % | 2 % | 30 % | nicht erfüllt |
| tmin | 71 | 00 UTC | 2171 | 66 % | +0.78 | +0.00 | 5 % | 1 % | 28 % | nicht erfüllt |
| tmin | 71 | 06 UTC | 2166 | 62 % | +0.04 | +0.00 | 38 % | 0 % | 0 % | nicht erfüllt |
| tmin | 71 | 12 UTC | 2168 | 40 % | +1.22 | +0.40 | 15 % | 2 % | 43 % | nicht erfüllt |
| tmin | 71 | 18 UTC | 2158 | 51 % | +0.55 | +0.00 | 15 % | 2 % | 32 % | nicht erfüllt |
| tmin | 73 | 00 UTC | 208 | 64 % | +0.92 | +0.00 | 8 % | 0 % | 28 % | nicht erfüllt |
| tmin | 73 | 06 UTC | 207 | 44 % | +0.00 | +0.00 | 56 % | 0 % | 0 % | nicht erfüllt |
| tmin | 73 | 12 UTC | 208 | 41 % | +1.35 | +0.35 | 14 % | 0 % | 45 % | nicht erfüllt |
| tmin | 73 | 18 UTC | 208 | 46 % | +0.85 | +0.00 | 14 % | 0 % | 40 % | nicht erfüllt |

Hinweis: Nationale Dienste grenzen den Klimatag teils anders ab als der Kalendertag in Ortszeit (etwa Beobachtungstermin am Morgen). Auch solche Unterschiede erscheinen hier als Abweichung zum Vortag.
