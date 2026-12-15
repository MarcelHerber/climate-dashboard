## Diagnose der SYNOP-Tageszuordnung (nur lesend)

Stand 2026-12-15 · Rohmeldungen im Archiv 2026-12-07 bis 2026-12-15 (9 UTC-Tage, lückenlos).
Ausgewertet: 4930 Stationstage an 641 Stationen (Ortstage 2026-12-08 bis 2026-12-11), 19490 einzelne Extremwertmeldungen.

Abweichung = SYNOP − nationaler GHCN-Wert desselben Ortstags. „= Vortag“ und „= Folgetag“: Wert weicht vom eigenen Tag ab, trifft aber den Nachbartag (±0,5 °C). Kriterien: ≥ 90 % innerhalb ±0,5 °C, mittlere Abweichung ≤ ±0,2 °C, ≥ 100 Stationstage.

Nachbildung der Produktion: 100.0 % von 18149 veröffentlichten Werten (2026-12-12, 2026-12-13, 2026-12-14) identisch.

### Referenzdaten je Kontinent (dieser Lauf)

| Kontinent | Stationen | mit unabhängigen Werten | Median letzter Tag | mit SSOD | GHCN-Quellen (Stationen) |
|---|---|---|---|---|---|
| Afrika | 318 | 0 | – | 48 | 2: 48 |
| Antarktis | 28 | 0 | – | 26 | 2: 26 |
| Asien | 1058 | 0 | – | 300 | 2: 300 |
| Europa | 463 | 0 | – | 94 | 2: 94 |
| Nord- und Mittelamerika | 932 | 638 | 2026-12-11 | 21 | C: 619, 2: 21, D: 9, d: 6, H: 3, R: 1 |
| Ozeanien, Südwestpazifik | 319 | 5 | 2026-12-11 | 42 | 2: 42, D: 3, H: 2 |
| Südamerika | 154 | 0 | – | 13 | 2: 13 |

### Überblick: Verfahren im Vergleich mit unabhängigen Referenzwerten

Nur die Produktion ist auf der Karte; alle anderen Zeilen sind Simulationen.

