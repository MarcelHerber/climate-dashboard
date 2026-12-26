## Diagnose der SYNOP-Tageszuordnung (nur lesend)

Stand 2026-12-26 · Rohmeldungen im Archiv 2026-12-07 bis 2026-12-26 (20 UTC-Tage, lückenlos).
Ausgewertet: 19282 Stationstage an 816 Stationen (Ortstage 2026-12-08 bis 2026-12-20), 75598 einzelne Extremwertmeldungen.

Abweichung = SYNOP − nationaler GHCN-Wert desselben Ortstags. „= Vortag“ und „= Folgetag“: Wert weicht vom eigenen Tag ab, trifft aber den Nachbartag (±0,5 °C). Kriterien: ≥ 90 % innerhalb ±0,5 °C, mittlere Abweichung ≤ ±0,2 °C, ≥ 100 Stationstage.

Nachbildung der Produktion: 100.0 % von 18720 veröffentlichten Werten (2026-12-23, 2026-12-24, 2026-12-25) identisch.

### Referenzdaten je Kontinent (dieser Lauf)

| Kontinent | Stationen | mit unabhängigen Werten | Median letzter Tag | mit SSOD | GHCN-Quellen (Stationen) |
|---|---|---|---|---|---|
| Afrika | 270 | 0 | – | 25 | 2: 25 |
| Antarktis | 29 | 0 | – | 26 | 2: 26 |
| Asien | 1054 | 0 | – | 309 | 2: 309 |
| Europa | 462 | 0 | – | 94 | 2: 94 |
| Nord- und Mittelamerika | 932 | 805 | 2026-12-20 | 51 | C: 619, 1: 167, 2: 51, D: 9, d: 6, H: 3, R: 1 |
| Ozeanien, Südwestpazifik | 324 | 6 | 2026-12-20 | 43 | 2: 43, D: 3, 1: 2, H: 1 |
| Südamerika | 151 | 0 | – | 13 | 2: 13 |

### Überblick: Verfahren im Vergleich mit unabhängigen Referenzwerten

Nur die Produktion ist auf der Karte; alle anderen Zeilen sind Simulationen.

| Element | Kontinent | Verfahren | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | Produktion | 9570 | 52 % | +1.77 | +0.10 | 45 % | 0 % | 3 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 9569 | 72 % | +0.76 | +0.00 | 2 % | 12 % | 14 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 9570 | 87 % | +0.34 | +0.00 | 1 % | 4 % | 8 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 9566 | 90 % | +0.30 | +0.00 | 8 % | 0 % | 2 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | Produktion | 73 | 57 % | -0.35 | -0.10 | 12 % | 3 % | 27 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 73 | 51 % | -0.37 | -0.50 | 8 % | 11 % | 30 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 73 | 60 % | -0.39 | -0.10 | 8 % | 3 % | 29 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 73 | 49 % | -0.52 | -0.50 | 10 % | 4 % | 37 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | Produktion | 9566 | 63 % | -0.83 | +0.00 | 22 % | 1 % | 14 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 9567 | 72 % | -0.71 | +0.00 | 8 % | 4 % | 16 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 9566 | 63 % | -0.83 | +0.00 | 22 % | 1 % | 14 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 9567 | 95 % | -0.02 | +0.00 | 1 % | 0 % | 4 % | erfüllt |
| tmin | Ozeanien, Südwestpazifik | Produktion | 73 | 63 % | +0.27 | +0.00 | 8 % | 1 % | 27 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 73 | 63 % | +0.26 | +0.00 | 8 % | 1 % | 27 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 73 | 63 % | +0.27 | +0.00 | 8 % | 1 % | 27 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 73 | 52 % | +0.38 | +0.50 | 14 % | 3 % | 32 % | zu wenige Daten |

Verschlechterung bisher zuverlässiger Gruppen durch „typischer Eintrittszeitpunkt“: keine.

Verschlechterung bisher zuverlässiger Gruppen durch „Morgen-Höchstwert zum Vortag“: keine.

Verschlechterung bisher zuverlässiger Gruppen durch „gelernter Zeitraum je Meldestunde“: keine.

### Plausibilität mit SSOD (nicht unabhängig, keine Abnahme)

SSOD (GHCN-Quelle 2) leitet NOAA aus denselben SYNOP-Meldungen ab, mit eigener Tagesabgrenzung. Übereinstimmung zeigt nur, dass ein Verfahren dieselbe Zuordnung trifft wie NOAA, nicht dass der Wert stimmt. Wo es in Nordamerika beides gibt, lässt sich SSOD am unabhängigen Vergleich eichen.

