## Diagnose der SYNOP-Tageszuordnung (nur lesend)

Stand 2026-12-30 · Rohmeldungen im Archiv 2026-12-07 bis 2026-12-30 (24 UTC-Tage, lückenlos).
Ausgewertet: 25165 Stationstage an 819 Stationen (Ortstage 2026-12-08 bis 2026-12-23), 98635 einzelne Extremwertmeldungen.

Abweichung = SYNOP − nationaler GHCN-Wert desselben Ortstags. „= Vortag“ und „= Folgetag“: Wert weicht vom eigenen Tag ab, trifft aber den Nachbartag (±0,5 °C). Kriterien: ≥ 90 % innerhalb ±0,5 °C, mittlere Abweichung ≤ ±0,2 °C, ≥ 100 Stationstage.

Nachbildung der Produktion: 100.0 % von 19008 veröffentlichten Werten (2026-12-27, 2026-12-28, 2026-12-29) identisch.

### Referenzdaten je Kontinent (dieser Lauf)

| Kontinent | Stationen | mit unabhängigen Werten | Median letzter Tag | mit SSOD | GHCN-Quellen (Stationen) |
|---|---|---|---|---|---|
| Afrika | 316 | 0 | – | 51 | 2: 51 |
| Antarktis | 31 | 0 | – | 27 | 2: 27 |
| Asien | 1052 | 0 | – | 311 | 2: 311 |
| Europa | 462 | 0 | – | 94 | 2: 94 |
| Nord- und Mittelamerika | 932 | 806 | 2026-12-23 | 55 | C: 619, 1: 168, 2: 55, D: 9, d: 9, H: 3, R: 1 |
| Ozeanien, Südwestpazifik | 323 | 6 | 2026-12-23 | 43 | 2: 43, D: 3, 1: 2, H: 1 |
| Südamerika | 154 | 0 | – | 13 | 2: 13 |

### Überblick: Verfahren im Vergleich mit unabhängigen Referenzwerten

Nur die Produktion ist auf der Karte; alle anderen Zeilen sind Simulationen.

| Element | Kontinent | Verfahren | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | Produktion | 12489 | 52 % | +1.64 | +0.00 | 44 % | 0 % | 4 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 12490 | 70 % | +0.86 | +0.00 | 2 % | 11 % | 17 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 12491 | 87 % | +0.35 | +0.00 | 1 % | 4 % | 9 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 12487 | 92 % | +0.06 | +0.00 | 3 % | 0 % | 4 % | erfüllt |
| tmax | Ozeanien, Südwestpazifik | Produktion | 96 | 58 % | -0.37 | -0.10 | 12 % | 3 % | 27 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 96 | 49 % | -0.37 | -0.50 | 10 % | 12 % | 29 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 96 | 60 % | -0.40 | -0.15 | 8 % | 3 % | 28 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 96 | 48 % | -0.54 | -0.55 | 12 % | 4 % | 36 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | Produktion | 12484 | 63 % | -0.83 | +0.00 | 22 % | 1 % | 14 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 12487 | 72 % | -0.68 | +0.00 | 8 % | 4 % | 16 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 12484 | 63 % | -0.83 | +0.00 | 22 % | 1 % | 14 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 12487 | 94 % | -0.01 | +0.00 | 1 % | 1 % | 5 % | erfüllt |
| tmin | Ozeanien, Südwestpazifik | Produktion | 96 | 65 % | +0.24 | +0.00 | 8 % | 2 % | 25 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 96 | 64 % | +0.22 | +0.00 | 9 % | 2 % | 25 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 96 | 65 % | +0.24 | +0.00 | 8 % | 2 % | 25 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 96 | 50 % | +0.37 | +0.50 | 16 % | 5 % | 29 % | zu wenige Daten |

Verschlechterung bisher zuverlässiger Gruppen durch „typischer Eintrittszeitpunkt“: keine.

Verschlechterung bisher zuverlässiger Gruppen durch „Morgen-Höchstwert zum Vortag“: keine.

Verschlechterung bisher zuverlässiger Gruppen durch „gelernter Zeitraum je Meldestunde“: keine.

### Plausibilität mit SSOD (nicht unabhängig, keine Abnahme)

SSOD (GHCN-Quelle 2) leitet NOAA aus denselben SYNOP-Meldungen ab, mit eigener Tagesabgrenzung. Übereinstimmung zeigt nur, dass ein Verfahren dieselbe Zuordnung trifft wie NOAA, nicht dass der Wert stimmt. Wo es in Nordamerika beides gibt, lässt sich SSOD am unabhängigen Vergleich eichen.

