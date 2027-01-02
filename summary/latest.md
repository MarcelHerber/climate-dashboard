## Diagnose der SYNOP-Tageszuordnung (nur lesend)

Stand 2027-01-02 · Rohmeldungen im Archiv 2026-12-07 bis 2027-01-02 (27 UTC-Tage, lückenlos).
Ausgewertet: 31863 Stationstage an 820 Stationen (Ortstage 2026-12-08 bis 2026-12-27), 124930 einzelne Extremwertmeldungen.

Abweichung = SYNOP − nationaler GHCN-Wert desselben Ortstags. „= Vortag“ und „= Folgetag“: Wert weicht vom eigenen Tag ab, trifft aber den Nachbartag (±0,5 °C). Kriterien: ≥ 90 % innerhalb ±0,5 °C, mittlere Abweichung ≤ ±0,2 °C, ≥ 100 Stationstage.

Nachbildung der Produktion: 100.0 % von 18911 veröffentlichten Werten (2026-12-30, 2026-12-31, 2027-01-01) identisch.

### Referenzdaten je Kontinent (dieser Lauf)

| Kontinent | Stationen | mit unabhängigen Werten | Median letzter Tag | mit SSOD | GHCN-Quellen (Stationen) |
|---|---|---|---|---|---|
| Afrika | 311 | 0 | – | 49 | 2: 49 |
| Antarktis | 30 | 0 | – | 27 | 2: 27 |
| Asien | 1056 | 0 | – | 312 | 2: 312 |
| Europa | 460 | 0 | – | 92 | 2: 92 |
| Nord- und Mittelamerika | 931 | 805 | 2026-12-27 | 64 | C: 618, 1: 168, 2: 64, D: 9, d: 7, H: 3, R: 1 |
| Ozeanien, Südwestpazifik | 324 | 7 | 2026-12-27 | 43 | 2: 43, D: 3, 1: 2, H: 2 |
| Südamerika | 155 | 0 | – | 13 | 2: 13 |

### Überblick: Verfahren im Vergleich mit unabhängigen Referenzwerten

Nur die Produktion ist auf der Karte; alle anderen Zeilen sind Simulationen.

| Element | Kontinent | Verfahren | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | Produktion | 15810 | 54 % | +1.64 | +0.00 | 42 % | 0 % | 4 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 15812 | 70 % | +0.87 | +0.00 | 2 % | 12 % | 16 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 15813 | 86 % | +0.37 | +0.00 | 1 % | 4 % | 9 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 15809 | 92 % | +0.05 | +0.00 | 3 % | 0 % | 4 % | erfüllt |
| tmax | Ozeanien, Südwestpazifik | Produktion | 123 | 58 % | -0.34 | +0.00 | 12 % | 4 % | 25 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 123 | 48 % | -0.33 | -0.50 | 11 % | 11 % | 30 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 123 | 62 % | -0.39 | -0.10 | 8 % | 4 % | 26 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 122 | 48 % | -0.53 | -0.55 | 12 % | 5 % | 35 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | Produktion | 15807 | 63 % | -0.90 | +0.00 | 22 % | 1 % | 14 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 15810 | 72 % | -0.70 | +0.00 | 8 % | 4 % | 16 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 15807 | 63 % | -0.90 | +0.00 | 22 % | 1 % | 14 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 15810 | 94 % | -0.02 | +0.00 | 1 % | 1 % | 5 % | erfüllt |
| tmin | Ozeanien, Südwestpazifik | Produktion | 123 | 65 % | +0.26 | +0.00 | 10 % | 2 % | 24 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 123 | 64 % | +0.25 | +0.00 | 11 % | 2 % | 24 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 123 | 65 % | +0.26 | +0.00 | 10 % | 2 % | 24 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 122 | 52 % | +0.41 | +0.50 | 16 % | 5 % | 28 % | nicht erfüllt |

Verschlechterung bisher zuverlässiger Gruppen durch „typischer Eintrittszeitpunkt“: keine.

Verschlechterung bisher zuverlässiger Gruppen durch „Morgen-Höchstwert zum Vortag“: keine.

Verschlechterung bisher zuverlässiger Gruppen durch „gelernter Zeitraum je Meldestunde“: keine.

### Plausibilität mit SSOD (nicht unabhängig, keine Abnahme)

SSOD (GHCN-Quelle 2) leitet NOAA aus denselben SYNOP-Meldungen ab, mit eigener Tagesabgrenzung. Übereinstimmung zeigt nur, dass ein Verfahren dieselbe Zuordnung trifft wie NOAA, nicht dass der Wert stimmt. Wo es in Nordamerika beides gibt, lässt sich SSOD am unabhängigen Vergleich eichen.