| Element | Kontinent | Verfahren | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Afrika | Produktion | 408 | 19 % | +2.88 | +2.00 | 7 % | 8 % | 66 % |
| tmax | Afrika | abgeleitet | 127 | 70 % | +0.51 | +0.00 | 6 % | 2 % | 21 % |
| tmax | Afrika | typischer Eintrittszeitpunkt | 408 | 19 % | +2.70 | +2.10 | 9 % | 6 % | 66 % |
| tmax | Afrika | Morgen-Höchstwert zum Vortag | 408 | 21 % | +1.85 | +1.60 | 9 % | 7 % | 64 % |
| tmax | Afrika | gelernter Zeitraum je Meldestunde | 408 | 21 % | +1.89 | +1.60 | 9 % | 7 % | 64 % |
| tmax | Antarktis | Produktion | 204 | 52 % | +0.58 | +0.40 | 9 % | 5 % | 33 % |
| tmax | Antarktis | abgeleitet | 138 | 81 % | +0.03 | +0.00 | 6 % | 1 % | 12 % |
| tmax | Antarktis | typischer Eintrittszeitpunkt | 204 | 50 % | +0.60 | +0.50 | 10 % | 7 % | 34 % |
| tmax | Antarktis | Morgen-Höchstwert zum Vortag | 204 | 52 % | +0.56 | +0.50 | 9 % | 7 % | 33 % |
| tmax | Antarktis | gelernter Zeitraum je Meldestunde | 204 | 56 % | +0.44 | +0.40 | 7 % | 6 % | 31 % |
| tmax | Asien | Produktion | 2582 | 32 % | +1.22 | +0.90 | 11 % | 7 % | 50 % |
| tmax | Asien | abgeleitet | 1834 | 66 % | +0.53 | +0.00 | 6 % | 4 % | 24 % |
| tmax | Asien | typischer Eintrittszeitpunkt | 2582 | 33 % | +1.16 | +0.85 | 10 % | 7 % | 49 % |
| tmax | Asien | Morgen-Höchstwert zum Vortag | 2582 | 34 % | +1.17 | +0.90 | 10 % | 7 % | 49 % |
| tmax | Asien | gelernter Zeitraum je Meldestunde | 2461 | 34 % | +1.17 | +0.90 | 10 % | 7 % | 49 % |
| tmax | Europa | Produktion | 813 | 60 % | +0.65 | +0.40 | 7 % | 6 % | 27 % |
| tmax | Europa | abgeleitet | 506 | 80 % | +0.20 | +0.00 | 3 % | 1 % | 15 % |
| tmax | Europa | typischer Eintrittszeitpunkt | 813 | 59 % | +0.67 | +0.40 | 7 % | 6 % | 27 % |
| tmax | Europa | Morgen-Höchstwert zum Vortag | 813 | 60 % | +0.64 | +0.40 | 7 % | 6 % | 26 % |
| tmax | Europa | gelernter Zeitraum je Meldestunde | 813 | 61 % | +0.62 | +0.40 | 7 % | 6 % | 26 % |
| tmax | Nord- und Mittelamerika | Produktion | 107 | 43 % | +1.10 | +0.50 | 9 % | 5 % | 43 % |
| tmax | Nord- und Mittelamerika | abgeleitet | 104 | 54 % | -0.38 | -0.20 | 0 % | 5 % | 41 % |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 107 | 43 % | +0.62 | +0.00 | 1 % | 9 % | 47 % |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 106 | 51 % | +0.28 | +0.00 | 1 % | 5 % | 43 % |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 107 | 53 % | +0.06 | +0.00 | 1 % | 5 % | 41 % |
| tmax | Ozeanien, Südwestpazifik | Produktion | 278 | 34 % | +1.04 | +0.80 | 16 % | 6 % | 45 % |
| tmax | Ozeanien, Südwestpazifik | abgeleitet | 265 | 62 % | +0.17 | +0.00 | 11 % | 4 % | 22 % |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 281 | 31 % | +1.02 | +0.80 | 16 % | 7 % | 46 % |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 281 | 31 % | +1.02 | +0.80 | 16 % | 7 % | 46 % |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 281 | 31 % | +1.02 | +0.80 | 16 % | 7 % | 46 % |
| tmax | Südamerika | Produktion | 106 | 51 % | +0.76 | +0.50 | 8 % | 3 % | 38 % |
| tmax | Südamerika | abgeleitet | 78 | 70 % | -0.07 | +0.00 | 3 % | 1 % | 26 % |
| tmax | Südamerika | typischer Eintrittszeitpunkt | 106 | 48 % | +0.78 | +0.60 | 8 % | 4 % | 41 % |
| tmax | Südamerika | Morgen-Höchstwert zum Vortag | 106 | 46 % | +0.73 | +0.60 | 8 % | 4 % | 42 % |
| tmax | Südamerika | gelernter Zeitraum je Meldestunde | 106 | 48 % | +0.71 | +0.50 | 8 % | 3 % | 41 % |
| tmin | Afrika | Produktion | 409 | 44 % | -0.76 | -0.60 | 7 % | 6 % | 44 % |
| tmin | Afrika | abgeleitet | 127 | 55 % | -0.99 | -0.30 | 9 % | 5 % | 32 % |
| tmin | Afrika | typischer Eintrittszeitpunkt | 409 | 38 % | -0.98 | -0.70 | 8 % | 11 % | 43 % |
| tmin | Afrika | Morgen-Höchstwert zum Vortag | 409 | 44 % | -0.76 | -0.60 | 7 % | 6 % | 44 % |
| tmin | Afrika | gelernter Zeitraum je Meldestunde | 395 | 34 % | -0.38 | -0.40 | 10 % | 11 % | 44 % |
| tmin | Antarktis | Produktion | 203 | 53 % | -0.54 | -0.30 | 20 % | 5 % | 22 % |
| tmin | Antarktis | abgeleitet | 137 | 63 % | -0.12 | +0.00 | 20 % | 3 % | 14 % |
| tmin | Antarktis | typischer Eintrittszeitpunkt | 203 | 52 % | -0.54 | -0.30 | 20 % | 6 % | 22 % |
| tmin | Antarktis | Morgen-Höchstwert zum Vortag | 203 | 53 % | -0.54 | -0.30 | 20 % | 5 % | 22 % |
| tmin | Antarktis | gelernter Zeitraum je Meldestunde | 203 | 57 % | -0.43 | -0.20 | 19 % | 6 % | 18 % |
| tmin | Asien | Produktion | 2568 | 32 % | -0.91 | -0.60 | 16 % | 5 % | 48 % |
| tmin | Asien | abgeleitet | 1830 | 39 % | -0.42 | -0.10 | 25 % | 3 % | 33 % |
| tmin | Asien | typischer Eintrittszeitpunkt | 2568 | 32 % | -0.92 | -0.60 | 16 % | 5 % | 48 % |
| tmin | Asien | Morgen-Höchstwert zum Vortag | 2568 | 32 % | -0.91 | -0.60 | 16 % | 5 % | 48 % |
| tmin | Asien | gelernter Zeitraum je Meldestunde | 2361 | 32 % | -0.93 | -0.50 | 16 % | 5 % | 47 % |
| tmin | Europa | Produktion | 813 | 55 % | -0.50 | -0.20 | 11 % | 3 % | 31 % |
| tmin | Europa | abgeleitet | 509 | 78 % | -0.06 | +0.00 | 4 % | 1 % | 17 % |
| tmin | Europa | typischer Eintrittszeitpunkt | 813 | 55 % | -0.51 | -0.20 | 11 % | 3 % | 31 % |
| tmin | Europa | Morgen-Höchstwert zum Vortag | 813 | 55 % | -0.50 | -0.20 | 11 % | 3 % | 31 % |
| tmin | Europa | gelernter Zeitraum je Meldestunde | 813 | 56 % | -0.47 | -0.20 | 10 % | 3 % | 31 % |
| tmin | Nord- und Mittelamerika | Produktion | 107 | 46 % | -1.46 | -0.50 | 5 % | 3 % | 47 % |
| tmin | Nord- und Mittelamerika | abgeleitet | 104 | 44 % | -0.30 | +0.00 | 1 % | 4 % | 51 % |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 107 | 40 % | -1.37 | -0.60 | 3 % | 8 % | 49 % |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 107 | 46 % | -1.46 | -0.50 | 5 % | 3 % | 47 % |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 107 | 41 % | -1.07 | -0.40 | 4 % | 6 % | 49 % |
| tmin | Ozeanien, Südwestpazifik | Produktion | 284 | 36 % | -0.76 | -0.50 | 32 % | 4 % | 28 % |
| tmin | Ozeanien, Südwestpazifik | abgeleitet | 265 | 43 % | -0.24 | +0.00 | 36 % | 3 % | 18 % |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 284 | 36 % | -0.76 | -0.50 | 32 % | 4 % | 28 % |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 284 | 36 % | -0.76 | -0.50 | 32 % | 4 % | 28 % |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 282 | 36 % | -0.76 | -0.50 | 32 % | 4 % | 28 % |
| tmin | Südamerika | Produktion | 108 | 43 % | -1.01 | -0.65 | 13 % | 11 % | 33 % |
| tmin | Südamerika | abgeleitet | 78 | 62 % | -0.64 | -0.20 | 8 % | 9 % | 22 % |
| tmin | Südamerika | typischer Eintrittszeitpunkt | 108 | 43 % | -1.01 | -0.65 | 13 % | 11 % | 33 % |
| tmin | Südamerika | Morgen-Höchstwert zum Vortag | 108 | 43 % | -1.01 | -0.65 | 13 % | 11 % | 33 % |
| tmin | Südamerika | gelernter Zeitraum je Meldestunde | 108 | 56 % | -0.63 | -0.20 | 12 % | 7 % | 25 % |