| Element | Kontinent | Verfahren | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Afrika | Produktion | 557 | 19 % | +2.92 | +2.00 | 6 % | 8 % | 67 % |
| tmax | Afrika | abgeleitet | 173 | 72 % | +0.48 | +0.00 | 5 % | 4 % | 19 % |
| tmax | Afrika | typischer Eintrittszeitpunkt | 557 | 19 % | +2.64 | +2.00 | 8 % | 7 % | 66 % |
| tmax | Afrika | Morgen-Höchstwert zum Vortag | 557 | 21 % | +1.85 | +1.50 | 9 % | 7 % | 64 % |
| tmax | Afrika | gelernter Zeitraum je Meldestunde | 557 | 21 % | +1.89 | +1.60 | 8 % | 7 % | 64 % |
| tmax | Antarktis | Produktion | 284 | 51 % | +0.64 | +0.40 | 12 % | 5 % | 32 % |
| tmax | Antarktis | abgeleitet | 194 | 78 % | +0.01 | +0.00 | 6 % | 3 % | 12 % |
| tmax | Antarktis | typischer Eintrittszeitpunkt | 284 | 49 % | +0.64 | +0.50 | 11 % | 7 % | 33 % |
| tmax | Antarktis | Morgen-Höchstwert zum Vortag | 284 | 51 % | +0.60 | +0.50 | 10 % | 6 % | 33 % |
| tmax | Antarktis | gelernter Zeitraum je Meldestunde | 284 | 55 % | +0.51 | +0.40 | 9 % | 6 % | 31 % |
| tmax | Asien | Produktion | 3469 | 34 % | +1.17 | +0.90 | 10 % | 7 % | 49 % |
| tmax | Asien | abgeleitet | 2463 | 68 % | +0.47 | +0.00 | 5 % | 4 % | 24 % |
| tmax | Asien | typischer Eintrittszeitpunkt | 3469 | 34 % | +1.11 | +0.80 | 10 % | 8 % | 48 % |
| tmax | Asien | Morgen-Höchstwert zum Vortag | 3469 | 35 % | +1.12 | +0.80 | 10 % | 7 % | 48 % |
| tmax | Asien | gelernter Zeitraum je Meldestunde | 3404 | 36 % | +1.11 | +0.80 | 10 % | 7 % | 47 % |
| tmax | Europa | Produktion | 1086 | 62 % | +0.61 | +0.40 | 6 % | 6 % | 27 % |
| tmax | Europa | abgeleitet | 676 | 82 % | +0.17 | +0.00 | 3 % | 2 % | 14 % |
| tmax | Europa | typischer Eintrittszeitpunkt | 1086 | 61 % | +0.63 | +0.40 | 6 % | 6 % | 27 % |
| tmax | Europa | Morgen-Höchstwert zum Vortag | 1086 | 62 % | +0.61 | +0.30 | 6 % | 5 % | 26 % |
| tmax | Europa | gelernter Zeitraum je Meldestunde | 1086 | 63 % | +0.58 | +0.30 | 6 % | 5 % | 26 % |
| tmax | Nord- und Mittelamerika | Produktion | 146 | 43 % | +1.04 | +0.50 | 8 % | 5 % | 44 % |
| tmax | Nord- und Mittelamerika | abgeleitet | 127 | 54 % | -0.37 | -0.20 | 0 % | 4 % | 42 % |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 145 | 42 % | +0.56 | +0.10 | 2 % | 9 % | 47 % |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 144 | 50 % | +0.27 | +0.10 | 2 % | 4 % | 44 % |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 146 | 54 % | +0.05 | +0.00 | 2 % | 4 % | 40 % |
| tmax | Ozeanien, Südwestpazifik | Produktion | 401 | 32 % | +1.04 | +0.80 | 14 % | 7 % | 48 % |
| tmax | Ozeanien, Südwestpazifik | abgeleitet | 386 | 65 % | +0.14 | +0.00 | 10 % | 5 % | 21 % |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 404 | 30 % | +1.02 | +0.80 | 14 % | 7 % | 49 % |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 404 | 30 % | +1.02 | +0.80 | 14 % | 7 % | 49 % |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 404 | 30 % | +1.02 | +0.80 | 14 % | 7 % | 49 % |
| tmax | Südamerika | Produktion | 143 | 48 % | +0.77 | +0.60 | 7 % | 5 % | 40 % |
| tmax | Südamerika | abgeleitet | 106 | 71 % | -0.07 | +0.00 | 3 % | 2 % | 24 % |
| tmax | Südamerika | typischer Eintrittszeitpunkt | 143 | 46 % | +0.78 | +0.60 | 6 % | 6 % | 42 % |
| tmax | Südamerika | Morgen-Höchstwert zum Vortag | 143 | 45 % | +0.75 | +0.60 | 6 % | 6 % | 43 % |
| tmax | Südamerika | gelernter Zeitraum je Meldestunde | 143 | 46 % | +0.73 | +0.60 | 7 % | 5 % | 42 % |
| tmin | Afrika | Produktion | 558 | 44 % | -0.75 | -0.60 | 9 % | 6 % | 40 % |
| tmin | Afrika | abgeleitet | 173 | 59 % | -0.87 | -0.30 | 9 % | 6 % | 27 % |
| tmin | Afrika | typischer Eintrittszeitpunkt | 558 | 39 % | -0.95 | -0.70 | 10 % | 10 % | 41 % |
| tmin | Afrika | Morgen-Höchstwert zum Vortag | 558 | 44 % | -0.75 | -0.60 | 9 % | 6 % | 40 % |
| tmin | Afrika | gelernter Zeitraum je Meldestunde | 549 | 36 % | -0.39 | -0.40 | 10 % | 12 % | 42 % |
| tmin | Antarktis | Produktion | 283 | 50 % | -0.60 | -0.30 | 23 % | 5 % | 23 % |
| tmin | Antarktis | abgeleitet | 193 | 57 % | -0.15 | +0.00 | 26 % | 4 % | 13 % |
| tmin | Antarktis | typischer Eintrittszeitpunkt | 283 | 49 % | -0.62 | -0.40 | 22 % | 6 % | 22 % |
| tmin | Antarktis | Morgen-Höchstwert zum Vortag | 283 | 50 % | -0.60 | -0.30 | 23 % | 5 % | 23 % |
| tmin | Antarktis | gelernter Zeitraum je Meldestunde | 283 | 53 % | -0.48 | -0.20 | 21 % | 6 % | 20 % |
| tmin | Asien | Produktion | 3454 | 31 % | -0.86 | -0.50 | 17 % | 5 % | 47 % |
| tmin | Asien | abgeleitet | 2458 | 39 % | -0.30 | +0.00 | 24 % | 4 % | 33 % |
| tmin | Asien | typischer Eintrittszeitpunkt | 3454 | 31 % | -0.86 | -0.60 | 17 % | 5 % | 47 % |
| tmin | Asien | Morgen-Höchstwert zum Vortag | 3454 | 31 % | -0.86 | -0.50 | 17 % | 5 % | 47 % |
| tmin | Asien | gelernter Zeitraum je Meldestunde | 3321 | 32 % | -0.84 | -0.50 | 17 % | 5 % | 47 % |
| tmin | Europa | Produktion | 1081 | 58 % | -0.49 | -0.20 | 10 % | 3 % | 29 % |
| tmin | Europa | abgeleitet | 674 | 79 % | -0.05 | +0.00 | 5 % | 1 % | 15 % |
| tmin | Europa | typischer Eintrittszeitpunkt | 1081 | 58 % | -0.50 | -0.20 | 10 % | 3 % | 29 % |
| tmin | Europa | Morgen-Höchstwert zum Vortag | 1081 | 58 % | -0.49 | -0.20 | 10 % | 3 % | 29 % |
| tmin | Europa | gelernter Zeitraum je Meldestunde | 1081 | 58 % | -0.45 | -0.20 | 10 % | 2 % | 29 % |
| tmin | Nord- und Mittelamerika | Produktion | 146 | 47 % | -1.27 | -0.50 | 6 % | 4 % | 44 % |
| tmin | Nord- und Mittelamerika | abgeleitet | 127 | 48 % | -0.27 | +0.00 | 1 % | 4 % | 47 % |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 146 | 42 % | -1.24 | -0.60 | 3 % | 8 % | 46 % |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 146 | 47 % | -1.27 | -0.50 | 6 % | 4 % | 44 % |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 146 | 44 % | -1.01 | -0.45 | 4 % | 6 % | 46 % |
| tmin | Ozeanien, Südwestpazifik | Produktion | 408 | 35 % | -0.72 | -0.50 | 34 % | 5 % | 26 % |
| tmin | Ozeanien, Südwestpazifik | abgeleitet | 386 | 45 % | -0.21 | +0.00 | 35 % | 3 % | 17 % |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 408 | 35 % | -0.72 | -0.50 | 34 % | 5 % | 26 % |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 408 | 35 % | -0.72 | -0.50 | 34 % | 5 % | 26 % |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 406 | 35 % | -0.72 | -0.50 | 34 % | 5 % | 26 % |
| tmin | Südamerika | Produktion | 145 | 47 % | -1.00 | -0.60 | 11 % | 10 % | 32 % |
| tmin | Südamerika | abgeleitet | 106 | 61 % | -0.67 | -0.20 | 8 % | 8 % | 24 % |
| tmin | Südamerika | typischer Eintrittszeitpunkt | 145 | 47 % | -1.00 | -0.60 | 11 % | 10 % | 32 % |
| tmin | Südamerika | Morgen-Höchstwert zum Vortag | 145 | 47 % | -1.00 | -0.60 | 11 % | 10 % | 32 % |
| tmin | Südamerika | gelernter Zeitraum je Meldestunde | 145 | 57 % | -0.63 | -0.20 | 10 % | 7 % | 26 % |

