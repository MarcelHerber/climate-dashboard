#!/usr/bin/env python3
"""MeteoLux · Luxemburg/Findel (WMO 06590): vollständige Tagesreihe TMAX/TMIN ab 1947.

Quelle
  data.public.lu, Datensatz "Daily meteorological parameters - Luxembourg/Findel Airport (WMO ID 06590)",
  Herausgeber MeteoLux, Lizenz CC0. Eine CSV-Datei mit der gesamten Reihe (1947 bis laufend), monatlich ergänzt.
  Die aktuelle Datei-URL wird über die udata-API des Portals ermittelt (sie enthält einen Zeitstempel).

Messgrößen (laut Datensatzbeschreibung)
  DXT  Tagesmaximum der Lufttemperatur in 2 m, 23:46 UTC (D-1) bis 23:45 UTC (D)  -> TMAX
  DNT  Tagesminimum der Lufttemperatur in 2 m, 23:46 UTC (D-1) bis 23:45 UTC (D)  -> TMIN
  DRR06_06 und DINS werden nicht verwendet.

Qualitätsregeln (die Datei hat keine Qualitätsflags)
  * leere oder nichtnumerische Felder -> fehlend
  * grobe Plausibilität (fängt Kodier-/Füllwertfehler, nicht echte Extreme)
  * Tmin > Tmax am selben Tag -> beide Werte des Tages verworfen (gleiches Zeitfenster, physikalisch unmöglich)
  * doppelte Datumszeilen mit abweichenden Werten -> Tag verworfen (keine stille Auswahl)
  * Tage nach dem heutigen UTC-Datum werden ignoriert
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import time
import urllib.request
from collections import Counter
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

SOURCE = "MeteoLux (data.public.lu, CC0)"
COUNTRY = "Luxemburg"
COUNTRY_CODE = "LU"                     # GHCN/FIPS-Code des Kerns (identisch zu ISO)
STATION_ID = "06590"
STATION_NAME = "Luxembourg/Findel"
# Stationsdaten laut Datensatzbeschreibung
STATION_LAT = 49.63265182
STATION_LON = 6.232928668
STATION_ELEV_M = 367.97

DATASET_SLUG = "daily-meteorological-parameters-luxembourg-findel-airport-wmo-id-06590"
DATASET_API = f"https://data.public.lu/api/1/datasets/{DATASET_SLUG}/"
RESOURCE_HINT = "dailyparams"           # Ressourcentitel: 06590-dailyparams-luxfindel-1947-ongoing.csv

UA = "climate-dashboard-meteolux-luxembourg-daily/1.0 (+GitHub Actions)"
HTTP_TIMEOUT = 120
TRIES = 4

COL_DATE = "DATE"
COL_TMAX = "DXT"
COL_TMIN = "DNT"

# Sehr breite Hülle, deutlich weiter als das Klima in Luxemburg: fängt Kodierfehler, nicht Extremwerte.
TMAX_FLOOR, TMAX_CEILING = -35.0, 45.0
TMIN_FLOOR, TMIN_CEILING = -40.0, 35.0

Day = Tuple[date, Optional[float], Optional[float]]           # (Datum, Tmax °C, Tmin °C)


def log(msg: str = "") -> None:
    print(msg, flush=True)


# =========================================================================== Download
def http_bytes(url: str, *, accept: str = "*/*", attempts: int = TRIES) -> bytes:
    last: Optional[Exception] = None
    for attempt in range(1, attempts + 1):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
        try:
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as response:
                data = response.read()
            if not data:
                raise RuntimeError("leere Antwort")
            return data
        except Exception as exc:                                   # Netzfehler: begrenzt wiederholen
            last = exc
            if attempt < attempts:
                time.sleep(min(20, 3 * attempt))
    raise RuntimeError(f"MeteoLux-Abruf fehlgeschlagen: {url}: {last}")


def pick_resource(dataset: dict) -> dict:
    """Die CSV-Ressource der Tagesreihe aus der udata-Antwort; bei mehreren die zuletzt geänderte."""
    resources = [r for r in dataset.get("resources", []) if isinstance(r, dict)]
    cands = [r for r in resources
             if str(r.get("format", "")).lower() == "csv"
             and RESOURCE_HINT in (str(r.get("title", "")) + str(r.get("url", ""))).lower()]
    if not cands:
        raise RuntimeError("MeteoLux: keine CSV-Ressource der Tagesreihe im Datensatz gefunden.")
    return max(cands, key=lambda r: str(r.get("last_modified") or ""))


def resolve_resource() -> dict:
    dataset = json.loads(http_bytes(DATASET_API, accept="application/json").decode("utf-8"))
    res = pick_resource(dataset)
    if not str(res.get("url", "")).startswith("https://"):
        raise RuntimeError(f"MeteoLux: unerwartete Ressourcen-URL {res.get('url')!r}")
    return res


def download_csv() -> Tuple[str, dict]:
    res = resolve_resource()
    raw = http_bytes(res["url"], accept="text/csv")
    return decode_text(raw), {"url": res["url"], "last_modified": res.get("last_modified"),
                              "filesize": res.get("filesize"), "title": res.get("title")}


def decode_text(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


# =========================================================================== Parser
def _column(names: List[str], code: str) -> int:
    """Spalte über das Kürzel am Anfang des Kopfes finden ('DXT (°C)' -> DXT)."""
    for i, name in enumerate(names):
        token = name.strip().split(" ", 1)[0].split("(", 1)[0].strip().upper()
        if token == code:
            return i
    raise RuntimeError(f"MeteoLux-Spalte {code} fehlt (Kopf: {names}).")


def _number(text: str, decimal_comma: bool) -> Optional[float]:
    s = text.strip()
    if not s:
        return None
    if decimal_comma:
        s = s.replace(",", ".")
    try:
        value = float(s)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _date(text: str) -> Optional[date]:
    s = text.strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


def parse_csv(text: str, *, today: Optional[date] = None) -> Tuple[List[Day], Counter]:
    """Tageswerte in zeitlicher Reihenfolge und Zählwerte der Qualitätsregeln."""
    today = today or utc_today()
    stats: Counter = Counter()
    lines = text.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    if not lines:
        raise RuntimeError("MeteoLux-Datei ist leer.")
    header = lines[0]
    delimiter = ";" if header.count(";") > header.count(",") else ","
    decimal_comma = delimiter == ";"
    reader = csv.reader(io.StringIO("\n".join(lines)), delimiter=delimiter)
    names = next(reader)
    i_date, i_tx, i_tn = _column(names, COL_DATE), _column(names, COL_TMAX), _column(names, COL_TMIN)

    seen: Dict[date, Tuple[Optional[float], Optional[float]]] = {}
    conflicts: set = set()
    for row in reader:
        if not row or not any(cell.strip() for cell in row):
            continue
        stats["rows"] += 1
        d = _date(row[i_date]) if i_date < len(row) else None
        if d is None:
            stats["rejected_bad_date"] += 1
            continue
        if d > today:
            stats["ignored_future_date"] += 1
            continue
        tx = _number(row[i_tx], decimal_comma) if i_tx < len(row) else None
        tn = _number(row[i_tn], decimal_comma) if i_tn < len(row) else None
        if tx is not None and not (TMAX_FLOOR <= tx <= TMAX_CEILING):
            stats["rejected_tmax_plausibility"] += 1
            tx = None
        if tn is not None and not (TMIN_FLOOR <= tn <= TMIN_CEILING):
            stats["rejected_tmin_plausibility"] += 1
            tn = None
        if tx is not None and tn is not None and tn > tx:
            stats["rejected_tmin_gt_tmax"] += 1
            tx = tn = None
        if d in seen:
            if seen[d] != (tx, tn):
                conflicts.add(d)
            stats["duplicate_dates"] += 1
            continue
        seen[d] = (tx, tn)

    for d in conflicts:
        seen.pop(d, None)
    stats["rejected_conflicting_duplicates"] = len(conflicts)
    days: List[Day] = []
    for d in sorted(seen):
        tx, tn = seen[d]
        if tx is None and tn is None:
            stats["days_without_temperature"] += 1
            continue
        days.append((d, tx, tn))
        stats["tmax_days"] += tx is not None
        stats["tmin_days"] += tn is not None
    stats["days"] = len(days)
    return days, stats


def coverage(days: List[Day]) -> dict:
    if not days:
        return {"first_date": None, "last_date": None, "days": 0}
    return {"first_date": days[0][0].isoformat(), "last_date": days[-1][0].isoformat(), "days": len(days)}


def year_complete(days: List[Day], year: int) -> bool:
    """Ein Jahr gilt als veröffentlicht, wenn die Datei den 31.12. dieses Jahres oder später enthält."""
    return bool(days) and days[-1][0] >= date(year, 12, 31)


def station_meta() -> dict:
    return {"id": STATION_ID, "name": STATION_NAME, "lat": STATION_LAT, "lon": STATION_LON,
            "elevation_m": STATION_ELEV_M, "wmo": STATION_ID}


# =========================================================================== Selbsttest / CLI
SAMPLE = (
    "DATE,DXT (°C),DNT (°C),DRR06_06 (mm),DINS (Hours)\n"
    "01.01.1947,0.7,-0.8,0,0\n"
    "02.01.1947,0,-1.5,0,0\n"
    "03.01.1947,,-2.8,0,6.5\n"
    "04.01.1947,-1.6,-9.2,0\n"
    "05.01.1947,99.9,-12.4,0,8\n"
    "06.01.1947,1.0,3.0,0,0\n"
    "07.01.1947,2.0,1.0,0,0\n"
    "07.01.1947,2.5,1.0,0,0\n"
    "31.12.1947,4.1,-0.2,2.3,0\n"
)


def self_test() -> None:
    days, stats = parse_csv(SAMPLE, today=date(2026, 11, 28))
    by = {d: (tx, tn) for d, tx, tn in days}
    assert by[date(1947, 1, 1)] == (0.7, -0.8)
    assert by[date(1947, 1, 3)] == (None, -2.8)                     # leeres Feld
    assert by[date(1947, 1, 4)] == (-1.6, -9.2)                     # fehlende letzte Spalte
    assert by[date(1947, 1, 5)] == (None, -12.4)                    # Plausibilität
    assert date(1947, 1, 6) not in by                               # Tmin > Tmax
    assert date(1947, 1, 7) not in by                               # widersprüchliche Doppelzeile
    assert stats["rejected_tmin_gt_tmax"] == 1 and stats["rejected_conflicting_duplicates"] == 1
    assert year_complete(days, 1947) and not year_complete(days, 1948)
    semi = SAMPLE.replace(",", ";").replace("0.7", "0,7").replace("-0.8", "-0,8")
    days2, _ = parse_csv(semi, today=date(2026, 11, 28))
    assert days2[0] == (date(1947, 1, 1), 0.7, -0.8)               # Semikolon + Dezimalkomma
    future, st3 = parse_csv(SAMPLE, today=date(1947, 1, 2))
    assert [d for d, _, _ in future] == [date(1947, 1, 1), date(1947, 1, 2)] and st3["ignored_future_date"] > 0
    res = pick_resource({"resources": [
        {"format": "csv", "title": "06590-dailyparams-luxfindel-1947-ongoing.csv", "url": "https://x/a.csv", "last_modified": "2026-10-01"},
        {"format": "csv", "title": "06590-dailyparams-luxfindel-1947-ongoing.csv", "url": "https://x/b.csv", "last_modified": "2026-11-09"},
        {"format": "pdf", "title": "dailyparams.pdf", "url": "https://x/c.pdf", "last_modified": "2026-12-01"}]})
    assert res["url"] == "https://x/b.csv"
    print("MeteoLux Luxemburg self-test OK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    text, info = download_csv()
    days, stats = parse_csv(text)
    log("=== METEOLUX LUXEMBURG/FINDEL · TAGESREIHE ===")
    log(f"Ressource: {info['url']} (geändert {info.get('last_modified')})")
    log(f"Zeitraum: {coverage(days)}")
    log(f"Qualitätsregeln: {dict(stats)}")
    if days:
        hot = max((x for x in days if x[1] is not None), key=lambda x: x[1])
        cold = min((x for x in days if x[2] is not None), key=lambda x: x[2])
        log(f"Höchstes TMAX: {hot[1]} °C am {hot[0]} · tiefstes TMIN: {cold[2]} °C am {cold[0]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