SSOD, Einzelmeldungen nach Meldestunde (ab 100 Meldungen):

| Element | Kontinent | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Afrika | 00 UTC | 233 | 10 % | +2.14 | +2.00 | 7 % | 4 % | 79 % |
| tmax | Afrika | 12 UTC | 237 | 15 % | +1.72 | +1.70 | 7 % | 5 % | 73 % |
| tmax | Afrika | 18 UTC | 396 | 18 % | +1.84 | +1.60 | 9 % | 8 % | 65 % |
| tmax | Antarktis | 12 UTC | 104 | 35 % | +0.13 | +0.30 | 12 % | 9 % | 44 % |
| tmax | Asien | 01 UTC | 115 | 42 % | +0.73 | +0.50 | 36 % | 1 % | 21 % |
| tmax | Asien | 02 UTC | 115 | 42 % | +0.73 | +0.50 | 36 % | 1 % | 21 % |
| tmax | Asien | 03 UTC | 252 | 24 % | +1.03 | +0.90 | 18 % | 8 % | 50 % |
| tmax | Asien | 04 UTC | 116 | 43 % | +0.74 | +0.50 | 34 % | 1 % | 22 % |
| tmax | Asien | 05 UTC | 116 | 46 % | +0.78 | +0.50 | 32 % | 2 % | 21 % |
| tmax | Asien | 07 UTC | 117 | 50 % | +0.86 | +0.50 | 26 % | 3 % | 22 % |
| tmax | Asien | 08 UTC | 108 | 52 % | +0.79 | +0.50 | 26 % | 4 % | 18 % |
| tmax | Asien | 10 UTC | 117 | 59 % | +0.70 | +0.50 | 14 % | 8 % | 19 % |
| tmax | Asien | 11 UTC | 115 | 60 % | +0.68 | +0.40 | 15 % | 6 % | 19 % |
| tmax | Asien | 12 UTC | 1625 | 31 % | +1.20 | +0.90 | 11 % | 8 % | 51 % |
| tmax | Asien | 13 UTC | 116 | 60 % | +0.68 | +0.40 | 15 % | 6 % | 19 % |
| tmax | Asien | 14 UTC | 115 | 60 % | +0.68 | +0.40 | 15 % | 6 % | 19 % |
| tmax | Asien | 15 UTC | 137 | 35 % | +1.11 | +0.90 | 7 % | 7 % | 50 % |
| tmax | Asien | 16 UTC | 115 | 61 % | +0.67 | +0.40 | 15 % | 6 % | 18 % |
| tmax | Asien | 17 UTC | 114 | 60 % | +0.66 | +0.40 | 18 % | 4 % | 18 % |
| tmax | Asien | 18 UTC | 826 | 40 % | +0.90 | +0.70 | 7 % | 5 % | 47 % |
| tmax | Asien | 19 UTC | 115 | 42 % | +0.72 | +0.50 | 37 % | 1 % | 20 % |
| tmax | Asien | 20 UTC | 115 | 42 % | +0.72 | +0.50 | 37 % | 1 % | 20 % |
| tmax | Asien | 22 UTC | 115 | 42 % | +0.76 | +0.50 | 37 % | 1 % | 20 % |
| tmax | Asien | 23 UTC | 115 | 42 % | +0.76 | +0.50 | 37 % | 1 % | 20 % |
| tmax | Europa | 18 UTC | 770 | 57 % | +0.44 | +0.30 | 6 % | 7 % | 30 % |
| tmax | Ozeanien, Südwestpazifik | 12 UTC | 190 | 35 % | +1.12 | +0.80 | 15 % | 6 % | 44 % |
| tmax | Südamerika | 00 UTC | 105 | 49 % | +0.68 | +0.50 | 8 % | 3 % | 41 % |
| tmin | Afrika | 00 UTC | 234 | 30 % | +1.03 | +0.80 | 12 % | 4 % | 54 % |
| tmin | Afrika | 06 UTC | 398 | 42 % | -0.65 | -0.50 | 7 % | 6 % | 44 % |
| tmin | Afrika | 12 UTC | 237 | 48 % | -0.01 | -0.30 | 5 % | 5 % | 43 % |
| tmin | Afrika | 18 UTC | 236 | 7 % | +5.56 | +4.75 | 2 % | 2 % | 89 % |
| tmin | Antarktis | 00 UTC | 109 | 41 % | -0.34 | -0.10 | 20 % | 9 % | 29 % |
| tmin | Asien | 00 UTC | 1136 | 24 % | -0.31 | -0.20 | 32 % | 4 % | 40 % |
| tmin | Asien | 01 UTC | 115 | 64 % | -0.16 | -0.20 | 28 % | 4 % | 5 % |
| tmin | Asien | 02 UTC | 115 | 64 % | -0.12 | -0.20 | 26 % | 4 % | 6 % |
| tmin | Asien | 03 UTC | 678 | 19 % | -1.10 | -1.40 | 11 % | 5 % | 66 % |
| tmin | Asien | 04 UTC | 116 | 65 % | -0.08 | -0.20 | 27 % | 3 % | 5 % |
| tmin | Asien | 05 UTC | 116 | 66 % | -0.07 | -0.20 | 27 % | 3 % | 4 % |
| tmin | Asien | 06 UTC | 836 | 38 % | +0.07 | -0.20 | 12 % | 4 % | 46 % |
| tmin | Asien | 07 UTC | 117 | 65 % | -0.07 | -0.20 | 27 % | 3 % | 4 % |
| tmin | Asien | 08 UTC | 108 | 64 % | -0.10 | -0.20 | 28 % | 4 % | 5 % |
| tmin | Asien | 10 UTC | 117 | 66 % | -0.08 | -0.20 | 26 % | 3 % | 4 % |
| tmin | Asien | 11 UTC | 115 | 66 % | -0.08 | -0.20 | 26 % | 4 % | 4 % |
| tmin | Asien | 13 UTC | 116 | 66 % | -0.08 | -0.20 | 26 % | 3 % | 4 % |
| tmin | Asien | 14 UTC | 115 | 67 % | -0.07 | -0.20 | 25 % | 4 % | 4 % |
| tmin | Asien | 16 UTC | 115 | 70 % | -0.09 | -0.20 | 24 % | 4 % | 4 % |
| tmin | Asien | 17 UTC | 114 | 68 % | -0.10 | -0.20 | 22 % | 2 % | 8 % |
| tmin | Asien | 19 UTC | 115 | 51 % | -0.20 | -0.20 | 33 % | 1 % | 15 % |
| tmin | Asien | 20 UTC | 115 | 53 % | -0.24 | -0.30 | 34 % | 0 % | 13 % |
| tmin | Asien | 22 UTC | 115 | 55 % | -0.39 | -0.30 | 35 % | 0 % | 10 % |
| tmin | Asien | 23 UTC | 115 | 54 % | -0.44 | -0.40 | 36 % | 0 % | 10 % |
| tmin | Europa | 03 UTC | 150 | 27 % | +0.34 | +0.15 | 29 % | 1 % | 43 % |
| tmin | Europa | 06 UTC | 774 | 43 % | +0.09 | -0.10 | 15 % | 4 % | 38 % |
| tmin | Ozeanien, Südwestpazifik | 00 UTC | 198 | 30 % | -0.62 | -0.60 | 37 % | 4 % | 28 % |
| tmin | Südamerika | 12 UTC | 105 | 43 % | -0.73 | -0.50 | 14 % | 10 % | 33 % |