SSOD, Einzelmeldungen nach Meldestunde (ab 100 Meldungen):

| Element | Kontinent | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Afrika | 00 UTC | 318 | 9 % | +2.52 | +2.25 | 6 % | 5 % | 80 % |
| tmax | Afrika | 12 UTC | 319 | 15 % | +1.80 | +1.80 | 7 % | 5 % | 73 % |
| tmax | Afrika | 18 UTC | 538 | 19 % | +1.86 | +1.60 | 9 % | 7 % | 65 % |
| tmax | Antarktis | 00 UTC | 114 | 40 % | +0.57 | +0.50 | 11 % | 10 % | 40 % |
| tmax | Antarktis | 12 UTC | 149 | 37 % | +0.34 | +0.40 | 15 % | 8 % | 40 % |
| tmax | Asien | 01 UTC | 152 | 45 % | +0.55 | +0.40 | 36 % | 1 % | 18 % |
| tmax | Asien | 02 UTC | 151 | 44 % | +0.55 | +0.40 | 36 % | 1 % | 18 % |
| tmax | Asien | 03 UTC | 342 | 25 % | +1.01 | +1.00 | 16 % | 7 % | 52 % |
| tmax | Asien | 04 UTC | 153 | 46 % | +0.57 | +0.50 | 34 % | 1 % | 18 % |
| tmax | Asien | 05 UTC | 152 | 49 % | +0.61 | +0.50 | 32 % | 2 % | 17 % |
| tmax | Asien | 07 UTC | 154 | 54 % | +0.67 | +0.40 | 26 % | 3 % | 18 % |
| tmax | Asien | 08 UTC | 144 | 59 % | +0.60 | +0.50 | 22 % | 4 % | 16 % |
| tmax | Asien | 10 UTC | 152 | 68 % | +0.49 | +0.40 | 9 % | 7 % | 16 % |
| tmax | Asien | 11 UTC | 151 | 70 % | +0.47 | +0.40 | 9 % | 6 % | 16 % |
| tmax | Asien | 12 UTC | 2178 | 33 % | +1.12 | +0.90 | 10 % | 8 % | 48 % |
| tmax | Asien | 13 UTC | 151 | 70 % | +0.47 | +0.40 | 9 % | 6 % | 16 % |
| tmax | Asien | 14 UTC | 150 | 69 % | +0.47 | +0.40 | 9 % | 6 % | 16 % |
| tmax | Asien | 15 UTC | 181 | 38 % | +0.99 | +0.70 | 7 % | 6 % | 50 % |
| tmax | Asien | 16 UTC | 152 | 70 % | +0.46 | +0.40 | 9 % | 6 % | 16 % |
| tmax | Asien | 17 UTC | 151 | 64 % | +0.49 | +0.40 | 16 % | 4 % | 17 % |
| tmax | Asien | 18 UTC | 1109 | 40 % | +0.92 | +0.70 | 7 % | 5 % | 48 % |
| tmax | Asien | 19 UTC | 151 | 44 % | +0.57 | +0.50 | 37 % | 1 % | 18 % |
| tmax | Asien | 20 UTC | 151 | 44 % | +0.57 | +0.50 | 37 % | 1 % | 18 % |
| tmax | Asien | 22 UTC | 150 | 43 % | +0.60 | +0.50 | 37 % | 1 % | 18 % |
| tmax | Asien | 23 UTC | 151 | 44 % | +0.60 | +0.50 | 37 % | 1 % | 18 % |
| tmax | Europa | 06 UTC | 128 | 21 % | -1.84 | -1.40 | 16 % | 7 % | 56 % |
| tmax | Europa | 18 UTC | 1033 | 59 % | +0.42 | +0.30 | 5 % | 6 % | 30 % |
| tmax | Ozeanien, Südwestpazifik | 12 UTC | 256 | 34 % | +1.12 | +0.80 | 12 % | 7 % | 47 % |
| tmax | Südamerika | 00 UTC | 142 | 46 % | +0.71 | +0.60 | 6 % | 5 % | 42 % |
| tmin | Afrika | 00 UTC | 319 | 32 % | +0.96 | +0.80 | 13 % | 7 % | 49 % |
| tmin | Afrika | 06 UTC | 540 | 42 % | -0.66 | -0.55 | 9 % | 6 % | 43 % |
| tmin | Afrika | 12 UTC | 319 | 47 % | -0.10 | -0.40 | 8 % | 5 % | 41 % |
| tmin | Afrika | 18 UTC | 320 | 8 % | +5.13 | +4.30 | 2 % | 2 % | 88 % |
| tmin | Antarktis | 00 UTC | 157 | 37 % | -0.36 | -0.10 | 22 % | 8 % | 33 % |
| tmin | Antarktis | 12 UTC | 102 | 59 % | -0.50 | -0.40 | 11 % | 5 % | 26 % |
| tmin | Asien | 00 UTC | 1528 | 23 % | -0.23 | -0.20 | 34 % | 4 % | 39 % |
| tmin | Asien | 01 UTC | 152 | 66 % | -0.05 | -0.20 | 26 % | 3 % | 5 % |
| tmin | Asien | 02 UTC | 151 | 67 % | -0.02 | -0.20 | 24 % | 3 % | 7 % |
| tmin | Asien | 03 UTC | 908 | 19 % | -0.99 | -1.20 | 11 % | 6 % | 64 % |
| tmin | Asien | 04 UTC | 153 | 68 % | +0.03 | -0.20 | 24 % | 3 % | 5 % |
| tmin | Asien | 05 UTC | 152 | 68 % | +0.03 | -0.20 | 24 % | 3 % | 5 % |
| tmin | Asien | 06 UTC | 1122 | 37 % | -0.02 | -0.20 | 12 % | 4 % | 46 % |
| tmin | Asien | 07 UTC | 154 | 68 % | +0.02 | -0.20 | 25 % | 3 % | 5 % |
| tmin | Asien | 08 UTC | 144 | 67 % | +0.02 | -0.20 | 25 % | 3 % | 5 % |
| tmin | Asien | 10 UTC | 152 | 69 % | +0.03 | -0.20 | 24 % | 3 % | 5 % |
| tmin | Asien | 11 UTC | 151 | 69 % | +0.03 | -0.20 | 23 % | 3 % | 5 % |
| tmin | Asien | 13 UTC | 151 | 70 % | +0.04 | -0.20 | 23 % | 3 % | 5 % |
| tmin | Asien | 14 UTC | 150 | 70 % | +0.04 | -0.15 | 23 % | 3 % | 5 % |
| tmin | Asien | 16 UTC | 152 | 71 % | +0.01 | -0.20 | 22 % | 3 % | 4 % |
| tmin | Asien | 17 UTC | 151 | 68 % | +0.01 | -0.10 | 20 % | 3 % | 9 % |
| tmin | Asien | 19 UTC | 151 | 52 % | -0.10 | +0.00 | 31 % | 5 % | 12 % |
| tmin | Asien | 20 UTC | 151 | 54 % | -0.13 | -0.10 | 31 % | 3 % | 11 % |
| tmin | Asien | 22 UTC | 150 | 56 % | -0.25 | -0.20 | 35 % | 2 % | 7 % |
| tmin | Asien | 23 UTC | 151 | 56 % | -0.32 | -0.30 | 36 % | 2 % | 7 % |
| tmin | Europa | 03 UTC | 193 | 29 % | +0.23 | +0.10 | 27 % | 1 % | 43 % |
| tmin | Europa | 06 UTC | 1032 | 46 % | +0.04 | -0.20 | 14 % | 3 % | 37 % |
| tmin | Europa | 18 UTC | 131 | 44 % | +0.64 | +0.50 | 8 % | 2 % | 45 % |
| tmin | Nord- und Mittelamerika | 12 UTC | 116 | 52 % | +0.68 | +0.00 | 4 % | 2 % | 42 % |
| tmin | Ozeanien, Südwestpazifik | 00 UTC | 264 | 26 % | -0.66 | -0.70 | 39 % | 5 % | 30 % |
| tmin | Südamerika | 12 UTC | 142 | 46 % | -0.75 | -0.40 | 15 % | 8 % | 30 % |

