#!/usr/bin/env python3
"""ANM România (Administrația Națională de Meteorologie): Tagesreihen TMAX/TMIN von rund 160 Stationen.

Quellen (beide ANM, Lizenz CC BY 4.0, hochwertige Datensätze nach Durchführungsverordnung (EU) 2023/138)
  Portal "Meteo România – Date Deschise"  https://opendata.geo.meteoromania.ro/data/stations/
    stations.geojson     Stationsverzeichnis: wsi (WIGOS-Kennung 0-20000-0-<WMO>), name, name_display, elevation_m,
                         county, first_date, last_date, has_edr_location, lat, lon
    by_year/<Jahr>.csv   alle Stationen eines Jahres, Spalten wsi,date,ff,p,r,ta,tn,tx,r_trace,qc
  ANM-EDR-API  https://odp.meteoromania.ro/edrapi  (OGC API EDR, Sammlung "observations", CoverageJSON)
    collections/observations/locations/<wsi>?datetime=<von>/<bis>&parameter-name=tx,tn
    Der Zeitstempel bezeichnet das ENDE des Tageszeitraums (Parameterdauer -P1D; die Sammlung beginnt 1871-01-02T00Z,
    das Portal am 1871-01-01): t = 2026-11-29T00:00:00Z ist der Tag 2026-11-28. Am 30.11.2026 gegen das Portal geprüft
    (0-20000-0-15015, 20.–28.11.2026: alle Werte identisch). Der Monitor prüft das in jedem Lauf erneut (Anschlusstest).
    Nicht jede Station hat einen EDR-Standort (has_edr_location).

Messgrößen
  tx  Tagesmaximum der Lufttemperatur in 2 m (°C)  -> TMAX
  tn  Tagesminimum der Lufttemperatur in 2 m (°C)  -> TMIN
  ta, r, r_trace, ff und p werden nicht verwendet.

Qualitätsregeln
  * Portal: nur Zeilen mit qc = 0 (wie im Abfragebeispiel des Portals; die Kennung ist dort nicht weiter erläutert)
  * leere oder nichtnumerische Felder -> fehlend; breite Plausibilitätshülle gegen Kodier- und Füllwertfehler
  * Tmin > Tmax am selben Tag -> beide Werte verworfen; widersprüchliche Doppelzeilen -> Tag verworfen
  * Tage nach dem heutigen UTC-Datum werden ignoriert. Keine Ersatzwerte.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from typing import Any, Dict, Iterable, List, Optional, Tuple

SOURCE = "ANM Meteo România (CC BY 4.0)"
COUNTRY = "Rumänien"
COUNTRY_CODE = "RO"                      # GHCN/FIPS-Code des Kerns (identisch zu ISO)

PORTAL = "https://opendata.geo.meteoromania.ro/data/stations"
STATIONS_URL = f"{PORTAL}/stations.geojson"
YEAR_URL = PORTAL + "/by_year/{year}.csv"
EDR_URL = "https://odp.meteoromania.ro/edrapi/collections/observations/locations/{wsi}"
FIRST_YEAR = 1871

UA = "climate-dashboard-anm-romania-daily/1.0 (+GitHub Actions)"
HTTP_TIMEOUT = 180
TRIES = 4

WSI_RE = re.compile(r"^0-20000-0-(\d{5})$")
LAT_RANGE, LON_RANGE = (43.4, 48.5), (20.1, 30.0)        # Rumänien mit Rand (Koordinaten-Plausibilität)
# Breite Hülle (Landesrekorde 44,5 °C / -38,5 °C): fängt Kodier- und Füllwertfehler, nicht echte Extreme.
TMAX_FLOOR, TMAX_CEILING = -40.0, 48.0
TMIN_FLOOR, TMIN_CEILING = -45.0, 35.0

# Jahresabschluss: mindestens 95 % der zum Jahresende aktiven Stationen (Wert zwischen 1.12. und 24.12.) haben
# an jedem Tag vom 25. bis 31.12. einen Wert.
COMPLETE_SHARE = 0.95

Day = Tuple[dt.date, Optional[float], Optional[float]]           # (Datum, Tmax °C, Tmin °C)


def log(msg: str = "") -> None:
    print(msg, flush=True)


def utc_today() -> dt.date:
    return dt.datetime.now(dt.timezone.utc).date()


# =========================================================================== Download
def http_bytes(url: str, *, accept: str = "*/*", attempts: int = TRIES, missing_ok: bool = False) -> Optional[bytes]:
    """GET mit begrenzten Wiederholungen; mit missing_ok liefert HTTP 404 None (Datei gibt es nicht)."""
    last: Optional[Exception] = None
    for attempt in range(1, attempts + 1):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
        try:
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as response:
                data = response.read()
            if not data:
                raise RuntimeError("leere Antwort")
            return data
        except urllib.error.HTTPError as exc:
            if exc.code == 404 and missing_ok:
                return None
            last = exc
            if exc.code not in (408, 425, 429, 500, 502, 503, 504):
                break
        except Exception as exc:                                   # Netzfehler: begrenzt wiederholen
            last = exc
        if attempt < attempts:
            time.sleep(min(30, 4 * attempt))
    raise RuntimeError(f"ANM-Abruf fehlgeschlagen: {url}: {last}")


def fetch_stations() -> List[dict]:
    return parse_stations(json.loads(http_bytes(STATIONS_URL, accept="application/geo+json").decode("utf-8")))


def download_year(year: int) -> Optional[str]:
    """Portal-Jahresdatei aller Stationen als Text; None, wenn es die Datei (noch) nicht gibt."""
    raw = http_bytes(YEAR_URL.format(year=int(year)), accept="text/csv", missing_ok=True)
    return None if raw is None else raw.decode("utf-8-sig")


def edr_url(wsi: str, first: dt.date, last: dt.date) -> str:
    """Abfrage-URL für die Tage first..last: Zeitstempel = Tagesende, also first+1 .. last+1 (mit einem Tag Rand)."""
    start = dt.datetime.combine(first, dt.time(0), dt.timezone.utc)
    end = dt.datetime.combine(last + dt.timedelta(days=2), dt.time(0), dt.timezone.utc)
    query = urllib.parse.urlencode({"datetime": f"{start:%Y-%m-%dT%H:%M:%SZ}/{end:%Y-%m-%dT%H:%M:%SZ}",
                                    "parameter-name": "tx,tn"}, safe=":/,")
    return EDR_URL.format(wsi=urllib.parse.quote(wsi, safe="-")) + "?" + query


def fetch_edr(wsi: str, first: dt.date, last: dt.date) -> Tuple[List[Day], Counter]:
    obj = json.loads(http_bytes(edr_url(wsi, first, last), accept="application/prs.coverage+json, application/json").decode("utf-8"))
    days, stats = parse_edr(obj)
    return [d for d in days if first <= d[0] <= last], stats


# =========================================================================== Parser
def parse_stations(obj: dict) -> List[dict]:
    """Stationsverzeichnis; Stationen ohne gültige WIGOS-Kennung oder mit Koordinaten außerhalb Rumäniens entfallen."""
    out = []
    for feat in obj.get("features", []) if isinstance(obj, dict) else []:
        p = feat.get("properties", {}) if isinstance(feat, dict) else {}
        wsi = str(p.get("wsi") or feat.get("id") or "").strip()
        m = WSI_RE.match(wsi)
        lat, lon = _number(p.get("lat")), _number(p.get("lon"))
        if (lat is None or lon is None) and isinstance(feat.get("geometry"), dict):
            coords = feat["geometry"].get("coordinates") or []
            if len(coords) >= 2:
                lon, lat = _number(coords[0]), _number(coords[1])
        if not m or lat is None or lon is None or not (LAT_RANGE[0] <= lat <= LAT_RANGE[1]) or not (LON_RANGE[0] <= lon <= LON_RANGE[1]):
            continue
        out.append({"wsi": wsi, "wmo": m.group(1), "name": str(p.get("name") or wsi).strip(),
                    "name_display": str(p.get("name_display") or p.get("name") or wsi).strip(),
                    "lat": round(lat, 5), "lon": round(lon, 5), "elevation_m": _number(p.get("elevation_m")),
                    "county": p.get("county"), "first_date": p.get("first_date"), "last_date": p.get("last_date"),
                    "edr": bool(p.get("has_edr_location"))})
    if not out:
        raise RuntimeError("ANM-Stationsverzeichnis ohne verwertbare Station.")
    return out


def _number(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        x = float(str(value).strip())
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def _plausible(tx: Optional[float], tn: Optional[float], stats: Counter) -> Tuple[Optional[float], Optional[float]]:
    if tx is not None and not (TMAX_FLOOR <= tx <= TMAX_CEILING):
        stats["rejected_tmax_plausibility"] += 1
        tx = None
    if tn is not None and not (TMIN_FLOOR <= tn <= TMIN_CEILING):
        stats["rejected_tmin_plausibility"] += 1
        tn = None
    if tx is not None and tn is not None and tn > tx:
        stats["rejected_tmin_gt_tmax"] += 1
        tx = tn = None
    return tx, tn


def _collect(rows: Iterable[Tuple[str, dt.date, Optional[float], Optional[float]]], stats: Counter) -> Dict[str, List[Day]]:
    """Doppelte Tage: gleiche Werte zählen einmal, widersprüchliche verwerfen den Tag."""
    seen: Dict[Tuple[str, dt.date], Tuple[Optional[float], Optional[float]]] = {}
    conflicts = set()
    for key, d, tx, tn in rows:
        k = (key, d)
        if k in seen:
            stats["duplicate_dates"] += 1
            if seen[k] != (tx, tn):
                conflicts.add(k)
            continue
        seen[k] = (tx, tn)
    for k in conflicts:
        seen.pop(k, None)
    stats["rejected_conflicting_duplicates"] += len(conflicts)
    out: Dict[str, List[Day]] = {}
    for (key, d), (tx, tn) in sorted(seen.items()):
        if tx is None and tn is None:
            stats["days_without_temperature"] += 1
            continue
        out.setdefault(key, []).append((d, tx, tn))
        stats["tmax_days"] += tx is not None
        stats["tmin_days"] += tn is not None
    stats["days"] += sum(len(v) for v in out.values())
    return out


def parse_year_csv(text: str, *, year: Optional[int] = None, today: Optional[dt.date] = None) -> Tuple[Dict[str, List[Day]], Counter]:
    """Portal-Jahresdatei -> {wsi: [(Datum, Tmax, Tmin)]} und Zählwerte der Qualitätsregeln."""
    today = today or utc_today()
    stats: Counter = Counter()
    reader = csv.reader(io.StringIO(text))
    try:
        names = [n.strip().lower() for n in next(reader)]
    except StopIteration:
        raise RuntimeError("ANM-Jahresdatei ist leer.")
    col = {n: i for i, n in enumerate(names)}
    missing = [n for n in ("wsi", "date", "tx", "tn") if n not in col]
    if missing:
        raise RuntimeError(f"ANM-Jahresdatei ohne Spalte(n) {missing} (Kopf: {names}).")
    i_qc = col.get("qc")
    if i_qc is None:
        stats["file_without_qc_column"] += 1

    def rows():
        for row in reader:
            if not row or not any(c.strip() for c in row):
                continue
            stats["rows"] += 1
            cell = lambda name: row[col[name]].strip() if col[name] < len(row) else ""
            wsi = cell("wsi")
            if not WSI_RE.match(wsi):
                stats["rejected_bad_station"] += 1
                continue
            try:
                d = dt.date.fromisoformat(cell("date"))
            except ValueError:
                stats["rejected_bad_date"] += 1
                continue
            if year is not None and d.year != year:
                stats["ignored_other_year"] += 1
                continue
            if d > today:
                stats["ignored_future_date"] += 1
                continue
            if i_qc is not None:
                qc = row[i_qc].strip() if i_qc < len(row) else ""
                if qc != "0":
                    stats["rejected_qc_not_0"] += 1
                    continue
            tx, tn = _plausible(_number(cell("tx")), _number(cell("tn")), stats)
            yield wsi, d, tx, tn

    return _collect(rows(), stats), stats


def _edr_time(text: str) -> dt.date:
    """EDR-Zeitstempel (Tagesende, 00:00 UTC) -> gemessener Tag (Vortag)."""
    s = str(text).strip().replace("Z", "+00:00")
    t = dt.datetime.fromisoformat(s)
    if t.tzinfo is None:
        raise ValueError(f"EDR-Zeitstempel ohne Zeitzone: {text!r}")
    t = t.astimezone(dt.timezone.utc)
    if (t.hour, t.minute, t.second, t.microsecond) != (0, 0, 0, 0):
        raise ValueError(f"EDR-Zeitstempel nicht auf 00:00 UTC: {text!r}")
    return t.date() - dt.timedelta(days=1)


def _range_values(rng: Any, n: int, name: str) -> List[Optional[float]]:
    if not isinstance(rng, dict) or rng.get("type") != "NdArray":
        raise ValueError(f"EDR-Bereich {name} ist kein NdArray.")
    values = rng.get("values")
    axes = rng.get("axisNames") or ["t"]
    shape = rng.get("shape") or [len(values or [])]
    if not isinstance(values, list) or axes[0] != "t" or int(shape[0]) != n or math.prod(int(x) for x in shape) != n:
        raise ValueError(f"EDR-Bereich {name}: Form {shape}/{axes} passt nicht zu {n} Zeitpunkten.")
    return [_number(v) for v in values]


def parse_edr(obj: dict) -> Tuple[List[Day], Counter]:
    """CoverageJSON (PointSeries) einer Station -> [(Tag, Tmax, Tmin)]; der Zeitstempel ist das Tagesende."""
    stats: Counter = Counter()
    covs = obj.get("coverages") if isinstance(obj, dict) and obj.get("type") == "CoverageCollection" else [obj]
    rows = []
    for cov in covs or []:
        dom = cov.get("domain", {}) if isinstance(cov, dict) else {}
        if dom.get("domainType") not in (None, "PointSeries"):
            raise ValueError(f"EDR: unerwarteter Domänentyp {dom.get('domainType')!r}.")
        times = (dom.get("axes", {}).get("t") or {}).get("values") or []
        n = len(times)
        ranges = cov.get("ranges", {})
        tx_vals = _range_values(ranges["tx"], n, "tx") if "tx" in ranges else [None] * n
        tn_vals = _range_values(ranges["tn"], n, "tn") if "tn" in ranges else [None] * n
        if "tx" not in ranges and "tn" not in ranges:
            raise ValueError("EDR-Antwort ohne tx und tn.")
        for t, tx, tn in zip(times, tx_vals, tn_vals):
            stats["rows"] += 1
            tx, tn = _plausible(tx, tn, stats)
            rows.append(("", _edr_time(t), tx, tn))
    days = _collect(rows, stats).get("", [])
    return days, stats


def year_coverage(by_station: Dict[str, List[Day]], year: int) -> dict:
    """Abdeckung des Jahresendes durch die zum Jahresende aktiven Stationen (Grundlage für den Jahresabschluss)."""
    lo, hi = dt.date(year, 12, 1), dt.date(year, 12, 24)
    tail = [dt.date(year, 12, d) for d in range(25, 32)]
    hits = dict.fromkeys(tail, 0)
    active = 0
    latest: Optional[dt.date] = None
    for days in by_station.values():
        have = {d for d, tx, tn in days if d.year == year}
        if have:
            latest = max(latest or max(have), max(have))
        if not any(lo <= d <= hi for d in have):
            continue
        active += 1
        for t in tail:
            hits[t] += t in have
    share = min(hits.values()) / active if active else 0.0
    return {"active_stations": active, "tail_min_share": round(share, 4), "complete": active > 0 and share >= COMPLETE_SHARE,
            "latest": latest.isoformat() if latest else None}


# =========================================================================== Selbsttest / CLI
SAMPLE_CSV = (
    "wsi,date,ff,p,r,ta,tn,tx,r_trace,qc\n"
    "0-20000-0-15015,2026-11-27,0.8,1018.8,2.3,2.7,1.4,4.2,false,0\n"
    "0-20000-0-15015,2026-11-28,1.7,1031.0,0.0,0.7,-4.5,2.8,false,0\n"
    "0-20000-0-15015,2026-11-26,0.7,1018.9,7.2,0.2,,1.9,false,0\n"
    "0-20000-0-15020,2026-11-27,3.4,1011.8,0.0,-1.7,-5.7,99.9,false,0\n"
    "0-20000-0-15020,2026-11-28,3.4,1011.8,0.0,-1.7,3.0,1.0,false,0\n"
    "0-20000-0-15020,2026-11-25,3.4,1011.8,0.0,-1.7,-2.0,4.0,false,1\n"
    "0-20000-0-15020,2026-11-24,3.4,1011.8,0.0,-1.7,-2.0,4.0,false,0\n"
    "0-20000-0-15020,2026-11-24,3.4,1011.8,0.0,-1.7,-2.5,4.0,false,0\n"
    "0-20000-0-15090,2026-12-02,1,1,0,0,-1.0,2.0,false,0\n"
    "15xx,2026-11-28,1,1,0,0,-1.0,2.0,false,0\n"
)
# Echte Antwort der EDR-API für 0-20000-0-15015 (Ocna Șugatag), abgefragt am 30.11.2026 (gekürzt auf 3 Zeitpunkte);
# laut Portal-Jahresdatei gehören die Werte zu den Tagen 26., 27. und 28.11.2026.
SAMPLE_EDR = {
    "type": "Coverage",
    "domain": {"type": "Domain", "domainType": "PointSeries",
               "axes": {"x": {"values": [23.94055555]}, "y": {"values": [47.77694445]},
                        "t": {"values": ["2026-11-27T00:00:00Z", "2026-11-28T00:00:00Z", "2026-11-29T00:00:00Z"]}}},
    "parameters": {"tx": {}, "tn": {}},
    "ranges": {"tx": {"type": "NdArray", "dataType": "float", "axisNames": ["t", "y", "x"], "shape": [3, 1, 1], "values": [1.9, 4.2, 2.8]},
               "tn": {"type": "NdArray", "dataType": "float", "axisNames": ["t", "y", "x"], "shape": [3, 1, 1], "values": [-1.8, 1.4, -4.5]}},
}


def self_test() -> None:
    by, stats = parse_year_csv(SAMPLE_CSV, year=2026, today=dt.date(2026, 11, 30))
    a = {d: (tx, tn) for d, tx, tn in by["0-20000-0-15015"]}
    assert a[dt.date(2026, 11, 28)] == (2.8, -4.5) and a[dt.date(2026, 11, 26)] == (1.9, None)
    b = {d: (tx, tn) for d, tx, tn in by["0-20000-0-15020"]}
    assert b[dt.date(2026, 11, 27)] == (None, -5.7)                     # Plausibilität (Füllwert 99.9)
    assert dt.date(2026, 11, 28) not in b                                # Tmin > Tmax
    assert dt.date(2026, 11, 25) not in b and stats["rejected_qc_not_0"] == 1
    assert dt.date(2026, 11, 24) not in b and stats["rejected_conflicting_duplicates"] == 1
    assert "0-20000-0-15090" not in by and stats["ignored_future_date"] == 1
    assert stats["rejected_bad_station"] == 1
    days, est = parse_edr(SAMPLE_EDR)
    edr = {d: (tx, tn) for d, tx, tn in days}
    assert edr == {dt.date(2026, 11, 26): (1.9, -1.8), dt.date(2026, 11, 27): (4.2, 1.4), dt.date(2026, 11, 28): (2.8, -4.5)}
    for d in (dt.date(2026, 11, 27), dt.date(2026, 11, 28)):             # Datumskonvention gegen das Portal
        assert edr[d] == a[d], (d, edr[d], a[d])
    url = edr_url("0-20000-0-15015", dt.date(2026, 11, 26), dt.date(2026, 11, 28))
    assert url.endswith("0-20000-0-15015?datetime=2026-11-26T00:00:00Z/2026-11-30T00:00:00Z&parameter-name=tx,tn"), url
    for bad in ("2026-11-29T06:00:00Z", "2026-11-29T00:00:00"):
        try:
            _edr_time(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    st = parse_stations({"features": [
        {"id": "0-20000-0-15015", "geometry": {"type": "Point", "coordinates": [23.94, 47.78]},
         "properties": {"wsi": "0-20000-0-15015", "name": "OCNA SUGATAG", "name_display": "Ocna Șugatag",
                        "elevation_m": 503.0, "lat": 47.78, "lon": 23.94, "has_edr_location": True}},
        {"properties": {"wsi": "0-20000-0-15999", "lat": 52.0, "lon": 13.0}},
        {"properties": {"wsi": "X", "lat": 45.0, "lon": 25.0}}]})
    assert [(s["wmo"], s["name_display"], s["edr"]) for s in st] == [("15015", "Ocna Șugatag", True)]
    full = {"S1": [(dt.date(2025, 12, 1) + dt.timedelta(days=i), 1.0, 0.0) for i in range(31)],
            "S2": [(dt.date(2025, 12, 1) + dt.timedelta(days=i), 1.0, 0.0) for i in range(29)]}
    assert year_coverage(full, 2025) == {"active_stations": 2, "tail_min_share": 0.5, "complete": False, "latest": "2025-12-31"}
    full["S2"] += [(dt.date(2025, 12, 30), 1.0, 0.0), (dt.date(2025, 12, 31), 1.0, 0.0)]
    assert year_coverage(full, 2025)["complete"]
    print("ANM Rumänien self-test OK")


def probe() -> int:
    """Echter Kurzabruf: Stationsverzeichnis, letzte Portal-Jahresdatei, EDR für eine Station, Datumsabgleich."""
    today = utc_today()
    stations = fetch_stations()
    log(f"Stationen: {len(stations)}, davon mit EDR-Standort {sum(s['edr'] for s in stations)}")
    text = download_year(today.year)
    by, stats = parse_year_csv(text or "wsi,date,tx,tn\n", year=today.year)
    log(f"Portal {today.year}: {len(by)} Stationen, {year_coverage(by, today.year)}; Regeln {dict(stats)}")
    st = next((s for s in stations if s["edr"] and s["wsi"] in by), None)
    if st is None:
        log("Keine Station mit EDR-Standort und Portalwerten gefunden.")
        return 1
    days, _ = fetch_edr(st["wsi"], today - dt.timedelta(days=20), today)
    portal = {d: (tx, tn) for d, tx, tn in by[st["wsi"]]}
    same = sum(1 for d, tx, tn in days if portal.get(d) == (tx, tn))
    common = sum(1 for d, _, _ in days if d in portal)
    log(f"EDR {st['wsi']} ({st['name_display']}): {len(days)} Tage bis {days[-1][0] if days else '-'}; "
        f"identisch mit dem Portal an {same} von {common} gemeinsamen Tagen.")
    return 0 if common and same == common else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--probe", action="store_true", help="echter Kurzabruf mit Datumsabgleich Portal/EDR")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.probe:
        return probe()
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