### Ohne Referenz: gemeldete Extreme gegen die eigenen Terminwerte (alle Kontinente)

Abweichung = gemeldetes Extrem − aus den Terminwerten desselben Ortstags abgeleitetes Extrem (beim Maximum systematisch positiv, weil Termine die Spitze verfehlen). Vortags- bzw. Folgetagssignatur: Der gemeldete Wert liegt um mehr als 1 °C näher am abgeleiteten Extrem des Nachbartags als am eigenen Tag. Nur gemeldete Extreme; in Nordamerika mit dem GHCN-Vergleich oben abzugleichen.

| Element | Kontinent | Verfahren | Stationstage | mittlere Abw. | Median | ±1 °C | Vortagssignatur | Folgetagssignatur |
|---|---|---|---|---|---|---|---|---|
| tmax | Afrika | Produktion | 2236 | +0.83 | +0.60 | 75 % | 5 % | 5 % |
| tmax | Afrika | typischer Eintrittszeitpunkt | 2236 | +0.81 | +0.60 | 75 % | 4 % | 6 % |
| tmax | Afrika | Morgen-Höchstwert zum Vortag | 2236 | +0.79 | +0.60 | 75 % | 4 % | 5 % |
| tmax | Afrika | gelernter Zeitraum je Meldestunde | 2210 | +0.78 | +0.60 | 76 % | 4 % | 5 % |
| tmax | Antarktis | Produktion | 168 | +0.92 | +0.70 | 70 % | 9 % | 4 % |
| tmax | Antarktis | typischer Eintrittszeitpunkt | 165 | +1.02 | +0.80 | 62 % | 7 % | 8 % |
| tmax | Antarktis | Morgen-Höchstwert zum Vortag | 168 | +0.93 | +0.70 | 68 % | 6 % | 6 % |
| tmax | Antarktis | gelernter Zeitraum je Meldestunde | 168 | +0.80 | +0.50 | 77 % | 5 % | 3 % |
| tmax | Asien | Produktion | 14003 | +0.60 | +0.40 | 82 % | 4 % | 3 % |
| tmax | Asien | typischer Eintrittszeitpunkt | 14000 | +0.56 | +0.40 | 84 % | 2 % | 3 % |
| tmax | Asien | Morgen-Höchstwert zum Vortag | 14002 | +0.55 | +0.40 | 84 % | 3 % | 2 % |
| tmax | Asien | gelernter Zeitraum je Meldestunde | 13908 | +0.53 | +0.30 | 85 % | 2 % | 2 % |
| tmax | Europa | Produktion | 6250 | +0.24 | +0.10 | 95 % | 1 % | 1 % |
| tmax | Europa | typischer Eintrittszeitpunkt | 6251 | +0.27 | +0.10 | 94 % | 1 % | 2 % |
| tmax | Europa | Morgen-Höchstwert zum Vortag | 6251 | +0.25 | +0.10 | 95 % | 1 % | 1 % |
| tmax | Europa | gelernter Zeitraum je Meldestunde | 6202 | +0.23 | +0.10 | 96 % | 0 % | 0 % |
| tmax | Nord- und Mittelamerika | Produktion | 15117 | +2.21 | +1.10 | 49 % | 38 % | 13 % |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 15098 | +1.53 | +0.80 | 57 % | 9 % | 22 % |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 15107 | +1.00 | +0.60 | 69 % | 5 % | 10 % |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 15063 | +0.92 | +0.50 | 75 % | 9 % | 4 % |
| tmax | Ozeanien, Südwestpazifik | Produktion | 3908 | +0.92 | +0.70 | 70 % | 4 % | 4 % |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 3907 | +0.90 | +0.70 | 71 % | 3 % | 4 % |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 3907 | +0.90 | +0.70 | 71 % | 3 % | 4 % |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 3901 | +0.90 | +0.70 | 71 % | 3 % | 4 % |
| tmax | Südamerika | Produktion | 1380 | +0.82 | +0.60 | 72 % | 4 % | 5 % |
| tmax | Südamerika | typischer Eintrittszeitpunkt | 1380 | +0.82 | +0.60 | 72 % | 4 % | 5 % |
| tmax | Südamerika | Morgen-Höchstwert zum Vortag | 1380 | +0.76 | +0.60 | 74 % | 3 % | 4 % |
| tmax | Südamerika | gelernter Zeitraum je Meldestunde | 1380 | +0.78 | +0.60 | 74 % | 3 % | 4 % |
| tmin | Afrika | Produktion | 2257 | -0.57 | -0.30 | 84 % | 3 % | 3 % |
| tmin | Afrika | typischer Eintrittszeitpunkt | 2258 | -0.59 | -0.30 | 83 % | 4 % | 4 % |
| tmin | Afrika | Morgen-Höchstwert zum Vortag | 2257 | -0.57 | -0.30 | 84 % | 3 % | 3 % |
| tmin | Afrika | gelernter Zeitraum je Meldestunde | 2199 | -0.52 | -0.20 | 85 % | 3 % | 3 % |
| tmin | Antarktis | Produktion | 170 | -0.72 | -0.50 | 69 % | 6 % | 4 % |
| tmin | Antarktis | typischer Eintrittszeitpunkt | 171 | -0.75 | -0.50 | 66 % | 6 % | 6 % |
| tmin | Antarktis | Morgen-Höchstwert zum Vortag | 170 | -0.72 | -0.50 | 69 % | 6 % | 4 % |
| tmin | Antarktis | gelernter Zeitraum je Meldestunde | 171 | -0.55 | -0.30 | 77 % | 4 % | 6 % |
| tmin | Asien | Produktion | 14018 | -0.74 | -0.40 | 77 % | 6 % | 3 % |
| tmin | Asien | typischer Eintrittszeitpunkt | 14017 | -0.75 | -0.40 | 77 % | 6 % | 3 % |
| tmin | Asien | Morgen-Höchstwert zum Vortag | 14018 | -0.74 | -0.40 | 77 % | 6 % | 3 % |
| tmin | Asien | gelernter Zeitraum je Meldestunde | 13935 | -0.71 | -0.40 | 78 % | 5 % | 3 % |
| tmin | Europa | Produktion | 6250 | -0.54 | -0.10 | 83 % | 6 % | 2 % |
| tmin | Europa | typischer Eintrittszeitpunkt | 6250 | -0.55 | -0.10 | 82 % | 6 % | 2 % |
| tmin | Europa | Morgen-Höchstwert zum Vortag | 6250 | -0.54 | -0.10 | 83 % | 6 % | 2 % |
| tmin | Europa | gelernter Zeitraum je Meldestunde | 6243 | -0.51 | -0.10 | 84 % | 5 % | 2 % |
| tmin | Nord- und Mittelamerika | Produktion | 15031 | -1.78 | -0.80 | 55 % | 24 % | 12 % |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 15030 | -1.57 | -1.10 | 49 % | 15 % | 15 % |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 15031 | -1.78 | -0.80 | 55 % | 24 % | 12 % |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 15019 | -0.90 | -0.60 | 68 % | 5 % | 6 % |
| tmin | Ozeanien, Südwestpazifik | Produktion | 3928 | -0.41 | -0.20 | 90 % | 2 % | 2 % |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 3928 | -0.41 | -0.20 | 90 % | 2 % | 2 % |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 3928 | -0.41 | -0.20 | 90 % | 2 % | 2 % |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 3843 | -0.40 | -0.20 | 90 % | 2 % | 2 % |
| tmin | Südamerika | Produktion | 1401 | -0.48 | -0.30 | 87 % | 3 % | 3 % |
| tmin | Südamerika | typischer Eintrittszeitpunkt | 1401 | -0.48 | -0.30 | 87 % | 3 % | 3 % |
| tmin | Südamerika | Morgen-Höchstwert zum Vortag | 1401 | -0.48 | -0.30 | 87 % | 3 % | 3 % |
| tmin | Südamerika | gelernter Zeitraum je Meldestunde | 1349 | -0.22 | +0.00 | 93 % | 2 % | 1 % |