| Element | Kontinent | Verfahren | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | Produktion | 2450 | 53 % | +1.57 | +0.20 | 46 % | 0 % | 1 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 2450 | 74 % | +0.64 | +0.00 | 3 % | 11 % | 12 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 2450 | 90 % | +0.25 | +0.00 | 1 % | 4 % | 5 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 2450 | 97 % | +0.07 | +0.00 | 2 % | 0 % | 1 % | erfüllt |
| tmax | Ozeanien, Südwestpazifik | Produktion | 15 | 53 % | -0.31 | -0.50 | 7 % | 0 % | 40 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 15 | 53 % | -0.39 | -0.50 | 0 % | 0 % | 47 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 15 | 60 % | -0.43 | -0.50 | 0 % | 0 % | 40 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 15 | 53 % | -0.39 | -0.50 | 0 % | 0 % | 47 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | Produktion | 2450 | 66 % | -0.70 | +0.00 | 23 % | 1 % | 10 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 2450 | 73 % | -0.69 | +0.00 | 8 % | 3 % | 15 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 2450 | 66 % | -0.70 | +0.00 | 23 % | 1 % | 10 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 2450 | 98 % | -0.03 | +0.00 | 0 % | 0 % | 1 % | erfüllt |
| tmin | Ozeanien, Südwestpazifik | Produktion | 15 | 67 % | +0.51 | +0.20 | 0 % | 0 % | 33 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 15 | 67 % | +0.48 | +0.00 | 0 % | 0 % | 33 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 15 | 67 % | +0.51 | +0.20 | 0 % | 0 % | 33 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 15 | 60 % | +0.52 | +0.20 | 7 % | 0 % | 33 % | zu wenige Daten |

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
| tmax | Antarktis | gelernter Zeitraum je Meldestunde | 43 | 54 % | +0.49 | +0.30 | 14 % | 0 % | 33 % |
| tmax | Asien | Produktion | 566 | 32 % | +1.19 | +0.90 | 12 % | 4 % | 53 % |
| tmax | Asien | abgeleitet | 410 | 68 % | +0.58 | +0.00 | 5 % | 1 % | 26 % |
| tmax | Asien | typischer Eintrittszeitpunkt | 566 | 33 % | +1.16 | +0.90 | 11 % | 4 % | 52 % |
| tmax | Asien | Morgen-Höchstwert zum Vortag | 566 | 33 % | +1.16 | +0.90 | 11 % | 4 % | 52 % |
| tmax | Asien | gelernter Zeitraum je Meldestunde | 554 | 34 % | +1.16 | +0.90 | 11 % | 3 % | 52 % |
| tmax | Europa | Produktion | 183 | 62 % | +0.60 | +0.40 | 9 % | 3 % | 26 % |
| tmax | Europa | abgeleitet | 114 | 80 % | +0.27 | +0.00 | 4 % | 1 % | 16 % |
| tmax | Europa | typischer Eintrittszeitpunkt | 183 | 63 % | +0.62 | +0.40 | 9 % | 2 % | 26 % |
| tmax | Europa | Morgen-Höchstwert zum Vortag | 183 | 63 % | +0.60 | +0.40 | 9 % | 3 % | 25 % |
| tmax | Europa | gelernter Zeitraum je Meldestunde | 183 | 64 % | +0.56 | +0.40 | 9 % | 3 % | 25 % |
| tmax | Nord- und Mittelamerika | Produktion | 23 | 44 % | +1.43 | +0.50 | 9 % | 0 % | 48 % |
| tmax | Nord- und Mittelamerika | abgeleitet | 23 | 61 % | -0.28 | -0.20 | 0 % | 0 % | 39 % |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 23 | 52 % | +0.40 | +0.00 | 0 % | 0 % | 48 % |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 23 | 56 % | +0.16 | +0.00 | 0 % | 0 % | 44 % |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 23 | 70 % | +0.14 | +0.00 | 0 % | 0 % | 30 % |
| tmax | Ozeanien, Südwestpazifik | Produktion | 62 | 36 % | +0.88 | +0.70 | 14 % | 5 % | 45 % |
| tmax | Ozeanien, Südwestpazifik | abgeleitet | 62 | 58 % | +0.17 | +0.00 | 8 % | 5 % | 29 % |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 62 | 31 % | +0.81 | +0.70 | 14 % | 5 % | 50 % |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 62 | 31 % | +0.81 | +0.70 | 14 % | 5 % | 50 % |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 62 | 48 % | +0.61 | +0.45 | 8 % | 5 % | 39 % |
| tmax | Südamerika | Produktion | 19 | 47 % | +0.79 | +0.60 | 16 % | 5 % | 32 % |
| tmax | Südamerika | abgeleitet | 16 | 69 % | -0.05 | +0.00 | 0 % | 0 % | 31 % |
| tmax | Südamerika | typischer Eintrittszeitpunkt | 19 | 42 % | +0.83 | +0.60 | 16 % | 5 % | 37 % |
| tmax | Südamerika | Morgen-Höchstwert zum Vortag | 19 | 37 % | +0.78 | +0.60 | 16 % | 5 % | 42 % |
| tmax | Südamerika | gelernter Zeitraum je Meldestunde | 19 | 47 % | +0.79 | +0.60 | 16 % | 5 % | 32 % |
| tmin | Afrika | Produktion | 90 | 49 % | -0.62 | -0.45 | 4 % | 3 % | 43 % |
| tmin | Afrika | abgeleitet | 27 | 52 % | -0.82 | -0.40 | 11 % | 7 % | 30 % |
| tmin | Afrika | typischer Eintrittszeitpunkt | 90 | 43 % | -0.68 | -0.60 | 4 % | 4 % | 48 % |
| tmin | Afrika | Morgen-Höchstwert zum Vortag | 90 | 49 % | -0.62 | -0.45 | 4 % | 3 % | 43 % |
| tmin | Afrika | gelernter Zeitraum je Meldestunde | 88 | 42 % | -0.06 | -0.30 | 8 % | 8 % | 42 % |
| tmin | Antarktis | Produktion | 42 | 45 % | -0.17 | -0.45 | 19 % | 2 % | 33 % |
| tmin | Antarktis | abgeleitet | 28 | 75 % | +0.58 | -0.05 | 14 % | 0 % | 11 % |
| tmin | Antarktis | typischer Eintrittszeitpunkt | 42 | 45 % | -0.17 | -0.45 | 19 % | 2 % | 33 % |
| tmin | Antarktis | Morgen-Höchstwert zum Vortag | 42 | 45 % | -0.17 | -0.45 | 19 % | 2 % | 33 % |
| tmin | Antarktis | gelernter Zeitraum je Meldestunde | 42 | 57 % | +0.11 | -0.15 | 24 % | 2 % | 17 % |
| tmin | Asien | Produktion | 568 | 33 % | -0.89 | -0.50 | 14 % | 1 % | 51 % |
| tmin | Asien | abgeleitet | 408 | 41 % | -0.46 | -0.10 | 22 % | 1 % | 36 % |
| tmin | Asien | typischer Eintrittszeitpunkt | 568 | 33 % | -0.90 | -0.50 | 14 % | 1 % | 52 % |
| tmin | Asien | Morgen-Höchstwert zum Vortag | 568 | 33 % | -0.89 | -0.50 | 14 % | 1 % | 51 % |
| tmin | Asien | gelernter Zeitraum je Meldestunde | 535 | 34 % | -0.85 | -0.40 | 13 % | 2 % | 51 % |
| tmin | Europa | Produktion | 181 | 67 % | -0.32 | -0.20 | 6 % | 1 % | 25 % |
| tmin | Europa | abgeleitet | 114 | 75 % | -0.11 | +0.00 | 5 % | 1 % | 19 % |
| tmin | Europa | typischer Eintrittszeitpunkt | 181 | 66 % | -0.33 | -0.30 | 6 % | 2 % | 26 % |
| tmin | Europa | Morgen-Höchstwert zum Vortag | 181 | 67 % | -0.32 | -0.20 | 6 % | 1 % | 25 % |
| tmin | Europa | gelernter Zeitraum je Meldestunde | 181 | 66 % | -0.30 | -0.20 | 5 % | 2 % | 27 % |
| tmin | Nord- und Mittelamerika | Produktion | 23 | 48 % | -0.99 | -0.60 | 4 % | 4 % | 44 % |
| tmin | Nord- und Mittelamerika | abgeleitet | 23 | 48 % | +0.17 | +0.00 | 0 % | 4 % | 48 % |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 23 | 44 % | -1.12 | -0.60 | 0 % | 9 % | 48 % |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 23 | 48 % | -0.99 | -0.60 | 4 % | 4 % | 44 % |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 23 | 39 % | -0.78 | -0.50 | 0 % | 4 % | 56 % |
| tmin | Ozeanien, Südwestpazifik | Produktion | 63 | 32 % | -0.95 | -0.90 | 44 % | 0 % | 24 % |
| tmin | Ozeanien, Südwestpazifik | abgeleitet | 62 | 37 % | -0.33 | -0.20 | 44 % | 2 % | 18 % |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 63 | 32 % | -0.95 | -0.90 | 44 % | 0 % | 24 % |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 63 | 32 % | -0.95 | -0.90 | 44 % | 0 % | 24 % |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 62 | 31 % | -0.77 | -0.75 | 44 % | 0 % | 26 % |
| tmin | Südamerika | Produktion | 21 | 29 % | -1.53 | -1.00 | 14 % | 10 % | 48 % |
| tmin | Südamerika | abgeleitet | 16 | 50 % | -1.21 | -0.60 | 6 % | 12 % | 31 % |
| tmin | Südamerika | typischer Eintrittszeitpunkt | 21 | 29 % | -1.53 | -1.00 | 14 % | 10 % | 48 % |
| tmin | Südamerika | Morgen-Höchstwert zum Vortag | 21 | 29 % | -1.53 | -1.00 | 14 % | 10 % | 48 % |
| tmin | Südamerika | gelernter Zeitraum je Meldestunde | 21 | 52 % | -1.03 | -0.40 | 10 % | 14 % | 24 % |