| Element | Kontinent | Verfahren | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Afrika | Produktion | 716 | 20 % | +2.79 | +1.80 | 6 % | 7 % | 66 % |
| tmax | Afrika | abgeleitet | 229 | 72 % | +0.48 | +0.00 | 6 % | 4 % | 18 % |
| tmax | Afrika | typischer Eintrittszeitpunkt | 716 | 20 % | +2.50 | +1.80 | 9 % | 8 % | 64 % |
| tmax | Afrika | Morgen-Höchstwert zum Vortag | 716 | 22 % | +1.80 | +1.40 | 9 % | 7 % | 62 % |
| tmax | Afrika | gelernter Zeitraum je Meldestunde | 716 | 22 % | +1.81 | +1.40 | 9 % | 7 % | 62 % |
| tmax | Antarktis | Produktion | 384 | 50 % | +0.71 | +0.50 | 14 % | 6 % | 31 % |
| tmax | Antarktis | abgeleitet | 265 | 78 % | +0.14 | +0.00 | 6 % | 3 % | 13 % |
| tmax | Antarktis | typischer Eintrittszeitpunkt | 384 | 48 % | +0.72 | +0.50 | 12 % | 8 % | 33 % |
| tmax | Antarktis | Morgen-Höchstwert zum Vortag | 384 | 50 % | +0.69 | +0.50 | 12 % | 7 % | 32 % |
| tmax | Antarktis | gelernter Zeitraum je Meldestunde | 384 | 53 % | +0.60 | +0.40 | 10 % | 6 % | 30 % |
| tmax | Asien | Produktion | 4602 | 34 % | +1.19 | +0.90 | 10 % | 7 % | 49 % |
| tmax | Asien | abgeleitet | 3269 | 68 % | +0.46 | +0.00 | 5 % | 3 % | 24 % |
| tmax | Asien | typischer Eintrittszeitpunkt | 4602 | 35 % | +1.13 | +0.80 | 10 % | 8 % | 47 % |
| tmax | Asien | Morgen-Höchstwert zum Vortag | 4602 | 35 % | +1.14 | +0.80 | 10 % | 8 % | 47 % |
| tmax | Asien | gelernter Zeitraum je Meldestunde | 4515 | 36 % | +1.12 | +0.80 | 9 % | 8 % | 47 % |
| tmax | Europa | Produktion | 1448 | 62 % | +0.58 | +0.30 | 6 % | 6 % | 26 % |
| tmax | Europa | abgeleitet | 906 | 83 % | +0.14 | +0.00 | 3 % | 2 % | 12 % |
| tmax | Europa | typischer Eintrittszeitpunkt | 1448 | 61 % | +0.61 | +0.40 | 6 % | 6 % | 27 % |
| tmax | Europa | Morgen-Höchstwert zum Vortag | 1448 | 62 % | +0.58 | +0.30 | 6 % | 6 % | 26 % |
| tmax | Europa | gelernter Zeitraum je Meldestunde | 1448 | 63 % | +0.56 | +0.30 | 6 % | 5 % | 26 % |
| tmax | Nord- und Mittelamerika | Produktion | 191 | 40 % | +1.06 | +0.60 | 10 % | 5 % | 45 % |
| tmax | Nord- und Mittelamerika | abgeleitet | 167 | 55 % | -0.42 | -0.10 | 1 % | 4 % | 41 % |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 189 | 44 % | +0.55 | +0.10 | 2 % | 11 % | 44 % |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 188 | 50 % | +0.23 | +0.10 | 2 % | 5 % | 42 % |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 190 | 55 % | -0.01 | +0.00 | 2 % | 4 % | 40 % |
| tmax | Ozeanien, Südwestpazifik | Produktion | 558 | 32 % | +1.00 | +0.80 | 12 % | 8 % | 48 % |
| tmax | Ozeanien, Südwestpazifik | abgeleitet | 543 | 66 % | +0.05 | +0.00 | 9 % | 4 % | 22 % |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 561 | 30 % | +0.96 | +0.80 | 13 % | 8 % | 49 % |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 561 | 30 % | +0.96 | +0.80 | 13 % | 8 % | 49 % |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 561 | 30 % | +0.96 | +0.80 | 13 % | 8 % | 49 % |
| tmax | Südamerika | Produktion | 192 | 47 % | +0.76 | +0.60 | 7 % | 5 % | 41 % |
| tmax | Südamerika | abgeleitet | 141 | 74 % | -0.03 | +0.00 | 2 % | 3 % | 21 % |
| tmax | Südamerika | typischer Eintrittszeitpunkt | 192 | 45 % | +0.78 | +0.60 | 7 % | 5 % | 43 % |
| tmax | Südamerika | Morgen-Höchstwert zum Vortag | 192 | 44 % | +0.76 | +0.60 | 7 % | 5 % | 44 % |
| tmax | Südamerika | gelernter Zeitraum je Meldestunde | 192 | 46 % | +0.73 | +0.60 | 7 % | 5 % | 43 % |
| tmin | Afrika | Produktion | 715 | 44 % | -0.68 | -0.50 | 10 % | 6 % | 41 % |
| tmin | Afrika | abgeleitet | 229 | 59 % | -0.80 | -0.30 | 9 % | 6 % | 26 % |
| tmin | Afrika | typischer Eintrittszeitpunkt | 715 | 39 % | -0.89 | -0.70 | 10 % | 10 % | 41 % |
| tmin | Afrika | Morgen-Höchstwert zum Vortag | 715 | 44 % | -0.68 | -0.50 | 10 % | 6 % | 41 % |
| tmin | Afrika | gelernter Zeitraum je Meldestunde | 703 | 37 % | -0.32 | -0.40 | 10 % | 11 % | 42 % |
| tmin | Antarktis | Produktion | 384 | 48 % | -0.61 | -0.35 | 22 % | 5 % | 25 % |
| tmin | Antarktis | abgeleitet | 265 | 55 % | -0.19 | +0.00 | 28 % | 4 % | 13 % |
| tmin | Antarktis | typischer Eintrittszeitpunkt | 384 | 47 % | -0.63 | -0.40 | 21 % | 6 % | 25 % |
| tmin | Antarktis | Morgen-Höchstwert zum Vortag | 384 | 48 % | -0.61 | -0.35 | 22 % | 5 % | 25 % |
| tmin | Antarktis | gelernter Zeitraum je Meldestunde | 384 | 50 % | -0.51 | -0.20 | 21 % | 6 % | 23 % |
| tmin | Asien | Produktion | 4597 | 30 % | -0.90 | -0.60 | 18 % | 5 % | 48 % |
| tmin | Asien | abgeleitet | 3270 | 38 % | -0.37 | +0.00 | 25 % | 4 % | 34 % |
| tmin | Asien | typischer Eintrittszeitpunkt | 4597 | 30 % | -0.91 | -0.60 | 17 % | 5 % | 48 % |
| tmin | Asien | Morgen-Höchstwert zum Vortag | 4597 | 30 % | -0.90 | -0.60 | 18 % | 5 % | 48 % |
| tmin | Asien | gelernter Zeitraum je Meldestunde | 4421 | 31 % | -0.90 | -0.60 | 18 % | 5 % | 47 % |
| tmin | Europa | Produktion | 1442 | 60 % | -0.45 | -0.20 | 10 % | 3 % | 27 % |
| tmin | Europa | abgeleitet | 902 | 80 % | -0.02 | +0.00 | 4 % | 1 % | 14 % |
| tmin | Europa | typischer Eintrittszeitpunkt | 1442 | 59 % | -0.46 | -0.20 | 10 % | 3 % | 27 % |
| tmin | Europa | Morgen-Höchstwert zum Vortag | 1442 | 60 % | -0.45 | -0.20 | 10 % | 3 % | 27 % |
| tmin | Europa | gelernter Zeitraum je Meldestunde | 1442 | 60 % | -0.42 | -0.20 | 10 % | 3 % | 27 % |
| tmin | Nord- und Mittelamerika | Produktion | 191 | 49 % | -1.28 | -0.50 | 6 % | 4 % | 41 % |
| tmin | Nord- und Mittelamerika | abgeleitet | 167 | 47 % | -0.09 | +0.00 | 1 % | 4 % | 48 % |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 190 | 45 % | -1.13 | -0.50 | 4 % | 7 % | 44 % |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 191 | 49 % | -1.28 | -0.50 | 6 % | 4 % | 41 % |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 190 | 44 % | -0.93 | -0.40 | 4 % | 7 % | 45 % |
| tmin | Ozeanien, Südwestpazifik | Produktion | 572 | 34 % | -0.69 | -0.50 | 38 % | 4 % | 25 % |
| tmin | Ozeanien, Südwestpazifik | abgeleitet | 549 | 44 % | -0.18 | +0.00 | 37 % | 2 % | 17 % |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 572 | 34 % | -0.69 | -0.50 | 38 % | 4 % | 25 % |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 572 | 34 % | -0.69 | -0.50 | 38 % | 4 % | 25 % |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 572 | 34 % | -0.69 | -0.50 | 38 % | 4 % | 25 % |
| tmin | Südamerika | Produktion | 193 | 46 % | -1.12 | -0.60 | 11 % | 8 % | 35 % |
| tmin | Südamerika | abgeleitet | 141 | 60 % | -0.62 | -0.10 | 8 % | 7 % | 26 % |
| tmin | Südamerika | typischer Eintrittszeitpunkt | 193 | 46 % | -1.12 | -0.60 | 11 % | 8 % | 35 % |
| tmin | Südamerika | Morgen-Höchstwert zum Vortag | 193 | 46 % | -1.12 | -0.60 | 11 % | 8 % | 35 % |
| tmin | Südamerika | gelernter Zeitraum je Meldestunde | 193 | 55 % | -0.73 | -0.10 | 10 % | 6 % | 29 % |