### Produktion: gemeldete und abgeleitete Extreme

| Element | Kontinent | Quelle | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | derived | 42 | 55 % | -0.55 | -0.50 | 2 % | 7 % | 36 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | reported | 9528 | 52 % | +1.78 | +0.10 | 45 % | 0 % | 3 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | derived | 39 | 28 % | -0.71 | -0.60 | 15 % | 5 % | 51 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | reported | 34 | 91 % | +0.06 | +0.00 | 9 % | 0 % | 0 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | derived | 45 | 29 % | +0.93 | +0.80 | 9 % | 4 % | 58 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | reported | 9521 | 64 % | -0.84 | +0.00 | 22 % | 1 % | 14 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | derived | 39 | 38 % | +0.55 | +0.60 | 15 % | 3 % | 44 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | reported | 34 | 91 % | -0.04 | +0.00 | 0 % | 0 % | 9 % | zu wenige Daten |

### Produktion nach GHCN-Quelle

Quellkennung des nationalen Werts laut GHCN-Daily (z. B. E = ECA&D, C = Kanada, a = Australien, 1/W = USA).

| Element | Kontinent | GHCN-Quelle | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 1 | 1478 | 55 % | +1.75 | +0.00 | 40 % | 0 % | 5 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | C | 7856 | 50 % | +1.81 | +0.20 | 47 % | 0 % | 3 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | D | 114 | 77 % | +0.33 | +0.00 | 12 % | 1 % | 10 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | H | 37 | 70 % | +0.63 | +0.00 | 8 % | 5 % | 16 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | R | 13 | 62 % | +1.48 | +0.50 | 38 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | d | 72 | 65 % | +1.04 | +0.00 | 18 % | 0 % | 17 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 1 | 19 | 53 % | -0.24 | +0.00 | 21 % | 5 % | 21 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | D | 39 | 59 % | -0.51 | -0.50 | 5 % | 3 % | 33 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | H | 15 | 60 % | -0.07 | -0.10 | 20 % | 0 % | 20 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 1 | 1475 | 68 % | -0.53 | +0.00 | 13 % | 1 % | 18 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | C | 7856 | 62 % | -0.89 | +0.00 | 23 % | 1 % | 13 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | D | 113 | 66 % | -0.59 | +0.00 | 25 % | 0 % | 9 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | H | 37 | 35 % | -0.19 | +0.00 | 14 % | 0 % | 51 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | R | 13 | 69 % | -0.16 | -0.20 | 0 % | 0 % | 31 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | d | 72 | 62 % | -0.97 | +0.00 | 19 % | 1 % | 17 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 1 | 19 | 63 % | +0.42 | +0.00 | 10 % | 0 % | 26 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | D | 39 | 59 % | +0.36 | +0.00 | 8 % | 0 % | 33 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | H | 15 | 73 % | -0.13 | +0.00 | 7 % | 7 % | 13 % | zu wenige Daten |

