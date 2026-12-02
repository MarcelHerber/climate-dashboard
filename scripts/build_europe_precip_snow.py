#!/usr/bin/env python3
"""Europa · Niederschlag und Schnee: statischer Export für GitHub Pages.

Lädt Tagesniederschlag und Schneehöhe der nationalen Wetterdienste (siehe
``europe_precip_snow_sources.py``) für ein gleitendes Fenster (Standard 100 Tage) und schreibt

    europe_precip_snow/index.json                 Quellen, Messfenster, Datumsliste, Kennzahlen je Tag
    europe_precip_snow/stations.json.gz           Stationsverzeichnis
    europe_precip_snow/days/<YYYY-MM-DD>.json.gz  eine Zeile je Station mit Wert an diesem Tag
    europe_precip_snow/series/<LAND>.json.gz      Tagesreihen je Station für den Stationsverlauf

Jeder Lauf baut das Fenster vollständig neu aus den Quellen auf (alle vier Quellen liefern mindestens die
letzten vier Monate erneut). Fällt eine Quelle aus, wird ihr letzter erfolgreicher Abruf aus dem Cache
verwendet und auf der Seite als veraltet gekennzeichnet. Es springt nie eine andere Quelle ein.

Die gz-Dateien werden ohne Zeitstempel geschrieben: Unveränderte Tage erzeugen keinen neuen Commit.
"""
from __future__ import annotations

import argparse
import gzip
import io
import json
import math
import os
import random
import shutil
import sys
import tempfile
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import europe_precip_snow_sources as S  # noqa: E402
import source_freshness as FRESH  # noqa: E402

PAYLOAD_VERSION = 1
DEFAULT_OUT = Path("europe_precip_snow")
DEFAULT_CACHE = Path(".cache/europe-precip-snow")
DEFAULT_DAYS = 100
DEFAULT_SOURCES = ("dwd", "geosphere", "smhi", "fmi", "frost", "meteoswiss")
DAY_FIELDS = ["idx", "rr", "rr_f", "rr48", "rr7", "rrm", "rrm_n", "sd", "sd_f", "sd_d1", "sd_d7"]
STATION_FIELDS = ["id", "name", "country", "source", "lat", "lon", "elev", "net"]
COMPLETE_SHARE = 0.7          # Tag gilt als ausreichend vollständig ab 70 % der höchsten Stationszahl der letzten 21 Tage
COMPLETE_LOOKBACK = 21
COUNTRY_NAMES = {"DE": "Deutschland", "AT": "Österreich", "SE": "Schweden", "FI": "Finnland", "CH": "Schweiz",
                 "NO": "Norwegen", "FR": "Frankreich", "DK": "Dänemark", "IS": "Island"}


def log(message: str = "") -> None:
    print(message, flush=True)


# =========================================================================== Dateien
def gz_bytes(obj) -> bytes:
    """Deterministisch: kompaktes JSON, gzip ohne Zeitstempel und Dateinamen."""
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, compresslevel=9, mtime=0) as gz:
        gz.write(raw)
    return buf.getvalue()


def write_gz(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gz_bytes(obj))