### Ohne Referenz: gemeldete Extreme gegen die eigenen Terminwerte (alle Kontinente)

Abweichung = gemeldetes Extrem − aus den Terminwerten desselben Ortstags abgeleitetes Extrem (beim Maximum systematisch positiv, weil Termine die Spitze verfehlen). Vortags- bzw. Folgetagssignatur: Der gemeldete Wert liegt um mehr als 1 °C näher am abgeleiteten Extrem des Nachbartags als am eigenen Tag. Nur gemeldete Extreme; in Nordamerika mit dem GHCN-Vergleich oben abzugleichen.

| Element | Kontinent | Verfahren | Stationstage | mittlere Abw. | Median | ±1 °C | Vortagssignatur | Folgetagssignatur |
|---|---|---|---|---|---|---|---|---|
| tmax | Afrika | Produktion | 2777 | +0.85 | +0.60 | 74 % | 5 % | 5 % |
| tmax | Afrika | typischer Eintrittszeitpunkt | 2764 | +0.83 | +0.60 | 74 % | 4 % | 6 % |
| tmax | Afrika | Morgen-Höchstwert zum Vortag | 2763 | +0.80 | +0.60 | 75 % | 4 % | 5 % |
| tmax | Afrika | gelernter Zeitraum je Meldestunde | 2758 | +0.80 | +0.60 | 75 % | 4 % | 5 % |
| tmax | Antarktis | Produktion | 213 | +0.98 | +0.70 | 68 % | 10 % | 5 % |
| tmax | Antarktis | typischer Eintrittszeitpunkt | 210 | +1.08 | +0.90 | 60 % | 8 % | 10 % |
| tmax | Antarktis | Morgen-Höchstwert zum Vortag | 213 | +0.96 | +0.70 | 66 % | 6 % | 8 % |
| tmax | Antarktis | gelernter Zeitraum je Meldestunde | 213 | +0.84 | +0.60 | 74 % | 6 % | 4 % |
| tmax | Asien | Produktion | 17304 | +0.60 | +0.40 | 82 % | 4 % | 3 % |
| tmax | Asien | typischer Eintrittszeitpunkt | 17301 | +0.55 | +0.30 | 84 % | 2 % | 3 % |
| tmax | Asien | Morgen-Höchstwert zum Vortag | 17302 | +0.55 | +0.30 | 84 % | 3 % | 2 % |
| tmax | Asien | gelernter Zeitraum je Meldestunde | 17282 | +0.52 | +0.30 | 85 % | 2 % | 2 % |
| tmax | Europa | Produktion | 7691 | +0.23 | +0.10 | 95 % | 1 % | 0 % |
| tmax | Europa | typischer Eintrittszeitpunkt | 7692 | +0.26 | +0.10 | 94 % | 1 % | 2 % |
| tmax | Europa | Morgen-Höchstwert zum Vortag | 7692 | +0.24 | +0.10 | 95 % | 1 % | 1 % |
| tmax | Europa | gelernter Zeitraum je Meldestunde | 7691 | +0.22 | +0.10 | 96 % | 0 % | 0 % |
| tmax | Nord- und Mittelamerika | Produktion | 18675 | +2.22 | +1.10 | 50 % | 37 % | 14 % |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 18652 | +1.48 | +0.70 | 58 % | 9 % | 22 % |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 18656 | +0.98 | +0.60 | 70 % | 5 % | 9 % |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 18616 | +0.68 | +0.40 | 81 % | 4 % | 3 % |
| tmax | Ozeanien, Südwestpazifik | Produktion | 5099 | +0.89 | +0.70 | 72 % | 4 % | 3 % |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 5098 | +0.88 | +0.70 | 73 % | 3 % | 3 % |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 5098 | +0.87 | +0.70 | 73 % | 3 % | 3 % |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 5098 | +0.87 | +0.70 | 73 % | 3 % | 3 % |
| tmax | Südamerika | Produktion | 1704 | +0.84 | +0.60 | 72 % | 5 % | 5 % |
| tmax | Südamerika | typischer Eintrittszeitpunkt | 1704 | +0.82 | +0.60 | 72 % | 4 % | 5 % |
| tmax | Südamerika | Morgen-Höchstwert zum Vortag | 1704 | +0.75 | +0.60 | 75 % | 4 % | 4 % |
| tmax | Südamerika | gelernter Zeitraum je Meldestunde | 1704 | +0.79 | +0.60 | 73 % | 4 % | 4 % |
| tmin | Afrika | Produktion | 2803 | -0.58 | -0.30 | 84 % | 4 % | 3 % |
| tmin | Afrika | typischer Eintrittszeitpunkt | 2804 | -0.61 | -0.30 | 83 % | 4 % | 4 % |
| tmin | Afrika | Morgen-Höchstwert zum Vortag | 2803 | -0.58 | -0.30 | 84 % | 4 % | 3 % |
| tmin | Afrika | gelernter Zeitraum je Meldestunde | 2778 | -0.54 | -0.20 | 85 % | 3 % | 3 % |
| tmin | Antarktis | Produktion | 216 | -0.73 | -0.50 | 70 % | 6 % | 4 % |
| tmin | Antarktis | typischer Eintrittszeitpunkt | 217 | -0.77 | -0.60 | 67 % | 6 % | 7 % |
| tmin | Antarktis | Morgen-Höchstwert zum Vortag | 216 | -0.73 | -0.50 | 70 % | 6 % | 4 % |
| tmin | Antarktis | gelernter Zeitraum je Meldestunde | 217 | -0.56 | -0.30 | 78 % | 5 % | 6 % |
| tmin | Asien | Produktion | 17335 | -0.76 | -0.40 | 77 % | 6 % | 3 % |
| tmin | Asien | typischer Eintrittszeitpunkt | 17334 | -0.77 | -0.40 | 76 % | 6 % | 4 % |
| tmin | Asien | Morgen-Höchstwert zum Vortag | 17335 | -0.76 | -0.40 | 77 % | 6 % | 3 % |
| tmin | Asien | gelernter Zeitraum je Meldestunde | 17292 | -0.73 | -0.40 | 77 % | 5 % | 3 % |
| tmin | Europa | Produktion | 7693 | -0.50 | -0.10 | 84 % | 5 % | 2 % |
| tmin | Europa | typischer Eintrittszeitpunkt | 7693 | -0.51 | -0.10 | 84 % | 5 % | 2 % |
| tmin | Europa | Morgen-Höchstwert zum Vortag | 7693 | -0.50 | -0.10 | 84 % | 5 % | 2 % |
| tmin | Europa | gelernter Zeitraum je Meldestunde | 7693 | -0.48 | -0.10 | 85 % | 5 % | 2 % |
| tmin | Nord- und Mittelamerika | Produktion | 18567 | -1.76 | -0.90 | 55 % | 24 % | 12 % |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 18563 | -1.56 | -1.10 | 49 % | 15 % | 15 % |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 18567 | -1.76 | -0.90 | 55 % | 24 % | 12 % |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 18556 | -0.90 | -0.60 | 68 % | 5 % | 6 % |
| tmin | Ozeanien, Südwestpazifik | Produktion | 5132 | -0.40 | -0.20 | 90 % | 2 % | 1 % |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 5132 | -0.40 | -0.20 | 90 % | 2 % | 1 % |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 5132 | -0.40 | -0.20 | 90 % | 2 % | 1 % |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 5005 | -0.39 | -0.20 | 91 % | 2 % | 1 % |
| tmin | Südamerika | Produktion | 1729 | -0.48 | -0.30 | 87 % | 3 % | 2 % |
| tmin | Südamerika | typischer Eintrittszeitpunkt | 1729 | -0.48 | -0.30 | 87 % | 3 % | 2 % |
| tmin | Südamerika | Morgen-Höchstwert zum Vortag | 1729 | -0.48 | -0.30 | 87 % | 3 % | 2 % |
| tmin | Südamerika | gelernter Zeitraum je Meldestunde | 1711 | -0.21 | +0.00 | 94 % | 2 % | 1 % |