SSOD, Einzelmeldungen nach Meldestunde (ab 100 Meldungen):

| Element | Kontinent | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Afrika | 00 UTC | 399 | 9 % | +2.42 | +2.10 | 7 % | 5 % | 79 % |
| tmax | Afrika | 12 UTC | 401 | 16 % | +1.77 | +1.70 | 8 % | 6 % | 69 % |
| tmax | Afrika | 18 UTC | 689 | 19 % | +1.82 | +1.50 | 9 % | 7 % | 64 % |
| tmax | Antarktis | 00 UTC | 153 | 37 % | +0.57 | +0.50 | 15 % | 11 % | 37 % |
| tmax | Antarktis | 12 UTC | 205 | 35 % | +0.30 | +0.40 | 17 % | 8 % | 40 % |
| tmax | Asien | 01 UTC | 201 | 38 % | +0.61 | +0.40 | 40 % | 2 % | 20 % |
| tmax | Asien | 02 UTC | 196 | 37 % | +0.56 | +0.40 | 41 % | 2 % | 20 % |
| tmax | Asien | 03 UTC | 452 | 23 % | +1.02 | +1.00 | 16 % | 8 % | 53 % |
| tmax | Asien | 04 UTC | 200 | 39 % | +0.59 | +0.50 | 38 % | 2 % | 20 % |
| tmax | Asien | 05 UTC | 197 | 42 % | +0.65 | +0.40 | 36 % | 2 % | 19 % |
| tmax | Asien | 07 UTC | 201 | 52 % | +0.83 | +0.40 | 27 % | 2 % | 18 % |
| tmax | Asien | 08 UTC | 193 | 56 % | +0.85 | +0.50 | 24 % | 3 % | 17 % |
| tmax | Asien | 09 UTC | 105 | 43 % | +0.37 | +0.50 | 17 % | 1 % | 39 % |
| tmax | Asien | 10 UTC | 200 | 65 % | +0.57 | +0.40 | 8 % | 7 % | 20 % |
| tmax | Asien | 11 UTC | 200 | 68 % | +0.52 | +0.40 | 7 % | 5 % | 20 % |
| tmax | Asien | 12 UTC | 2910 | 35 % | +1.10 | +0.80 | 10 % | 8 % | 46 % |
| tmax | Asien | 13 UTC | 201 | 68 % | +0.52 | +0.40 | 7 % | 4 % | 20 % |
| tmax | Asien | 14 UTC | 198 | 69 % | +0.46 | +0.40 | 7 % | 4 % | 19 % |
| tmax | Asien | 15 UTC | 233 | 36 % | +0.99 | +0.70 | 7 % | 7 % | 50 % |
| tmax | Asien | 16 UTC | 199 | 71 % | +0.45 | +0.40 | 7 % | 4 % | 18 % |
| tmax | Asien | 17 UTC | 198 | 63 % | +0.49 | +0.40 | 17 % | 3 % | 18 % |
| tmax | Asien | 18 UTC | 1464 | 38 % | +0.95 | +0.70 | 7 % | 6 % | 49 % |
| tmax | Asien | 19 UTC | 196 | 37 % | +0.60 | +0.50 | 42 % | 2 % | 20 % |
| tmax | Asien | 20 UTC | 198 | 37 % | +0.63 | +0.50 | 41 % | 2 % | 20 % |
| tmax | Asien | 22 UTC | 195 | 36 % | +0.62 | +0.50 | 42 % | 2 % | 20 % |
| tmax | Asien | 23 UTC | 197 | 37 % | +0.62 | +0.50 | 42 % | 2 % | 20 % |
| tmax | Europa | 06 UTC | 172 | 22 % | -1.80 | -1.30 | 17 % | 6 % | 55 % |
| tmax | Europa | 18 UTC | 1379 | 60 % | +0.41 | +0.30 | 5 % | 6 % | 30 % |
| tmax | Nord- und Mittelamerika | 00 UTC | 108 | 52 % | +0.00 | +0.20 | 3 % | 6 % | 40 % |
| tmax | Nord- und Mittelamerika | 12 UTC | 132 | 23 % | +0.28 | +0.30 | 17 % | 2 % | 58 % |
| tmax | Nord- und Mittelamerika | 18 UTC | 114 | 46 % | -0.99 | -0.40 | 3 % | 0 % | 52 % |
| tmax | Ozeanien, Südwestpazifik | 12 UTC | 340 | 34 % | +1.05 | +0.80 | 12 % | 7 % | 47 % |
| tmax | Ozeanien, Südwestpazifik | 13 UTC | 116 | 27 % | +0.89 | +0.75 | 14 % | 8 % | 52 % |
| tmax | Südamerika | 00 UTC | 191 | 46 % | +0.72 | +0.60 | 6 % | 5 % | 43 % |
| tmin | Afrika | 00 UTC | 399 | 32 % | +1.01 | +0.80 | 14 % | 7 % | 48 % |
| tmin | Afrika | 06 UTC | 686 | 42 % | -0.57 | -0.50 | 9 % | 7 % | 42 % |
| tmin | Afrika | 12 UTC | 400 | 47 % | -0.08 | -0.40 | 8 % | 5 % | 39 % |
| tmin | Afrika | 18 UTC | 402 | 7 % | +4.99 | +4.10 | 3 % | 1 % | 89 % |
| tmin | Antarktis | 00 UTC | 217 | 37 % | -0.34 | -0.10 | 20 % | 9 % | 34 % |
| tmin | Antarktis | 12 UTC | 137 | 61 % | -0.48 | -0.40 | 9 % | 4 % | 26 % |
| tmin | Asien | 00 UTC | 2050 | 22 % | -0.30 | -0.20 | 36 % | 4 % | 39 % |
| tmin | Asien | 01 UTC | 201 | 61 % | +0.16 | -0.10 | 28 % | 2 % | 8 % |
| tmin | Asien | 02 UTC | 196 | 63 % | +0.20 | -0.10 | 26 % | 2 % | 9 % |
| tmin | Asien | 03 UTC | 1205 | 18 % | -1.08 | -1.30 | 11 % | 6 % | 65 % |
| tmin | Asien | 04 UTC | 200 | 64 % | +0.22 | -0.10 | 26 % | 2 % | 8 % |
| tmin | Asien | 05 UTC | 197 | 64 % | +0.23 | -0.10 | 27 % | 2 % | 7 % |
| tmin | Asien | 06 UTC | 1486 | 37 % | +0.12 | -0.20 | 12 % | 4 % | 47 % |
| tmin | Asien | 07 UTC | 201 | 63 % | +0.22 | -0.10 | 27 % | 2 % | 8 % |
| tmin | Asien | 08 UTC | 193 | 62 % | +0.23 | -0.10 | 27 % | 3 % | 8 % |
| tmin | Asien | 10 UTC | 200 | 64 % | +0.21 | -0.10 | 26 % | 2 % | 8 % |
| tmin | Asien | 11 UTC | 200 | 64 % | +0.20 | -0.10 | 25 % | 2 % | 10 % |
| tmin | Asien | 13 UTC | 201 | 64 % | +0.19 | -0.10 | 24 % | 2 % | 10 % |
| tmin | Asien | 14 UTC | 198 | 65 % | +0.20 | -0.10 | 24 % | 2 % | 10 % |
| tmin | Asien | 16 UTC | 199 | 66 % | +0.16 | -0.10 | 22 % | 2 % | 10 % |
| tmin | Asien | 17 UTC | 198 | 64 % | +0.20 | +0.00 | 21 % | 2 % | 13 % |
| tmin | Asien | 19 UTC | 196 | 45 % | +0.20 | +0.10 | 33 % | 5 % | 16 % |
| tmin | Asien | 20 UTC | 198 | 48 % | +0.16 | +0.10 | 34 % | 3 % | 14 % |
| tmin | Asien | 21 UTC | 106 | 11 % | -0.15 | -0.20 | 43 % | 4 % | 42 % |
| tmin | Asien | 22 UTC | 195 | 52 % | -0.01 | +0.00 | 39 % | 2 % | 8 % |
| tmin | Asien | 23 UTC | 197 | 52 % | -0.09 | -0.20 | 40 % | 2 % | 6 % |
| tmin | Europa | 03 UTC | 258 | 32 % | +0.15 | +0.00 | 24 % | 2 % | 42 % |
| tmin | Europa | 06 UTC | 1379 | 48 % | +0.02 | -0.20 | 14 % | 3 % | 34 % |
| tmin | Europa | 18 UTC | 175 | 46 % | +0.62 | +0.50 | 6 % | 3 % | 44 % |
| tmin | Nord- und Mittelamerika | 12 UTC | 153 | 54 % | +0.58 | +0.00 | 4 % | 1 % | 41 % |
| tmin | Nord- und Mittelamerika | 18 UTC | 110 | 56 % | -0.23 | -0.10 | 6 % | 3 % | 36 % |
| tmin | Ozeanien, Südwestpazifik | 00 UTC | 349 | 27 % | -0.69 | -0.70 | 41 % | 5 % | 27 % |
| tmin | Ozeanien, Südwestpazifik | 01 UTC | 120 | 26 % | -0.27 | -0.30 | 61 % | 1 % | 12 % |
| tmin | Südamerika | 12 UTC | 190 | 46 % | -0.84 | -0.50 | 14 % | 7 % | 33 % |