def read_gz_json(path: Path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


# =========================================================================== Cache je Quelle
def cache_path(cache_dir: Path, key: str) -> Path:
    return cache_dir / f"{key}_v{PAYLOAD_VERSION}.json.gz"


def save_cache(cache_dir: Path, src: S.SourceData, fetched_at: str) -> None:
    write_gz(cache_path(cache_dir, src.key), {"fetched_at": fetched_at, "source": src.to_json()})


def load_cache(cache_dir: Path, key: str) -> Tuple[Optional[S.SourceData], Optional[str]]:
    path = cache_path(cache_dir, key)
    if not path.exists():
        return None, None
    try:
        obj = read_gz_json(path)
        return S.SourceData.from_json(obj["source"]), obj.get("fetched_at")
    except Exception as exc:                                   # defekter Cache: wie kein Cache
        log(f"WARNUNG Cache {path} unlesbar: {exc}")
        return None, None


# =========================================================================== Kennzahlen
def iso_days(start: date, end: date) -> List[str]:
    return [(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)]


def station_rows(rr: Dict[str, Tuple[int, int]], sd: Dict[str, Tuple[int, int]], window: List[str]) -> Dict[str, list]:
    """Für eine Station: Datum -> Zeile ohne idx (Felder DAY_FIELDS[1:]). Nur Tage mit Niederschlag oder Schnee."""
    out: Dict[str, list] = {}
    month_sum: Dict[str, Tuple[int, int]] = {}
    for i, iso in enumerate(window):
        r = rr.get(iso)
        s = sd.get(iso)
        ym = iso[:7]
        msum, mn = month_sum.get(ym, (0, 0))
        if r is not None:
            msum, mn = msum + r[0], mn + 1
            month_sum[ym] = (msum, mn)
        if r is None and s is None:
            continue
        prev = window[i - 1] if i >= 1 else None
        rr48 = r[0] + rr[prev][0] if r is not None and prev and prev in rr else None
        last7 = window[i - 6:i + 1] if i >= 6 else []
        rr7 = sum(rr[d][0] for d in last7) if r is not None and len(last7) == 7 and all(d in rr for d in last7) else None
        d1 = window[i - 1] if i >= 1 else None
        d7 = window[i - 7] if i >= 7 else None
        sd_d1 = s[0] - sd[d1][0] if s is not None and d1 and d1 in sd else None
        sd_d7 = s[0] - sd[d7][0] if s is not None and d7 and d7 in sd else None
        out[iso] = [
            None if r is None else r[0], 0 if r is None else r[1], rr48, rr7,
            msum if mn else None, mn,
            None if s is None else s[0], 0 if s is None else s[1], sd_d1, sd_d7,
        ]
    return out


def default_dates(dates: List[str], counts: Dict[str, List[int]], col: int) -> Tuple[Optional[str], Optional[str]]:
    """(neuester Tag mit Werten, neuester ausreichend vollständiger Tag) für Spalte col (0 = rr, 1 = sd)."""
    with_values = [d for d in dates if counts[d][col] > 0]
    if not with_values:
        return None, None
    latest = with_values[-1]
    recent = with_values[-COMPLETE_LOOKBACK:]
    peak = max(counts[d][col] for d in recent)
    complete = next((d for d in reversed(recent) if counts[d][col] >= COMPLETE_SHARE * peak), latest)
    return latest, complete


def build_payload(results: List[dict], window: List[str]) -> dict:
    """results: [{"src": SourceData|None, "status": ..., "message": ..., "fetched_at": ...}] -> alle Dateien im Speicher."""
    stations: List[list] = []
    station_country: List[str] = []
    rows_by_day: Dict[str, List[list]] = {d: [] for d in window}
    series: Dict[str, dict] = {}
    sources_out: List[dict] = []

    for res in results:
        src: Optional[S.SourceData] = res["src"]
        entry = {"key": res["key"], "label": res["label"], "countries": res["countries"], "status": res["status"],
                 "message": res.get("message", ""), "fetched_at": res.get("fetched_at")}
        if src is not None:
            entry.update({"public_url": src.public_url, "license": src.license, "windows": src.windows,
                          "notes": src.notes, "counters": src.counters,
                          "latest_rr": src.latest("rr"), "latest_sd": src.latest("sd"),
                          "stations_rr": 0, "stations_sd": 0})
            for sid in sorted(src.stations):
                st = src.stations[sid]
                rr, sd = src.rr.get(sid, {}), src.sd.get(sid, {})
                per_day = station_rows(rr, sd, window)
                if not per_day:
                    continue
                idx = len(stations)
                stations.append([st.id, st.name, st.country, src.key, round(st.lat, 4), round(st.lon, 4),
                                 None if st.elev is None else round(st.elev), st.network])
                station_country.append(st.country)
                entry["stations_rr"] += 1 if rr else 0
                entry["stations_sd"] += 1 if sd else 0
                for iso, row in per_day.items():
                    rows_by_day[iso].append([idx] + row)
                ser = series.setdefault(st.country, {"dates": window, "rr": {}, "sd": {}})
                if rr:
                    ser["rr"][str(idx)] = [rr[d][0] if d in rr else None for d in window]
                if sd:
                    ser["sd"][str(idx)] = [sd[d][0] if d in sd else None for d in window]
        sources_out.append(entry)

    # Aktualitätsampel je Quelle und Messgröße (Stand: letzter Tag des Fensters = Erzeugungstag).
    # Die Seiten rechnen sie beim Ansehen neu, damit ein alter Export nicht als aktuell erscheint.
    as_of = date.fromisoformat(window[-1])
    for entry in sources_out:
        entry["freshness"] = FRESH.source_freshness(entry, as_of)

    dates = [d for d in window if rows_by_day[d]]
    counts = {d: [sum(1 for r in rows_by_day[d] if r[1] is not None), sum(1 for r in rows_by_day[d] if r[7] is not None)] for d in dates}
    latest_rr, default_rr = default_dates(dates, counts, 0)
    latest_sd, default_sd = default_dates(dates, counts, 1)
    return {
        "stations": stations, "rows_by_day": {d: rows_by_day[d] for d in dates}, "series": series,
        "sources": sources_out, "dates": dates, "counts": counts,
        "latest": {"rr": latest_rr, "sd": latest_sd}, "default": {"rr": default_rr, "sd": default_sd},
        "countries": sorted(set(station_country)),
    }


def write_export(out_dir: Path, payload: dict, window: List[str], *, generated_at: str, synthetic: bool = False) -> None:
    """Schreibt in ein temporäres Verzeichnis und tauscht dann aus: Ein Fehler hinterlässt nie einen halben Export."""
    out_dir = out_dir.resolve()
    tmp = Path(tempfile.mkdtemp(prefix=out_dir.name + ".", dir=str(out_dir.parent)))
    try:
        stations_id = gz_bytes(payload["stations"])[-8:].hex()          # CRC32 + Länge aus dem gzip-Trailer: ändert sich mit dem Inhalt
        write_gz(tmp / "stations.json.gz", {"fields": STATION_FIELDS, "stations": payload["stations"], "stations_id": stations_id})
        for iso, rows in payload["rows_by_day"].items():
            write_gz(tmp / "days" / f"{iso}.json.gz", {"date": iso, "fields": DAY_FIELDS, "rows": rows})
        for cc, ser in payload["series"].items():
            write_gz(tmp / "series" / f"{cc}.json.gz", ser)
        planned = [p for p in S.PLANNED if p["key"] not in {s["key"] for s in payload["sources"]}]
        index = {
            "payload_version": PAYLOAD_VERSION, "generated_at": generated_at, "synthetic": synthetic,
            "window": {"first": window[0], "last": window[-1], "days": len(window)},
            "dates": payload["dates"], "counts": payload["counts"],
            "latest_date": payload["latest"], "default_date": payload["default"],
            "fields": DAY_FIELDS, "units": {"rr": "0.1 mm", "sd": "cm"},
            "flags": {"coded_zero": S.FLAG_CODED_ZERO, "provisional": S.FLAG_PROVISIONAL},
            "stations_id": stations_id, "station_count": len(payload["stations"]),
            "countries": payload["countries"], "series_countries": sorted(payload["series"]),
            "sources": payload["sources"],
            "planned": [{**p, "status": "planned"} for p in planned],
            "date_convention": {
                "rr": "Datum = Beginn des 24-Stunden-Fensters (um 06 UTC des Tages bis 06 UTC des Folgetags)",
                "sd": "Datum = Tag des Morgentermins (um 06 UTC)",
            },
            "rules": {
                "rr48": "Summe der Fenster des Vortags und des Tages; nur wenn beide vorliegen",
                "rr7": "Summe der letzten sieben Fenster bis einschließlich des Tages; nur wenn alle sieben vorliegen",
                "rrm": "Summe seit Monatsbeginn bis einschließlich des Tages über die vorhandenen Tage; rrm_n = Anzahl dieser Tage",
                "sd_d1": "Schneehöhe minus Schneehöhe des Vortags (keine Neuschneemenge)",
                "sd_d7": "Schneehöhe minus Schneehöhe sieben Tage zuvor (keine Neuschneemenge)",
                "complete_day": f"ausreichend vollständig: mindestens {int(COMPLETE_SHARE * 100)} % der höchsten Stationszahl der letzten {COMPLETE_LOOKBACK} Tage",
            },
        }
        (tmp / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
        if synthetic:
            (tmp / "BEISPIELDATEN_KEINE_MESSWERTE.txt").write_text("Synthetische Beispieldaten für die lokale Entwicklung. Nicht veröffentlichen.\n", encoding="utf-8")
        old = out_dir.with_name(out_dir.name + ".old")
        if old.exists():
            shutil.rmtree(old)
        if out_dir.exists():
            out_dir.rename(old)
        tmp.rename(out_dir)
        if old.exists():
            shutil.rmtree(old)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)


# =========================================================================== Lauf
def run(args: argparse.Namespace) -> int:
    end = date.fromisoformat(args.end) if args.end else datetime.now(timezone.utc).date()
    start = end - timedelta(days=args.days - 1)
    window = iso_days(start, end)
    cache_dir = Path(args.cache_dir)
    keys = [k.strip() for k in args.sources.split(",") if k.strip()]
    unknown = [k for k in keys if k not in S.FETCHERS]
    if unknown:
        raise SystemExit(f"Unbekannte Quelle(n): {unknown}. Verfügbar: {sorted(S.FETCHERS)}")
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    log(f"=== EUROPA NIEDERSCHLAG UND SCHNEE · {start} bis {end} · Quellen: {', '.join(keys)} ===")
    results = []
    for key in keys:
        label, countries = S.LABELS.get(key, (key, []))
        try:
            src = S.FETCHERS[key](start, end, log=log)
            src.restrict(start, end)
            if not src.stations:
                raise RuntimeError("keine Station mit Niederschlag oder Schneehöhe im Fenster")
            save_cache(cache_dir, src, now)
            results.append({"key": key, "label": src.label, "countries": list(src.countries), "src": src, "status": "ok", "fetched_at": now})
            lag = {p: FRESH.assess(src.latest(p), p, end) for p in ("rr", "sd")}
            log(f"{src.label}: {len(src.stations)} Stationen · Niederschlag bis {src.latest('rr')} ({lag['rr']['label']}) · "
                f"Schnee bis {src.latest('sd')} ({lag['sd']['label']}) · {src.counters}")
        except Exception as exc:
            log(f"FEHLER {label}: {exc}")
            cached, fetched_at = load_cache(cache_dir, key)
            if cached is not None:
                cached.restrict(start, end)
                results.append({"key": key, "label": cached.label, "countries": list(cached.countries), "src": cached, "status": "stale",
                                "message": f"Aktueller Abruf fehlgeschlagen ({exc}); gezeigt wird der letzte erfolgreiche Abruf.", "fetched_at": fetched_at})
            else:
                results.append({"key": key, "label": label, "countries": countries, "src": None, "status": "failed", "message": str(exc)})
    payload = build_payload(results, window)
    n = len(payload["stations"])
    if n < args.min_stations:
        raise SystemExit(f"Veröffentlichung gestoppt: nur {n} Stationen (Minimum {args.min_stations}).")
    if not any(r["status"] == "ok" for r in results):
        raise SystemExit("Veröffentlichung gestoppt: keine Quelle wurde in diesem Lauf erfolgreich abgerufen.")
    write_export(Path(args.out), payload, window, generated_at=now)
    log(f"Export: {n} Stationen · {len(payload['dates'])} Tage · Niederschlag Standardtag {payload['default']['rr']} · "
        f"Schnee Standardtag {payload['default']['sd']} · {args.out}")
    if args.require_all and any(r["status"] != "ok" for r in results):
        bad = ", ".join(f"{r['label']} ({r['status']})" for r in results if r["status"] != "ok")
        log(f"Hinweis: nicht alle Quellen aktuell: {bad}")
        return 2
    return 0


# =========================================================================== Beispieldaten (nur lokal)
SAMPLE_BOXES = {"DE": (47.4, 54.9, 6.0, 14.9, 1100), "AT": (46.5, 48.9, 9.6, 16.9, 260), "SE": (55.4, 68.8, 11.5, 23.5, 700),
                "FI": (60.0, 69.9, 21.0, 31.0, 320), "NO": (58.0, 70.5, 5.5, 29.0, 450), "CH": (45.9, 47.7, 6.1, 10.4, 380)}


def build_sample(out_dir: Path, end: date, days: int) -> None:
    rnd = random.Random(20261202)
    start = end - timedelta(days=days - 1)
    window = iso_days(start, end)
    results = []
    for key, cc in (("dwd", "DE"), ("geosphere", "AT"), ("smhi", "SE"), ("fmi", "FI"), ("frost", "NO"), ("meteoswiss", "CH")):
        src = S.SourceData(key, S.LABELS[key][0],
                           (cc,), "https://example.invalid/", "Beispieldaten", {"rr": "06 UTC bis 06 UTC (Beispiel)", "sd": "06 UTC (Beispiel)"})
        la0, la1, lo0, lo1, n = SAMPLE_BOXES[cc]
        for i in range(n):
            lat, lon = rnd.uniform(la0, la1), rnd.uniform(lo0, lo1)
            elev = max(0.0, rnd.gauss(1400 if cc in ("AT", "CH") else 250, 700 if cc in ("AT", "CH") else 200))
            sid = f"SAMPLE:{cc}{i:04d}"
            src.stations[sid] = S.Station(sid, f"Beispiel {cc} {i + 1}", cc, lat, lon, round(elev), "Beispiel")
            snow, has_snow_gauge = 0.0, rnd.random() < 0.55
            for j, iso in enumerate(window):
                d = date.fromisoformat(iso)
                if rnd.random() < 0.06:
                    continue                                   # fehlende Tage
                cold = (lat - 50) / 20 + elev / 1500 + (j - days * 0.55) / (days * 0.4)
                wet = rnd.random() < 0.45
                mm = round(rnd.expovariate(1 / 4.5), 1) if wet else 0.0
                if wet and rnd.random() < 0.03:
                    mm = round(mm + rnd.uniform(20, 70), 1)
                if j >= days - 2:
                    if j == days - 1 and rnd.random() < 0.5:
                        continue                               # letzter Tag erst teilweise gemeldet
                src.put_rr(sid, d, mm, S.FLAG_PROVISIONAL if key == "smhi" and rnd.random() < 0.1 else 0)
                if has_snow_gauge:
                    cold = (lat - 58) / 6 + elev / 900 + (j - days * 0.7) / (days * 0.5)
                    snow = max(0.0, snow + (mm * 1.1 if cold > 0.9 and wet else 0) - (3.0 if cold < 1.0 else 0.3))
                    src.put_sd(sid, d, round(snow), 0)
        results.append({"key": key, "label": src.label, "countries": [cc], "src": src, "status": "ok", "fetched_at": end.isoformat() + "T08:00:00+00:00"})
    results[2]["status"] = "stale"
    results[2]["message"] = "Beispiel: aktueller Abruf fehlgeschlagen; gezeigt wird der letzte erfolgreiche Abruf."
    write_export(out_dir, build_payload(results, window), window, generated_at=end.isoformat() + "T08:30:00+00:00", synthetic=True)


# =========================================================================== Selbsttest (offline)
def _fmi_xml(rows: List[Tuple[int, str, str]]) -> bytes:
    positions = " ".join(f"67.36663 26.62901 {epoch}" for epoch, _a, _b in rows)
    tuples = " ".join(f"{a} {b}" for _e, a, b in rows)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" xmlns:gml="http://www.opengis.net/gml/3.2"
  xmlns:target="http://xml.fmi.fi/namespace/om/atmosphericfeatures/1.1" xmlns:xlink="http://www.w3.org/1999/xlink"
  xmlns:swe="http://www.opengis.net/swe/2.0" xmlns:gmlcov="http://www.opengis.net/gmlcov/1.0">
 <target:Location gml:id="obsloc-fmisid-101932-pos">
  <gml:identifier codeSpace="http://xml.fmi.fi/namespace/stationcode/fmisid">101932</gml:identifier>
  <gml:name codeSpace="http://xml.fmi.fi/namespace/locationcode/name">Sodankylä Tähtelä</gml:name>
  <target:representativePoint xlink:href="#point-101932"/>
 </target:Location>
 <gml:Point gml:id="point-101932"><gml:pos>67.36663 26.62901</gml:pos></gml:Point>
 <gmlcov:positions>{positions}</gmlcov:positions>
 <gml:doubleOrNilReasonTupleList>{tuples}</gml:doubleOrNilReasonTupleList>
 <swe:field name="rrday"/><swe:field name="snow"/>
</wfs:FeatureCollection>""".encode("utf-8")


def self_test() -> None:
    d = date.fromisoformat
    # --- DWD-ZIP (RR-Netz): −999 fehlt, Datum = Fensterbeginn
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("produkt_nieder_tag_20250101_20261201_00044.txt",
                   "STATIONS_ID;MESS_DATUM;QN_6;  RS;RSF;SH_TAG;NSH_TAG;eor\n"
                   "   44;20261129;    3;   0.0;   0;     0;     0;eor\n"
                   "   44;20261130;    3;  12.4;   7;     5;     4;eor\n"
                   "   44;20261201;    3;-999;-999;    12;-999;eor\n")
    sid, rows = S.parse_dwd_zip(buf.getvalue())
    assert sid == "00044" and rows[1] == (d("2026-11-30"), 12.4, 5.0, 3) and rows[2][1] is None and rows[2][2] == 12.0
    # --- GeoSphere: −1 der Handmessung = 0 cm (Code), Pegel nur ohne Handmessung
    src = S.SourceData("geosphere", "GeoSphere", ("AT",), "", "", {})
    S.parse_geosphere({"timestamps": ["2026-11-30T00:00+00:00", "2026-12-01T00:00+00:00"],
                       "features": [{"properties": {"station": "105", "parameters": {
                           "rr": {"data": [3.2, None]}, "sh": {"data": [7, 9]}, "sh_manu": {"data": [-1, None]}}}}]},
                      src, d("2026-11-01"), d("2026-12-01"))
    assert src.rr["GSA:105"] == {"2026-11-30": (32, 0)}
    assert src.sd["GSA:105"] == {"2026-11-30": (0, S.FLAG_CODED_ZERO), "2026-12-01": (9, 0)}
    # --- SMHI: Datum aus Fensterbeginn, Meter -> cm, Qualität Y vorläufig, Mehrtagessummen verworfen
    src = S.SourceData("smhi", "SMHI", ("SE",), "", "", {})
    rr_json = json.dumps({"value": [
        {"from": 1796104801000, "to": 1796191200000, "ref": "2026-12-01", "value": "1.0", "quality": "G"},   # 01.12. 06 UTC bis 02.12. 06 UTC
        {"from": 1796018401000, "to": 1796104800000, "ref": "2026-11-30", "value": "0.2", "quality": "Y"},
        {"from": 1795759201000, "to": 1796018400000, "ref": "2026-11-28", "value": "9.9", "quality": "Y"},   # 48 h: verworfen
        {"from": 1795672801000, "to": 1795759200000, "ref": "2026-11-27", "value": "4.0", "quality": "R"}]}).encode()
    S.parse_smhi_values(rr_json, "rr", src, "SMHI:188790", d("2026-11-01"), d("2026-12-01"))
    assert src.rr["SMHI:188790"] == {"2026-12-01": (10, 0), "2026-11-30": (2, S.FLAG_PROVISIONAL)}, src.rr
    assert src.counters.get("rr_multi_day_sum") == 1 and src.counters.get("rr_quality_R") == 1
    sd_json = json.dumps({"value": [{"date": 1796191200000, "value": "0.08", "quality": "G"}]}).encode()
    S.parse_smhi_values(sd_json, "sd", src, "SMHI:188790", d("2026-11-01"), d("2026-12-02"))
    assert src.sd["SMHI:188790"] == {"2026-12-02": (8, 0)}
    # --- FMI: −1 = kein Niederschlag, NaN fehlt
    src = S.SourceData("fmi", "FMI", ("FI",), "", "", {})
    e0 = int(datetime(2026, 11, 29, tzinfo=timezone.utc).timestamp())
    S.parse_fmi(_fmi_xml([(e0, "-1.0", "11.0"), (e0 + 86400, "7.7", "NaN")]), src, d("2026-11-01"), d("2026-12-01"))
    assert src.rr["FMI:101932"] == {"2026-11-29": (0, S.FLAG_CODED_ZERO), "2026-11-30": (77, 0)}
    assert src.sd["FMI:101932"] == {"2026-11-29": (11, 0)} and src.stations["FMI:101932"].name == "Sodankylä Tähtelä"
    # --- Frost: Niederschlag auf Fensterbeginn (Vortag), −1 = 0 (Code), −3 verworfen, bester Qualitätscode, nur PT6H
    src = S.SourceData("frost", "Frost", ("NO",), "", "", {})
    S.parse_frost([
        {"sourceId": "SN18700:0", "referenceTime": "2026-12-02T00:00:00.000Z", "observations": [
            {"elementId": S.FROST_RR, "value": 12.3, "timeOffset": "PT6H", "timeResolution": "P1D", "qualityCode": 2},
            {"elementId": S.FROST_RR, "value": 12.0, "timeOffset": "PT6H", "timeResolution": "P1D", "qualityCode": 0},
            {"elementId": S.FROST_SD, "value": 35, "timeOffset": "PT6H", "timeResolution": "P1D", "qualityCode": 0},
            {"elementId": S.FROST_RR, "value": 99.0, "timeOffset": "PT18H", "timeResolution": "P1D", "qualityCode": 0}]},
        {"sourceId": "SN18700:0", "referenceTime": "2026-12-01T00:00:00.000Z", "observations": [
            {"elementId": S.FROST_SD, "value": -1, "timeOffset": "PT6H", "timeResolution": "P1D", "qualityCode": 4},
            {"elementId": S.FROST_RR, "value": -1, "timeOffset": "PT6H", "timeResolution": "P1D", "qualityCode": 0}]},
        {"sourceId": "SN50540:0", "referenceTime": "2026-12-02T00:00:00.000Z", "observations": [
            {"elementId": S.FROST_SD, "value": -3, "timeOffset": "PT6H", "timeResolution": "P1D", "qualityCode": 0}]}],
        src, d("2026-11-01"), d("2026-12-02"))
    assert src.rr["FROST:SN18700"] == {"2026-12-01": (120, 0), "2026-11-30": (0, S.FLAG_CODED_ZERO)}, src.rr
    assert src.sd["FROST:SN18700"] == {"2026-12-02": (35, 0), "2026-12-01": (0, S.FLAG_CODED_ZERO | S.FLAG_PROVISIONAL)}, src.sd
    assert "FROST:SN50540" not in src.sd and src.counters["sd_not_measurable"] == 1 and src.counters["offset_not_pt6h"] == 1
    # --- Frost: 403 „estimated number … exceeds the maximum“ wird erkannt und aufgeteilt; Elemente getrennt
    import os
    import urllib.error
    import update_frost_norway_station_cache as frost
    body = ('{"error": {"code": 403, "message": "Forbidden", "reason": "The estimated number of observations (361479) '
            'exceeds the maximum number allowed (100000)"}}').encode()
    real_urlopen = frost.urllib.request.urlopen

    def fake_urlopen(*_a, **_k):
        raise urllib.error.HTTPError("https://frost.met.no/x", 403, "Forbidden", {}, io.BytesIO(body))
    frost.urllib.request.urlopen = fake_urlopen
    try:
        try:
            frost.get_json("/observations/v0.jsonld", "id", {"sources": "SN1"}, allow_no_data=True)
            raise AssertionError("403 nicht erkannt")
        except frost.FrostTooManyObservations:
            pass
    finally:
        frost.urllib.request.urlopen = real_urlopen
    calls = []
    real_paged, real_get, env = frost.paged_data, frost.get_json, os.environ.get("FROST_CLIENT_ID")

    def fake_paged(path, cid, params):
        n = 23 if params["elements"] == S.FROST_RR else 7
        return [{"id": f"SN{i}", "name": f"N{i}", "stationHolders": ["MET.NO"], "geometry": {"coordinates": [10.0, 60.0 + i / 100]},
                 "masl": 100 + i} for i in range(n)]

    def fake_get(path, cid, params, allow_no_data=False):
        sources = params["sources"].split(",")
        calls.append((params["elements"], len(sources)))
        assert "," not in params["elements"].replace("P1D),", "P1D)|"), "ein Element je Anfrage"
        if len(sources) > 4:
            raise frost.FrostTooManyObservations("zu groß")
        el = params["elements"]
        return {"data": [{"sourceId": s + ":0", "referenceTime": "2026-12-02T00:00:00.000Z", "observations": [
            {"elementId": el, "value": 2.0, "timeOffset": "PT6H", "timeResolution": "P1D", "qualityCode": 0}]} for s in sources]}
    frost.paged_data, frost.get_json, os.environ["FROST_CLIENT_ID"] = fake_paged, fake_get, "test"
    try:
        out = S.fetch_frost(d("2026-11-01"), d("2026-12-02"), log=lambda *_: None)
    finally:
        frost.paged_data, frost.get_json = real_paged, real_get
        if env is None:
            os.environ.pop("FROST_CLIENT_ID", None)
        else:
            os.environ["FROST_CLIENT_ID"] = env
    assert len(out.rr) == 23 and len(out.sd) == 7 and len(out.stations) == 23
    assert {el for el, _n in calls} == {S.FROST_RR, S.FROST_SD} and out.counters["requests_split"] > 0
    assert out.rr["FROST:SN0"] == {"2026-12-01": (20, 0)} and out.sd["FROST:SN0"] == {"2026-12-02": (2, 0)}
    # --- MeteoSchweiz: Semikolon-CSV, Datum TT.MM.JJJJ, leere Felder fehlen
    src = S.SourceData("meteoswiss", "MeteoSchweiz", ("CH",), "", "", {})
    csv_raw = ("station_abbr;reference_timestamp;rre150d0;hns000d0;hto000d0\n"
               "ABO;30.11.2026 00:00;4.2;5;31\nABO;01.12.2026 00:00;;0;30\nABO;02.12.2026 00:00;0;;\n").encode("utf-8")
    assert S.parse_meteoswiss_csv(csv_raw, "rre150d0", "hto000d0", src, "MCH:ABO", d("2026-11-01"), d("2026-12-02")) == 4
    assert src.rr["MCH:ABO"] == {"2026-11-30": (42, 0), "2026-12-02": (0, 0)} and src.sd["MCH:ABO"] == {"2026-11-30": (31, 0), "2026-12-01": (30, 0)}
    # --- Plausibilität
    assert not src.put_rr("x", d("2026-11-30"), 900.0) and not src.put_sd("x", d("2026-11-30"), -5.0)
    # --- Kennzahlen: 48 h, 7 Tage, Monatssumme über Monatsgrenze, Schneehöhenänderung
    win = iso_days(d("2026-11-24"), d("2026-12-02"))
    rr = {iso: (10 * (i + 1), 0) for i, iso in enumerate(win) if iso != "2026-11-25"}
    sd = {"2026-11-24": (20, 0), "2026-11-25": (25, 0), "2026-12-01": (40, 0), "2026-12-02": (31, 0)}
    rows = station_rows(rr, sd, win)
    assert rows["2026-11-27"][2] == 70 and rows["2026-11-26"][2] is None and rows["2026-11-24"][2] is None, "48 h nur mit beiden Tagen"
    assert rows["2026-12-02"][3] == sum(rr[x][0] for x in win[-7:]), "7 Tage vollständig"
    assert rows["2026-12-01"][3] is None, "7 Tage mit Lücke"
    assert rows["2026-11-30"][4] == 260 and rows["2026-11-30"][5] == 6, "Monatssumme über vorhandene Tage"
    assert rows["2026-12-01"][4] == 80 and rows["2026-12-01"][5] == 1 and rows["2026-12-02"][4] == 170 and rows["2026-12-02"][5] == 2, "Monat beginnt neu"
    assert rows["2026-11-25"][0] is None and rows["2026-11-25"][6] == 25 and rows["2026-11-25"][8] == 5, "Schnee ohne Niederschlag"
    assert rows["2026-12-02"][8] == -9 and rows["2026-12-01"][8] is None and rows["2026-12-02"][9] == 6
    # --- Standarddatum: letzter Tag nur teilweise gemeldet
    counts = {"a": [100, 50], "b": [98, 51], "c": [20, 49]}
    assert default_dates(["a", "b", "c"], counts, 0) == ("c", "b") and default_dates(["a", "b", "c"], counts, 1) == ("c", "c")
    # --- deterministische gz-Dateien
    assert gz_bytes({"a": [1, None]}) == gz_bytes({"a": [1, None]})
    # --- Cache-Rundreise und Gesamtexport
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        src = S.SourceData("fmi", "FMI", ("FI",), "u", "l", {"rr": "x", "sd": "y"})
        src.stations["FMI:1"] = S.Station("FMI:1", "A", "FI", 60.0, 25.0, None, "FMI")
        src.put_rr("FMI:1", d("2026-12-01"), 1.5)
        src.put_sd("FMI:1", d("2026-12-02"), 4)
        save_cache(tmp, src, "2026-12-02T08:00:00+00:00")
        back, when = load_cache(tmp, "fmi")
        assert back.to_json() == src.to_json() and when.startswith("2026-12-02")
        payload = build_payload([{"key": "fmi", "label": "FMI", "countries": ["FI"], "src": back, "status": "ok"},
                                 {"key": "smhi", "label": "SMHI", "countries": ["SE"], "src": None, "status": "failed", "message": "x"}],
                                iso_days(d("2026-11-30"), d("2026-12-02")))
        out = tmp / "europe_precip_snow"
        write_export(out, payload, iso_days(d("2026-11-30"), d("2026-12-02")), generated_at="t")
        index = json.loads((out / "index.json").read_text(encoding="utf-8"))
        assert index["dates"] == ["2026-12-01", "2026-12-02"] and index["counts"]["2026-12-02"] == [0, 1]
        assert index["latest_date"] == {"rr": "2026-12-01", "sd": "2026-12-02"} and [s["status"] for s in index["sources"]] == ["ok", "failed"]
        assert index["sources"][0]["freshness"]["rr"] == {"latest": "2026-12-01", "lag": 0, "level": "green", "label": "aktuell"}
        assert index["sources"][1]["freshness"]["sd"]["level"] == "grey"
        assert {p["key"] for p in index["planned"]} == {"meteofrance", "dmi"}
        day = read_gz_json(out / "days" / "2026-12-01.json.gz")
        assert day["fields"] == DAY_FIELDS and day["rows"] == [[0, 15, 0, None, None, 15, 1, None, 0, None, None]]
        ser = read_gz_json(out / "series" / "FI.json.gz")
        assert ser["rr"]["0"] == [None, 15, None] and ser["sd"]["0"] == [None, None, 4]
        write_export(out, payload, iso_days(d("2026-11-30"), d("2026-12-02")), generated_at="t")   # zweiter Lauf ersetzt sauber
        assert not out.with_name(out.name + ".old").exists()
        build_sample(tmp / "sample", d("2026-12-02"), 30)
        assert json.loads((tmp / "sample" / "index.json").read_text(encoding="utf-8"))["synthetic"] is True
    print("Europa Niederschlag und Schnee: Selbsttest OK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--sample", metavar="DIR", help="synthetische Beispieldaten in DIR schreiben (nur lokal)")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--cache-dir", default=str(DEFAULT_CACHE))
    parser.add_argument("--days", type=int, default=DEFAULT_DAYS)
    parser.add_argument("--end", help="letzter Tag des Fensters (Standard: heute, UTC)")
    parser.add_argument("--sources", default=",".join(DEFAULT_SOURCES))
    parser.add_argument("--min-stations", type=int, default=200)
    parser.add_argument("--require-all", action="store_true", help="Exitcode 2, wenn nicht alle Quellen aktuell sind (Export wird trotzdem geschrieben)")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.sample:
        build_sample(Path(args.sample), date.fromisoformat(args.end) if args.end else datetime.now(timezone.utc).date(), args.days)
        log(f"Beispieldaten geschrieben: {args.sample}")
        return 0
    if not 14 <= args.days <= 120:
        raise SystemExit("--days muss zwischen 14 und 120 liegen (SMHI liefert nur die letzten vier Monate erneut).")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