SSOD, Einzelmeldungen nach Meldestunde (ab 100 Meldungen):

| Element | Kontinent | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Asien | 12 UTC | 361 | 32 % | +1.17 | +1.00 | 10 % | 4 % | 54 % |
| tmax | Asien | 18 UTC | 174 | 42 % | +0.93 | +0.60 | 7 % | 4 % | 47 % |
| tmax | Europa | 18 UTC | 172 | 60 % | +0.41 | +0.30 | 8 % | 4 % | 28 % |
| tmin | Asien | 00 UTC | 252 | 19 % | +0.19 | +0.20 | 35 % | 1 % | 44 % |
| tmin | Asien | 03 UTC | 151 | 17 % | -1.45 | -1.60 | 11 % | 2 % | 70 % |
| tmin | Asien | 06 UTC | 178 | 38 % | -0.02 | -0.20 | 13 % | 1 % | 48 % |
| tmin | Europa | 06 UTC | 171 | 55 % | +0.19 | -0.10 | 12 % | 2 % | 32 % |

### Ohne Referenz: gemeldete Extreme gegen die eigenen Terminwerte (alle Kontinente)

Abweichung = gemeldetes Extrem − aus den Terminwerten desselben Ortstags abgeleitetes Extrem (beim Maximum systematisch positiv, weil Termine die Spitze verfehlen). Vortags- bzw. Folgetagssignatur: Der gemeldete Wert liegt um mehr als 1 °C näher am abgeleiteten Extrem des Nachbartags als am eigenen Tag. Nur gemeldete Extreme; in Nordamerika mit dem GHCN-Vergleich oben abzugleichen.