### Ohne Referenz: gemeldete Extreme gegen die eigenen Terminwerte (alle Kontinente)

Abweichung = gemeldetes Extrem − aus den Terminwerten desselben Ortstags abgeleitetes Extrem (beim Maximum systematisch positiv, weil Termine die Spitze verfehlen). Vortags- bzw. Folgetagssignatur: Der gemeldete Wert liegt um mehr als 1 °C näher am abgeleiteten Extrem des Nachbartags als am eigenen Tag. Nur gemeldete Extreme; in Nordamerika mit dem GHCN-Vergleich oben abzugleichen.

| Element | Kontinent | Verfahren | Stationstage | mittlere Abw. | Median | ±1 °C | Vortagssignatur | Folgetagssignatur |
|---|---|---|---|---|---|---|---|---|
| tmax | Afrika | Produktion | 3197 | +0.85 | +0.60 | 74 % | 5 % | 6 % |
| tmax | Afrika | typischer Eintrittszeitpunkt | 3185 | +0.83 | +0.60 | 74 % | 4 % | 6 % |
| tmax | Afrika | Morgen-Höchstwert zum Vortag | 3184 | +0.80 | +0.60 | 75 % | 4 % | 5 % |
| tmax | Afrika | gelernter Zeitraum je Meldestunde | 3183 | +0.79 | +0.60 | 75 % | 4 % | 5 % |
| tmax | Antarktis | Produktion | 249 | +0.96 | +0.70 | 69 % | 10 % | 4 % |
| tmax | Antarktis | typischer Eintrittszeitpunkt | 246 | +1.05 | +0.80 | 63 % | 8 % | 9 % |
| tmax | Antarktis | Morgen-Höchstwert zum Vortag | 249 | +0.93 | +0.70 | 69 % | 6 % | 7 % |
| tmax | Antarktis | gelernter Zeitraum je Meldestunde | 249 | +0.81 | +0.50 | 76 % | 6 % | 4 % |
| tmax | Asien | Produktion | 19786 | +0.59 | +0.30 | 82 % | 4 % | 3 % |
| tmax | Asien | typischer Eintrittszeitpunkt | 19783 | +0.55 | +0.30 | 84 % | 2 % | 3 % |
| tmax | Asien | Morgen-Höchstwert zum Vortag | 19785 | +0.54 | +0.30 | 84 % | 3 % | 2 % |
| tmax | Asien | gelernter Zeitraum je Meldestunde | 19761 | +0.51 | +0.30 | 86 % | 2 % | 2 % |
| tmax | Europa | Produktion | 8784 | +0.23 | +0.10 | 95 % | 1 % | 1 % |
| tmax | Europa | typischer Eintrittszeitpunkt | 8785 | +0.26 | +0.10 | 94 % | 1 % | 2 % |
| tmax | Europa | Morgen-Höchstwert zum Vortag | 8785 | +0.24 | +0.10 | 95 % | 1 % | 1 % |
| tmax | Europa | gelernter Zeitraum je Meldestunde | 8784 | +0.22 | +0.10 | 96 % | 0 % | 0 % |
| tmax | Nord- und Mittelamerika | Produktion | 21336 | +2.17 | +1.10 | 49 % | 37 % | 13 % |
| tmax | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 21312 | +1.43 | +0.70 | 59 % | 9 % | 21 % |
| tmax | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 21310 | +0.96 | +0.60 | 70 % | 5 % | 9 % |
| tmax | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 21266 | +0.68 | +0.40 | 80 % | 4 % | 3 % |
| tmax | Ozeanien, Südwestpazifik | Produktion | 5992 | +0.90 | +0.70 | 71 % | 4 % | 4 % |
| tmax | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 5992 | +0.89 | +0.70 | 72 % | 3 % | 3 % |
| tmax | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 5992 | +0.88 | +0.70 | 72 % | 3 % | 3 % |
| tmax | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 5992 | +0.88 | +0.70 | 72 % | 3 % | 3 % |
| tmax | Südamerika | Produktion | 1953 | +0.87 | +0.60 | 71 % | 5 % | 5 % |
| tmax | Südamerika | typischer Eintrittszeitpunkt | 1953 | +0.85 | +0.60 | 72 % | 4 % | 5 % |
| tmax | Südamerika | Morgen-Höchstwert zum Vortag | 1953 | +0.75 | +0.60 | 75 % | 4 % | 4 % |
| tmax | Südamerika | gelernter Zeitraum je Meldestunde | 1953 | +0.81 | +0.60 | 73 % | 4 % | 4 % |
| tmin | Afrika | Produktion | 3206 | -0.58 | -0.30 | 84 % | 3 % | 3 % |
| tmin | Afrika | typischer Eintrittszeitpunkt | 3207 | -0.60 | -0.30 | 83 % | 4 % | 4 % |
| tmin | Afrika | Morgen-Höchstwert zum Vortag | 3206 | -0.58 | -0.30 | 84 % | 3 % | 3 % |
| tmin | Afrika | gelernter Zeitraum je Meldestunde | 3170 | -0.54 | -0.20 | 85 % | 3 % | 3 % |
| tmin | Antarktis | Produktion | 252 | -0.73 | -0.50 | 70 % | 6 % | 4 % |
| tmin | Antarktis | typischer Eintrittszeitpunkt | 253 | -0.77 | -0.60 | 66 % | 7 % | 6 % |
| tmin | Antarktis | Morgen-Höchstwert zum Vortag | 252 | -0.73 | -0.50 | 70 % | 6 % | 4 % |
| tmin | Antarktis | gelernter Zeitraum je Meldestunde | 253 | -0.57 | -0.30 | 77 % | 5 % | 6 % |
| tmin | Asien | Produktion | 19818 | -0.76 | -0.40 | 77 % | 6 % | 3 % |
| tmin | Asien | typischer Eintrittszeitpunkt | 19817 | -0.77 | -0.40 | 76 % | 6 % | 4 % |
| tmin | Asien | Morgen-Höchstwert zum Vortag | 19818 | -0.76 | -0.40 | 77 % | 6 % | 3 % |
| tmin | Asien | gelernter Zeitraum je Meldestunde | 19777 | -0.73 | -0.40 | 78 % | 5 % | 3 % |
| tmin | Europa | Produktion | 8788 | -0.49 | -0.10 | 85 % | 5 % | 2 % |
| tmin | Europa | typischer Eintrittszeitpunkt | 8788 | -0.50 | -0.10 | 84 % | 5 % | 2 % |
| tmin | Europa | Morgen-Höchstwert zum Vortag | 8788 | -0.49 | -0.10 | 85 % | 5 % | 2 % |
| tmin | Europa | gelernter Zeitraum je Meldestunde | 8787 | -0.46 | -0.10 | 86 % | 5 % | 2 % |
| tmin | Nord- und Mittelamerika | Produktion | 21215 | -1.74 | -0.80 | 55 % | 24 % | 12 % |
| tmin | Nord- und Mittelamerika | typischer Eintrittszeitpunkt | 21209 | -1.55 | -1.10 | 49 % | 15 % | 15 % |
| tmin | Nord- und Mittelamerika | Morgen-Höchstwert zum Vortag | 21215 | -1.74 | -0.80 | 55 % | 24 % | 12 % |
| tmin | Nord- und Mittelamerika | gelernter Zeitraum je Meldestunde | 21202 | -0.89 | -0.60 | 68 % | 5 % | 6 % |
| tmin | Ozeanien, Südwestpazifik | Produktion | 6029 | -0.39 | -0.20 | 91 % | 2 % | 1 % |
| tmin | Ozeanien, Südwestpazifik | typischer Eintrittszeitpunkt | 6029 | -0.39 | -0.20 | 91 % | 2 % | 1 % |
| tmin | Ozeanien, Südwestpazifik | Morgen-Höchstwert zum Vortag | 6029 | -0.39 | -0.20 | 91 % | 2 % | 1 % |
| tmin | Ozeanien, Südwestpazifik | gelernter Zeitraum je Meldestunde | 5998 | -0.39 | -0.20 | 91 % | 2 % | 1 % |
| tmin | Südamerika | Produktion | 1984 | -0.47 | -0.30 | 87 % | 3 % | 2 % |
| tmin | Südamerika | typischer Eintrittszeitpunkt | 1984 | -0.47 | -0.30 | 87 % | 3 % | 2 % |
| tmin | Südamerika | Morgen-Höchstwert zum Vortag | 1984 | -0.47 | -0.30 | 87 % | 3 % | 2 % |
| tmin | Südamerika | gelernter Zeitraum je Meldestunde | 1983 | -0.21 | +0.00 | 94 % | 2 % | 1 % |

