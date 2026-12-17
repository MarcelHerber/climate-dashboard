#!/usr/bin/env python3
"""Rekordübersicht: bündelt die Rekorde eines Jahres aus den bestehenden Produkten.

Die Übersicht führt keine neue Methodik ein. Jede Rubrik übernimmt die Definition
ihres Quellprodukts:

* DWD-Gebietsmittel (data.json): Monate, Jahreszeiten, Jahr und Jahr bisher. Die
  Jahreszeiten und Jahre sind wie im Dashboard aggregiert (Temperatur nach Tagen
  gewichtet, Niederschlag und Sonne als Summe, nur vollständige Zeiträume).
* DWD-Gebietsmittel der Kenntage (jährlich, data/dwd_regional_annual_climate_days.json).
* HYRAS-/DUETT-Flächenmittel des Bundesländer-Rekordmonitors (Branches
  bundeslaender-data-<parameter>): höchste und niedrigste Tageswerte je Kalendertag,
  Monatsdekade, Monat, Jahreszeit und Jahr – wie bundeslaender_rekord_core.js.
* Stationsrekorde (europe_stations, DWD-KL): Allzeit- und Kalendertagsrekorde.
* Dekadenrekorde (data/dwd_decade_*.json): Stationen und Bundesländer.
* Jahresextremwerte und Stations-Kenntage (data/dwd_annual_*.json).

Verglichen wird stets mit den Jahren vor dem Zieljahr („Rekord zum Zeitpunkt“).
Schlägt eine Quelle fehl oder liefert sie plötzlich nichts mehr, bleibt der
letzte gültige Stand dieser Rubrik aus der vorhandenen Ausgabe erhalten.
"""
from __future__ import annotations

import argparse
import calendar
import gzip
import json
import math
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

VERSION = 1
STATES = [
    "Baden-Württemberg", "Bayern", "Berlin", "Brandenburg", "Bremen", "Hamburg", "Hessen",
    "Mecklenburg-Vorpommern", "Niedersachsen", "Nordrhein-Westfalen", "Rheinland-Pfalz",
    "Saarland", "Sachsen", "Sachsen-Anhalt", "Schleswig-Holstein", "Thüringen",
]
# DWD weist Berlin, Hamburg und Bremen in den Gebietsmitteln nur in Kombinationen aus.
AREA_STATES = {
    "Deutschland": ["Deutschland"],
    "Brandenburg/Berlin": ["Berlin"],
    "Niedersachsen/Hamburg/Bremen": ["Hamburg", "Bremen"],
}
# Thüringen und Sachsen-Anhalt haben eigene Reihen; die Kombination würde nur doppeln.
SKIPPED_AREAS = {"Thüringen/Sachsen-Anhalt"}

# Stationen mit kürzerer Reihe (Jahre seit Messbeginn) liefern keine aussagekräftigen Rekorde.
MIN_STATION_YEARS = 10

COLUMNS = ["cat", "src", "where", "metric", "period", "date", "value", "station",
           "prev", "prev_date", "prev_station", "rank", "flags", "since"]
PRELIM, RUNNING, TIE = 1, 2, 4