| Element | Kontinent | Verfahren | Stationstage | mittlere Abw. | Median | ±1 °C | Vortagssignatur | Folgetagssignatur |
|---|---|---|---|---|---|---|---|---|
| tmax | Afrika | Produktion | 786 | +0.87 | +0.60 | 74 % | 4 % | 5 % |
| tmax | Afrika | typischer Eintrittszeitpunkt | 786 | +0.84 | +0.60 | 74 % | 4 % | 5 % |
| tmax | Afrika | Morgen-Höchstwert zum Vortag | 785 | +0.82 | +0.60 | 74 % | 3 % | 5 % |
| tmax | Afrika | gelernter Zeitraum je Meldestunde | 756 | +0.82 | +0.60 | 74 % | 3 % | 5 % |
| tmax | Antarktis | Produktion | 46 | +0.64 | +0.35 | 76 % | 4 % | 2 % |
| tmax | Antarktis | typischer Eintrittszeitpunkt | 45 | +0.98 | +0.70 | 58 % | 4 % | 16 % |
| tmax | Antarktis | Morgen-Höchstwert zum Vortag | 46 | +0.83 | +0.60 | 67 % | 2 % | 11 % |
| tmax | Antarktis | gelernter Zeitraum je Meldestunde | 42 | +0.52 | +0.30 | 81 % | 0 % | 0 % |
| tmax | Asien | Produktion | 4892 | +0.61 | +0.40 | 81 % | 4 % | 3 % |
| tmax | Asien | typischer Eintrittszeitpunkt | 4891 | +0.56 | +0.40 | 83 % | 2 % | 2 % |
| tmax | Asien | Morgen-Höchstwert zum Vortag | 4891 | +0.56 | +0.40 | 83 % | 2 % | 2 % |
| tmax | Asien | gelernter Zeitraum je Meldestunde | 4848 | +0.54 | +0.40 | 84 % | 2 % | 2 % |
| tmax | Europa | Produktion | 2204 | +0.26 | +0.10 | 95 % | 1 % | 1 % |
| tmax | Europa | typischer Eintrittszeitpunkt | 2204 | +0.28 | +0.10 | 94 % | 1 % | 2 % |
| tmax | Europa | Morgen-Höchstwert zum Vortag | 2204 | +0.26 | +0.10 | 95 % | 1 % | 1 % |
| tmax | Europa | gelernter Zeitraum je Meldestunde | 2192 | +0.24 | +0.10 | 96 % | 0 % | 1 % |
| tmax | Nord- und Mittelamerika | Produktion | 5328 | +2.32 | +1.10 | 48 % | 37 % | 14 % |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 5320 | +1.41 | +0.80 | 56 % | 10 % | 22 % |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 5323 | +0.93 | +0.60 | 70 % | 6 % | 9 % |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 5303 | +0.67 | +0.40 | 81 % | 4 % | 2 % |
| tmax | Ozeanien, Südwestpazifik | Produktion | 782 | +0.89 | +0.70 | 70 % | 4 % | 4 % |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 782 | +0.86 | +0.70 | 71 % | 4 % | 4 % |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 782 | +0.86 | +0.70 | 71 % | 4 % | 4 % |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 597 | +0.87 | +0.70 | 70 % | 5 % | 5 % |
| tmax | Südamerika | Produktion | 485 | +0.78 | +0.60 | 74 % | 3 % | 5 % |
| tmax | Südamerika | typischer Eintrittszeitpunkt | 485 | +0.77 | +0.60 | 74 % | 2 % | 5 % |
| tmax | Südamerika | Morgen-Höchstwert zum Vortag | 485 | +0.73 | +0.60 | 77 % | 2 % | 4 % |
| tmax | Südamerika | gelernter Zeitraum je Meldestunde | 485 | +0.75 | +0.60 | 75 % | 2 % | 5 % |
| tmin | Afrika | Produktion | 799 | -0.55 | -0.20 | 86 % | 2 % | 3 % |
| tmin | Afrika | typischer Eintrittszeitpunkt | 799 | -0.59 | -0.30 | 85 % | 2 % | 4 % |
| tmin | Afrika | Morgen-Höchstwert zum Vortag | 799 | -0.55 | -0.20 | 86 % | 2 % | 3 % |
| tmin | Afrika | gelernter Zeitraum je Meldestunde | 748 | -0.48 | -0.20 | 88 % | 2 % | 3 % |
| tmin | Antarktis | Produktion | 46 | -0.83 | -0.65 | 59 % | 11 % | 0 % |
| tmin | Antarktis | typischer Eintrittszeitpunkt | 46 | -0.84 | -0.65 | 59 % | 11 % | 2 % |
| tmin | Antarktis | Morgen-Höchstwert zum Vortag | 46 | -0.83 | -0.65 | 59 % | 11 % | 0 % |
| tmin | Antarktis | gelernter Zeitraum je Meldestunde | 42 | -0.44 | +0.00 | 76 % | 7 % | 2 % |
| tmin | Asien | Produktion | 4898 | -0.71 | -0.40 | 78 % | 5 % | 3 % |
| tmin | Asien | typischer Eintrittszeitpunkt | 4897 | -0.71 | -0.40 | 78 % | 5 % | 3 % |
| tmin | Asien | Morgen-Höchstwert zum Vortag | 4898 | -0.71 | -0.40 | 78 % | 5 % | 3 % |
| tmin | Asien | gelernter Zeitraum je Meldestunde | 4880 | -0.63 | -0.30 | 80 % | 4 % | 3 % |
| tmin | Europa | Produktion | 2199 | -0.48 | -0.10 | 85 % | 5 % | 2 % |
| tmin | Europa | typischer Eintrittszeitpunkt | 2199 | -0.49 | -0.10 | 85 % | 5 % | 2 % |
| tmin | Europa | Morgen-Höchstwert zum Vortag | 2199 | -0.48 | -0.10 | 85 % | 5 % | 2 % |
| tmin | Europa | gelernter Zeitraum je Meldestunde | 2198 | -0.44 | +0.00 | 86 % | 5 % | 2 % |
| tmin | Nord- und Mittelamerika | Produktion | 5300 | -1.59 | -0.80 | 56 % | 22 % | 13 % |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 5299 | -1.42 | -1.00 | 52 % | 13 % | 14 % |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 5300 | -1.59 | -0.80 | 56 % | 22 % | 13 % |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 5292 | -0.83 | -0.60 | 70 % | 5 % | 6 % |
| tmin | Ozeanien, Südwestpazifik | Produktion | 823 | -0.50 | -0.30 | 87 % | 2 % | 2 % |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 823 | -0.50 | -0.30 | 87 % | 2 % | 2 % |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 823 | -0.50 | -0.30 | 87 % | 2 % | 2 % |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 641 | -0.50 | -0.30 | 87 % | 3 % | 2 % |
| tmin | Südamerika | Produktion | 494 | -0.48 | -0.30 | 88 % | 3 % | 3 % |
| tmin | Südamerika | typischer Eintrittszeitpunkt | 494 | -0.48 | -0.30 | 88 % | 3 % | 3 % |
| tmin | Südamerika | Morgen-Höchstwert zum Vortag | 494 | -0.48 | -0.30 | 88 % | 3 % | 3 % |
| tmin | Südamerika | gelernter Zeitraum je Meldestunde | 478 | -0.22 | +0.00 | 93 % | 2 % | 2 % |