### Produktion: gemeldete und abgeleitete Extreme

| Element | Kontinent | Quelle | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | derived | 65 | 58 % | -0.54 | -0.50 | 3 % | 6 % | 32 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | reported | 12424 | 52 % | +1.65 | +0.00 | 44 % | 0 % | 4 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | derived | 51 | 28 % | -0.73 | -0.60 | 16 % | 6 % | 51 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | reported | 45 | 93 % | +0.04 | +0.00 | 7 % | 0 % | 0 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | derived | 69 | 32 % | +0.97 | +0.70 | 7 % | 4 % | 56 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | reported | 12415 | 63 % | -0.84 | +0.00 | 22 % | 1 % | 14 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | derived | 51 | 41 % | +0.52 | +0.60 | 14 % | 4 % | 41 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | reported | 45 | 91 % | -0.08 | +0.00 | 2 % | 0 % | 7 % | zu wenige Daten |

### Produktion nach GHCN-Quelle

Quellkennung des nationalen Werts laut GHCN-Daily (z. B. E = ECA&D, C = Kanada, a = Australien, 1/W = USA).

| Element | Kontinent | GHCN-Quelle | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 1 | 2516 | 57 % | +1.55 | +0.00 | 39 % | 0 % | 4 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | C | 9680 | 50 % | +1.70 | +0.20 | 46 % | 0 % | 4 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | D | 137 | 78 % | +0.32 | +0.00 | 11 % | 1 % | 10 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | H | 46 | 63 % | +0.64 | +0.00 | 9 % | 4 % | 24 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | R | 16 | 50 % | +2.08 | +0.95 | 50 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | d | 94 | 67 % | +0.88 | +0.00 | 16 % | 0 % | 17 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 1 | 31 | 58 % | -0.24 | +0.00 | 16 % | 3 % | 23 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | D | 48 | 56 % | -0.56 | -0.50 | 6 % | 4 % | 33 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | H | 17 | 65 % | -0.09 | -0.10 | 18 % | 0 % | 18 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 1 | 2512 | 68 % | -0.60 | +0.00 | 15 % | 1 % | 17 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | C | 9680 | 62 % | -0.89 | +0.00 | 24 % | 1 % | 13 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | D | 136 | 64 % | -0.86 | +0.00 | 24 % | 1 % | 12 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | H | 46 | 37 % | -0.33 | +0.00 | 13 % | 0 % | 50 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | R | 16 | 75 % | -0.14 | -0.10 | 0 % | 0 % | 25 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | d | 94 | 60 % | -1.14 | +0.00 | 17 % | 2 % | 21 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 1 | 31 | 68 % | +0.35 | +0.00 | 6 % | 3 % | 23 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | D | 48 | 60 % | +0.34 | +0.00 | 8 % | 0 % | 31 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | H | 17 | 71 % | -0.25 | -0.10 | 12 % | 6 % | 12 % | zu wenige Daten |