### Produktion: gemeldete und abgeleitete Extreme

| Element | Kontinent | Quelle | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | derived | 85 | 53 % | -0.67 | -0.50 | 2 % | 5 % | 40 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | reported | 15725 | 54 % | +1.65 | +0.00 | 42 % | 0 % | 4 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | derived | 63 | 27 % | -0.73 | -0.60 | 16 % | 8 % | 49 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | reported | 60 | 92 % | +0.06 | +0.00 | 8 % | 0 % | 0 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | derived | 90 | 33 % | +0.88 | +0.70 | 8 % | 6 % | 53 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | reported | 15717 | 63 % | -0.91 | +0.00 | 22 % | 1 % | 14 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | derived | 63 | 41 % | +0.54 | +0.60 | 16 % | 3 % | 40 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | reported | 60 | 90 % | -0.04 | +0.00 | 3 % | 0 % | 7 % | zu wenige Daten |

### Produktion nach GHCN-Quelle

Quellkennung des nationalen Werts laut GHCN-Daily (z. B. E = ECA&D, C = Kanada, a = Australien, 1/W = USA).

| Element | Kontinent | GHCN-Quelle | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 1 | 3326 | 57 % | +1.73 | +0.00 | 39 % | 0 % | 4 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | C | 12115 | 52 % | +1.64 | +0.00 | 44 % | 0 % | 4 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | D | 174 | 77 % | +0.33 | +0.00 | 10 % | 1 % | 12 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | H | 58 | 66 % | +0.49 | +0.00 | 9 % | 3 % | 22 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | R | 20 | 55 % | +1.86 | +0.50 | 45 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | d | 117 | 66 % | +0.98 | +0.00 | 19 % | 0 % | 15 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 1 | 40 | 62 % | -0.23 | +0.00 | 15 % | 5 % | 18 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | D | 60 | 53 % | -0.57 | -0.50 | 7 % | 5 % | 35 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | H | 23 | 65 % | +0.03 | +0.00 | 22 % | 0 % | 13 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 1 | 3324 | 67 % | -0.64 | +0.00 | 15 % | 1 % | 17 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | C | 12115 | 62 % | -0.98 | +0.00 | 24 % | 1 % | 14 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | D | 173 | 68 % | -0.73 | +0.00 | 22 % | 1 % | 10 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | H | 58 | 40 % | -0.33 | +0.00 | 12 % | 3 % | 45 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | R | 20 | 75 % | -0.18 | -0.15 | 0 % | 0 % | 25 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | d | 117 | 60 % | -1.01 | +0.00 | 15 % | 3 % | 22 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 1 | 40 | 65 % | +0.33 | +0.00 | 10 % | 2 % | 22 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | D | 60 | 62 % | +0.34 | +0.00 | 10 % | 0 % | 28 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | H | 23 | 74 % | -0.06 | -0.10 | 9 % | 4 % | 13 % | zu wenige Daten |