### Produktion: gemeldete und abgeleitete Extreme

| Element | Kontinent | Quelle | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | derived | 4 | 25 % | -0.57 | -0.60 | 0 % | 25 % | 50 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | reported | 2446 | 53 % | +1.57 | +0.20 | 46 % | 0 % | 1 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | derived | 8 | 25 % | -0.78 | -0.60 | 0 % | 0 % | 75 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | reported | 7 | 86 % | +0.21 | +0.00 | 14 % | 0 % | 0 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | derived | 4 | 25 % | +1.27 | +0.90 | 25 % | 0 % | 50 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | reported | 2446 | 66 % | -0.70 | +0.00 | 23 % | 1 % | 10 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | derived | 8 | 38 % | +0.89 | +0.85 | 0 % | 0 % | 62 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | reported | 7 | 100 % | +0.09 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |

### Produktion nach GHCN-Quelle

Quellkennung des nationalen Werts laut GHCN-Daily (z. B. E = ECA&D, C = Kanada, a = Australien, 1/W = USA).

| Element | Kontinent | GHCN-Quelle | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | C | 2378 | 53 % | +1.60 | +0.30 | 47 % | 0 % | 1 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | D | 36 | 83 % | +0.21 | +0.00 | 14 % | 3 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | H | 11 | 64 % | +0.25 | +0.00 | 9 % | 9 % | 18 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | R | 4 | 75 % | +0.85 | +0.50 | 25 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | d | 21 | 62 % | +0.90 | +0.00 | 24 % | 0 % | 14 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | D | 12 | 50 % | -0.52 | -0.55 | 0 % | 0 % | 50 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | H | 3 | 67 % | +0.50 | +0.10 | 33 % | 0 % | 0 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | C | 2378 | 66 % | -0.71 | +0.00 | 23 % | 1 % | 10 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | D | 36 | 75 % | -0.29 | +0.00 | 19 % | 0 % | 6 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | H | 11 | 36 % | -0.05 | +0.00 | 18 % | 0 % | 46 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | R | 4 | 75 % | +0.07 | -0.10 | 0 % | 0 % | 25 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | d | 21 | 67 % | -0.50 | +0.00 | 24 % | 0 % | 10 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | D | 12 | 58 % | +0.63 | +0.25 | 0 % | 0 % | 42 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | H | 3 | 100 % | +0.03 | +0.20 | 0 % | 0 % | 0 % | zu wenige Daten |