### Nur aus Terminwerten abgeleitet

Alle Stationstage mit genügend Terminwerten, ohne gemeldete Extreme.

| Element | Kontinent | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 9448 | 58 % | -0.62 | -0.50 | 4 % | 4 % | 34 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 61 | 25 % | -0.85 | -0.60 | 13 % | 7 % | 56 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 9447 | 47 % | +0.84 | +0.60 | 6 % | 4 % | 42 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 61 | 38 % | +0.63 | +0.60 | 16 % | 3 % | 43 % | zu wenige Daten |

### Einzelmeldungen nach Meldestunde

Jede gemeldete Extremwertgruppe einzeln, zugeordnet wie in der Produktion zum Ortsdatum ihres Meldezeitpunkts.

| Element | Kontinent | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00 UTC | 9297 | 71 % | -0.65 | +0.00 | 2 % | 2 % | 25 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 9463 | 52 % | -0.11 | +0.00 | 36 % | 1 % | 11 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 09 UTC | 196 | 94 % | +0.02 | +0.00 | 6 % | 0 % | 0 % | erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 9206 | 13 % | +0.45 | +0.20 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 9422 | 51 % | -1.29 | -0.50 | 6 % | 2 % | 40 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 00 UTC | 21 | 100 % | -0.02 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 06 UTC | 22 | 59 % | -0.45 | -0.50 | 4 % | 4 % | 32 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 12 UTC | 12 | 50 % | -0.14 | -0.25 | 42 % | 0 % | 8 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 18 UTC | 22 | 0 % | -4.06 | -3.90 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 00 UTC | 9327 | 63 % | +0.90 | +0.00 | 5 % | 1 % | 31 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 9462 | 56 % | +0.19 | +0.00 | 38 % | 0 % | 5 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 09 UTC | 197 | 93 % | +0.11 | +0.10 | 5 % | 0 % | 2 % | erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 9459 | 36 % | +1.40 | +0.50 | 15 % | 2 % | 47 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 9393 | 46 % | +0.67 | +0.00 | 13 % | 2 % | 38 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 00 UTC | 33 | 48 % | +0.46 | +0.50 | 18 % | 6 % | 27 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 06 UTC | 22 | 46 % | +0.66 | +0.60 | 27 % | 9 % | 18 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 12 UTC | 22 | 41 % | +0.73 | +0.60 | 32 % | 9 % | 18 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 18 UTC | 22 | 91 % | +0.02 | +0.00 | 0 % | 0 % | 9 % | zu wenige Daten |

### Einzelmeldungen nach gelerntem Zeitraum (ab 100 Meldungen)

Zeitraum je Station und Meldestunde aus den Terminwerten des Archivs (Grundlage von „gelernter Zeitraum“).

| Element | Kontinent | Meldestunde | Zeitraum | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00 UTC | 12 h | 7629 | 68 % | -0.73 | +0.00 | 2 % | 2 % | 27 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 00 UTC | 18 h | 1503 | 82 % | -0.30 | +0.00 | 1 % | 2 % | 15 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 00 UTC | 24 h | 165 | 95 % | -0.09 | +0.00 | 0 % | 0 % | 5 % | erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 24 h | 7892 | 59 % | +0.25 | +0.00 | 40 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 6 h | 1541 | 17 % | -1.95 | -1.70 | 12 % | 4 % | 68 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 09 UTC | 24 h | 196 | 94 % | +0.02 | +0.00 | 6 % | 0 % | 0 % | erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 24 h | 1043 | 13 % | +0.22 | +0.00 | 86 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 3 h | 1527 | 13 % | +0.57 | +0.20 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | nicht bestimmbar | 6627 | 13 % | +0.46 | +0.30 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 12 h | 8892 | 51 % | -1.32 | -0.50 | 6 % | 2 % | 40 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 18 h | 501 | 57 % | -0.83 | -0.20 | 6 % | 3 % | 34 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 18 h | 7355 | 66 % | +0.88 | +0.00 | 4 % | 1 % | 29 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 24 h | 1130 | 65 % | +0.78 | +0.00 | 5 % | 1 % | 30 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 6 h | 829 | 38 % | +1.29 | +0.60 | 8 % | 4 % | 49 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 12 h | 584 | 42 % | +0.62 | +0.50 | 17 % | 5 % | 36 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 24 h | 8712 | 57 % | +0.16 | +0.00 | 40 % | 0 % | 2 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 6 h | 153 | 39 % | +0.68 | +0.00 | 12 % | 1 % | 49 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 09 UTC | 24 h | 197 | 93 % | +0.11 | +0.10 | 5 % | 0 % | 2 % | erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 12 h | 6281 | 35 % | +1.42 | +0.50 | 16 % | 2 % | 46 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 18 h | 3128 | 38 % | +1.36 | +0.55 | 12 % | 2 % | 48 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 12 h | 210 | 41 % | +0.80 | +0.00 | 8 % | 3 % | 48 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 24 h | 7989 | 47 % | +0.56 | +0.00 | 15 % | 2 % | 37 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 6 h | 1189 | 44 % | +1.40 | +0.50 | 6 % | 2 % | 48 % | nicht erfüllt |