### Nur aus Terminwerten abgeleitet

Alle Stationstage mit genügend Terminwerten, ohne gemeldete Extreme.

| Element | Kontinent | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 15615 | 58 % | -0.62 | -0.50 | 5 % | 3 % | 34 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 103 | 25 % | -0.83 | -0.60 | 14 % | 7 % | 54 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 15614 | 46 % | +0.86 | +0.60 | 7 % | 4 % | 43 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 103 | 41 % | +0.64 | +0.60 | 16 % | 6 % | 37 % | nicht erfüllt |

### Einzelmeldungen nach Meldestunde

Jede gemeldete Extremwertgruppe einzeln, zugeordnet wie in der Produktion zum Ortsdatum ihres Meldezeitpunkts.

| Element | Kontinent | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00 UTC | 15421 | 71 % | -0.65 | +0.00 | 2 % | 2 % | 25 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 15616 | 50 % | -0.44 | +0.00 | 34 % | 1 % | 15 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 09 UTC | 331 | 94 % | +0.01 | +0.00 | 5 % | 0 % | 2 % | erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 15177 | 13 % | +0.12 | +0.00 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 15563 | 47 % | -1.47 | -0.60 | 6 % | 3 % | 44 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 00 UTC | 39 | 97 % | -0.03 | +0.00 | 0 % | 0 % | 3 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 06 UTC | 40 | 57 % | -0.47 | -0.50 | 10 % | 2 % | 30 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 12 UTC | 20 | 50 % | -0.09 | -0.10 | 45 % | 0 % | 5 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 18 UTC | 40 | 0 % | -4.04 | -3.90 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 00 UTC | 15451 | 63 % | +0.91 | +0.00 | 5 % | 2 % | 31 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 15615 | 55 % | +0.08 | +0.00 | 38 % | 1 % | 6 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 09 UTC | 332 | 93 % | +0.11 | +0.10 | 5 % | 0 % | 2 % | erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 15594 | 37 % | +1.34 | +0.50 | 14 % | 2 % | 46 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 15512 | 46 % | +0.62 | +0.00 | 13 % | 2 % | 39 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 00 UTC | 59 | 49 % | +0.56 | +0.50 | 17 % | 10 % | 24 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 06 UTC | 40 | 40 % | +0.84 | +0.60 | 25 % | 15 % | 20 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 12 UTC | 40 | 38 % | +0.90 | +0.60 | 25 % | 15 % | 22 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 18 UTC | 40 | 92 % | -0.01 | +0.00 | 2 % | 0 % | 5 % | zu wenige Daten |

### Einzelmeldungen nach gelerntem Zeitraum (ab 100 Meldungen)

Zeitraum je Station und Meldestunde aus den Terminwerten des Archivs (Grundlage von „gelernter Zeitraum“).

| Element | Kontinent | Meldestunde | Zeitraum | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00 UTC | 12 h | 9033 | 64 % | -0.84 | +0.00 | 2 % | 2 % | 31 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 00 UTC | 18 h | 5066 | 78 % | -0.46 | +0.00 | 1 % | 1 % | 19 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 00 UTC | 24 h | 1322 | 91 % | -0.16 | +0.00 | 1 % | 1 % | 7 % | erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 12 h | 154 | 54 % | -0.17 | +0.00 | 10 % | 6 % | 30 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 24 h | 12228 | 60 % | +0.05 | +0.00 | 40 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06 UTC | 6 h | 3233 | 15 % | -2.31 | -2.20 | 14 % | 3 % | 68 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 09 UTC | 24 h | 331 | 94 % | +0.01 | +0.00 | 5 % | 0 % | 2 % | erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 24 h | 3957 | 12 % | +0.12 | -0.20 | 87 % | 0 % | 1 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | 3 h | 790 | 13 % | +0.15 | +0.00 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12 UTC | nicht bestimmbar | 10352 | 13 % | +0.12 | +0.00 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 12 h | 14139 | 47 % | -1.49 | -0.60 | 6 % | 3 % | 44 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18 UTC | 18 h | 1370 | 41 % | -1.32 | -0.80 | 7 % | 4 % | 48 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 12 h | 113 | 52 % | +1.22 | +0.50 | 5 % | 1 % | 42 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 18 h | 10098 | 65 % | +0.89 | +0.00 | 4 % | 1 % | 29 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 24 h | 4061 | 65 % | +0.81 | +0.00 | 4 % | 1 % | 30 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 00 UTC | 6 h | 1178 | 35 % | +1.37 | +0.70 | 10 % | 5 % | 50 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 12 h | 1016 | 47 % | +0.60 | +0.50 | 9 % | 5 % | 38 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06 UTC | 24 h | 14446 | 56 % | +0.04 | +0.00 | 40 % | 0 % | 4 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 09 UTC | 24 h | 332 | 93 % | +0.11 | +0.10 | 5 % | 0 % | 2 % | erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 12 h | 6578 | 34 % | +1.38 | +0.50 | 16 % | 2 % | 48 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 18 h | 8826 | 39 % | +1.31 | +0.50 | 13 % | 3 % | 46 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12 UTC | 24 h | 190 | 52 % | +1.07 | +0.00 | 10 % | 2 % | 36 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 12 h | 727 | 44 % | +0.92 | +0.00 | 7 % | 2 % | 47 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 24 h | 12569 | 47 % | +0.47 | +0.00 | 14 % | 2 % | 36 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18 UTC | 6 h | 2202 | 43 % | +1.37 | +0.60 | 6 % | 2 % | 49 % | nicht erfüllt |