### Nur aus Terminwerten abgeleitet

Alle Stationstage mit genügend Terminwerten, ohne gemeldete Extreme.

| Element | Kontinent | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 2416 | 59 % | -0.61 | -0.40 | 5 % | 4 % | 32 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 12 | 17 % | -0.94 | -0.60 | 0 % | 0 % | 83 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 2416 | 50 % | +0.80 | +0.60 | 8 % | 3 % | 39 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 12 | 42 % | +0.82 | +0.60 | 0 % | 0 % | 58 % | zu wenige Daten |

### Einzelmeldungen nach Meldestunde

Jede gemeldete Extremwertgruppe einzeln, zugeordnet wie in der Produktion zum Ortsdatum ihres Meldezeitpunkts.

| Element | Kontinent | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00 UTC | 2424 | 74 % | -0.57 | +0.00 | 2 % | 2 % | 23 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 2431 | 59 % | +0.43 | +0.00 | 40 % | 0 % | 1 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 09 UTC | 50 | 94 % | +0.06 | +0.00 | 6 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | 12 UTC | 2363 | 16 % | +0.54 | +0.30 | 84 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 2424 | 59 % | -0.97 | -0.30 | 5 % | 2 % | 33 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 00 UTC | 4 | 100 % | +0.00 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 06 UTC | 4 | 75 % | -0.27 | -0.25 | 0 % | 0 % | 25 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 12 UTC | 3 | 33 % | +0.20 | +0.10 | 67 % | 0 % | 0 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 18 UTC | 4 | 0 % | -3.65 | -3.65 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 00 UTC | 2435 | 66 % | +0.81 | +0.00 | 5 % | 1 % | 28 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 2431 | 60 % | +0.05 | +0.00 | 39 % | 0 % | 1 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 09 UTC | 50 | 94 % | +0.09 | +0.10 | 6 % | 0 % | 0 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 12 UTC | 2436 | 40 % | +1.25 | +0.40 | 15 % | 2 % | 43 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 2412 | 50 % | +0.60 | +0.00 | 15 % | 2 % | 34 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 00 UTC | 7 | 71 % | +0.40 | +0.50 | 14 % | 0 % | 14 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 06 UTC | 4 | 75 % | +0.40 | +0.50 | 25 % | 0 % | 0 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 12 UTC | 4 | 50 % | +0.67 | +0.55 | 25 % | 0 % | 25 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 18 UTC | 4 | 100 % | +0.12 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |

### Einzelmeldungen nach gelerntem Zeitraum (ab 100 Meldungen)

Zeitraum je Station und Meldestunde aus den Terminwerten des Archivs (Grundlage von „gelernter Zeitraum“).

| Element | Kontinent | Meldestunde | Zeitraum | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00 UTC | 12 h | 1271 | 67 % | -0.78 | +0.00 | 3 % | 2 % | 29 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 00 UTC | 18 h | 869 | 79 % | -0.38 | +0.00 | 1 % | 2 % | 18 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 00 UTC | 24 h | 278 | 90 % | -0.20 | +0.00 | 1 % | 0 % | 10 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 24 h | 2387 | 59 % | +0.46 | +0.00 | 41 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 24 h | 1021 | 17 % | +0.68 | +0.40 | 83 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 3 h | 115 | 16 % | +0.35 | -0.20 | 84 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | nicht bestimmbar | 1227 | 14 % | +0.44 | +0.30 | 85 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 12 h | 1784 | 57 % | -1.08 | -0.30 | 5 % | 2 % | 36 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 18 h | 558 | 63 % | -0.71 | -0.20 | 6 % | 2 % | 28 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 18 h | 1251 | 66 % | +0.76 | +0.00 | 5 % | 1 % | 28 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 24 h | 1160 | 65 % | +0.85 | +0.00 | 6 % | 1 % | 28 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 24 h | 2382 | 60 % | +0.04 | +0.00 | 39 % | 0 % | 0 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 12 h | 839 | 34 % | +1.34 | +0.60 | 18 % | 2 % | 47 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 18 h | 1258 | 42 % | +1.26 | +0.40 | 14 % | 2 % | 42 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 24 h | 336 | 46 % | +1.01 | +0.05 | 14 % | 0 % | 40 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 24 h | 2377 | 51 % | +0.58 | +0.00 | 15 % | 2 % | 33 % | nicht erfüllt |