### Nur aus Terminwerten abgeleitet

Alle Stationstage mit genügend Terminwerten, ohne gemeldete Extreme.

| Element | Kontinent | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 12335 | 58 % | -0.61 | -0.50 | 5 % | 4 % | 33 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 82 | 26 % | -0.85 | -0.60 | 13 % | 6 % | 55 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 12333 | 47 % | +0.86 | +0.60 | 6 % | 4 % | 42 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 82 | 39 % | +0.62 | +0.60 | 16 % | 6 % | 39 % | zu wenige Daten |

### Einzelmeldungen nach Meldestunde

Jede gemeldete Extremwertgruppe einzeln, zugeordnet wie in der Produktion zum Ortsdatum ihres Meldezeitpunkts.

| Element | Kontinent | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00 UTC | 12153 | 72 % | -0.62 | +0.00 | 2 % | 2 % | 25 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 12340 | 50 % | -0.42 | +0.00 | 34 % | 1 % | 14 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 09 UTC | 259 | 93 % | +0.00 | +0.00 | 5 % | 0 % | 1 % | erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 11994 | 13 % | +0.29 | +0.10 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 12293 | 49 % | -1.38 | -0.60 | 6 % | 3 % | 42 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 00 UTC | 30 | 97 % | -0.04 | +0.00 | 0 % | 0 % | 3 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 06 UTC | 31 | 58 % | -0.46 | -0.50 | 10 % | 3 % | 29 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 12 UTC | 14 | 50 % | -0.18 | -0.35 | 43 % | 0 % | 7 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 18 UTC | 31 | 0 % | -4.05 | -3.90 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 00 UTC | 12180 | 63 % | +0.91 | +0.00 | 5 % | 2 % | 31 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 12339 | 55 % | +0.13 | +0.00 | 38 % | 1 % | 6 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 09 UTC | 260 | 93 % | +0.09 | +0.10 | 5 % | 0 % | 2 % | erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 12324 | 37 % | +1.35 | +0.50 | 15 % | 2 % | 46 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 12250 | 46 % | +0.68 | +0.00 | 13 % | 2 % | 38 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 00 UTC | 44 | 46 % | +0.50 | +0.55 | 20 % | 9 % | 25 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 06 UTC | 31 | 42 % | +0.77 | +0.60 | 26 % | 13 % | 19 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 12 UTC | 31 | 39 % | +0.82 | +0.60 | 29 % | 13 % | 19 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 18 UTC | 31 | 94 % | +0.02 | +0.00 | 0 % | 0 % | 6 % | zu wenige Daten |

### Einzelmeldungen nach gelerntem Zeitraum (ab 100 Meldungen)

Zeitraum je Station und Meldestunde aus den Terminwerten des Archivs (Grundlage von „gelernter Zeitraum“).

| Element | Kontinent | Meldestunde | Zeitraum | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00 UTC | 12 h | 6749 | 64 % | -0.82 | +0.00 | 2 % | 2 % | 31 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 00 UTC | 18 h | 4337 | 78 % | -0.42 | +0.00 | 1 % | 2 % | 19 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 00 UTC | 24 h | 1067 | 90 % | -0.15 | +0.00 | 1 % | 1 % | 8 % | erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 12 h | 134 | 54 % | -0.22 | +0.00 | 10 % | 5 % | 31 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 24 h | 9785 | 60 % | +0.11 | +0.00 | 40 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 6 h | 2420 | 14 % | -2.56 | -2.30 | 12 % | 4 % | 70 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 09 UTC | 24 h | 259 | 93 % | +0.00 | +0.00 | 5 % | 0 % | 1 % | erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 24 h | 3157 | 13 % | +0.22 | +0.00 | 86 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 3 h | 635 | 13 % | +0.47 | +0.10 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | nicht bestimmbar | 8143 | 13 % | +0.31 | +0.20 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 12 h | 10868 | 49 % | -1.41 | -0.60 | 6 % | 3 % | 42 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 18 h | 1383 | 48 % | -1.16 | -0.60 | 7 % | 3 % | 41 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 18 h | 7557 | 65 % | +0.89 | +0.00 | 4 % | 1 % | 30 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 24 h | 3736 | 65 % | +0.83 | +0.00 | 4 % | 1 % | 30 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 6 h | 858 | 35 % | +1.39 | +0.70 | 10 % | 6 % | 49 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 12 h | 723 | 48 % | +0.60 | +0.50 | 8 % | 6 % | 37 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 24 h | 11530 | 56 % | +0.10 | +0.00 | 40 % | 0 % | 4 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 09 UTC | 24 h | 260 | 93 % | +0.09 | +0.10 | 5 % | 0 % | 2 % | erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 12 h | 4746 | 34 % | +1.37 | +0.50 | 18 % | 2 % | 47 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 18 h | 7395 | 39 % | +1.34 | +0.50 | 13 % | 3 % | 46 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 24 h | 183 | 53 % | +0.86 | +0.00 | 11 % | 0 % | 36 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 12 h | 495 | 40 % | +0.85 | +0.50 | 8 % | 2 % | 49 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 24 h | 10174 | 47 % | +0.58 | +0.00 | 15 % | 2 % | 36 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 6 h | 1571 | 44 % | +1.30 | +0.50 | 6 % | 3 % | 47 % | nicht erfüllt |