### Einzelmeldungen nach Ortszeit

| Element | Kontinent | Ortszeit | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 00–05 Uhr | 15227 | 13 % | -0.10 | -0.20 | 81 % | 0 % | 6 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 06–11 Uhr | 15522 | 25 % | -1.01 | -0.90 | 43 % | 2 % | 30 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 12–17 Uhr | 15475 | 67 % | -0.74 | +0.00 | 3 % | 2 % | 28 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 18–23 Uhr | 15884 | 77 % | -0.59 | +0.00 | 2 % | 1 % | 20 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 00–05 Uhr | 19 | 47 % | -0.09 | -0.20 | 47 % | 0 % | 5 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 06–11 Uhr | 40 | 0 % | -4.04 | -3.90 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 12–17 Uhr | 39 | 97 % | -0.03 | +0.00 | 0 % | 0 % | 3 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 18–23 Uhr | 41 | 58 % | -0.46 | -0.50 | 10 % | 2 % | 29 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 00–05 Uhr | 15603 | 25 % | +0.81 | +0.60 | 45 % | 2 % | 28 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 06–11 Uhr | 15527 | 45 % | +0.82 | +0.00 | 13 % | 2 % | 40 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 12–17 Uhr | 15485 | 53 % | +0.87 | +0.00 | 9 % | 2 % | 36 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 18–23 Uhr | 15889 | 78 % | +0.44 | +0.00 | 3 % | 1 % | 18 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 00–05 Uhr | 40 | 38 % | +0.90 | +0.60 | 25 % | 15 % | 22 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 06–11 Uhr | 41 | 90 % | +0.05 | +0.00 | 2 % | 0 % | 7 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 12–17 Uhr | 58 | 50 % | +0.52 | +0.50 | 17 % | 10 % | 22 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 18–23 Uhr | 40 | 40 % | +0.84 | +0.60 | 25 % | 15 % | 20 % | zu wenige Daten |

### Einzelmeldungen nach geschätztem Extremwertzeitraum

| Element | Kontinent | Zeitraum | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | nicht bestimmbar | 1 | 0 % | -4.00 | -4.00 | 100 % | 0 % | 0 % | zu wenige Daten |
| tmax | Nord- und Mittelamerika | unvereinbar schon mit 6 h | 1933 | 2 % | -4.88 | -4.20 | 96 % | 0 % | 2 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 12 h, nicht 24 h | 10020 | 38 % | -1.74 | -1.10 | 1 % | 4 % | 57 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 24 h | 48073 | 51 % | -0.07 | +0.00 | 37 % | 1 % | 11 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | vereinbar mit 6 h, nicht 12 h | 2081 | 3 % | -3.74 | -3.30 | 6 % | 4 % | 86 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 12 h, nicht 24 h | 40 | 0 % | -4.04 | -3.90 | 0 % | 0 % | 100 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 24 h | 97 | 73 % | -0.21 | +0.00 | 12 % | 1 % | 13 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | vereinbar mit 6 h, nicht 12 h | 2 | 0 % | -0.85 | -0.85 | 50 % | 0 % | 50 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | nicht bestimmbar | 1 | 100 % | +0.00 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | unvereinbar schon mit 6 h | 20 | 5 % | +1.47 | +0.30 | 5 % | 5 % | 85 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | vereinbar mit 12 h, nicht 24 h | 6305 | 37 % | +1.28 | +0.10 | 1 % | 3 % | 59 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | vereinbar mit 24 h | 55555 | 53 % | +0.65 | +0.00 | 19 % | 2 % | 27 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | vereinbar mit 6 h, nicht 12 h | 623 | 4 % | +2.61 | +2.20 | 10 % | 5 % | 82 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 12 h, nicht 24 h | 23 | 39 % | +1.02 | +0.60 | 22 % | 13 % | 26 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 24 h | 147 | 58 % | +0.47 | +0.20 | 16 % | 8 % | 18 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | vereinbar mit 6 h, nicht 12 h | 9 | 22 % | +1.09 | +1.10 | 33 % | 33 % | 11 % | zu wenige Daten |

### Einzelmeldungen nach Abstand zur vorigen Meldung derselben Gruppe

| Element | Kontinent | Abstand | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | Nord- und Mittelamerika | 12 h | 187 | 19 % | -2.06 | -1.70 | 17 % | 5 % | 59 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 24 h | 110 | 49 % | -0.41 | +0.00 | 36 % | 1 % | 14 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | 3 h | 325 | 94 % | +0.01 | +0.00 | 5 % | 0 % | 2 % | erfüllt |
| tmax | Nord- und Mittelamerika | 6 h | 61015 | 46 % | -0.61 | +0.00 | 32 % | 1 % | 21 % | nicht erfüllt |
| tmax | Nord- und Mittelamerika | andere | 471 | 44 % | -1.02 | +0.00 | 10 % | 2 % | 44 % | nicht erfüllt |
| tmax | Ozeanien, Südwestpazifik | 12 h | 41 | 2 % | -3.95 | -3.90 | 0 % | 0 % | 98 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 24 h | 19 | 47 % | -0.09 | -0.20 | 47 % | 0 % | 5 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | 6 h | 78 | 77 % | -0.26 | +0.00 | 5 % | 1 % | 17 % | zu wenige Daten |
| tmax | Ozeanien, Südwestpazifik | andere | 1 | 100 % | +0.00 | +0.00 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmin | Nord- und Mittelamerika | 12 h | 244 | 43 % | +0.53 | +0.10 | 18 % | 4 % | 34 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 24 h | 129 | 54 % | +0.52 | +0.00 | 19 % | 0 % | 26 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 3 h | 653 | 57 % | +0.94 | +0.10 | 17 % | 1 % | 26 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | 6 h | 61354 | 50 % | +0.73 | +0.00 | 17 % | 2 % | 30 % | nicht erfüllt |
| tmin | Nord- und Mittelamerika | andere | 124 | 45 % | +1.15 | +0.40 | 7 % | 1 % | 47 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | 12 h | 1 | 100 % | +0.50 | +0.50 | 0 % | 0 % | 0 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 24 h | 19 | 79 % | -0.07 | -0.10 | 5 % | 0 % | 16 % | zu wenige Daten |
| tmin | Ozeanien, Südwestpazifik | 6 h | 158 | 51 % | +0.64 | +0.50 | 19 % | 11 % | 18 % | nicht erfüllt |
| tmin | Ozeanien, Südwestpazifik | andere | 1 | 0 % | +2.70 | +2.70 | 0 % | 0 % | 100 % | zu wenige Daten |

### WMO-Blöcke, Produktion (ab 100 Stationstagen)

