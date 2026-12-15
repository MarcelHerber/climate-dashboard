# Unwetter-Outlook (Ensemble, Level 1–3)

Seite: `unwetter_outlook.html` · Pipeline: `scripts/build_unwetter_outlook.py` + `scripts/unwetter_outlook/`
Workflow: `.github/workflows/update-unwetter-outlook.yml` · Daten: Branch `unwetter-outlook-data`, Ordner `data/unwetter-outlook/`

## Ablauf

1. **Modelldaten**
   - Europa: ECMWF IFS ENS Open Data (0,25°, Kontrolllauf + 50 Member), alle 3 h bis +96 h. Felder: `10fg`, `tp`, `mucape`, `mx2t3`, `ptype`, `sf` sowie alle 6 h `10u/10v` und `u/v` 500 hPa.
   - Mitteleuropa (experimentell): DWD ICON-D2-EPS (20 Member) über die Open-Data-Struktur v1 mit `/e/<Member>/`. Parameter werden aus der Verzeichnisliste erkannt (`VMAX_10M`, `TOT_PREC`, `CAPE_ML`, optional `LPI_MAX`, `DHAIL_MX`, `TMAX_2M`, `SNOW_GSP/SNOW_CON`). Natives Gitter → 0,05°-Raster (Maximum je Zelle).
2. **Tagesfelder je Member** (06–06 UTC): max. Böe, 24-h-Niederschlag, Neuschnee (10:1), gefrierender Niederschlag (`ptype` 3/12), Tmax, Gewitter- und Unwetter-Proxys (CAPE + Niederschlag, WMAXSHEAR).
3. **Wahrscheinlichkeit**: Anteil der Member mit Überschreitung im Umkreis von 40 km, leicht geglättet.
4. **Level**: je Gefahr `P(schwer) ≥ l1` → Level 1, `≥ l2` → Level 2, `P(extrem) ≥ l3` (plus Level 2) → Level 3. Gesamtübersicht = höchste Stufe aller Gefahren.
5. **Flächen**: Konturen → Chaikin-Glättung → Vereinfachung → Mindestflächen. Texte und Gebietsnamen automatisch (`places.py`).

## Schwellen anpassen

Alle Schwellen, Level-Wahrscheinlichkeiten und Mindestflächen stehen in `scripts/unwetter_outlook/config.py`. Die Seite liest die Werte aus den veröffentlichten JSON-Dateien, eine Änderung wirkt also ab dem nächsten Lauf.

## Lokal testen (ohne Netz)

```bash
python -m pytest -q tests/test_unwetter_outlook.py
python scripts/build_unwetter_outlook.py --region europe --synthetic --outdir /tmp/preview/data/unwetter-outlook
python -m http.server  # dann unwetter_outlook.html?data=/tmp/... bzw. relativen Pfad über ?data= angeben
```

`?data=<Pfad>` überschreibt die Datenquelle der Seite (Standard: `raw.githubusercontent.com/.../unwetter-outlook-data/...`).

## Hinweise

- Keine amtlichen Warnungen. Hagel und Tornados werden nur über Umgebungsbedingungen abgeschätzt.
- Bei Fehlern einer Region bleibt deren letzter Stand stehen, die andere Region wird trotzdem veröffentlicht.
- Ein neuerer Lauf wird nie durch einen älteren überschrieben. Archiv: die letzten 40 Läufe je Region (`runs/`).