SOURCES = {
    "gm": {"label": "DWD-Gebietsmittel", "level": "land", "page": "index.html",
           "detail": "Amtliche Monatswerte; Jahreszeiten und Jahr wie im Dashboard aggregiert"},
    "gmk": {"label": "DWD-Gebietsmittel · Kenntage", "level": "land", "page": "gebietsmittel_kenntage.html",
            "detail": "Flächenmittlere Anzahl der Kenntage, nur als Jahreswert"},
    "hy": {"label": "HYRAS-Flächenmittel · Tageswerte", "level": "land", "page": "bundeslaender_rekord.html",
           "detail": "Höchster bzw. niedrigster Tageswert des Flächenmittels im Vergleichszeitraum"},
    "abs": {"label": "Stationen · Allzeitrekorde", "level": "station", "page": "index.html",
            "detail": "DWD-KL-Tageswerte TXK/TNK der Europa-Stationsrekorde"},
    "cal": {"label": "Stationen · Kalendertagsrekorde", "level": "station", "page": "index.html",
            "detail": "Höchstes Tmax bzw. tiefstes Tmin je Kalendertag (DWD-KL)"},
    "dek_st": {"label": "Stationen · Dekadenrekorde", "level": "station", "page": "dekadenrekorde.html",
               "detail": "Persönlicher Rekord der Station für die Monatsdekade"},
    "dek_land": {"label": "Bundesländer · Dekadenrekorde", "level": "land", "page": "dekadenrekorde.html",
                 "detail": "Extremwert aller Stationen des Gebiets für die Monatsdekade"},
    "jx": {"label": "Bundesländer · Jahresextreme und Stations-Kenntage", "level": "land",
           "page": "jahresextremwerte.html",
           "detail": "Extremwert bzw. höchste Kenntagszahl aller Stationen des Gebiets im Jahr"},
}
SECTIONS = {
    "gebietsmittel": ["gm"],
    "kenntage_gebietsmittel": ["gmk"],
    "hyras": ["hy"],
    "stationen_absolut": ["abs"],
    "stationen_kalender": ["cal"],
    "dekaden": ["dek_st", "dek_land"],
    "jahresextreme": ["jx"],
}
SEASONS = {"winter": (12, 1, 2), "spring": (3, 4, 5), "summer": (6, 7, 8), "autumn": (9, 10, 11)}
SEASON_LABEL = {"winter": "Winter", "spring": "Frühling", "summer": "Sommer", "autumn": "Herbst"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KEY_RE = re.compile(r"^(?:[A-Z]{2}:)?(\d{5}):\d{8}$")


class Unavailable(Exception):
    """Quelle fehlt oder passt nicht zum Zieljahr; der alte Stand bleibt erhalten."""


class Collector:
    def __init__(self, year: int):
        self.year = year
        self.rows: list[list] = []
        self.metrics: dict[str, dict] = {}
        self.stations: dict[str, list] = {}
        self.station_meta: dict[str, dict] = {}

    def metric(self, key, label, unit, direction, theme, digits=1):
        self.metrics.setdefault(key, {"label": label, "unit": unit, "dir": direction,
                                      "theme": theme, "digits": digits})
        return key

    def first_year(self, sid, start=None):
        """Erstes Messjahr: Reihenbeginn der Quelle, sonst frühester DWD-Metadatenabschnitt."""
        meta = self.station_meta.get(sid) or {}
        years = [y for y in (year_of(start), year_of(meta.get("first"))) if y]
        return min(years) if years else None

    def long_enough(self, sid, start=None):
        first = self.first_year(sid, start)
        return first is not None and self.year - first + 1 >= MIN_STATION_YEARS

    def station(self, sid, start=None):
        if not sid:
            return None
        meta = self.station_meta.get(sid) or {}
        entry = self.stations.get(sid)
        first = self.first_year(sid, start)
        if entry is None:
            self.stations[sid] = [meta.get("name") or f"Station {sid}", meta.get("state"), meta.get("height"), first]
        elif first and (not entry[3] or first < entry[3]):
            entry[3] = first
        return sid

    def add(self, cat, src, where, metric, period, day, value, station=None, prev=None, prev_date=None,
            prev_station=None, rank=1, flags=0, since=None):
        if not finite(value):
            return
        self.rows.append([cat, src, where, metric, period, day, rnd(value), station,
                          rnd(prev) if finite(prev) else None, prev_date, prev_station, rank, flags, since])


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def rnd(value, digits=2):
    if not finite(value):
        return None
    out = round(float(value), digits)
    return int(out) if out == int(out) and abs(out) < 1e15 and isinstance(value, int) else out


def better(a, b, direction):
    return a > b if direction == "high" else a < b


def read_json(path: Path):
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return json.loads(raw)


def year_of(value):
    try:
        return int(str(value)[:4])
    except (TypeError, ValueError):
        return None


def iso(value):
    """YYYYMMDD (int/str) oder YYYY-MM-DD → YYYY-MM-DD."""
    if value is None:
        return None
    text = str(value)
    if DATE_RE.match(text):
        return text
    if re.fullmatch(r"\d{8}", text):
        return f"{text[:4]}-{text[4:6]}-{text[6:]}"
    return None


def month_end(year, month):
    return date(year, month, calendar.monthrange(year, month)[1])


def decade_end(year, month, decade):
    return date(year, month, 10 if decade == 1 else 20 if decade == 2 else calendar.monthrange(year, month)[1])


def theme_for(key: str, direction: str) -> str:
    k = key.lower()
    if "dry" in k or "trocken" in k:
        return "trocken"
    if k.startswith(("p_", "dek_p_")) or "pressure" in k:
        return "druck"
    if "snow" in k or "sno" in k or "shk" in k:
        return "schnee"
    if "fx" in k or "fgx" in k or "gust" in k or "wind" in k:
        return "wind"
    if "sd" in k or "sun" in k:
        return "sonne" if direction == "high" else "truebe"
    if any(x in k for x in ("rr", "rs", "rain", "precip", "wet")):
        return "nass" if direction == "high" else "trocken"
    if any(x in k for x in ("frost", "ice")):
        return "kalt" if direction == "high" else "warm"
    if any(x in k for x in ("summer", "hot", "desert", "tropical")):
        return "warm" if direction == "high" else "kalt"
    if k in ("tnn", "txn") or k.endswith("_low"):
        return "kalt"
    return "warm" if direction == "high" else "kalt"


def area_entry(area):
    if area in AREA_STATES:
        return AREA_STATES[area]
    return [area] if area in STATES else []


# ---------------------------------------------------------------- Gebietsmittel

def days_weight(year, month):
    return calendar.monthrange(year, month)[1]


def aggregate(series, keys, param):
    vals = [series.get(k) for k in keys]
    if any(not finite(v) for v in vals):
        return None
    if param == "temp":
        weights = [days_weight(y, m) for y, m in keys]
        return round(sum(v * w for v, w in zip(vals, weights)) / sum(weights), 3)
    return round(sum(vals), 3)


GM_PARAMS = {
    "temp": ("Temperatur", "°C", {"high": ("warm", "Wärmster Zeitraum"), "low": ("kalt", "Kältester Zeitraum")}, 1),
    "rain": ("Niederschlag", "mm", {"high": ("nass", "Nassester Zeitraum"), "low": ("trocken", "Trockenster Zeitraum")}, 0),
    "sun": ("Sonnenscheindauer", "h", {"high": ("sonne", "Sonnigster Zeitraum"), "low": ("truebe", "Sonnenärmster Zeitraum")}, 0),
}


def section_gebietsmittel(c: Collector, root: Path, bl_root: Path | None):
    rows = read_json(root / "data.json")
    if not isinstance(rows, list) or not rows:
        raise Unavailable("data.json leer")
    y = c.year
    by_area: dict[str, dict[str, dict]] = {}
    for row in rows:
        area, stamp = row.get("area"), row.get("date")
        if area in SKIPPED_AREAS or not isinstance(stamp, str) or len(stamp) != 7:
            continue
        key = (int(stamp[:4]), int(stamp[5:7]))
        for p in GM_PARAMS:
            if finite(row.get(p)):
                by_area.setdefault(area, {}).setdefault(p, {})[key] = row[p]
    if "Deutschland" not in by_area:
        raise Unavailable("data.json ohne Deutschland")
    latest = max((k for a in by_area.values() for k in a.get("temp", {})), default=None)
    if latest is None or latest[0] < y:
        raise Unavailable(f"data.json ohne Monatswerte {y}")
    through = month_end(*latest).isoformat() if latest[0] == y else f"{y}-12-31"

    for area, params in by_area.items():
        for p, series in params.items():
            label, unit, dirs, digits = GM_PARAMS[p]
            years = sorted({k[0] for k in series})
            periods = [(f"month:{m:02d}", lambda yy, m=m: [(yy, m)]) for m in range(1, 13)]
            periods += [(f"season:{s}", lambda yy, ms=ms: [((yy - 1) if mm == 12 else yy, mm) for mm in ms])
                        for s, ms in SEASONS.items()]
            periods.append(("year", lambda yy: [(yy, m) for m in range(1, 13)]))
            months_y = [m for m in range(1, 13) if (y, m) in series]
            last = 0
            while last + 1 in months_y:
                last += 1
            if 2 <= last <= 11:
                periods.append((f"ytd:{last:02d}", lambda yy, last=last: [(yy, m) for m in range(1, last + 1)]))
            for period, keys_for in periods:
                current = aggregate(series, keys_for(y), p)
                if current is None:
                    continue
                history = [(yy, v) for yy in years if yy < y and (v := aggregate(series, keys_for(yy), p)) is not None]
                if len(history) < 10:
                    continue
                cat = ("monat" if period.startswith("month") else "jahreszeit" if period.startswith("season")
                       else "jahr")
                flags = RUNNING if period.startswith("ytd") else 0
                for direction, (theme, _) in dirs.items():
                    metric = c.metric(f"gm_{p}_{direction}", f"{label} · {'höchster' if direction == 'high' else 'niedrigster'} Wert",
                                      unit, direction, theme, digits)
                    best = None
                    for yy, v in history:
                        if best is None or better(v, best[1], direction):
                            best = (yy, v)
                    rank = 1 + sum(1 for _, v in history if better(v, current, direction))
                    if rank > 3:
                        continue
                    tie = any(v == current for _, v in history)
                    c.add(cat, "gm", area, metric, period, None, current, prev=best[1], prev_date=str(best[0]),
                          rank=rank, flags=flags | (TIE if tie else 0), since=history[0][0])
    return {"data_through": through, "note": f"Monatswerte bis {latest[1]:02d}/{latest[0]}; laufender Monat nicht enthalten"}


# ------------------------------------------------------- Gebietsmittel Kenntage

GMK_LABELS = {"frost": "Frosttage", "ice": "Eistage", "summer": "Sommertage", "hot": "Heiße Tage",
              "tropical": "Tropennächte", "rr10": "Tage mit ≥ 10 mm", "rr20": "Tage mit ≥ 20 mm"}


def section_kenntage_gm(c: Collector, root: Path, bl_root: Path | None):
    doc = read_json(root / "data" / "dwd_regional_annual_climate_days.json")
    areas = doc.get("areas") or []
    metrics = doc.get("metrics") or {}
    latest = max((int(yy) for m in metrics.values() for yy in (m.get("years") or {})), default=None)
    y = c.year
    if latest is None:
        raise Unavailable("Kenntage-Datei leer")
    if latest < y:
        return {"data_through": f"{latest}-12-31", "status": "pending",
                "note": f"DWD veröffentlicht die Kenntage {y} als Jahreswert erst nach Jahresende; letzter Jahrgang {latest}"}
    for key, meta in metrics.items():
        years = {int(k): v for k, v in (meta.get("years") or {}).items()}
        label = meta.get("label") or GMK_LABELS.get(key, key)
        for i, area in enumerate(areas):
            if area in SKIPPED_AREAS:
                continue
            cur = (years.get(y) or [None] * len(areas))[i] if i < len(years.get(y) or []) else None
            if not finite(cur):
                continue
            history = [(yy, vals[i]) for yy, vals in sorted(years.items())
                       if yy < y and i < len(vals) and finite(vals[i])]
            if len(history) < 10:
                continue
            for direction in ("high", "low"):
                metric = c.metric(f"gmk_{key}_{direction}", f"{label} · {'meiste' if direction == 'high' else 'wenigste'}",
                                  "Tage", direction, theme_for(key, direction), 1)
                rank = 1 + sum(1 for _, v in history if better(v, cur, direction))
                if rank > 3:
                    continue
                best = min(history, key=lambda h: -h[1] if direction == "high" else h[1])
                tie = any(v == cur for _, v in history)
                c.add("kenntage", "gmk", area, metric, "year", None, cur, prev=best[1], prev_date=str(best[0]),
                      rank=rank, flags=TIE if tie else 0, since=history[0][0])
    return {"data_through": f"{latest}-12-31"}


# ------------------------------------------------------------------ HYRAS/DUETT

HY_PARAMS = {
    "tmax": ("Tmax-Flächenmittel", "°C", ("high", "low")),
    "tmin": ("Tmin-Flächenmittel", "°C", ("high", "low")),
    "tmean": ("Tagesmittel-Flächenmittel", "°C", ("high", "low")),
    "precipitation": ("Niederschlag-Flächenmittel", "mm", ("high",)),
    "sunshine": ("Sonnenschein-Flächenmittel", "h", ("high",)),
}
HY_CAT = {"day": "kalendertag", "decade": "dekade", "month": "monat", "season": "jahreszeit", "year": "jahr"}


def hy_bucket(day: str, period: str):
    m, d = int(day[5:7]), int(day[8:10])
    if period == "day":
        return day[5:]
    if period == "decade":
        return f"{m:02d}-{min(3, (d + 9) // 10)}"
    if period == "month":
        return f"{m:02d}"
    if period == "season":
        return ("winter", "spring", "summer", "autumn")[(m % 12) // 3]
    return ""


def hy_bucket_end(year, period, bucket):
    if period == "day":
        return date(year, int(bucket[:2]), int(bucket[3:]))
    if period == "decade":
        return decade_end(year, int(bucket[:2]), int(bucket[3:]))
    if period == "month":
        return month_end(year, int(bucket))
    if period == "season":
        return {"winter": date(year, 12, 31), "spring": date(year, 5, 31),
                "summer": date(year, 8, 31), "autumn": date(year, 11, 30)}[bucket]
    return date(year, 12, 31)


def section_hyras(c: Collector, root: Path, bl_root: Path | None):
    if bl_root is None or not bl_root.is_dir():
        raise Unavailable("Bundesländer-Tagesarchive nicht geladen")
    y = c.year
    coverage, notes = {}, []
    for p, (label, unit, directions) in HY_PARAMS.items():
        folder = bl_root / p
        current_file = folder / f"{y}.json"
        if not current_file.is_file():
            notes.append(f"{p}: kein Jahrgang {y}")
            continue
        prior_years = sorted(int(f.stem) for f in folder.glob("*.json") if f.stem.isdigit() and int(f.stem) < y)
        if len(prior_years) < 10:
            notes.append(f"{label}: Archiv mit nur {len(prior_years)} Vorjahren – noch kein Rekordvergleich")
            continue
        # region → period → bucket → direction → (value, date); plus first year per bucket
        best: dict = {}
        first: dict = {}
        for yy in prior_years:
            doc = read_json(folder / f"{yy}.json")
            dates = doc.get("dates") or []
            for region, values in (doc.get("regions") or {}).items():
                rb = best.setdefault(region, {})
                rf = first.setdefault(region, {})
                for day, v in zip(dates, values):
                    if not finite(v):
                        continue
                    v = round(v, 3)
                    for period in HY_CAT:
                        b = hy_bucket(day, period)
                        slot = rb.setdefault(period, {}).setdefault(b, {})
                        rf.setdefault(period, {}).setdefault(b, yy)
                        for direction in directions:
                            old = slot.get(direction)
                            if old is None or better(v, old[0], direction):
                                slot[direction] = (v, day)
        doc = read_json(current_file)
        dates = doc.get("dates") or []
        if not dates or not any(finite(v) for vs in (doc.get("regions") or {}).values() for v in vs):
            notes.append(f"{p}: Jahrgang {y} ohne Tage")
            continue
        through = date.fromisoformat(dates[-1])
        coverage[p] = through.isoformat()
        for region, values in (doc.get("regions") or {}).items():
            if region in SKIPPED_AREAS:
                continue
            now: dict = {}
            for day, v in zip(dates, values):
                if not finite(v):
                    continue
                v = round(v, 3)
                for period in HY_CAT:
                    b = hy_bucket(day, period)
                    slot = now.setdefault(period, {}).setdefault(b, {})
                    for direction in directions:
                        old = slot.get(direction)
                        if old is None or better(v, old[0], direction):
                            slot[direction] = (v, day)
            for period, buckets in now.items():
                for b, slot in buckets.items():
                    for direction, (v, day) in slot.items():
                        prev = best.get(region, {}).get(period, {}).get(b, {}).get(direction)
                        if prev is None:
                            continue
                        if better(prev[0], v, direction):
                            continue
                        tie = prev[0] == v
                        metric = c.metric(f"hy_{p}_{direction}",
                                          f"{label} · {'höchster' if direction == 'high' else 'niedrigster'} Tageswert",
                                          unit, direction, theme_for(p, direction), 1)
                        period_key = f"{period}:{b}" if period != "year" else "year"
                        flags = PRELIM | (TIE if tie else 0)
                        if period != "day" and hy_bucket_end(y, period, b) > through:
                            flags |= RUNNING
                        c.add(HY_CAT[period], "hy", region, metric, period_key, day, v, prev=prev[0],
                              prev_date=prev[1], flags=flags, since=first[region][period][b])
    if not coverage:
        raise Unavailable("; ".join(notes) or "keine HYRAS-Parameter")
    return {"data_through": min(coverage.values()), "coverage": coverage, "note": "; ".join(notes)}


# ------------------------------------------------------------- Stationsrekorde

def load_station_meta(c: Collector, root: Path):
    """id → Name/Bundesland/Höhe aus den DWD-Produkten; jüngste Metadaten gewinnen."""
    files = ["dwd_annual_extremes.json", "dwd_decade_records.json", "dwd_decade_precip_records.json",
             "dwd_decade_snow_records.json", "dwd_decade_pressure_records.json", "dwd_decade_extra_kl.json",
             "dwd_decade_extra_rr.json", "dwd_annual_extra_kl.json", "dwd_annual_extra_rr.json",
             "dwd_annual_extra_tu.json"]
    for name in files:
        path = root / "data" / name
        if not path.is_file():
            continue
        try:
            stations = read_json(path).get("stations") or {}
        except (OSError, ValueError):
            continue
        for key, meta in stations.items():
            if not isinstance(meta, dict):
                continue
            match = KEY_RE.match(key)
            sid = meta.get("id") or (match.group(1) if match else None)
            if not sid:
                continue
            old = c.station_meta.get(sid)
            start = meta.get("from") or (key.split(":")[-1] if match else None)
            first = min(x for x in (iso(start), (old or {}).get("first")) if x) if (iso(start) or old) else None
            if old is None or str(meta.get("from") or "") >= str(old.get("from") or ""):
                c.station_meta[sid] = {"name": meta.get("name"), "state": meta.get("state"),
                                       "height": meta.get("height"), "from": meta.get("from")}
            c.station_meta[sid]["first"] = first


def europe_german(root: Path, y: int):
    idx = read_json(root / "europe_stations" / "index.json")
    if idx.get("current_year") != y:
        raise Unavailable(f"Europa-Stationen führen {idx.get('current_year')} als aktuelles Jahr")
    stations = idx.get("stations") or []
    return idx, stations, {i: s for i, s in enumerate(stations) if s.get("country_code") == "DE"}


def section_stations_absolute(c: Collector, root: Path, bl_root: Path | None):
    y = c.year
    idx, _, german = europe_german(root, y)
    latest = []
    specs = (
        ("tmax", "record", "st_tx_high", "Tmax · höchster Wert aller Zeiten", "high", "warm", True),
        ("tmin", "record", "st_tn_low", "Tmin · tiefster Wert aller Zeiten", "low", "kalt", True),
        ("tmin", "highest_record", "st_tn_high", "Tmin · höchster Wert aller Zeiten (wärmste Nacht)", "high", "warm", False),
        ("tmax", "lowest_record", "st_tx_low", "Tmax · tiefster Wert aller Zeiten (kältester Tag)", "low", "kalt", False),
    )
    for s in german.values():
        sid = s.get("source_id")
        if s.get("last_observation"):
            latest.append(s["last_observation"])
        for param, field, key, label, direction, theme, flagged in specs:
            block = s.get(param) or {}
            rec = block.get(field) or {}
            if year_of(rec.get("date")) != y or not finite(rec.get("value")):
                continue
            if not c.long_enough(sid, block.get("start")):
                continue
            prev = block.get("previous") if flagged else None
            if flagged and not block.get("new_absolute_current_year") and not prev:
                continue  # weder neuer Rekord noch belegter Gleichstand
            metric = c.metric(key, label, "°C", direction, theme, 1)
            new = bool(block.get("new_absolute_current_year")) if flagged else (rec.get("ties") or 1) <= 1
            tie = not new or (rec.get("ties") or 1) > 1
            c.add("absolut", "abs", c.station(sid, block.get("start")), metric, "abs", iso(rec["date"]), rec["value"],
                  prev=(prev or {}).get("value"), prev_date=iso((prev or {}).get("date")),
                  flags=PRELIM | (TIE if tie else 0))
    return {"data_through": max(latest) if latest else None,
            "note": "Laufendes Jahr aus DWD-recent-Tageswerten (noch nicht endgültig geprüft)"}


def section_stations_calendar(c: Collector, root: Path, bl_root: Path | None):
    y = c.year
    idx, stations, german = europe_german(root, y)
    files = sorted((root / "europe_stations" / "calendar").glob("*.json.gz"))
    if len(files) < 365:
        raise Unavailable(f"nur {len(files)} Kalenderdateien")
    specs = {"tmax": ("cal_tx_high", "Tmax · Kalendertagsrekord (höchster Wert)", "high", "warm"),
             "tmin": ("cal_tn_low", "Tmin · Kalendertagsrekord (tiefster Wert)", "low", "kalt")}
    for f in files:
        doc = read_json(f)
        if doc.get("current_year") != y:
            raise Unavailable(f"{f.name}: Jahr {doc.get('current_year')}")
        mmdd = doc.get("mmdd") or f.name[:5]
        for param, (key, label, direction, theme) in specs.items():
            for row in doc.get(param) or []:
                si, rec, rdate, prev, pdate, cur, cdate, strict = row[:8]
                s = german.get(si)
                if s is None or cur is None or year_of(cdate) != y or rec is None or cur != rec:
                    continue
                if prev is None:
                    continue  # erster Messwert für diesen Kalendertag, kein Rekord
                block = s.get(param) or {}
                sid = s.get("source_id")
                if not c.long_enough(sid, block.get("start")):
                    continue
                metric = c.metric(key, label, "°C", direction, theme, 1)
                c.add("kalendertag", "cal", c.station(sid, block.get("start")), metric,
                      f"day:{mmdd}", iso(cdate), cur / 10, prev=prev / 10, prev_date=iso(pdate),
                      flags=PRELIM | (0 if strict else TIE))
    return {"data_through": idx.get("source_latest_observation", {}).get("DWD")
            or max((s.get("last_observation") or "") for s in german.values()) or None,
            "note": "Kalendertagsrekorde aller deutschen DWD-KL-Stationen (Tmax hoch, Tmin tief)"}


# ---------------------------------------------------------------- Dekadenrekorde

DECADE_FILES = ["dwd_decade_records.json", "dwd_decade_precip_records.json", "dwd_decade_snow_records.json",
                "dwd_decade_pressure_records.json", "dwd_decade_extra_kl.json", "dwd_decade_extra_rr.json"]


def decade_layout(doc):
    if doc.get("metric") and isinstance(doc.get("metric_meta"), dict):
        m = doc["metric"]
        return {m: doc["metric_meta"]}, {m: doc.get("leaders") or {}}, {m: doc.get("station_records") or {}}
    return doc.get("metrics") or {}, doc.get("leaders") or {}, doc.get("station_records") or {}


def entry_parts(entry):
    """[value, date?, key, preliminary, …] in allen Varianten der DWD-Produkte."""
    if not isinstance(entry, list) or not entry or not finite(entry[0]):
        return None
    value, day, sid, prelim, dates = entry[0], None, None, 0, []
    for i, x in enumerate(entry[1:], 1):
        if isinstance(x, str) and DATE_RE.match(x):
            dates.append(x)
        elif isinstance(x, str) and sid is None and (m := KEY_RE.match(x)):
            sid = m.group(1)
            nxt = entry[i + 1] if i + 1 < len(entry) else None
            prelim = 1 if nxt in (1, True) else 0
    day = dates[0] if dates else None
    return value, day, sid, prelim, dates


def section_decades(c: Collector, root: Path, bl_root: Path | None):
    y = c.year
    throughs, notes, loaded = [], [], 0
    for name in DECADE_FILES:
        path = root / "data" / name
        if not path.is_file():
            notes.append(f"{name} fehlt")
            continue
        doc = read_json(path)
        loaded += 1
        through = doc.get("data_through")
        if through:
            throughs.append(through)
        through_d = date.fromisoformat(through) if through else date(y, 12, 31)
        metrics, leaders, station_records = decade_layout(doc)
        for m, meta in metrics.items():
            direction = "high" if (meta.get("direction") or "desc") == "desc" else "low"
            metric = c.metric(f"dek_{m}", meta.get("label") or m, meta.get("unit") or "", direction,
                              theme_for(m, direction), 1)
            for area, periods in (leaders.get(m) or {}).items():
                if area in SKIPPED_AREAS or not isinstance(periods, dict):
                    continue
                for pid, entries in periods.items():
                    mt = re.fullmatch(r"month-(\d{2})-d([123])", pid)
                    if not mt or not isinstance(entries, list):
                        continue
                    parsed = [p for e in entries if (p := entry_parts(e)) and year_of(p[1]) and year_of(p[1]) <= y]
                    if not parsed or year_of(parsed[0][1]) != y:
                        continue
                    top = parsed[0]
                    prev = next((p for p in parsed if year_of(p[1]) < y), None)
                    tie = prev is not None and prev[0] == top[0]
                    flags = (PRELIM if top[3] else 0) | (TIE if tie else 0)
                    if decade_end(y, int(mt.group(1)), int(mt.group(2))) > through_d:
                        flags |= RUNNING
                    c.add("dekade", "dek_land", area, metric, f"decade:{mt.group(1)}-{mt.group(2)}", top[1], top[0],
                          station=c.station(top[2]), prev=prev[0] if prev else None,
                          prev_date=prev[1] if prev else None, prev_station=c.station(prev[2]) if prev else None,
                          flags=flags)
            records = (station_records.get(m) or {}).get("Deutschland") or {}
            for pid, per_station in records.items():
                mt = re.fullmatch(r"month-(\d{2})-d([123])", pid)
                if not mt or not isinstance(per_station, dict):
                    continue
                running = decade_end(y, int(mt.group(1)), int(mt.group(2))) > through_d
                for sid, entry in per_station.items():
                    p = entry_parts(entry)
                    if not p or year_of(p[1]) != y or not c.long_enough(p[2] or sid):
                        continue
                    c.add("dekade", "dek_st", c.station(p[2] or sid), metric, f"decade:{mt.group(1)}-{mt.group(2)}",
                          p[1], p[0], flags=(PRELIM if p[3] else 0) | (RUNNING if running else 0))
    if not loaded:
        raise Unavailable("keine Dekadendateien")
    return {"data_through": min(throughs) if throughs else None, "note": "; ".join(notes)}


# ----------------------------------------------------------- Jahresextremwerte

ANNUAL_FILES = ["dwd_annual_extremes.json", "dwd_annual_extra_kl.json", "dwd_annual_extra_rr.json",
                "dwd_annual_extra_tu.json"]


def annual_meta(meta):
    """Beschriftung, Einheit, Richtung und Art (Zählgröße/Serie/Extremwert) einer Jahresgröße."""
    if not isinstance(meta, dict):
        return None, "", "desc", None
    label, desc = meta.get("label"), meta.get("description")
    if label and desc and (len(label) <= 6 or re.match(r"^[A-Z]{2,4}\d*[a-z]? [<>≥≤]", label)):
        text = desc.replace(" des Jahres", "")
        label = f"{text[:1].lower()}{text[1:]} ({label})"
    elif label and " · " in label and re.match(r"^[A-Z]{2,4}\d*[a-z]? · ", label):
        code, text = label.split(" · ", 1)
        label = f"{text} ({code})"
    label = label or desc
    return label[:1].upper() + label[1:] if label else label, meta.get("unit") or "", meta.get("direction") or "desc", meta.get("kind")


def section_annual(c: Collector, root: Path, bl_root: Path | None):
    y = c.year
    throughs, loaded = [], 0
    for name in ANNUAL_FILES:
        path = root / "data" / name
        if not path.is_file():
            continue
        doc = read_json(path)
        loaded += 1
        through = doc.get("data_through")
        if through:
            throughs.append(through)
        running = not through or through < f"{y}-12-31"
        for m, meta in (doc.get("metrics") or {}).items():
            label, unit, raw_dir, kind = annual_meta(meta)
            if raw_dir not in ("asc", "desc"):
                continue
            direction = "high" if raw_dir == "desc" else "low"
            counts = kind == "station_year_count" if kind else bool(re.search(r"(days|nights)_max$", m))
            cat = "kenntage" if counts else "jahr"
            metric = c.metric(f"jx_{m}", label or m, unit, direction, theme_for(m, direction), 0 if counts else 1)
            for area, by_year in (doc.get("records") or {}).items():
                if area in SKIPPED_AREAS or not isinstance(by_year, dict):
                    continue
                cur = entry_parts((by_year.get(str(y)) or {}).get(m))
                if cur is None:
                    continue
                history = []
                for yy, entries in by_year.items():
                    if not yy.isdigit() or int(yy) >= y or not isinstance(entries, dict):
                        continue
                    p = entry_parts(entries.get(m))
                    if p is not None:
                        history.append((int(yy), p))
                if len(history) < 10:
                    continue
                history.sort(key=lambda h: h[0])
                best = None
                for yy, p in history:
                    if best is None or better(p[0], best[1][0], direction):
                        best = (yy, p)
                if better(best[1][0], cur[0], direction):
                    continue
                tie = best[1][0] == cur[0]
                # Zählgrößen (Kenntage) können im laufenden Jahr nur wachsen: Ein Rekord bleibt bestehen.
                flags = (PRELIM if cur[3] else 0) | (TIE if tie else 0) | (RUNNING if running else 0)
                prev_date = best[1][1] if best[1][1] else str(best[0])
                if counts or not best[1][1]:
                    prev_date = str(best[0])
                c.add(cat, "jx", area, metric, "year", cur[1] if not counts else None, cur[0],
                      station=c.station(cur[2]), prev=best[1][0], prev_date=prev_date,
                      prev_station=c.station(best[1][2]), flags=flags, since=history[0][0])
    if not loaded:
        raise Unavailable("keine Jahresextrem-Dateien")
    return {"data_through": min(throughs) if throughs else None}


SECTION_FUNCS = {
    "gebietsmittel": section_gebietsmittel,
    "kenntage_gebietsmittel": section_kenntage_gm,
    "hyras": section_hyras,
    "stationen_absolut": section_stations_absolute,
    "stationen_kalender": section_stations_calendar,
    "dekaden": section_decades,
    "jahresextreme": section_annual,
}


# ------------------------------------------------------------------- Ausgabe

def decode(doc):
    cols = doc.get("columns") or COLUMNS
    return [dict(zip(cols, r)) for r in doc.get("rows") or []]


def build_year(year: int, root: Path, bl_root: Path | None, old: dict | None, now: datetime):
    c = Collector(year)
    load_station_meta(c, root)
    sources, notes = {}, []
    old_rows_by_src: dict[str, list] = {}
    if old and old.get("columns") == COLUMNS:
        for r in old.get("rows") or []:
            old_rows_by_src.setdefault(r[1], []).append(r)
    old_sources = (old or {}).get("sources") or {}
    for section, srcs in SECTIONS.items():
        start = len(c.rows)
        try:
            info = SECTION_FUNCS[section](c, root, bl_root) or {}
            if section == "hyras":
                coverage = info["coverage"]
                prev = old_sources.get("hy", {})
                prior = dict(prev.get("coverage", {}))
                previous_rows = old_rows_by_src.get("hy", [])
                restored = []
                for param in HY_PARAMS:
                    prefix = f"hy_{param}_"
                    saved = [r for r in previous_rows if r[3].startswith(prefix)]
                    last = prior.get(param) or (prev.get("data_through") if saved else None)
                    if last and coverage.get(param, "") < last:
                        c.rows[start:] = [r for r in c.rows[start:] if not r[3].startswith(prefix)]
                        c.rows.extend(list(r) for r in saved)
                        coverage[param] = last
                        restored.append(f"{param} vom {last}")
                if restored:
                    info.update(status="carried", data_through=min(coverage.values()),
                                note="Übernommen: " + ", ".join(restored) + ". " + info["note"])
            produced = len(c.rows) - start
            previous = sum(len(old_rows_by_src.get(s, [])) for s in srcs)
            if produced == 0 and previous > 0 and info.get("status") != "pending":
                raise Unavailable("Quelle lieferte keine Rekorde mehr; letzter Stand bleibt erhalten")
            for s in srcs:
                sources[s] = {**SOURCES[s], **info, "section": section, "status": info.get("status", "ok"),
                              "data_through": info.get("data_through"), "note": info.get("note") or ""}
        except (Unavailable, OSError, ValueError, KeyError, TypeError) as exc:
            del c.rows[start:]
            reason = str(exc) or exc.__class__.__name__
            for s in srcs:
                kept = old_rows_by_src.get(s, [])
                for r in kept:
                    c.rows.append(list(r))
                prev = old_sources.get(s) or {}
                sources[s] = {**SOURCES[s], "section": section,
                              "status": "carried" if kept or prev.get("data_through") else "missing",
                              "data_through": prev.get("data_through"),
                              "note": f"Nicht aktualisiert: {reason}" + (f" · Stand vom {prev.get('updated') or prev.get('data_through')}" if prev else "")}
                if "coverage" in prev:
                    sources[s]["coverage"] = prev["coverage"]
                if prev.get("updated"):
                    sources[s]["updated"] = prev["updated"]
            notes.append(f"{section}: {reason}")
            continue
        for s in srcs:
            sources[s]["updated"] = now.isoformat(timespec="seconds").replace("+00:00", "Z")
    # Metriken/Stationen aus übernommenen Zeilen ergänzen
    old_metrics = (old or {}).get("metrics") or {}
    old_stations = (old or {}).get("stations") or {}
    for r in c.rows:
        if r[3] not in c.metrics and r[3] in old_metrics:
            c.metrics[r[3]] = old_metrics[r[3]]
        for idx in (2, 7, 10):
            sid = r[idx]
            if sid and (idx != 2 or SOURCES.get(r[1], {}).get("level") == "station") and sid not in c.stations:
                c.stations[sid] = old_stations.get(sid) or c.stations.get(sid) or [f"Station {sid}", None, None, None]
    validate(c, sources)
    c.rows.sort(key=lambda r: (r[0], r[1], r[5] or "", r[4], str(r[2]), r[3]))
    areas = sorted({r[2] for r in c.rows if SOURCES[r[1]]["level"] == "land"},
                   key=lambda a: (a != "Deutschland", a))
    return {
        "version": VERSION, "year": year,
        "generated_at": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "columns": COLUMNS, "flags": {"preliminary": PRELIM, "running": RUNNING, "tie": TIE},
        "states": STATES,
        "areas": {a: area_entry(a) for a in areas},
        "sources": sources, "metrics": c.metrics,
        "stations": dict(sorted(c.stations.items())),
        "rows": c.rows, "notes": notes,
    }


def validate(c: Collector, sources):
    for r in c.rows:
        cat, src, where, metric = r[:4]
        if src not in SOURCES or metric not in c.metrics:
            raise SystemExit(f"Ungültige Zeile {r}")
        if not finite(r[6]):
            raise SystemExit(f"Ungültiger Wert {r}")
        if r[5] is not None and not DATE_RE.match(r[5]):
            raise SystemExit(f"Ungültiges Datum {r}")
        if SOURCES[src]["level"] == "station" and where not in c.stations:
            raise SystemExit(f"Station fehlt {r}")


def target_years(now: datetime, explicit: list[int] | None):
    if explicit:
        return sorted(set(explicit))
    years = [now.year]
    if now.month <= 2:
        years.insert(0, now.year - 1)  # Vorjahr mit Dezember-Daten abschließen
    return years


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".", help="Repository-Wurzel")
    ap.add_argument("--bundeslaender-root", help="Ordner mit tmax/, tmin/, tmean/, precipitation/, sunshine/")
    ap.add_argument("--output-dir", default="data/rekorduebersicht")
    ap.add_argument("--year", type=int, action="append")
    ap.add_argument("--now", help="ISO-Zeitpunkt (Tests)")
    args = ap.parse_args(argv)
    root = Path(args.root)
    out_dir = Path(args.output_dir)
    if not out_dir.is_absolute():
        out_dir = root / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.fromisoformat(args.now.replace("Z", "+00:00")) if args.now else datetime.now(timezone.utc)
    bl_root = Path(args.bundeslaender_root) if args.bundeslaender_root else None
    index_path = out_dir / "index.json"
    index = read_json(index_path) if index_path.is_file() else {"version": VERSION, "years": []}
    entries = {e["year"]: e for e in index.get("years", []) if isinstance(e, dict) and "year" in e}
    for year in target_years(now, args.year):
        path = out_dir / f"{year}.json"
        old = read_json(path) if path.is_file() else None
        doc = build_year(year, root, bl_root, old, now)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        tmp.replace(path)
        status = {s: v["status"] for s, v in doc["sources"].items()}
        entries[year] = {"year": year, "file": f"{year}.json", "generated_at": doc["generated_at"],
                         "rows": len(doc["rows"]), "status": status}
        print(f"{year}: {len(doc['rows'])} Rekorde · " + ", ".join(f"{k}={v}" for k, v in status.items()))
        for note in doc["notes"]:
            print(f"  Hinweis: {note}")
    index = {"version": VERSION, "generated_at": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
             "latest": max(entries), "years": [entries[y] for y in sorted(entries, reverse=True)]}
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