### Einzelmeldungen nach Ortszeit

| Element | Kontinent | Ortszeit | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00–05 Uhr | 9233 | 13 % | +0.28 | +0.10 | 82 % | 0 % | 5 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06–11 Uhr | 9395 | 27 % | -0.71 | -0.60 | 43 % | 2 % | 28 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12–17 Uhr | 9348 | 68 % | -0.69 | +0.00 | 3 % | 2 % | 27 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18–23 Uhr | 9608 | 80 % | -0.47 | +0.00 | 2 % | 1 % | 17 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 00–05 Uhr | 12 | 50 % | -0.14 | -0.25 | 42 % | 0 % | 8 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 06–11 Uhr | 22 | 0 % | -4.06 | -3.90 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 12–17 Uhr | 21 | 100 % | -0.02 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 18–23 Uhr | 22 | 59 % | -0.45 | -0.50 | 4 % | 4 % | 32 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 00–05 Uhr | 9458 | 24 % | +0.99 | +0.60 | 46 % | 2 % | 28 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06–11 Uhr | 9403 | 45 % | +0.86 | +0.00 | 14 % | 2 % | 40 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12–17 Uhr | 9364 | 53 % | +0.89 | +0.00 | 9 % | 2 % | 36 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18–23 Uhr | 9613 | 80 % | +0.42 | +0.00 | 3 % | 1 % | 17 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 00–05 Uhr | 22 | 41 % | +0.73 | +0.60 | 32 % | 9 % | 18 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 06–11 Uhr | 22 | 91 % | +0.02 | +0.00 | 0 % | 0 % | 9 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 12–17 Uhr | 33 | 48 % | +0.46 | +0.50 | 18 % | 6 % | 27 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 18–23 Uhr | 22 | 46 % | +0.66 | +0.60 | 27 % | 9 % | 18 % | zu wenige Daten |

### Einzelmeldungen nach geschätztem Extremwertzeitraum

| Element | Kontinent | Zeitraum | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | nicht bestimmbar | 1 | 0 % | -4.00 | -4.00 | 100 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | unvereinbar schon mit 6 h | 1061 | 2 % | -4.37 | -3.90 | 94 % | 0 % | 3 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 12 h, nicht 24 h | 6300 | 40 % | -1.58 | -0.90 | 1 % | 4 % | 55 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 24 h | 29256 | 52 % | +0.09 | +0.00 | 38 % | 1 % | 10 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 6 h, nicht 12 h | 966 | 3 % | -3.31 | -3.30 | 6 % | 4 % | 87 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 12 h, nicht 24 h | 22 | 0 % | -4.06 | -3.90 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 24 h | 54 | 74 % | -0.21 | +0.00 | 11 % | 2 % | 13 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 6 h, nicht 12 h | 1 | 0 % | -0.60 | -0.60 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | nicht bestimmbar | 1 | 100 % | +0.00 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | unvereinbar schon mit 6 h | 9 | 11 % | +1.24 | -0.50 | 11 % | 11 % | 67 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | vereinbar mit 12 h, nicht 24 h | 3506 | 38 % | +1.25 | +0.10 | 1 % | 3 % | 59 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | vereinbar mit 24 h | 34061 | 52 % | +0.73 | +0.00 | 20 % | 1 % | 27 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | vereinbar mit 6 h, nicht 12 h | 261 | 3 % | +2.51 | +2.20 | 8 % | 5 % | 84 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 12 h, nicht 24 h | 9 | 44 % | +0.98 | +0.60 | 22 % | 11 % | 22 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 24 h | 86 | 58 % | +0.39 | +0.35 | 17 % | 5 % | 20 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 6 h, nicht 12 h | 4 | 25 % | +0.95 | +1.10 | 50 % | 25 % | 0 % | zu wenige Daten |

### Einzelmeldungen nach Abstand zur vorigen Meldung derselben Gruppe

| Element | Kontinent | Abstand | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 12 h | 107 | 24 % | -2.00 | -1.70 | 11 % | 3 % | 62 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 24 h | 60 | 55 % | -0.58 | +0.00 | 28 % | 2 % | 15 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | 3 h | 190 | 94 % | +0.02 | +0.00 | 6 % | 0 % | 0 % | erfüllt |
| tmax | Nord- und Mittelamerika | 6 h | 36946 | 47 % | -0.40 | +0.00 | 33 % | 1 % | 19 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | andere | 281 | 46 % | -0.87 | +0.00 | 8 % | 3 % | 43 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 12 h | 23 | 4 % | -3.88 | -3.90 | 0 % | 0 % | 96 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 24 h | 12 | 50 % | -0.14 | -0.25 | 42 % | 0 % | 8 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 6 h | 42 | 79 % | -0.25 | +0.00 | 2 % | 2 % | 17 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 12 h | 155 | 54 % | +0.70 | +0.10 | 6 % | 3 % | 37 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 24 h | 75 | 51 % | +0.67 | +0.00 | 15 % | 0 % | 35 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 3 h | 384 | 57 % | +1.06 | +0.10 | 17 % | 0 % | 26 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 6 h | 37151 | 50 % | +0.79 | +0.00 | 18 % | 2 % | 30 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | andere | 73 | 48 % | +1.18 | +0.30 | 8 % | 1 % | 42 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 12 h | 1 | 100 % | +0.50 | +0.50 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 24 h | 12 | 75 % | +0.07 | +0.00 | 0 % | 0 % | 25 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 6 h | 86 | 52 % | +0.52 | +0.50 | 22 % | 7 % | 19 % | zu wenige Daten |

### WMO-Blöcke, Produktion (ab 100 Stationstagen)