### Einzelmeldungen nach Ortszeit

| Element | Kontinent | Ortszeit | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00–05 Uhr | 2370 | 16 % | +0.53 | +0.30 | 84 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06–11 Uhr | 2411 | 31 % | -0.30 | -0.10 | 44 % | 2 % | 24 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12–17 Uhr | 2424 | 70 % | -0.62 | +0.00 | 3 % | 2 % | 25 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18–23 Uhr | 2487 | 90 % | -0.16 | +0.00 | 1 % | 1 % | 8 % | erfüllt |
| tmax | Ozeanien, Südwestpazifik | 00–05 Uhr | 3 | 33 % | +0.20 | +0.10 | 67 % | 0 % | 0 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 06–11 Uhr | 4 | 0 % | -3.65 | -3.65 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 12–17 Uhr | 4 | 100 % | +0.00 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 18–23 Uhr | 4 | 75 % | -0.27 | -0.25 | 0 % | 0 % | 25 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 00–05 Uhr | 2431 | 26 % | +0.88 | +0.60 | 47 % | 1 % | 26 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06–11 Uhr | 2414 | 48 % | +0.75 | +0.00 | 15 % | 1 % | 35 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12–17 Uhr | 2432 | 58 % | +0.76 | +0.00 | 9 % | 1 % | 32 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18–23 Uhr | 2487 | 84 % | +0.31 | +0.00 | 3 % | 0 % | 13 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 00–05 Uhr | 4 | 50 % | +0.67 | +0.55 | 25 % | 0 % | 25 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 06–11 Uhr | 4 | 100 % | +0.12 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 12–17 Uhr | 7 | 71 % | +0.40 | +0.50 | 14 % | 0 % | 14 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 18–23 Uhr | 4 | 75 % | +0.40 | +0.50 | 25 % | 0 % | 0 % | zu wenige Daten |

### Einzelmeldungen nach geschätztem Extremwertzeitraum

| Element | Kontinent | Zeitraum | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | unvereinbar schon mit 6 h | 268 | 2 % | -3.83 | -3.10 | 96 % | 0 % | 2 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 12 h, nicht 24 h | 1485 | 45 % | -1.45 | -0.80 | 1 % | 3 % | 51 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 24 h | 7930 | 56 % | +0.23 | +0.00 | 36 % | 1 % | 8 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 6 h, nicht 12 h | 9 | 11 % | -2.04 | -2.80 | 11 % | 0 % | 78 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 12 h, nicht 24 h | 4 | 0 % | -3.65 | -3.65 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 24 h | 11 | 73 % | -0.05 | +0.00 | 18 % | 0 % | 9 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | unvereinbar schon mit 6 h | 2 | 0 % | +2.25 | +2.25 | 0 % | 50 % | 50 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | vereinbar mit 12 h, nicht 24 h | 784 | 35 % | +1.48 | +0.60 | 0 % | 2 % | 62 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | vereinbar mit 24 h | 8963 | 56 % | +0.60 | +0.00 | 20 % | 1 % | 23 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | vereinbar mit 6 h, nicht 12 h | 15 | 0 % | +2.67 | +2.20 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 12 h, nicht 24 h | 2 | 50 % | +0.80 | +0.80 | 0 % | 0 % | 50 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 24 h | 16 | 75 % | +0.34 | +0.50 | 19 % | 0 % | 6 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 6 h, nicht 12 h | 1 | 100 % | +0.50 | +0.50 | 0 % | 0 % | 0 % | zu wenige Daten |

### Einzelmeldungen nach Abstand zur vorigen Meldung derselben Gruppe

