# Europa · Niederschlag und Schnee

Neue Seite `europa_niederschlag_schnee.html` mit eigenem Datenordner `europe_precip_snow/` und eigenem Workflow.
Sie läuft unabhängig von der Temperatur-Anomalie-Pipeline.

## Quellen (Stufe 1)

| Land | Quelle | Niederschlag | Schneehöhe | Abruf |
|---|---|---|---|---|
| Deutschland | DWD CDC | `more_precip/recent` RS, für Stationen ohne RR-Datei `kl/recent` RSK | SH_TAG bzw. SHK_TAG | ca. 2.000 ZIP-Dateien, 8 parallel |
| Österreich | GeoSphere `klima-v2-1d` | `rr` (06:01–06:00 UTC) | `sh_manu` (Handmessung, −1 = kein Schnee), sonst `sh` | eine API-Anfrage |
| Schweden | SMHI Open Data | Parameter 5 (mm) | Parameter 8 (**Meter**, wird in cm umgerechnet) | je Station `latest-months`, nacheinander wie von SMHI erbeten |
| Finnland | FMI WFS | `rrday` (−1 = kein Niederschlag) | `snow` (−1 = kein Schnee) | `daily::multipointcoverage`, Blöcke von 31 Tagen |

Die Adapter verwenden die vorhandenen Module (`update_station_records`, `update_geosphere_austria_station_cache`,
`update_smhi_sweden_station_cache`, `update_fmi_finland_station_cache`) für Endpunkte, Wiederholungen, Metadaten und XML.
Neu ist nur die Auswahl der Messgrößen (`scripts/europe_precip_snow_sources.py`).

Für Niederschlag und Schnee werden **alle aktiven Stationen** verwendet, nicht nur die Temperaturstationen.
Bei SMHI also auch das Netz `ADDITIONAL`, beim DWD das erweiterte Niederschlagsnetz.

## Datumskonvention

* **Niederschlag:** Datum = Beginn des 24-Stunden-Fensters (06 UTC des Tages bis 06 UTC des Folgetags).
  DWD, GeoSphere, SMHI und FMI liefern so. Bei SMHI wird das Datum aus dem Fensterbeginn `from` bestimmt,
  über mehrere Tage aufsummierte Werte werden verworfen. Bei FMI wurde die Zuordnung mit Stundensummen
  geprüft (Sodankylä, 30.11.2026: `rrday` 7,7 mm = Summe 30.11. 07 UTC bis 01.12. 06 UTC).
* **Schneehöhe:** Datum = Morgentermin (um 06 UTC; DWD 05:50 UTC).
* Eine Zunahme der Schneehöhe ist kein Neuschnee. Neuschnee wird nicht abgeleitet.

## Export

```
europe_precip_snow/index.json                Quellen, Messfenster, Daten, Stationszahlen je Tag, Standardtage
europe_precip_snow/stations.json.gz          Stationsverzeichnis
europe_precip_snow/days/<YYYY-MM-DD>.json.gz idx, rr, rr_f, rr48, rr7, rrm, rrm_n, sd, sd_f, sd_d1, sd_d7
europe_precip_snow/series/<LAND>.json.gz     Tagesreihen je Station (Stationsverlauf)
```

Niederschlag in 0,1 mm, Schneehöhe in cm. `rr48` und `rr7` nur, wenn alle Einzeltage vorliegen. `rrm` ist die
Summe seit Monatsbeginn über die vorhandenen Tage, `rrm_n` deren Anzahl. Die Seite rankt nur vollständige Monate.

Jeder Lauf baut das gleitende Fenster (Standard 100 Tage, höchstens 120 wegen SMHI `latest-months`) vollständig
neu auf. Die gz-Dateien werden ohne Zeitstempel geschrieben; unveränderte Tage erzeugen keinen Commit.

## Ausfälle

Der letzte erfolgreiche Abruf jeder Quelle liegt im Actions-Cache (`.cache/europe-precip-snow`).
Scheitert eine Quelle, wird dieser Stand verwendet und auf der Seite als **veraltet** markiert.
Ohne Cache erscheint die Quelle als **fehlgeschlagen**, ihr Land wird schraffiert. Es springt nie eine andere Quelle ein.
Der Export wird gestoppt, wenn keine Quelle in diesem Lauf erfolgreich war oder weniger als 200 Stationen vorliegen.

## Workflow

**Actions → Update Europe precipitation and snow** (`update-europe-precip-snow.yml`)

* automatisch um 09:23 und 15:23 UTC, außerdem bei Änderungen an den beiden Skripten
* manuell: `sources` (z. B. nur `fmi`) und `days`
* committet nur `europe_precip_snow/` und startet danach den Pages-Deploy

## Lokal testen

```bash
python scripts/build_europe_precip_snow.py --self-test
python scripts/build_europe_precip_snow.py --sample _sample_eps   # synthetische Beispieldaten, nie committen
python -m http.server 8000
# http://localhost:8000/europa_niederschlag_schnee.html?data=_sample_eps/
node tests/test_europa_niederschlag_schnee.cjs
```

Der Pages-Build lehnt Beispieldaten ab (`synthetic` oder `SAMPLE:`-Stationen).

## Nächste Quellen

Als „geplant“ angelegt und auf der Karte schraffiert: MeteoSchweiz, MET Norway Frost, Météo-France, DMI.
Ein neuer Adapter ist eine Funktion `fetch_<quelle>(start, end, log=...) -> SourceData` plus Eintrag in `FETCHERS`
und im Workflow-Standard `sources`.
