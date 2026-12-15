# Diagnose der SYNOP-Tageszuordnung

Nur lesende Diagnose; die produktive Berechnung bleibt unverändert. Erzeugt von
`scripts/diagnose_synop_attribution.py` (Workflow „SYNOP-Tageszuordnung diagnostizieren“).

- `reports/JJJJ-MM-TT.csv.gz`: gesicherte SYNOP-Rohmeldungen je UTC-Tag (Terminwert, gemeldetes Maximum und Minimum)
- `pairs/JJJJ-MM-TT.csv.gz`: Stationstage je Verfahren mit nationalem GHCN-Wert von Vortag, Tag und Folgetag
- `meldungen/JJJJ-MM-TT.csv.gz`: jede gemeldete Extremwertgruppe mit Meldestunde, Zeitraumklasse und GHCN-Vergleich
- `intern/JJJJ-MM-TT.csv.gz`: gemeldete Extreme gegen die aus Terminwerten abgeleiteten Extreme von Vortag, Tag und Folgetag
- `ssod_pairs/`, `ssod_meldungen/`: dasselbe gegen SSOD (GHCN-Quelle 2); nicht unabhängig, nur Plausibilität
- `summary/latest.md`, `summary/latest.json`, `summary/JJJJ-MM-TT.json`: Auswertung
- `state.json`: letzter Schnappschuss und letzte Auswertung
