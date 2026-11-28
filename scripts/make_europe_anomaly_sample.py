#!/usr/bin/env python3
"""Synthetischer BEISPIEL-Export für die Entwicklung des Europa-Anomalie-Frontends.

ACHTUNG: Die erzeugten Daten sind frei erfunden. Es sind KEINE Messwerte und sie dürfen nicht als solche
veröffentlicht werden. Dafür gibt es mehrere Sicherungen:

* Der Export entsteht nie im Verzeichnis ``europe_anomaly`` (dem Veröffentlichungsverzeichnis).
* ``index.json`` trägt ``"synthetic": true``; das Frontend zeigt dann ein dauerhaftes Warnbanner.
* Stationskennungen beginnen mit ``SAMPLE:``, Stationsnamen mit ``BEISPIEL``, Quellen mit ``sample_``.
* Im Ausgabeverzeichnis liegt eine ``.gitignore`` mit ``*``: ``git add -A`` nimmt nichts davon auf.
* Ein vorhandenes Verzeichnis wird nur überschrieben, wenn es leer ist oder selbst ein Beispiel-Export ist.

Der Export läuft durch dieselbe Ausgabe-Pipeline wie die echten Daten (europe_anomaly_map.write_map),
sodass das Frontend gegen das echte Format entwickelt wird, einschließlich fehlender Quellen
(failed / building / planned), Stationen ohne Klimamittel, unvollständigem letzten Tag und allen vier Rekordarten.

Aufruf (aus dem Verzeichnis scripts/)
  python make_europe_anomaly_sample.py                       # -> sample_europe_anomaly/
  python make_europe_anomaly_sample.py --output /tmp/beispiel --stations 120
  python make_europe_anomaly_sample.py --self-test
Die Seite lädt den Export mit  europa_stationsanomalien.html?data=sample_europe_anomaly/
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import shutil
import sys
import tempfile
from array import array
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import europe_anomaly_map as emap          # noqa: E402
import europe_climate_engine as E          # noqa: E402

SAMPLE_NOTICE = ("BEISPIELDATEN: synthetisch erzeugt, keine Messwerte. "
                 "Nicht veröffentlichen und nicht als Wetterdaten verwenden.")
PUBLISH_DIR_NAME = "europe_anomaly"

# Quelle -> {Land (ISO, wie in den Quellenangaben): (englischer Basemap-Name, Stationszahl, Länder-Code der Stationen)}.
# Die Stationen tragen die Codes des Kerns (teils FIPS: AT -> AU, IE -> EI, EE -> EN, GB -> UK, PT -> PO), genau wie in den echten Daten.
SAMPLE_SOURCES: List[dict] = [
    {"key": "sample_de", "label": "Beispiel · Deutschland", "stage": "A", "status": "ok",
     "countries": {"DE": ("Germany", 30, "DE")}},
    {"key": "sample_fr", "label": "Beispiel · Frankreich", "stage": "A", "status": "ok",
     "countries": {"FR": ("France", 36, "FR")}},
    {"key": "sample_cz", "label": "Beispiel · Tschechien", "stage": "A", "status": "ok",
     "countries": {"CZ": ("Czechia", 12, "CZ")}},
    {"key": "sample_ghcn", "label": "Beispiel · übriges Europa (GHCN-artig)", "stage": "A", "status": "ok",
     "countries": {"IT": ("Italy", 14, "IT"), "GR": ("Greece", 8, "GR"), "GB": ("United Kingdom", 12, "UK"), "PT": ("Portugal", 8, "PO")}},
    {"key": "sample_at", "label": "Beispiel · Österreich", "stage": "B1", "status": "ok",
     "countries": {"AT": ("Austria", 14, "AU")}},
    {"key": "sample_pl", "label": "Beispiel · Polen", "stage": "B1", "status": "building",
     "message": "Beispiel: Baseline im Aufbau, Fenster 3/12; nächster Lauf setzt fort.", "countries": {"PL": ("Poland", 0, "PL")}},
    {"key": "sample_ch", "label": "Beispiel · Schweiz", "stage": "B2.1", "status": "ok",
     "countries": {"CH": ("Switzerland", 10, "CH")}},
    {"key": "sample_nl", "label": "Beispiel · Niederlande", "stage": "B2.1", "status": "ok",
     "countries": {"NL": ("Netherlands", 6, "NL")}},
    {"key": "sample_be", "label": "Beispiel · Belgien", "stage": "B2.1", "status": "ok",
     "countries": {"BE": ("Belgium", 6, "BE")}},
    {"key": "sample_es", "label": "Beispiel · Spanien", "stage": "B2.1", "status": "failed",
     "message": "RuntimeError: Beispiel – Quelle nicht erreichbar (HTTP 503)", "countries": {"ES": ("Spain", 0, "ES")}},
    {"key": "sample_dk", "label": "Beispiel · Dänemark", "stage": "B2.2", "status": "ok",
     "countries": {"DK": ("Denmark", 8, "DK")}},
    {"key": "sample_se", "label": "Beispiel · Schweden", "stage": "B2.2", "status": "ok",
     "countries": {"SE": ("Sweden", 18, "SE")}},
    {"key": "sample_no", "label": "Beispiel · Norwegen", "stage": "B2.2", "status": "ok",
     "countries": {"NO": ("Norway", 16, "NO")}},
    {"key": "sample_fi", "label": "Beispiel · Finnland", "stage": "B2.2", "status": "ok",
     "countries": {"FI": ("Finland", 14, "FI")}},
    {"key": "sample_hu", "label": "Beispiel · Ungarn", "stage": "B2.3", "status": "ok",
     "countries": {"HU": ("Hungary", 10, "HU")}},
    {"key": "sample_ie", "label": "Beispiel · Irland", "stage": "B2.3", "status": "ok",
     "countries": {"IE": ("Ireland", 6, "EI")}},
    {"key": "sample_ee", "label": "Beispiel · Estland", "stage": "B2.3", "status": "ok",
     "countries": {"EE": ("Estonia", 5, "EN")}},
    {"key": "sample_si", "label": "Beispiel · Slowenien", "stage": "B2.3", "status": "ok",
     "countries": {"SI": ("Slovenia", 5, "SI")}},
    {"key": "sample_ro", "label": "Beispiel · Rumänien (Stufe C)", "stage": "C", "status": "planned",
     "message": "Beispiel: Adapter noch nicht angebunden.", "countries": {"RO": ("Romania", 0, "RO")}},
]
# grobe Ersatzkästen (lon0, lon1, lat0, lat1), falls die Basemap-Datei fehlt
FALLBACK_BOX = {
    "DE": (6.5, 14, 47.7, 54.5), "FR": (-3.5, 7.5, 42.5, 50), "CZ": (12.5, 18.5, 48.7, 50.6), "IT": (7.5, 17.5, 38, 45.5),
    "GR": (20.5, 26.5, 36.5, 40.5), "GB": (-5.5, 1.5, 50.2, 57.5), "PT": (-9.2, -7, 37, 41.8), "AT": (9.7, 17, 46.5, 48.8),
    "CH": (6.1, 10.3, 46.1, 47.7), "NL": (3.6, 7, 51.2, 53.4), "BE": (2.7, 6.2, 49.6, 51.3), "DK": (8.2, 12.4, 54.9, 57.3),
    "SE": (12, 20, 56, 66), "NO": (5.5, 12, 59, 69), "FI": (22, 29.5, 61, 68.5), "HU": (16.3, 22.5, 46, 48.4),
    "IE": (-9.5, -6.2, 51.6, 54.5), "EE": (23.5, 27.5, 57.8, 59.4), "SI": (13.5, 16.3, 45.5, 46.8),
}


@dataclass
class SampleStation:
    sid: str
    name: str
    lat: float
    lon: float
    elev: float
    country_code: str
    cont: float
    first_year: int


@dataclass
class SampleResult:
    """Minimale Entsprechung zu europe_anomaly_sources.SourceResult; der Export liest nur diese Felder."""
    key: str
    label: str
    stage: str
    countries: Tuple[str, ...]
    status: str = "ok"
    message: str = ""
    notes: List[str] = field(default_factory=list)
    stations: Dict[str, Any] = field(default_factory=dict)
    engines: Dict[str, dict] = field(default_factory=dict)
    current: Dict[str, dict] = field(default_factory=dict)


# --------------------------------------------------------------------------- Geografie
def load_polygons(basemap: Optional[Path]) -> Dict[str, list]:
    if basemap is None or not Path(basemap).is_file():
        return {}
    data = json.loads(Path(basemap).read_text(encoding="utf-8"))
    return {c["n"]: c["p"] for c in data.get("countries", []) if c.get("p")}


def _inside_ring(ring: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Strahlverfahren, vektorisiert über viele Punkte."""
    inside = np.zeros(x.shape, dtype=bool)
    x1, y1 = ring[:, 0], ring[:, 1]
    x2, y2 = np.roll(x1, -1), np.roll(y1, -1)
    for ax, ay, bx, by in zip(x1, y1, x2, y2):
        if ay == by:
            continue
        cond = ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
        inside ^= cond
    return inside