### Einzelmeldungen nach Ortszeit

| Element | Kontinent | Ortszeit | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00–05 Uhr | 12033 | 13 % | +0.06 | +0.00 | 81 % | 0 % | 6 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06–11 Uhr | 12260 | 27 % | -0.93 | -0.70 | 43 % | 2 % | 28 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12–17 Uhr | 12207 | 67 % | -0.72 | +0.00 | 4 % | 2 % | 28 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18–23 Uhr | 12539 | 78 % | -0.53 | +0.00 | 2 % | 1 % | 19 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 00–05 Uhr | 14 | 50 % | -0.18 | -0.35 | 43 % | 0 % | 7 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 06–11 Uhr | 31 | 0 % | -4.05 | -3.90 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 12–17 Uhr | 30 | 97 % | -0.04 | +0.00 | 0 % | 0 % | 3 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 18–23 Uhr | 31 | 58 % | -0.46 | -0.50 | 10 % | 3 % | 29 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 00–05 Uhr | 12330 | 24 % | +0.91 | +0.60 | 45 % | 2 % | 28 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06–11 Uhr | 12261 | 46 % | +0.84 | +0.00 | 13 % | 2 % | 39 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12–17 Uhr | 12220 | 53 % | +0.89 | +0.00 | 9 % | 2 % | 36 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18–23 Uhr | 12542 | 79 % | +0.42 | +0.00 | 3 % | 1 % | 17 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 00–05 Uhr | 31 | 39 % | +0.82 | +0.60 | 29 % | 13 % | 19 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 06–11 Uhr | 31 | 94 % | +0.02 | +0.00 | 0 % | 0 % | 6 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 12–17 Uhr | 44 | 46 % | +0.50 | +0.55 | 20 % | 9 % | 25 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 18–23 Uhr | 31 | 42 % | +0.77 | +0.60 | 26 % | 13 % | 19 % | zu wenige Daten |

### Einzelmeldungen nach geschätztem Extremwertzeitraum

| Element | Kontinent | Zeitraum | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | nicht bestimmbar | 1 | 0 % | -4.00 | -4.00 | 100 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | unvereinbar schon mit 6 h | 1281 | 2 % | -4.48 | -3.90 | 95 % | 0 % | 3 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 12 h, nicht 24 h | 8127 | 40 % | -1.63 | -1.00 | 1 % | 5 % | 55 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 24 h | 37996 | 51 % | -0.03 | +0.00 | 38 % | 1 % | 11 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 6 h, nicht 12 h | 1634 | 3 % | -3.74 | -3.30 | 6 % | 4 % | 86 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 12 h, nicht 24 h | 31 | 0 % | -4.05 | -3.90 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 24 h | 74 | 73 % | -0.24 | +0.00 | 12 % | 1 % | 14 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 6 h, nicht 12 h | 1 | 0 % | -0.60 | -0.60 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | nicht bestimmbar | 1 | 100 % | +0.00 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | unvereinbar schon mit 6 h | 10 | 10 % | +1.31 | +0.35 | 10 % | 10 % | 70 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | vereinbar mit 12 h, nicht 24 h | 4624 | 38 % | +1.23 | +0.10 | 1 % | 3 % | 58 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | vereinbar mit 24 h | 44277 | 52 % | +0.69 | +0.00 | 20 % | 1 % | 27 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | vereinbar mit 6 h, nicht 12 h | 441 | 4 % | +2.62 | +2.20 | 9 % | 6 % | 81 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 12 h, nicht 24 h | 16 | 38 % | +1.16 | +1.10 | 19 % | 12 % | 31 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 24 h | 114 | 59 % | +0.39 | +0.35 | 18 % | 7 % | 17 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 6 h, nicht 12 h | 7 | 14 % | +1.17 | +1.10 | 43 % | 29 % | 14 % | zu wenige Daten |

### Einzelmeldungen nach Abstand zur vorigen Meldung derselben Gruppe

| Element | Kontinent | Abstand | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 12 h | 184 | 19 % | -2.05 | -1.70 | 16 % | 5 % | 60 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 24 h | 81 | 56 % | -0.62 | +0.00 | 31 % | 1 % | 12 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | 3 h | 253 | 93 % | +0.00 | +0.00 | 6 % | 0 % | 1 % | erfüllt |
| tmax | Nord- und Mittelamerika | 6 h | 48149 | 46 % | -0.53 | +0.00 | 32 % | 1 % | 20 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | andere | 372 | 43 % | -1.18 | +0.00 | 8 % | 2 % | 46 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 12 h | 32 | 3 % | -3.93 | -3.90 | 0 % | 0 % | 97 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 24 h | 14 | 50 % | -0.18 | -0.35 | 43 % | 0 % | 7 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 6 h | 60 | 77 % | -0.26 | +0.00 | 5 % | 2 % | 17 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 12 h | 231 | 43 % | +0.49 | +0.10 | 19 % | 4 % | 34 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 24 h | 99 | 54 % | +0.52 | +0.00 | 17 % | 0 % | 29 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 3 h | 509 | 57 % | +0.87 | +0.10 | 16 % | 1 % | 26 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 6 h | 48415 | 51 % | +0.76 | +0.00 | 18 % | 2 % | 30 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | andere | 99 | 46 % | +1.11 | +0.30 | 8 % | 1 % | 44 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 12 h | 1 | 100 % | +0.50 | +0.50 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 24 h | 14 | 71 % | -0.11 | -0.05 | 7 % | 0 % | 21 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 6 h | 122 | 52 % | +0.59 | +0.50 | 20 % | 10 % | 18 % | nicht erfüllt |

### WMO-Blöcke, Produktion (ab 100 Stationstagen)