| Element | Block | Stationstage | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|
| tmax | 70 | 369 | 74 % | +0.51 | +0.00 | 11 % | 0 % | 15 % | nicht erfüllt |
| tmax | 71 | 11092 | 52 % | +1.64 | +0.00 | 44 % | 0 % | 4 % | nicht erfüllt |
| tmax | 72 | 3268 | 56 % | +1.76 | +0.00 | 39 % | 0 % | 4 % | nicht erfüllt |
| tmax | 73 | 1043 | 52 % | +1.72 | +0.00 | 43 % | 0 % | 5 % | nicht erfüllt |
| tmax | 91 | 123 | 58 % | -0.34 | +0.00 | 12 % | 4 % | 25 % | nicht erfüllt |
| tmin | 70 | 368 | 66 % | -0.91 | +0.00 | 16 % | 2 % | 16 % | nicht erfüllt |
| tmin | 71 | 11092 | 62 % | -0.95 | +0.00 | 23 % | 1 % | 13 % | nicht erfüllt |
| tmin | 72 | 3266 | 66 % | -0.63 | +0.00 | 15 % | 1 % | 18 % | nicht erfüllt |
| tmin | 73 | 1043 | 54 % | -1.22 | +0.00 | 30 % | 1 % | 15 % | nicht erfüllt |
| tmin | 91 | 123 | 65 % | +0.26 | +0.00 | 10 % | 2 % | 24 % | nicht erfüllt |

### WMO-Blöcke nach Meldestunde (ab 100 Meldungen)

| Element | Block | Meldestunde | Meldungen | ±0,5 °C | mittlere Abw. | Median | = Vortag | = Folgetag | keiner | Kriterium |
|---|---|---|---|---|---|---|---|---|---|---|
| tmax | 70 | 00 UTC | 312 | 59 % | -0.85 | +0.00 | 4 % | 3 % | 35 % | nicht erfüllt |
| tmax | 70 | 06 UTC | 361 | 56 % | -0.16 | +0.00 | 8 % | 4 % | 33 % | nicht erfüllt |
| tmax | 70 | 09 UTC | 331 | 94 % | +0.01 | +0.00 | 5 % | 0 % | 2 % | erfüllt |
| tmax | 70 | 18 UTC | 330 | 41 % | -1.26 | +0.00 | 8 % | 2 % | 49 % | nicht erfüllt |
| tmax | 71 | 00 UTC | 11020 | 67 % | -0.74 | +0.00 | 2 % | 2 % | 28 % | nicht erfüllt |
| tmax | 71 | 06 UTC | 11044 | 61 % | +0.05 | +0.00 | 39 % | 0 % | 0 % | nicht erfüllt |
| tmax | 71 | 12 UTC | 10909 | 13 % | +0.13 | +0.00 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | 71 | 18 UTC | 11020 | 53 % | -1.28 | -0.40 | 6 % | 2 % | 39 % | nicht erfüllt |
| tmax | 72 | 00 UTC | 3012 | 88 % | -0.31 | +0.00 | 1 % | 1 % | 11 % | nicht erfüllt |
| tmax | 72 | 06 UTC | 3139 | 14 % | -2.34 | -2.20 | 14 % | 3 % | 68 % | nicht erfüllt |
| tmax | 72 | 12 UTC | 3163 | 12 % | +0.12 | -0.50 | 87 % | 0 % | 1 % | nicht erfüllt |
| tmax | 72 | 18 UTC | 3136 | 21 % | -2.30 | -1.70 | 7 % | 4 % | 68 % | nicht erfüllt |
| tmax | 73 | 00 UTC | 1043 | 69 % | -0.74 | +0.00 | 2 % | 2 % | 27 % | nicht erfüllt |
| tmax | 73 | 06 UTC | 1036 | 42 % | +0.08 | +0.00 | 58 % | 0 % | 0 % | nicht erfüllt |
| tmax | 73 | 12 UTC | 1034 | 13 % | +0.15 | +0.00 | 87 % | 0 % | 0 % | nicht erfüllt |
| tmax | 73 | 18 UTC | 1043 | 59 % | -1.07 | -0.30 | 5 % | 3 % | 34 % | nicht erfüllt |
| tmin | 70 | 00 UTC | 340 | 39 % | +1.20 | +0.50 | 10 % | 2 % | 48 % | nicht erfüllt |
| tmin | 70 | 06 UTC | 361 | 46 % | +0.51 | +0.00 | 8 % | 2 % | 43 % | nicht erfüllt |
| tmin | 70 | 09 UTC | 332 | 93 % | +0.11 | +0.10 | 5 % | 0 % | 2 % | erfüllt |
| tmin | 70 | 12 UTC | 364 | 21 % | +1.82 | +1.10 | 27 % | 1 % | 51 % | nicht erfüllt |
| tmin | 70 | 18 UTC | 330 | 26 % | +0.79 | +0.60 | 16 % | 3 % | 55 % | nicht erfüllt |
| tmin | 71 | 00 UTC | 11020 | 68 % | +0.82 | +0.00 | 4 % | 1 % | 27 % | nicht erfüllt |
| tmin | 71 | 06 UTC | 11043 | 62 % | +0.00 | +0.00 | 38 % | 0 % | 0 % | nicht erfüllt |
| tmin | 71 | 12 UTC | 11001 | 36 % | +1.32 | +0.40 | 15 % | 3 % | 47 % | nicht erfüllt |
| tmin | 71 | 18 UTC | 10967 | 46 % | +0.44 | +0.00 | 15 % | 2 % | 37 % | nicht erfüllt |
| tmin | 72 | 00 UTC | 3014 | 45 % | +1.17 | +0.60 | 7 % | 3 % | 45 % | nicht erfüllt |
| tmin | 72 | 06 UTC | 3139 | 39 % | +0.36 | +0.10 | 31 % | 3 % | 27 % | nicht erfüllt |
| tmin | 72 | 12 UTC | 3153 | 43 % | +1.31 | +0.50 | 9 % | 3 % | 45 % | nicht erfüllt |
| tmin | 72 | 18 UTC | 3140 | 50 % | +1.19 | +0.10 | 5 % | 2 % | 43 % | nicht erfüllt |
| tmin | 73 | 00 UTC | 1043 | 65 % | +0.93 | +0.00 | 5 % | 1 % | 29 % | nicht erfüllt |
| tmin | 73 | 06 UTC | 1036 | 42 % | -0.03 | +0.00 | 58 % | 0 % | 0 % | nicht erfüllt |
| tmin | 73 | 12 UTC | 1042 | 36 % | +1.45 | +0.40 | 14 % | 1 % | 48 % | nicht erfüllt |
| tmin | 73 | 18 UTC | 1039 | 44 % | +0.69 | +0.00 | 14 % | 2 % | 41 % | nicht erfüllt |

Hinweis: Nationale Dienste grenzen den Klimatag teils anders ab als der Kalendertag in Ortszeit (etwa Beobachtungstermin am Morgen). Auch solche Unterschiede erscheinen hier als Abweichung zum Vortag.