def _inside_multipolygon(polys: list, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    result = np.zeros(x.shape, dtype=bool)
    for poly in polys:
        if not poly:
            continue
        outer = np.asarray(poly[0], dtype=float)
        mask = _inside_ring(outer, x, y)
        for hole in poly[1:]:
            mask &= ~_inside_ring(np.asarray(hole, dtype=float), x, y)
        result |= mask
    return result


def sample_points(rng: np.random.Generator, code: str, english: str, n: int, polygons: Dict[str, list]) -> List[Tuple[float, float]]:
    polys = polygons.get(english)
    pts: List[Tuple[float, float]] = []
    if polys:
        allp = np.concatenate([np.asarray(p[0], dtype=float) for p in polys if p])
        lon0, lat0 = allp.min(axis=0)
        lon1, lat1 = allp.max(axis=0)
        for _ in range(40):
            x = rng.uniform(lon0, lon1, 400)
            y = rng.uniform(lat0, lat1, 400)
            keep = _inside_multipolygon(polys, x, y)
            pts.extend(zip(x[keep].tolist(), y[keep].tolist()))
            if len(pts) >= n:
                break
        if len(pts) < n:
            raise RuntimeError(f"Zu wenige Punkte innerhalb von {english} gefunden.")
        return [(lon, lat) for lon, lat in pts[:n]]
    box = FALLBACK_BOX[code]
    return [(float(rng.uniform(box[0], box[1])), float(rng.uniform(box[2], box[3]))) for _ in range(n)]


# --------------------------------------------------------------------------- Wettermodell
def _pos_table(year: int) -> Tuple[np.ndarray, np.ndarray]:
    """(pos je Kalendertag, Tag im Jahr) für ein Jahr; pos folgt dem 366-Tage-Kalender der Engine."""
    days = (dt.date(year + 1, 1, 1) - dt.date(year, 1, 1)).days
    pos = np.empty(days, dtype=np.int64)
    doy = np.arange(1, days + 1)
    d = dt.date(year, 1, 1)
    for i in range(days):
        pos[i] = E.POS[d.strftime("%m-%d")]
        d += dt.timedelta(days=1)
    return pos, doy


def _climatology(st_lat: np.ndarray, st_elev: np.ndarray, st_cont: np.ndarray, doy: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    amp = 5.5 + 0.17 * (st_lat - 38.0) + 2.5 * st_cont
    mean = (15.0 - 0.52 * (st_lat - 40.0) - 0.0065 * st_elev)[:, None] + amp[:, None] * np.sin(2 * np.pi * (doy[None, :] - 108) / 365.25)
    dtr = (8.5 + 2.5 * st_cont)[:, None]
    return mean + dtr * 0.55, mean - dtr * 0.45


def _block_anomaly(rng: np.random.Generator, st_lat: np.ndarray, st_lon: np.ndarray, n_blocks: int,
                   overrides: Optional[Dict[int, List[Tuple[float, float, float, float]]]] = None) -> np.ndarray:
    """Räumlich zusammenhängende Wetterlagen: je 4-Tage-Block drei gaußförmige Anomalien (Breite, Länge, Amplitude, Breite in Grad)."""
    out = np.zeros((st_lat.size, n_blocks))
    for b in range(n_blocks):
        blobs = [(rng.uniform(36, 68), rng.uniform(-10, 32), rng.normal(0, 3.8), rng.uniform(6, 12)) for _ in range(3)]
        if overrides and b in overrides:
            blobs = overrides[b]
        for lat0, lon0, amp, sigma in blobs:
            dlat = st_lat - lat0
            dlon = (st_lon - lon0) * np.cos(np.radians((st_lat + lat0) / 2))
            out[:, b] += amp * np.exp(-(dlat ** 2 + dlon ** 2) / (2 * sigma ** 2))
    return out


def _year_arrays(rng: np.random.Generator, year: int, sts: List[SampleStation], lat: np.ndarray, lon: np.ndarray,
                 elev: np.ndarray, cont: np.ndarray, through: Optional[dt.date], overrides=None) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Tmax/Tmin in Zehntelgrad (Stationen x Kalendertage) für ein Jahr, ohne Lücken."""
    pos, doy = _pos_table(year)
    n_days = doy.size
    n_blocks = (n_days + 3) // 4
    tx, tn = _climatology(lat, elev, cont, doy)
    anom = _block_anomaly(rng, lat, lon, n_blocks, overrides)
    expand = np.repeat(anom, 4, axis=1)[:, :n_days]
    trend = 0.035 * (year - 1990)
    noise_x = rng.normal(0, 1.6, tx.shape)
    noise_n = rng.normal(0, 1.8, tn.shape)
    tx = tx + expand + trend + noise_x
    tn = np.minimum(tn + expand + trend + noise_n, tx - 0.8)
    return np.rint(tx * 10).astype(np.int64), np.rint(tn * 10).astype(np.int64), pos


def _to_series(first_year: int, per_year: Dict[int, Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]], idx: int) -> E.Series:
    """Zeile ``idx`` je Jahr in eine Engine-Reihe übertragen (Lücken = MISSING)."""
    ser = E.Series()
    for year, (txa, tna, pos, gaps) in per_year.items():
        if year < first_year:
            continue
        row = np.full(732, E.MISSING, dtype=np.int16)
        tx = txa[idx].astype(np.int64)
        tn = tna[idx].astype(np.int64)
        g = gaps[idx]                                          # 0 = ok, 1 = Tag fehlt, 2 = Tmin fehlt, 3 = Tmax fehlt
        ok_tx = (g == 0) | (g == 2)
        ok_tn = (g == 0) | (g == 3)
        row[pos[ok_tx]] = tx[ok_tx]
        row[366 + pos[ok_tn]] = tn[ok_tn]
        arr = array("h")
        arr.frombytes(row.tobytes())
        ser.y[year] = arr
    return ser


def build_sample(output: Path, *, n_scale: float = 1.0, seed: int = 7, basemap: Optional[Path] = None, year: int = 2026,
                 through: dt.date = dt.date(2026, 11, 26), quick: bool = False, log=print) -> dict:
    """Erzeugt den Beispiel-Export und liefert den Index zurück. ``quick`` = kurze Reihen für den Selbsttest."""
    rng = np.random.default_rng(seed)
    polygons = load_polygons(basemap)
    results: List[SampleResult] = []
    stations: List[SampleStation] = []
    key_of: Dict[str, str] = {}
    for spec in SAMPLE_SOURCES:
        res = SampleResult(spec["key"], spec["label"], spec["stage"], ("*",) if spec["key"] == "sample_ghcn" else tuple(spec["countries"]),
                           spec["status"], spec.get("message", ""))
        res.notes.append("Synthetische Beispieldaten – keine Messwerte.")
        results.append(res)
        if spec["status"] != "ok":
            continue
        for code, (english, count, core_code) in spec["countries"].items():
            n = max(1, round(count * n_scale)) if not quick else max(2, min(3, count))
            for i, (lon, lat) in enumerate(sample_points(rng, code, english, n, polygons)):
                first = int(rng.choice([1951, 1961, 1971, 1981, 1991, 2008], p=[.18, .2, .14, .2, .2, .08]))
                if quick:
                    first = 1961 if i == 0 else 1991
                elev = float(min(2500.0, rng.exponential(250.0))) * (3.0 if code in ("AT", "CH") else 1.0)
                cont = float(np.clip((lon + 10) / 45.0 + rng.normal(0, 0.1), 0, 1))
                stations.append(SampleStation(f"SAMPLE:{core_code}{i:03d}", f"BEISPIEL {core_code} {i + 1:03d}", round(lat, 4), round(lon, 4),
                                              round(elev, 0), core_code, cont, first))
                res.stations[stations[-1].sid] = stations[-1]
                key_of[stations[-1].sid] = spec["key"]
    by_key = {r.key: r for r in results}
    lat = np.array([s.lat for s in stations]); lon = np.array([s.lon for s in stations])
    elev = np.array([s.elev for s in stations]); cont = np.array([s.cont for s in stations])
    first_year_all = min(s.first_year for s in stations)
    log(f"Beispiel-Export: {len(stations)} synthetische Stationen, Reihen ab {first_year_all}")

    # ---- Vergangene Jahre (gemeinsame Wetterlagen für alle Stationen, Lücken je Station)
    per_year: Dict[int, tuple] = {}
    for y in range(first_year_all, year):
        txa, tna, pos = _year_arrays(rng, y, stations, lat, lon, elev, cont, None)
        gap = rng.random(txa.shape)
        gaps = np.where(gap < 0.015, 1, np.where(gap < 0.025, 2, np.where(gap < 0.035, 3, 0)))
        per_year[y] = (txa, tna, pos, gaps)
    series = [_to_series(s.first_year, per_year, i) for i, s in enumerate(stations)]

    # ---- laufendes Jahr: Warmluft über Südwesteuropa, Kaltluft über Nordosteuropa in den letzten Novembertagen
    pos_cur, doy_cur = _pos_table(year)
    n_blocks = (doy_cur.size + 3) // 4
    last_block = (through.timetuple().tm_yday - 1) // 4
    overrides = {}
    for b in range(max(0, last_block - 1), last_block + 2):
        overrides[b] = [(43.0, 0.0, 9.0, 9.0), (64.0, 28.0, -8.0, 8.0), (50.0, 12.0, 2.0, 10.0)]
    txc, tnc, _ = _year_arrays(rng, year, stations, lat, lon, elev, cont, through, overrides)
    day_dates = [dt.date(year, 1, 1) + dt.timedelta(days=i) for i in range(doy_cur.size)]
    n_last = int(0.3 * len(stations))                                # letzter Tag: nur 30 % der Stationen (unvollständig)
    late_station = set(rng.permutation(len(stations))[:n_last].tolist())
    for i, s in enumerate(stations):
        cur = {"TMAX": {}, "TMIN": {}}
        for k, d in enumerate(day_dates):
            if d > through or (d == through and i not in late_station):
                continue
            mmdd = d.strftime("%m-%d")
            stamp = int(d.strftime("%Y%m%d"))
            r = (k * 2654435761 + i * 40503) % 1000                  # deterministische Lücken
            if r >= 15:
                if r >= 25:
                    cur["TMAX"][mmdd] = (int(txc[i, k]), stamp)
                if r < 15 or r >= 35:
                    cur["TMIN"][mmdd] = (int(tnc[i, k]), stamp)
        by_key[key_of[s.sid]].current[s.sid] = cur

    # ---- Engine-Stand je Station
    for i, s in enumerate(stations):
        by_key[key_of[s.sid]].engines[s.sid] = series[i].to_final()
        if (i + 1) % 50 == 0:
            log(f"  Engine {i + 1}/{len(stations)}")

    _engineer_records(results, stations, key_of, through)

    if output.exists():
        shutil.rmtree(output)
    index = emap.write_map(output, results, year, generated_at="2026-11-26T06:00:00+00:00", log=log, clean=False)
    mark_synthetic(output)
    return json.loads((output / "index.json").read_text(encoding="utf-8"))      # mit Kennzeichnung


def _engineer_records(results: List[SampleResult], stations: List[SampleStation], key_of: Dict[str, str], through: dt.date) -> None:
    """Am Standarddatum je Richtung einen neuen und einen eingestellten Rekord erzwingen, damit alle Rekordarten sichtbar sind."""
    by_key = {r.key: r for r in results}
    default_day = through - dt.timedelta(days=1)
    mmdd = default_day.strftime("%m-%d")
    pos = E.POS[mmdd]
    stamp = int(default_day.strftime("%Y%m%d"))
    combos = [("TMAX", "hi", 8), ("TMAX", "hi", 0), ("TMAX", "lo", -8), ("TMAX", "lo", 0),
              ("TMIN", "hi", 8), ("TMIN", "hi", 0), ("TMIN", "lo", -8), ("TMIN", "lo", 0)]
    used: set = set()
    for element, which, delta in combos:
        for s in stations:
            res = by_key[key_of[s.sid]]
            eng = res.engines.get(s.sid)
            if s.sid in used or s.first_year > 1971 or not eng:
                continue
            block = eng.get(element)
            rec = E.record_at(block, which, pos)
            if rec is None or E.observed_years_at(block, pos) < 50:
                continue
            cur = res.current[s.sid]
            other = "TMIN" if element == "TMAX" else "TMAX"
            value = rec[0] + delta
            cur[element][mmdd] = (value, stamp)
            tx = cur["TMAX"].get(mmdd, (None,))[0]
            tn = cur["TMIN"].get(mmdd, (None,))[0]
            if element == "TMAX" and (tn is None or tn >= value):
                cur["TMIN"][mmdd] = (value - 60, stamp)
            if element == "TMIN" and (tx is None or tx <= value):
                cur["TMAX"][mmdd] = (value + 60, stamp)
            used.add(s.sid)
            break
        else:
            raise RuntimeError(f"Keine geeignete Station für {element}/{which} gefunden.")


# --------------------------------------------------------------------------- Kennzeichnung und Sicherungen
def mark_synthetic(output: Path) -> None:
    index_path = output / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["synthetic"] = True
    index["synthetic_notice"] = SAMPLE_NOTICE
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    (output / ".gitignore").write_text("*\n", encoding="utf-8")
    (output / "BEISPIELDATEN_KEINE_MESSWERTE.txt").write_text(SAMPLE_NOTICE + "\n", encoding="utf-8")


def assert_safe_target(output: Path) -> None:
    resolved = output.resolve()
    if resolved.name == PUBLISH_DIR_NAME or PUBLISH_DIR_NAME in {p.name for p in resolved.parents}:
        raise SystemExit(f"Abbruch: {output} liegt im Veröffentlichungsverzeichnis '{PUBLISH_DIR_NAME}'. "
                         "Beispieldaten gehören nicht dorthin.")
    if resolved.exists() and any(resolved.iterdir()):
        try:
            payload = json.loads((resolved / "index.json").read_text(encoding="utf-8"))
        except Exception:
            payload = {}
        if payload.get("synthetic") is not True:
            raise SystemExit(f"Abbruch: {output} ist nicht leer und kein Beispiel-Export – es wird nichts überschrieben.")


def self_test() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "beispiel"
        index = build_sample(out, quick=True, log=lambda m: None)
        checked = emap.validate_output(out)
        assert checked["synthetic"] is True and index["synthetic_notice"].startswith("BEISPIELDATEN")
        stations = emap._read_gz(out / "stations.json.gz")
        assert stations["stations"] and all(r[0].startswith("SAMPLE:") and r[1].startswith("BEISPIEL") for r in stations["stations"])
        assert {s["status"] for s in index["sources"]} == {"ok", "failed", "building", "planned"}
        assert not index["complete"] and len(index["missing"]) == 3
        assert {"AU", "EI", "EN", "UK", "PO"} <= {r[5] for r in stations["stations"]}      # Codes des Kerns, nicht ISO
        assert (out / ".gitignore").read_text() == "*\n"
        day = emap._read_gz(out / "calendar" / f"{index['default_date'][5:]}.json.gz")
        F = {name: i for i, name in enumerate(day["fields"])}
        statuses = {(name, row[F[name]]) for row in day["rows"] for name in
                    ("tx_hi_status", "tx_lo_status", "tn_hi_status", "tn_lo_status")}
        for name in ("tx_hi_status", "tx_lo_status", "tn_hi_status", "tn_lo_status"):
            assert (name, 1) in statuses and (name, 2) in statuses, (name, statuses)
        # zweiter Lauf überschreibt nur den eigenen Beispiel-Export
        assert_safe_target(out)
        (Path(tmp) / "fremd").mkdir()
        (Path(tmp) / "fremd" / "wichtig.txt").write_text("x")
        try:
            assert_safe_target(Path(tmp) / "fremd")
        except SystemExit:
            pass
        else:
            raise AssertionError("Fremdes Verzeichnis wurde nicht geschützt")
        try:
            assert_safe_target(Path(tmp) / PUBLISH_DIR_NAME)
        except SystemExit:
            pass
        else:
            raise AssertionError("Veröffentlichungsverzeichnis wurde nicht geschützt")
        assert not (Path(tmp) / PUBLISH_DIR_NAME).exists()
    print("Selbsttest Beispiel-Export: OK")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--output", default="sample_europe_anomaly")
    p.add_argument("--stations", type=float, default=1.0, help="Faktor auf die Stationszahl je Land (1.0 = rund 240 Stationen)")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--basemap", default="", help="wettergefahren_basemap.json (Länderumrisse für realistische Lage); Standard: ../wettergefahren_basemap.json")
    p.add_argument("--self-test", action="store_true")
    args = p.parse_args()
    if args.self_test:
        self_test()
        return 0
    output = Path(args.output)
    assert_safe_target(output)
    basemap = Path(args.basemap) if args.basemap else Path(__file__).resolve().parent.parent / "wettergefahren_basemap.json"
    if not basemap.is_file():
        print(f"Hinweis: {basemap} nicht gefunden, Stationen liegen in groben Ländergrenzen-Kästen (teils im Meer).")
    build_sample(output, n_scale=args.stations, seed=args.seed, basemap=basemap)
    print(f"\n{SAMPLE_NOTICE}\nAusgabe: {output}/   Seite: europa_stationsanomalien.html?data={output.name}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