| Element | Block | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|
| tmax | 70 | 220 | 74 % | +0.54 | +0.00 | 11 % | 0 % | 14 % | nicht erfüllt |
| tmax | 71 | 7194 | 50 % | +1.81 | +0.20 | 47 % | 0 % | 3 % | nicht erfüllt |
| tmax | 72 | 1459 | 54 % | +1.78 | +0.00 | 41 % | 0 % | 5 % | nicht erfüllt |
| tmax | 73 | 675 | 50 % | +1.84 | +0.20 | 46 % | 0 % | 3 % | nicht erfüllt |
| tmin | 70 | 219 | 67 % | -0.79 | +0.00 | 20 % | 0 % | 13 % | nicht erfüllt |
| tmin | 71 | 7194 | 63 % | -0.86 | +0.00 | 22 % | 1 % | 13 % | nicht erfüllt |
| tmin | 72 | 1456 | 67 % | -0.52 | +0.00 | 13 % | 1 % | 19 % | nicht erfüllt |
| tmin | 73 | 675 | 54 % | -1.21 | +0.00 | 30 % | 0 % | 15 % | nicht erfüllt |

### WMO-Blöcke nach Meldestunde (ab 100 Meldungen)

| Element | Block | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | 70 | 00 UTC | 163 | 58 % | -0.69 | +0.00 | 4 % | 5 % | 33 % | nicht erfüllt |
| tmax | 70 | 06 UTC | 212 | 58 % | -0.13 | +0.00 | 7 % | 4 % | 31 % | nicht erfüllt |
| tmax | 70 | 09 UTC | 196 | 94 % | +0.02 | +0.00 | 6 % | 0 % | 0 % | erfüllt |
| tmax | 70 | 18 UTC | 181 | 44 % | -1.00 | +0.00 | 7 % | 3 % | 46 % | nicht erfüllt |
| tmax | 71 | 00 UTC | 7156 | 68 % | -0.72 | +0.00 | 2 % | 2 % | 28 % | nicht erfüllt |
| tmax | 71 | 06 UTC | 7164 | 61 % | +0.24 | +0.00 | 39 % | 0 % | 0 % | nicht erfüllt |
| tmax | 71 | 12 UTC | 7085 | 13 % | +0.47 | +0.30 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | 71 | 18 UTC | 7156 | 56 % | -1.17 | -0.30 | 6 % | 2 % | 36 % | nicht erfüllt |
| tmax | 72 | 00 UTC | 1285 | 89 % | -0.21 | +0.00 | 0 % | 1 % | 9 % | nicht erfüllt |
| tmax | 72 | 06 UTC | 1394 | 13 % | -2.09 | -2.20 | 12 % | 4 % | 71 % | nicht erfüllt |
| tmax | 72 | 12 UTC | 1409 | 13 % | +0.39 | +0.00 | 86 % | 0 % | 1 % | nicht erfüllt |
| tmax | 72 | 18 UTC | 1390 | 21 % | -2.17 | -1.70 | 8 % | 5 % | 67 % | nicht erfüllt |
| tmax | 73 | 00 UTC | 675 | 70 % | -0.72 | +0.00 | 2 % | 2 % | 26 % | nicht erfüllt |
| tmax | 73 | 06 UTC | 671 | 41 % | +0.29 | +0.00 | 59 % | 0 % | 0 % | nicht erfüllt |
| tmax | 73 | 12 UTC | 669 | 13 % | +0.41 | +0.20 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | 73 | 18 UTC | 675 | 63 % | -0.92 | -0.20 | 5 % | 2 % | 30 % | nicht erfüllt |
| tmin | 70 | 00 UTC | 191 | 35 % | +1.44 | +0.60 | 11 % | 3 % | 52 % | nicht erfüllt |
| tmin | 70 | 06 UTC | 212 | 44 % | +0.58 | +0.00 | 8 % | 2 % | 46 % | nicht erfüllt |
| tmin | 70 | 09 UTC | 197 | 93 % | +0.11 | +0.10 | 5 % | 0 % | 2 % | erfüllt |
| tmin | 70 | 12 UTC | 216 | 21 % | +2.08 | +1.10 | 26 % | 1 % | 51 % | nicht erfüllt |
| tmin | 70 | 18 UTC | 182 | 26 % | +1.16 | +0.60 | 18 % | 3 % | 53 % | nicht erfüllt |
| tmin | 71 | 00 UTC | 7156 | 67 % | +0.84 | +0.00 | 4 % | 1 % | 28 % | nicht erfüllt |
| tmin | 71 | 06 UTC | 7163 | 61 % | +0.12 | +0.00 | 39 % | 0 % | 0 % | nicht erfüllt |
| tmin | 71 | 12 UTC | 7146 | 35 % | +1.39 | +0.50 | 16 % | 2 % | 47 % | nicht erfüllt |
| tmin | 71 | 18 UTC | 7121 | 46 % | +0.54 | +0.00 | 15 % | 2 % | 37 % | nicht erfüllt |
| tmin | 72 | 00 UTC | 1286 | 43 % | +1.16 | +0.60 | 7 % | 3 % | 47 % | nicht erfüllt |
| tmin | 72 | 06 UTC | 1394 | 38 % | +0.57 | +0.50 | 32 % | 3 % | 27 % | nicht erfüllt |
| tmin | 72 | 12 UTC | 1401 | 42 % | +1.30 | +0.60 | 8 % | 2 % | 47 % | nicht erfüllt |
| tmin | 72 | 18 UTC | 1395 | 50 % | +1.21 | +0.00 | 5 % | 2 % | 43 % | nicht erfüllt |
| tmin | 73 | 00 UTC | 675 | 65 % | +0.95 | +0.00 | 5 % | 1 % | 29 % | nicht erfüllt |
| tmin | 73 | 06 UTC | 671 | 42 % | +0.04 | +0.00 | 57 % | 0 % | 0 % | nicht erfüllt |
| tmin | 73 | 12 UTC | 675 | 36 % | +1.51 | +0.40 | 15 % | 1 % | 48 % | nicht erfüllt |
| tmin | 73 | 18 UTC | 674 | 43 % | +0.78 | +0.00 | 13 % | 1 % | 42 % | nicht erfüllt |

Hinweis: Nationale Dienste grenzen den Klimatag teils anders ab als der Kalendertag in Ortszeit (etwa Beobachtungstermin am Morgen). Auch solche Unterschiede erscheinen hier als Abweichung zum Vortag.