| Element | Block | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|
| tmax | 70 | 289 | 75 % | +0.47 | +0.00 | 10 % | 0 % | 14 % | nicht erfüllt |
| tmax | 71 | 8863 | 50 % | +1.70 | +0.20 | 47 % | 0 % | 4 % | nicht erfüllt |
| tmax | 72 | 2473 | 57 % | +1.58 | +0.00 | 39 % | 0 % | 4 % | nicht erfüllt |
| tmax | 73 | 833 | 51 % | +1.65 | +0.10 | 44 % | 0 % | 5 % | nicht erfüllt |
| tmin | 70 | 288 | 64 % | -1.06 | +0.00 | 18 % | 1 % | 17 % | nicht erfüllt |
| tmin | 71 | 8863 | 63 % | -0.86 | +0.00 | 23 % | 1 % | 13 % | nicht erfüllt |
| tmin | 72 | 2469 | 67 % | -0.58 | +0.00 | 15 % | 1 % | 18 % | nicht erfüllt |
| tmin | 73 | 833 | 54 % | -1.18 | +0.00 | 30 % | 1 % | 16 % | nicht erfüllt |

### WMO-Blöcke nach Meldestunde (ab 100 Meldungen)

| Element | Block | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | 70 | 00 UTC | 232 | 58 % | -0.95 | -0.25 | 4 % | 4 % | 34 % | nicht erfüllt |
| tmax | 70 | 06 UTC | 281 | 56 % | -0.21 | +0.00 | 7 % | 3 % | 34 % | nicht erfüllt |
| tmax | 70 | 09 UTC | 259 | 93 % | +0.00 | +0.00 | 5 % | 0 % | 1 % | erfüllt |
| tmax | 70 | 18 UTC | 250 | 38 % | -1.52 | +0.00 | 8 % | 2 % | 52 % | nicht erfüllt |
| tmax | 71 | 00 UTC | 8811 | 67 % | -0.71 | +0.00 | 2 % | 2 % | 28 % | nicht erfüllt |
| tmax | 71 | 06 UTC | 8826 | 61 % | +0.11 | +0.00 | 39 % | 0 % | 0 % | nicht erfüllt |
| tmax | 71 | 12 UTC | 8718 | 13 % | +0.37 | +0.20 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | 71 | 18 UTC | 8811 | 55 % | -1.19 | -0.30 | 6 % | 2 % | 36 % | nicht erfüllt |
| tmax | 72 | 00 UTC | 2250 | 90 % | -0.20 | +0.00 | 0 % | 1 % | 9 % | nicht erfüllt |
| tmax | 72 | 06 UTC | 2374 | 14 % | -2.57 | -2.30 | 12 % | 4 % | 70 % | nicht erfüllt |
| tmax | 72 | 12 UTC | 2393 | 13 % | +0.04 | -0.50 | 86 % | 0 % | 1 % | nicht erfüllt |
| tmax | 72 | 18 UTC | 2372 | 21 % | -2.25 | -1.70 | 8 % | 5 % | 66 % | nicht erfüllt |
| tmax | 73 | 00 UTC | 833 | 70 % | -0.70 | +0.00 | 2 % | 2 % | 26 % | nicht erfüllt |
| tmax | 73 | 06 UTC | 829 | 42 % | +0.12 | +0.00 | 58 % | 0 % | 0 % | nicht erfüllt |
| tmax | 73 | 12 UTC | 827 | 13 % | +0.22 | +0.10 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | 73 | 18 UTC | 833 | 61 % | -0.96 | -0.20 | 5 % | 2 % | 31 % | nicht erfüllt |
| tmin | 70 | 00 UTC | 260 | 38 % | +1.18 | +0.50 | 10 % | 2 % | 50 % | nicht erfüllt |
| tmin | 70 | 06 UTC | 281 | 47 % | +0.45 | +0.00 | 8 % | 2 % | 43 % | nicht erfüllt |
| tmin | 70 | 09 UTC | 260 | 93 % | +0.09 | +0.10 | 5 % | 0 % | 2 % | erfüllt |
| tmin | 70 | 12 UTC | 284 | 22 % | +1.69 | +0.60 | 26 % | 1 % | 52 % | nicht erfüllt |
| tmin | 70 | 18 UTC | 250 | 24 % | +0.60 | +0.50 | 16 % | 2 % | 58 % | nicht erfüllt |
| tmin | 71 | 00 UTC | 8811 | 67 % | +0.85 | +0.00 | 4 % | 1 % | 28 % | nicht erfüllt |
| tmin | 71 | 06 UTC | 8825 | 61 % | +0.08 | +0.00 | 39 % | 0 % | 0 % | nicht erfüllt |
| tmin | 71 | 12 UTC | 8794 | 35 % | +1.38 | +0.50 | 16 % | 2 % | 46 % | nicht erfüllt |
| tmin | 71 | 18 UTC | 8765 | 46 % | +0.55 | +0.00 | 15 % | 2 % | 36 % | nicht erfüllt |
| tmin | 72 | 00 UTC | 2249 | 46 % | +1.12 | +0.60 | 6 % | 4 % | 44 % | nicht erfüllt |
| tmin | 72 | 06 UTC | 2374 | 39 % | +0.33 | +0.10 | 32 % | 4 % | 26 % | nicht erfüllt |
| tmin | 72 | 12 UTC | 2385 | 44 % | +1.18 | +0.50 | 9 % | 3 % | 44 % | nicht erfüllt |
| tmin | 72 | 18 UTC | 2374 | 51 % | +1.14 | +0.00 | 5 % | 2 % | 42 % | nicht erfüllt |
| tmin | 73 | 00 UTC | 833 | 65 % | +0.92 | +0.00 | 5 % | 1 % | 29 % | nicht erfüllt |
| tmin | 73 | 06 UTC | 829 | 42 % | +0.01 | +0.00 | 58 % | 0 % | 0 % | nicht erfüllt |
| tmin | 73 | 12 UTC | 833 | 36 % | +1.42 | +0.40 | 16 % | 1 % | 48 % | nicht erfüllt |
| tmin | 73 | 18 UTC | 832 | 43 % | +0.74 | +0.00 | 14 % | 1 % | 41 % | nicht erfüllt |

Hinweis: Nationale Dienste grenzen den Klimatag teils anders ab als der Kalendertag in Ortszeit (etwa Beobachtungstermin am Morgen). Auch solche Unterschiede erscheinen hier als Abweichung zum Vortag.
