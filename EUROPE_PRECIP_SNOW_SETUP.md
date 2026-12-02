# Europa · Niederschlag und Schnee

Neue Seite `europa_niederschlag_schnee.html` mit eigenem Datenordner `europe_precip_snow/` und eigenem Workflow.
Sie läuft unabhängig von der Temperatur-Anomalie-Pipeline.

## Quellen

| Land | Quelle | Niederschlag | Schneehöhe | Abruf |
|---|---|---|---|---|
| Deutschland | DWD CDC | `more_precip/recent` RS, für Stationen ohne RR-Datei `kl/recent` RSK | SH_TAG bzw. SHK_TAG | ca. 2.000 ZIP-Dateien, 8 parallel |
| Österreich | GeoSphere `klima-v2-1d` | `rr` (06:01–06:00 UTC) | `sh_manu` (Handmessung, −1 = kein Schnee), sonst `sh` | eine API-Anfrage |
| Schweden | SMHI Open Data | Parameter 5 (mm) | Parameter 8 (**Meter**, wird in cm umgerechnet) | je Station `latest-months`, nacheinander wie von SMHI erbeten |
| Finnland | FMI WFS | `rrday` (−1 = kein Niederschlag) | `snow` (−1 = kein Schnee) | `daily::multipointcoverage`, Blöcke von 31 Tagen |
| Norwegen | MET Norway Frost (Secret `FROST_CLIENT_ID`) | `sum(precipitation_amount P1D)`, nur Zeitversatz PT6H | `surface_snow_thickness` (−1 = keine oder lückenhafte Schneedecke → 0, −3 = nicht messbar → verworfen) | Stationshalter MET.NO; Niederschlag und Schnee getrennt, Blöcke à 10 Stationen, bei HTTP 403 („estimated number of observations … exceeds the maximum“) automatisch weiter geteilt |
| Schweiz | MeteoSchweiz OGD | `rre150d0` (06–06 UTC) | SwissMetNet `htoautd0` (automatisch), manuelle Stationen `hto000d0` | `*_d_recent.csv` je Station aus `ogd-smn` und `ogd-nime`; gleiche Abkürzung: SwissMetNet gewinnt |

Die Adapter verwenden die vorhandenen Module (`update_station_records`, `update_geosphere_austria_station_cache`,
`update_smhi_sweden_station_cache`, `update_fmi_finland_station_cache`,
`update_frost_norway_station_cache`, `update_meteoswiss_switzerland_station_cache`) für Endpunkte, Wiederholungen, Metadaten und XML.
Neu ist nur die Auswahl der Messgrößen (`scripts/europe_precip_snow_sources.py`).

Für Niederschlag und Schnee werden **alle aktiven Stationen** verwendet, nicht nur die Temperaturstationen.
Bei SMHI also auch das Netz `ADDITIONAL`, beim DWD das erweiterte Niederschlagsnetz, bei MeteoSchweiz die manuellen
Niederschlagsstationen (`ogd-nime`).

## Hinweise zur Aktualität

* MeteoSchweiz veröffentlicht die Tagesdateien (`*_d_recent.csv`) mit einigen Tagen Verzug, die manuellen
  Stationen teils deutlich später. Der Datenstand je Land steht in der Länderrangliste und im Methodenteil.
* Frost liefert vorläufige Werte (Qualitätscode 2–4); sie sind auf der Seite als vorläufig markiert.

## Datumskonvention

* **Niederschlag:** Datum = Beginn des 24-Stunden-Fensters (06 UTC des Tages bis 06 UTC des Folgetags).
  DWD, GeoSphere, SMHI, FMI und MeteoSchweiz liefern so. **MET Norway datiert auf das Fensterende**
  (referenceTime D + PT6H = D−1 06 UTC bis D 06 UTC); diese Werte werden um einen Tag zurückgesetzt. Bei SMHI wird das Datum aus dem Fensterbeginn `from` bestimmt,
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

## Aktualitätsampel

Für jede Quelle und jeden Parameter getrennt (Temperatur aus `europe_anomaly/`, Niederschlag und Schneehöhe aus
`europe_precip_snow/`): grün 0–2 Tage, gelb 3–7 Tage, rot über 7 Tage Rückstand, grau keine Daten. Rückstand =
Kalendertage (UTC) zwischen heute und dem Ende des jüngsten Messzeitraums; beim Niederschlag ist das der Folgetag
um 06 UTC. Ein technisch erfolgreicher Abruf mit altem Datenstand bleibt rot.

* Seiten: `dashboard_freshness.js` rechnet die Ampel beim Ansehen neu (ein alter Export erscheint nie als aktuell).
  Beide Europa-Seiten zeigen die Matrix „Datenstand aller Europa-Quellen“.
* Workflow und lokal: `python scripts/source_freshness.py` (Tabelle) bzw. `--markdown` (Step Summary).
  Der Exitcode bleibt 0; mit `--fail-on-red` wird er 1, wenn eine Quelle rot oder grau ist.
* Der Export von Niederschlag und Schnee enthält zusätzlich `sources[].freshness` zum Erzeugungszeitpunkt.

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

Als „geplant“ angelegt und auf der Karte schraffiert: Météo-France, DMI.
Ein neuer Adapter ist eine Funktion `fetch_<quelle>(start, end, log=...) -> SourceData` plus Eintrag in `FETCHERS`
und im Workflow-Standard `sources`.