| Element | Kontinent | Abstand | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 12 h | 1 | 100 % | +0.00 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | 24 h | 12 | 58 % | -0.85 | +0.00 | 8 % | 0 % | 33 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | 3 h | 48 | 94 % | +0.06 | +0.00 | 6 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | 6 h | 9558 | 52 % | -0.14 | +0.00 | 33 % | 1 % | 14 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | andere | 73 | 51 % | -0.96 | +0.00 | 10 % | 3 % | 37 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 12 h | 4 | 0 % | -3.65 | -3.65 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 24 h | 3 | 33 % | +0.20 | +0.10 | 67 % | 0 % | 0 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 6 h | 8 | 88 % | -0.14 | +0.00 | 0 % | 0 % | 12 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 12 h | 23 | 48 % | +1.16 | +0.60 | 4 % | 4 % | 44 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 24 h | 22 | 59 % | +0.64 | +0.00 | 4 % | 0 % | 36 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 3 h | 97 | 59 % | +0.98 | +0.10 | 19 % | 1 % | 22 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 6 h | 9607 | 54 % | +0.67 | +0.00 | 18 % | 1 % | 26 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | andere | 15 | 53 % | +0.33 | +0.00 | 20 % | 0 % | 27 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 24 h | 3 | 100 % | +0.03 | +0.20 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 6 h | 16 | 69 % | +0.47 | +0.50 | 19 % | 0 % | 12 % | zu wenige Daten |

### WMO-Blöcke, Produktion (ab 100 Stationstagen)

| Element | Block | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|
| tmax | 71 | 2177 | 53 % | +1.58 | +0.30 | 46 % | 0 % | 1 % | nicht erfüllt |
| tmax | 73 | 205 | 52 % | +1.83 | +0.50 | 48 % | 0 % | 0 % | nicht erfüllt |
| tmin | 71 | 2177 | 67 % | -0.68 | +0.00 | 22 % | 1 % | 10 % | nicht erfüllt |
| tmin | 73 | 205 | 55 % | -1.02 | +0.00 | 31 % | 0 % | 14 % | nicht erfüllt |

### WMO-Blöcke nach Meldestunde (ab 100 Meldungen)

| Element | Block | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | 71 | 00 UTC | 2171 | 74 % | -0.57 | +0.00 | 2 % | 2 % | 22 % | nicht erfüllt |
| tmax | 71 | 06 UTC | 2165 | 60 % | +0.43 | +0.00 | 40 % | 0 % | 0 % | nicht erfüllt |
| tmax | 71 | 12 UTC | 2145 | 15 % | +0.52 | +0.30 | 85 % | 0 % | 0 % | nicht erfüllt |
| tmax | 71 | 18 UTC | 2171 | 59 % | -0.97 | -0.30 | 5 % | 2 % | 33 % | nicht erfüllt |
| tmax | 73 | 00 UTC | 205 | 76 % | -0.56 | +0.00 | 0 % | 2 % | 22 % | nicht erfüllt |
| tmax | 73 | 06 UTC | 204 | 41 % | +0.68 | +0.00 | 59 % | 0 % | 0 % | nicht erfüllt |
| tmax | 73 | 12 UTC | 204 | 18 % | +0.74 | +0.50 | 82 % | 0 % | 0 % | nicht erfüllt |
| tmax | 73 | 18 UTC | 205 | 64 % | -0.85 | -0.10 | 3 % | 2 % | 30 % | nicht erfüllt |
| tmin | 71 | 00 UTC | 2171 | 66 % | +0.78 | +0.00 | 5 % | 1 % | 28 % | nicht erfüllt |
| tmin | 71 | 06 UTC | 2165 | 62 % | +0.04 | +0.00 | 38 % | 0 % | 0 % | nicht erfüllt |
| tmin | 71 | 12 UTC | 2168 | 40 % | +1.22 | +0.40 | 15 % | 2 % | 43 % | nicht erfüllt |
| tmin | 71 | 18 UTC | 2158 | 51 % | +0.55 | +0.00 | 15 % | 2 % | 32 % | nicht erfüllt |
| tmin | 73 | 00 UTC | 205 | 63 % | +0.94 | +0.00 | 8 % | 0 % | 29 % | nicht erfüllt |
| tmin | 73 | 06 UTC | 204 | 43 % | +0.00 | +0.00 | 57 % | 0 % | 0 % | nicht erfüllt |
| tmin | 73 | 12 UTC | 205 | 40 % | +1.36 | +0.40 | 14 % | 0 % | 46 % | nicht erfüllt |
| tmin | 73 | 18 UTC | 205 | 45 % | +0.86 | +0.00 | 14 % | 0 % | 41 % | nicht erfüllt |

Hinweis: Nationale Dienste grenzen den Klimatag teils anders ab als der Kalendertag in Ortszeit (etwa Beobachtungstermin am Morgen). Auch solche Unterschiede erscheinen hier als Abweichung zum Vortag.
