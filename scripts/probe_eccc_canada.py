#!/usr/bin/env python3
"""Probeabruf Kanada (ECCC, MSC GeoMet OGC API): Wie viele Stationen liefern aktuelle tägliche Tmax/Tmin, und für
welche Klimareferenzen reicht die Historie?

Zweck: Entscheidungsgrundlage für einen späteren Kanada-Adapter. Es wird nichts in den Monitor übernommen, nichts
gecacht und nichts veröffentlicht; Ergebnis ist ein Bericht (JSON) und eine Zusammenfassung (Markdown).

Quelle und Bedingungen (am 03.12.2026 gelesen)
  Dienst   https://api.weather.gc.ca (OGC API Features), anonym und kostenlos. Hinweis der Nutzungsrichtlinie:
           ab 86 400 Anfragen pro Tag ECCC kontaktieren, aussagekräftigen User-Agent senden, keine no-cache-Header,
           für lokale Archive den Datamart statt GeoMet verwenden.
  Lizenz   MSC Data Server End-use Licence: weltweit, gebührenfrei, auch kommerziell, Quellenangabe Pflicht:
           "Data Source: Environment and Climate Change Canada" bzw. der Standardhinweis
           "Contains information licenced under the Data Server End-use Licence of Environment and Climate Change Canada."
           Die ältere Vereinbarung von Climate Data Online verlangt zusätzlich "based on Environment and Climate Change
           Canada data" und verbietet die Weitergabe gegen ausdrückliche Gebühr; beide Hinweise werden aufgenommen.
  Collections
    climate-stations  CLIMATE_IDENTIFIER, STN_ID, STATION_NAME, PROV_STATE_TERR_CODE, TIMEZONE, WMO_IDENTIFIER,
                      STATION_TYPE, HAS_HOURLY_DATA, DLY_FIRST_DATE, DLY_LAST_DATE, ... Koordinaten stehen in geometry.
    climate-monthly   CLIMATE_IDENTIFIER, LOCAL_YEAR, LOCAL_MONTH, MAX_TEMPERATURE, MIN_TEMPERATURE,
                      DAYS_WITH_VALID_MAX_TEMP, DAYS_WITH_VALID_MIN_TEMP (Queryables der Seite bestätigt).
    climate-daily     LOCAL_DATE, LOCAL_YEAR, MAX_TEMPERATURE, MIN_TEMPERATURE, <FELD>_FLAG, CLIMATE_IDENTIFIER, STN_ID
                      (nur aus einem Anwendungsbeispiel bekannt; die Schemaseite war nicht lesbar). Das Skript prüft die
                      Namen deshalb beim Start an echten Antworten und bricht mit Exit-Code 2 ab, wenn etwas fehlt.
                      Die Collection zeigt laut Beschreibung nur eine Teilmenge aller Stationen (aktuell in Betrieb,
                      lange Reihen, Fortsetzungen am selben Ort); das Skript prüft die Zugehörigkeit je Station.
  Tagesdefinition (technische Doku "Daily Data"): Stationen mit 24-Stunden-Beobachtung seit 01.07.1961: der
           klimatologische Tag endet um 06:00 UTC des Folgetags; Stationen mit nur einer Beobachtung pro Tag: Kalendertag.
           Seit 14.05.2018 werden Tageswerte automatischer Klimastationen von ECCC aus Stundenwerten abgeleitet.
Abfrage: Eigenschaften als Parameter (CLIMATE_IDENTIFIER=...), limit (höchstens 10 000), offset, datetime=a/b, f=json.
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, Iterable, List, Optional, Tuple

BASE = "https://api.weather.gc.ca"
UA = "climate-dashboard-canada-probe/1.0 (+GitHub Actions; Stationsanomalien; github.com/MarcelHerber/climate-dashboard)"
HTTP_TIMEOUT = 120
TRIES = 4
STATION_PAGE = 2000                   # Stationsverzeichnis in Seiten (die API erlaubt bis 10 000)
ITEM_LIMIT = 10000                    # Obergrenze je Abfrage laut ECCC-Dokumentation
MAX_PAGES = 200
REFERENCES = ((1961, 1990), (1981, 2010), (1991, 2020))
MIN_REF_YEARS = 24                    # 80 % von 30 Jahren (wie die Engine)
MIN_GOOD_MONTHS = 11                  # ein Jahr zählt, wenn mindestens 11 Monate verwertbar sind
MONTH_SHARE = 0.8                     # Monat verwertbar ab 80 % Tagen mit gültigem Tmax und Tmin
DAILY_OK_DAYS = 330                   # Stichprobenjahr: so viele Tage mit Tmax und Tmin gelten als vollständig
FRESH_DAYS = 7                        # aktuell = letzter vollständiger Tag höchstens so alt
LATENCY_STEPS = (3, 7, 14, 30)
ACTIVE_DAYS = 60                      # Kandidat = Tagesdaten laut Verzeichnis bis höchstens so lange her
RECENT_WINDOW = 30                    # Tage, die für "letzter vollständiger Tag" abgefragt werden
TMIN_PLAUSIBLE, TMAX_PLAUSIBLE = -75.0, 55.0
PAIR_KM = 2.0                         # frühere Station am selben Ort (Hinweis auf Standortwechsel)
SAMPLE_TARGETS = {"ref": (1991, 2020, 2005), "old": (1961, 1990, 1975)}     # (von, bis, bevorzugtes Jahr)
TRUE_VALUES = {"Y", "YES", "TRUE", "1", "T", "J"}
RANGE_VARIANTS = ("date", "space", "year")
REQUIRED = {
    "stations": ("CLIMATE_IDENTIFIER", "DLY_FIRST_DATE", "DLY_LAST_DATE"),
    "monthly": ("CLIMATE_IDENTIFIER", "LOCAL_YEAR", "LOCAL_MONTH", "MAX_TEMPERATURE", "MIN_TEMPERATURE",
                "DAYS_WITH_VALID_MAX_TEMP", "DAYS_WITH_VALID_MIN_TEMP"),
    "daily": ("CLIMATE_IDENTIFIER", "LOCAL_DATE", "MAX_TEMPERATURE", "MIN_TEMPERATURE"),
}
LICENCE_NOTE = ("Data Source: Environment and Climate Change Canada. Contains information licenced under the Data Server "
                "End-use Licence of Environment and Climate Change Canada. Based on Environment and Climate Change Canada data.")
DAY_NOTE = ("Tagesdefinition ECCC: 24-Stunden-Stationen seit 01.07.1961 klimatologischer Tag bis 06:00 UTC des Folgetags, "
            "Stationen mit einer Beobachtung pro Tag Kalendertag; Tageswerte automatischer Stationen seit 14.05.2018 von "
            "ECCC aus Stundenwerten abgeleitet.")

CAPS: Dict[str, Any] = {}             # welche Abfragevarianten funktioniert haben (für den Bericht)


class ProbeHTTPError(RuntimeError):
    def __init__(self, code: int, url: str, body: str):
        super().__init__(f"HTTP {code}: {url}: {body[:200]}")
        self.code = code


class ProbeDataError(RuntimeError):
    """Antwort passt nicht zur Erwartung (z. B. Filter wirkungslos, Pflichtfeld fehlt)."""


def log(msg: str) -> None:
    print(msg, flush=True)


def utc_today() -> dt.date:
    return dt.datetime.now(dt.timezone.utc).date()


# =========================================================================== HTTP
def get_json(base: str, path: str, params: Optional[dict] = None) -> Any:
    query = dict(params or {})
    query.setdefault("f", "json")
    url = f"{base}{path}?{urllib.parse.urlencode(query)}"
    last: Optional[Exception] = None
    for attempt in range(1, TRIES + 1):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/geo+json, application/json"})
        wait = min(30, 3 * attempt * attempt)
        try:
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace") if hasattr(exc, "read") else ""
            last = ProbeHTTPError(exc.code, url, body)
            if exc.code not in (408, 425, 429, 500, 502, 503, 504):
                raise last
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            if retry_after and str(retry_after).isdigit():
                wait = min(60, int(retry_after))
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as exc:
            last = exc                                              # Netzfehler: begrenzt wiederholen
        if attempt < TRIES:
            time.sleep(wait)
    raise last if last else RuntimeError(url)


def features(obj: Any) -> List[dict]:
    if isinstance(obj, dict) and isinstance(obj.get("features"), list):
        return [f for f in obj["features"] if isinstance(f, dict)]
    return []


def props(feat: dict) -> dict:
    p = feat.get("properties")
    return p if isinstance(p, dict) else {}


def fetch_items(base: str, collection: str, params: Optional[dict] = None, page: int = ITEM_LIMIT) -> Tuple[List[dict], int]:
    """Alle Treffer einer Abfrage per offset/limit; Rückgabe (Features, Anzahl Abfragen)."""
    out: List[dict] = []
    calls = 0
    offset = 0
    for _ in range(MAX_PAGES):
        q = dict(params or {})
        q.update(limit=page, offset=offset)
        obj = get_json(base, f"/collections/{collection}/items", q)
        calls += 1
        got = features(obj)
        out += got
        matched = obj.get("numberMatched") if isinstance(obj, dict) else None
        if not got or (isinstance(matched, int) and len(out) >= matched):
            break                                   # ohne Trefferzahl bis zur leeren Seite lesen (der Server kann limit kürzen)
        offset += len(got)
    else:
        raise ProbeDataError(f"{collection}: mehr als {MAX_PAGES} Seiten, Abfrage abgebrochen")
    return out, calls


def fetch_station_items(base: str, collection: str, cid: str, extra: Optional[dict] = None) -> Tuple[List[dict], int]:
    """Wie fetch_items, prüft aber, dass der Stationsfilter wirkt (sonst würde man die ganze Collection laden)."""
    q = {"CLIMATE_IDENTIFIER": cid}
    q.update(extra or {})
    feats, calls = fetch_items(base, collection, q)
    for f in feats:
        if str(props(f).get("CLIMATE_IDENTIFIER")) != cid:
            raise ProbeDataError(f"{collection}: Filter CLIMATE_IDENTIFIER={cid} wirkungslos (Treffer {props(f).get('CLIMATE_IDENTIFIER')})")
    return feats, calls


# =========================================================================== Werte
def _num(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _int(v: Any) -> Optional[int]:
    x = _num(v)
    return int(x) if x is not None and x == int(x) else None


def date_of(v: Any) -> Optional[dt.date]:
    if v is None:
        return None
    try:
        return dt.date.fromisoformat(str(v).strip()[:10])
    except ValueError:
        return None


def flag_set(v: Any) -> bool:
    return v is not None and str(v).strip() != ""


def truthy(v: Any) -> Optional[bool]:
    if v is None or str(v).strip() == "":
        return None
    return v is True or str(v).strip().upper() in TRUE_VALUES


def parse_station(feat: dict) -> Optional[dict]:
    p = props(feat)
    cid = str(p.get("CLIMATE_IDENTIFIER") or "").strip()
    if not cid:
        return None
    coords = (feat.get("geometry") or {}).get("coordinates") if isinstance(feat.get("geometry"), dict) else None
    lon = _num(coords[0]) if isinstance(coords, list) and len(coords) >= 2 else None
    lat = _num(coords[1]) if isinstance(coords, list) and len(coords) >= 2 else None
    return {"id": cid, "stn_id": p.get("STN_ID"), "name": p.get("STATION_NAME"), "prov": p.get("PROV_STATE_TERR_CODE"),
            "lat": lat, "lon": lon, "elev": _num(p.get("ELEVATION")), "type": p.get("STATION_TYPE"),
            "operator": p.get("ENG_STN_OPERATOR_ACRONYM"), "has_hourly": truthy(p.get("HAS_HOURLY_DATA")),
            "tz": p.get("TIMEZONE"), "wmo": p.get("WMO_IDENTIFIER"),
            "dly_first": date_of(p.get("DLY_FIRST_DATE")), "dly_last": date_of(p.get("DLY_LAST_DATE"))}


def candidates(stations: List[dict], today: dt.date, active_days: int, provinces: Optional[set] = None,
               max_first_year: int = 0) -> List[dict]:
    """Stationen mit Tagesdaten, die laut Verzeichnis noch aktuell sind."""
    limit = today - dt.timedelta(days=active_days)
    out = []
    for st in stations:
        if st["dly_first"] is None or st["dly_last"] is None or st["dly_last"] < limit:
            continue
        if provinces and str(st.get("prov") or "").upper() not in provinces:
            continue
        if max_first_year and st["dly_first"].year > max_first_year:
            continue
        out.append(st)
    out.sort(key=lambda s: (s["dly_first"], s["id"]))
    return out


# =========================================================================== Monate und Referenzen
def month_ok(rec: dict) -> bool:
    """Monat verwertbar: Extremwerte vorhanden und mindestens 80 % der Tage mit gültigem Tmax und Tmin."""
    y, m = _int(rec.get("LOCAL_YEAR")), _int(rec.get("LOCAL_MONTH"))
    if y is None or m is None or not 1 <= m <= 12:
        return False
    if _num(rec.get("MAX_TEMPERATURE")) is None or _num(rec.get("MIN_TEMPERATURE")) is None:
        return False
    need = MONTH_SHARE * calendar.monthrange(y, m)[1]
    vx, vn = _num(rec.get("DAYS_WITH_VALID_MAX_TEMP")), _num(rec.get("DAYS_WITH_VALID_MIN_TEMP"))
    return vx is not None and vn is not None and vx >= need and vn >= need


def good_years(months: Iterable[dict]) -> Dict[int, int]:
    per: Dict[int, set] = {}
    for rec in months:
        if month_ok(rec):
            per.setdefault(_int(rec["LOCAL_YEAR"]), set()).add(_int(rec["LOCAL_MONTH"]))
    return {y: len(m) for y, m in sorted(per.items())}


def reference_eligibility(years: Dict[int, int]) -> Dict[str, dict]:
    out = {}
    for y0, y1 in REFERENCES:
        n = sum(1 for y in range(y0, y1 + 1) if years.get(y, 0) >= MIN_GOOD_MONTHS)
        out[f"{y0}-{y1}"] = {"years": n, "eligible": n >= MIN_REF_YEARS}
    return out


def pick_sample_years(years: Dict[int, int]) -> Dict[str, int]:
    full = [y for y, n in years.items() if n == 12]
    out = {}
    for key, (y0, y1, pref) in SAMPLE_TARGETS.items():
        pool = [y for y in full if y0 <= y <= y1]
        if pool:
            out[key] = min(pool, key=lambda y: (abs(y - pref), y))
    return out


# =========================================================================== Tage
def classify_day(rec: dict, flag_x: Optional[str], flag_n: Optional[str]) -> str:
    """ok | missing | flagged | inverted | implausible (Reihenfolge = Priorität)."""
    tx, tn = _num(rec.get("MAX_TEMPERATURE")), _num(rec.get("MIN_TEMPERATURE"))
    if tx is None or tn is None:
        return "missing"
    if (flag_x and flag_set(rec.get(flag_x))) or (flag_n and flag_set(rec.get(flag_n))):
        return "flagged"
    if not (TMIN_PLAUSIBLE <= tn <= TMAX_PLAUSIBLE and TMIN_PLAUSIBLE <= tx <= TMAX_PLAUSIBLE):
        return "implausible"
    if tn > tx:
        return "inverted"
    return "ok"


def flag_names(fields: Iterable[str]) -> Tuple[Optional[str], Optional[str]]:
    names = set(fields)
    return ("MAX_TEMPERATURE_FLAG" if "MAX_TEMPERATURE_FLAG" in names else None,
            "MIN_TEMPERATURE_FLAG" if "MIN_TEMPERATURE_FLAG" in names else None)


def tally(rows: List[dict], flag_x: Optional[str], flag_n: Optional[str]) -> dict:
    out = {"ok": 0, "missing": 0, "flagged": 0, "inverted": 0, "implausible": 0, "with_value": 0}
    flags: Dict[str, Dict[str, int]] = {}
    for p in rows:
        cls = classify_day(p, flag_x, flag_n)
        out[cls] += 1
        out["with_value"] += cls != "missing"
        for name in (flag_x, flag_n):
            if name and flag_set(p.get(name)):
                bucket = flags.setdefault(name, {})
                bucket[str(p.get(name))] = bucket.get(str(p.get(name)), 0) + 1
    out["flags"] = flags
    return out


def range_params(variant: str, start: dt.date, end: dt.date) -> List[dict]:
    if variant == "date":
        return [{"datetime": f"{start.isoformat()}/{end.isoformat()}"}]
    if variant == "space":
        return [{"datetime": f"{start.isoformat()} 00:00:00/{end.isoformat()} 23:59:59"}]
    return [{"LOCAL_YEAR": y} for y in range(start.year, end.year + 1)]            # "year": Eigenschaftsfilter


def daily_between(base: str, cid: str, start: dt.date, end: dt.date) -> Tuple[List[dict], int]:
    """Tageswerte einer Station zwischen zwei Daten (inklusive). Probiert Datumsformate durch und merkt sich das erste,
    das funktioniert UND wirkt (Zeilen außerhalb des Bereichs bedeuten: Parameter wurde ignoriert)."""
    first = CAPS.get("range")
    order = ([first] if first else []) + [v for v in RANGE_VARIANTS if v != first]
    last: Optional[Exception] = None
    calls = 0
    for variant in order:
        try:
            rows: List[dict] = []
            for extra in range_params(variant, start, end):
                feats, n = fetch_station_items(base, "climate-daily", cid, extra)
                calls += n
                rows += [props(f) for f in feats]
        except ProbeHTTPError as exc:
            if exc.code in (400, 422):
                last = exc
                continue
            raise
        dates = [date_of(p.get("LOCAL_DATE")) for p in rows]
        if any(d is None for d in dates):
            raise ProbeDataError("climate-daily: LOCAL_DATE fehlt oder ist nicht lesbar")
        if variant != "year" and any(not start <= d <= end for d in dates):
            last = ProbeDataError(f"climate-daily: Datumsparameter '{variant}' wurde ignoriert")
            ignored = CAPS.setdefault("ignored", [])
            if variant not in ignored:
                ignored.append(variant)
            continue
        keep = [p for p, d in zip(rows, dates) if start <= d <= end]
        if keep:                                     # nur ein nicht leeres Ergebnis belegt, dass die Variante wirkt
            CAPS.setdefault("range", variant)
        keep.sort(key=lambda p: str(p.get("LOCAL_DATE")))
        return keep, calls
    raise last if last else ProbeDataError("climate-daily: keine Abfragevariante funktioniert")


def has_any_daily(base: str, cid: str) -> Tuple[bool, int]:
    obj = get_json(base, "/collections/climate-daily/items", {"CLIMATE_IDENTIFIER": cid, "limit": 1})
    feats = features(obj)
    for f in feats:
        if str(props(f).get("CLIMATE_IDENTIFIER")) != cid:
            raise ProbeDataError(f"climate-daily: Filter CLIMATE_IDENTIFIER={cid} wirkungslos")
    return bool(feats), 1


def latest_complete(rows: List[dict], flag_x: Optional[str], flag_n: Optional[str]) -> Optional[dt.date]:
    ok = [date_of(p.get("LOCAL_DATE")) for p in rows if classify_day(p, flag_x, flag_n) == "ok"]
    return max((d for d in ok if d), default=None)


# =========================================================================== Stationen
def probe_station(base: str, st: dict, today: dt.date, flags: Tuple[Optional[str], Optional[str]]) -> dict:
    fx, fn = flags
    row = {k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in st.items()}
    row["calls"] = 0
    try:
        feats, calls = fetch_station_items(base, "climate-monthly", st["id"])
        row["calls"] += calls
        months = [props(f) for f in feats]
        years = good_years(months)
        row["months"] = len(months)
        row["first_good_year"] = min(years) if years else None
        row["last_good_year"] = max(years) if years else None
        row["good_years_total"] = sum(1 for n in years.values() if n >= MIN_GOOD_MONTHS)
        row["references"] = reference_eligibility(years)
        recent, calls = daily_between(base, st["id"], today - dt.timedelta(days=RECENT_WINDOW), today)
        row["calls"] += calls
        if recent:
            row["in_daily"] = True
        else:
            row["in_daily"], calls = has_any_daily(base, st["id"])
            row["calls"] += calls
        last = latest_complete(recent, fx, fn)
        row["recent_days"] = tally(recent, fx, fn)
        row["latest_daily"] = last.isoformat() if last else None
        row["latency_days"] = (today - last).days if last else None
        if row["in_daily"]:
            samples = {}
            for key, year in pick_sample_years(years).items():
                days, calls = daily_between(base, st["id"], dt.date(year, 1, 1), dt.date(year, 12, 31))
                row["calls"] += calls
                t = tally(days, fx, fn)
                valid = [sum(_num(m.get(k)) or 0 for m in months if _int(m.get("LOCAL_YEAR")) == year)
                         for k in ("DAYS_WITH_VALID_MAX_TEMP", "DAYS_WITH_VALID_MIN_TEMP")]
                samples[key] = {"year": year, "rows": len(days), "ok_days": t["ok"], "flagged": t["flagged"],
                                "missing": t["missing"], "inverted": t["inverted"], "implausible": t["implausible"],
                                "monthly_valid_days": int(min(valid)), "complete": t["ok"] >= DAILY_OK_DAYS,
                                "flags": t["flags"]}
            row["samples"] = samples
    except Exception as exc:
        row["error"] = f"{type(exc).__name__}: {exc}"
    return row


def km(a: dict, b: dict) -> float:
    la1, lo1, la2, lo2 = (math.radians(float(x)) for x in (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(min(1.0, h)))


def continuation_pairs(cands: List[dict], stations: List[dict]) -> List[dict]:
    """Aktive Station mit einer älteren, nicht mehr aktiven Station am selben Ort (Hinweis auf Standortwechsel)."""
    active = {s["id"] for s in cands}
    grid: Dict[Tuple[int, int], List[dict]] = {}
    for s in stations:
        if s["id"] not in active and s["lat"] is not None and s["lon"] is not None and s["dly_first"] and s["dly_last"]:
            grid.setdefault((math.floor(s["lat"] * 20), math.floor(s["lon"] * 20)), []).append(s)
    out = []
    for a in cands:
        if a["lat"] is None or a["lon"] is None:
            continue
        ci, cj = math.floor(a["lat"] * 20), math.floor(a["lon"] * 20)
        near = [(km(a, b), b) for di in (-1, 0, 1) for dj in (-1, 0, 1) for b in grid.get((ci + di, cj + dj), ())
                if b["dly_first"] < a["dly_first"]]
        near = [x for x in near if x[0] <= PAIR_KM]
        if near:
            d, b = min(near, key=lambda x: x[0])
            out.append({"active": a["id"], "active_name": a["name"], "active_first": a["dly_first"].isoformat(),
                        "older": b["id"], "older_name": b["name"], "older_first": b["dly_first"].isoformat(),
                        "older_last": b["dly_last"].isoformat(), "km": round(d, 2)})
    return out


# =========================================================================== Felder prüfen
def discover_fields(base: str, cands: List[dict], today: dt.date) -> dict:
    """Namen der Felder an echten Antworten prüfen. Fehlt ein Pflichtfeld, bricht der Lauf mit Exit-Code 2 ab."""
    seen: Dict[str, set] = {"stations": set(), "monthly": set(), "daily": set()}
    for st in cands[:25]:
        if seen["monthly"] and seen["daily"]:
            break
        if not seen["monthly"]:
            f = features(get_json(base, "/collections/climate-monthly/items", {"CLIMATE_IDENTIFIER": st["id"], "limit": 1}))
            for x in f:
                seen["monthly"] |= set(props(x))
        if not seen["daily"]:
            f = features(get_json(base, "/collections/climate-daily/items", {"CLIMATE_IDENTIFIER": st["id"], "limit": 1}))
            for x in f:
                seen["daily"] |= set(props(x))
    return {k: sorted(v) for k, v in seen.items()}


def verify_range(base: str, cands: List[dict], today: dt.date) -> bool:
    """Die Datumsabfrage von climate-daily muss an Stationen mit sehr frischen Tagesdaten Treffer liefern; ein leeres
    Ergebnis allein beweist nicht, dass der Parameter richtig verstanden wurde."""
    fresh = [s for s in cands if s["dly_last"] >= today - dt.timedelta(days=14)][:15]
    for st in fresh:
        try:
            rows, _ = daily_between(base, st["id"], today - dt.timedelta(days=RECENT_WINDOW), today)
        except Exception as exc:
            log(f"Datumsabfrage {st['id']}: {type(exc).__name__}: {exc}")
            continue
        if rows:
            return True
    return False


def missing_fields(found: Dict[str, List[str]]) -> Dict[str, List[str]]:
    return {k: [n for n in names if n not in found.get(k, ())] for k, names in REQUIRED.items()
            if any(n not in found.get(k, ()) for n in names)}


# =========================================================================== Auswertung
def percentile(values: List[int], q: float) -> Optional[int]:
    if not values:
        return None
    v = sorted(values)
    return v[min(len(v) - 1, int(math.ceil(q * len(v))) - 1)]


def summarize(rows: List[dict], stations: List[dict], cands: List[dict], today: dt.date, fresh_days: int) -> dict:
    fresh = [r for r in rows if r.get("in_daily") and r.get("latency_days") is not None and r["latency_days"] <= fresh_days]
    lat = [r["latency_days"] for r in rows if r.get("latency_days") is not None]
    refs = {}
    for y0, y1 in REFERENCES:
        key = f"{y0}-{y1}"
        refs[key] = sum(1 for r in fresh if r.get("references", {}).get(key, {}).get("eligible"))
    prov: Dict[str, Dict[str, int]] = {}
    for r in rows:
        e = prov.setdefault(str(r.get("prov") or "?"), {"aktiv": 0, "aktuell": 0, "klimamittel_1991_2020": 0})
        e["aktiv"] += 1
    for r in fresh:
        e = prov[str(r.get("prov") or "?")]
        e["aktuell"] += 1
        e["klimamittel_1991_2020"] += bool(r.get("references", {}).get("1991-2020", {}).get("eligible"))
    types: Dict[str, int] = {}
    for r in fresh:
        types[str(r.get("type") or "?")] = types.get(str(r.get("type") or "?"), 0) + 1
    hourly = {"ja": sum(r.get("has_hourly") is True for r in fresh), "nein": sum(r.get("has_hourly") is False for r in fresh),
              "unbekannt": sum(r.get("has_hourly") is None for r in fresh)}
    samples = [s for r in rows for s in (r.get("samples") or {}).values()]
    flag_totals: Dict[str, Dict[str, int]] = {}
    for r in rows:
        blocks = [r.get("recent_days", {})] + list((r.get("samples") or {}).values())
        for b in blocks:
            for name, vals in (b.get("flags") or {}).items():
                tgt = flag_totals.setdefault(name, {})
                for v, n in vals.items():
                    tgt[v] = tgt.get(v, 0) + n
    gaps = [s["monthly_valid_days"] - s["ok_days"] for s in samples]
    pairs = continuation_pairs(cands, stations)
    return {"date": today.isoformat(), "fresh_days": fresh_days, "stations_total": len(stations),
            "with_daily": sum(1 for s in stations if s["dly_first"]), "active_candidates": len(cands), "probed": len(rows),
            "errors": sum(1 for r in rows if r.get("error")), "requests": sum(r.get("calls", 0) for r in rows),
            "in_daily_collection": sum(1 for r in rows if r.get("in_daily")),
            "not_in_daily_collection": sum(1 for r in rows if r.get("in_daily") is False),
            "current_daily": len(fresh),
            "latency": {"median_days": percentile(lat, 0.5), "p90_days": percentile(lat, 0.9),
                        "within": {str(s): sum(1 for x in lat if x <= s) for s in LATENCY_STEPS}},
            "references_current": refs, "by_province": dict(sorted(prov.items())), "by_type_current": types,
            "has_hourly_current": hourly,
            "samples": {"checked": len(samples), "complete": sum(s["complete"] for s in samples),
                        "flagged_days": sum(s["flagged"] for s in samples), "inverted_days": sum(s["inverted"] for s in samples),
                        "implausible_days": sum(s["implausible"] for s in samples),
                        "monthly_minus_ok_median": (sorted(gaps)[len(gaps) // 2] if gaps else None),
                        "monthly_minus_ok_max": max(gaps) if gaps else None},
            "flag_values": flag_totals, "continuation_pairs": len(pairs), "continuation_examples": pairs[:15],
            "variants": dict(CAPS)}


def markdown(s: dict, rows: List[dict], found: Optional[dict] = None) -> str:
    lines = [f"## Kanada · Probeabruf ECCC MSC GeoMet ({s['date']})", "",
             f"Verzeichnis: {s['stations_total']} Stationen, davon {s['with_daily']} mit Tagesdaten; {s['active_candidates']} "
             f"mit Tagesdaten in den letzten {ACTIVE_DAYS} Tagen abgefragt, {s['requests']} Abfragen, {s['errors']} mit Fehler.", "",
             f"In der Collection climate-daily vorhanden: {s['in_daily_collection']}; **nicht** vorhanden: {s['not_in_daily_collection']}.", "",
             f"**Aktuelle Tageswerte** (letzter vollständiger Tag höchstens {s['fresh_days']} Tage alt): **{s['current_daily']}** Stationen. "
             f"Verzug Median {s['latency']['median_days']} Tage, 90 % innerhalb {s['latency']['p90_days']} Tage; "
             "bis 3/7/14/30 Tage: " + " / ".join(str(s['latency']['within'][str(x)]) for x in LATENCY_STEPS) + ".", "",
             "| Referenz | aktuell und mit Klimamittel (80-%-Regel) |", "|---|---|"]
    for key, n in s["references_current"].items():
        lines.append(f"| {key} | {n} |")
    lines += ["", "| Provinz | aktiv | aktuell | davon Klimamittel 1991–2020 |", "|---|---|---|---|"]
    for p, e in s["by_province"].items():
        lines.append(f"| {p} | {e['aktiv']} | {e['aktuell']} | {e['klimamittel_1991_2020']} |")
    h = s["has_hourly_current"]
    lines += ["", f"Stationstypen der aktuellen Stationen: {json.dumps(s['by_type_current'], ensure_ascii=False)}. "
              f"Mit Stundendaten (Tageswerte seit 14.05.2018 von ECCC aus Stundenwerten abgeleitet): {h['ja']} ja, {h['nein']} nein, "
              f"{h['unbekannt']} unbekannt.", ""]
    sm = s["samples"]
    lines += [f"Stichproben echter Tageswerte ({sm['checked']} Stationsjahre, je eines um 2005 und um 1975): {sm['complete']} mit mindestens "
              f"{DAILY_OK_DAYS} fehlerfreien Tagen; markierte Tage {sm['flagged_days']}, Tmin > Tmax {sm['inverted_days']}, "
              f"unplausible Werte {sm['implausible_days']}. Monatsstatistik minus fehlerfreie Tage: Median {sm['monthly_minus_ok_median']}, "
              f"Maximum {sm['monthly_minus_ok_max']} (groß = Monatswerte zählen auch markierte Tage).", ""]
    if s["flag_values"]:
        lines += ["Beobachtete Flags: " + json.dumps(s["flag_values"], ensure_ascii=False), ""]
    if s["continuation_examples"]:
        lines += [f"Aktive Stationen mit älterer Station am selben Ort (Hinweis auf Standortwechsel, Überlappung nicht geprüft): {s['continuation_pairs']}", ""]
        for p in s["continuation_examples"][:10]:
            lines.append(f"- {p['active_name']} ({p['active']}, ab {p['active_first']}) ← {p['older_name']} ({p['older']}, {p['older_first']} bis {p['older_last']}), {p['km']} km")
        lines.append("")
    longest = sorted((r for r in rows if r.get("in_daily") and r.get("latency_days") is not None and r["latency_days"] <= s["fresh_days"]
                      and r.get("first_good_year")), key=lambda r: (r["first_good_year"], r["id"]))[:12]
    if longest:
        lines += ["Längste aktuelle Reihen:", "", "| Station | Provinz | ab | Referenzen |", "|---|---|---|---|"]
        for r in longest:
            ok = ", ".join(k for k, v in r.get("references", {}).items() if v["eligible"]) or "–"
            lines.append(f"| {r['name']} ({r['id']}) | {r.get('prov') or ''} | {r['first_good_year']} | {ok} |")
        lines.append("")
    if found:
        lines += ["Felder in echten Antworten: " + "; ".join(f"{k}: {len(v)}" for k, v in found.items()), ""]
    lines += [f"Abfragevarianten: {json.dumps(s['variants'], ensure_ascii=False)}", "", DAY_NOTE, "", f"Quellenangabe: {LICENCE_NOTE}"]
    errs = [r for r in rows if r.get("error")]
    if errs:
        lines += ["", f"Fehler ({len(errs)}), erste fünf:"] + [f"- {r['name']} ({r['id']}): {r['error']}" for r in errs[:5]]
    return "\n".join(lines) + "\n"


# =========================================================================== Selbsttest / CLI
def self_test() -> None:
    # Hilfsfunktionen
    assert date_of("1840-03-01 00:00:00") == dt.date(1840, 3, 1) and date_of(None) is None and date_of("x") is None
    assert _int("2005") == 2005 and _int("2005.5") is None and _int(None) is None
    assert truthy("Y") is True and truthy("N") is False and truthy("") is None and truthy(None) is None
    feat = {"geometry": {"type": "Point", "coordinates": [-79.4, 43.7]},
            "properties": {"CLIMATE_IDENTIFIER": "6158355", "STATION_NAME": "TORONTO CITY", "PROV_STATE_TERR_CODE": "ON",
                           "DLY_FIRST_DATE": "1840-03-01 00:00:00", "DLY_LAST_DATE": "2026-12-01 00:00:00", "HAS_HOURLY_DATA": "Y",
                           "ELEVATION": "113.0"}}
    st = parse_station(feat)
    assert st["lat"] == 43.7 and st["lon"] == -79.4 and st["dly_first"].year == 1840 and st["has_hourly"] is True and st["elev"] == 113.0
    assert parse_station({"properties": {}}) is None
    today = dt.date(2026, 12, 3)
    mk = lambda i, first, last, prov="ON": {"id": i, "dly_first": first, "dly_last": last, "prov": prov, "lat": 43.0, "lon": -79.0, "name": i}
    sts = [mk("a", dt.date(1950, 1, 1), dt.date(2026, 12, 2)), mk("b", dt.date(1950, 1, 1), dt.date(2025, 6, 1)),
           mk("c", dt.date(2010, 1, 1), dt.date(2026, 11, 1), "QC"), mk("d", None, None)]
    assert [s["id"] for s in candidates(sts, today, 60)] == ["a", "c"]
    assert [s["id"] for s in candidates(sts, today, 60, {"QC"})] == ["c"]
    assert [s["id"] for s in candidates(sts, today, 60, None, 2000)] == ["a"]
    assert [s["id"] for s in candidates(sts, today, 60, None, 2010)] == ["a", "c"]       # Grenze: erstes Jahr = 2010 zählt noch
    edge = [mk("e", dt.date(1990, 1, 1), today - dt.timedelta(days=60)), mk("f", dt.date(1990, 1, 1), today - dt.timedelta(days=61))]
    assert [s["id"] for s in candidates(edge, today, 60)] == ["e"]                     # genau 60 Tage alt zählt noch
    # Monate: 80 % gültige Tage in beiden Elementen, Extremwerte vorhanden
    ok = {"LOCAL_YEAR": 2000, "LOCAL_MONTH": 2, "MAX_TEMPERATURE": 8.0, "MIN_TEMPERATURE": -9.0,
          "DAYS_WITH_VALID_MAX_TEMP": 24, "DAYS_WITH_VALID_MIN_TEMP": 24}          # Februar 2000: 29 Tage, 80 % = 23,2
    assert month_ok(ok)
    assert not month_ok({**ok, "DAYS_WITH_VALID_MIN_TEMP": 23}) and not month_ok({**ok, "MAX_TEMPERATURE": None})
    assert not month_ok({**ok, "LOCAL_MONTH": 13}) and not month_ok({"LOCAL_YEAR": 2000})
    full = [{**ok, "LOCAL_YEAR": y, "LOCAL_MONTH": m, "DAYS_WITH_VALID_MAX_TEMP": 31, "DAYS_WITH_VALID_MIN_TEMP": 31}
            for y in range(1985, 2021) for m in (1, 3, 5, 7, 8, 10, 12)]
    full += [{**ok, "LOCAL_YEAR": y, "LOCAL_MONTH": m, "DAYS_WITH_VALID_MAX_TEMP": 28, "DAYS_WITH_VALID_MIN_TEMP": 28}
             for y in range(1985, 2021) for m in (4, 6, 9, 11)]
    full += [{**ok, "LOCAL_YEAR": y, "LOCAL_MONTH": 2, "DAYS_WITH_VALID_MAX_TEMP": 27, "DAYS_WITH_VALID_MIN_TEMP": 27}
             for y in range(1985, 2021) if y != 1995]                                # 1995: nur 11 Monate
    yrs = good_years(full)
    assert yrs[1995] == 11 and yrs[1996] == 12
    ref = reference_eligibility(yrs)
    assert ref["1991-2020"] == {"years": 30, "eligible": True} and ref["1961-1990"]["eligible"] is False
    assert reference_eligibility({y: 12 for y in range(1991, 2013)})["1991-2020"] == {"years": 22, "eligible": False}
    assert pick_sample_years({1950: 12, 1975: 12, 1976: 12, 2004: 12, 2005: 11, 2006: 12}) == {"ref": 2004, "old": 1975}
    assert pick_sample_years({2010: 11}) == {}
    # Tage
    base = {"LOCAL_DATE": "2000-01-01 00:00:00", "MAX_TEMPERATURE": 1.0, "MIN_TEMPERATURE": -4.0}
    fx, fn = flag_names(["MAX_TEMPERATURE", "MAX_TEMPERATURE_FLAG"])
    assert fx == "MAX_TEMPERATURE_FLAG" and fn is None
    assert classify_day(base, fx, fn) == "ok"
    assert classify_day({**base, "MAX_TEMPERATURE": None}, fx, fn) == "missing"
    assert classify_day({**base, "MAX_TEMPERATURE_FLAG": "E"}, fx, fn) == "flagged"
    assert classify_day({**base, "MAX_TEMPERATURE_FLAG": " "}, fx, fn) == "ok"        # leeres Flag = unmarkiert
    assert classify_day({**base, "MIN_TEMPERATURE": 3.0}, fx, fn) == "inverted"
    assert classify_day({**base, "MIN_TEMPERATURE": 1.0}, fx, fn) == "ok"             # Tmin = Tmax ist zulässig
    assert classify_day({**base, "MAX_TEMPERATURE": 55.0}, fx, fn) == "ok" and classify_day({**base, "MAX_TEMPERATURE": 55.1}, fx, fn) == "implausible"
    assert classify_day({**base, "MIN_TEMPERATURE": -75.0, "MAX_TEMPERATURE": -70.0}, fx, fn) == "ok"
    assert classify_day({**base, "MIN_TEMPERATURE": -75.1}, fx, fn) == "implausible"
    assert classify_day({**base, "MIN_TEMPERATURE_FLAG": "E"}, fx, "MIN_TEMPERATURE_FLAG") == "flagged"
    assert classify_day({**base, "MAX_TEMPERATURE": 99.0}, fx, fn) == "implausible"
    t = tally([base, {**base, "MAX_TEMPERATURE_FLAG": "E"}, {**base, "MAX_TEMPERATURE": None}], fx, fn)
    assert t["ok"] == 1 and t["flagged"] == 1 and t["missing"] == 1 and t["with_value"] == 2 and t["flags"] == {fx: {"E": 1}}
    days = [{**base, "LOCAL_DATE": "2026-11-29 00:00:00"}, {**base, "LOCAL_DATE": "2026-12-01 00:00:00", "MAX_TEMPERATURE": None},
            {**base, "LOCAL_DATE": "2026-11-30 00:00:00", "MAX_TEMPERATURE_FLAG": "M"}]
    assert latest_complete(days, fx, fn) == dt.date(2026, 11, 29)
    assert range_params("date", dt.date(2026, 1, 1), dt.date(2026, 1, 31)) == [{"datetime": "2026-01-01/2026-01-31"}]
    assert range_params("year", dt.date(2025, 12, 1), dt.date(2026, 1, 3)) == [{"LOCAL_YEAR": 2025}, {"LOCAL_YEAR": 2026}]
    # Pflichtfelder und Perzentil
    ok_names = {"stations": list(REQUIRED["stations"]), "monthly": list(REQUIRED["monthly"]), "daily": list(REQUIRED["daily"])}
    assert missing_fields(ok_names) == {}
    assert missing_fields({**ok_names, "daily": ["LOCAL_DATE", "CLIMATE_IDENTIFIER", "MAX_TEMPERATURE"]}) == {"daily": ["MIN_TEMPERATURE"]}
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.5) == 5 and percentile([], 0.5) is None and percentile([7], 0.9) == 7
    # Stationen am selben Ort
    A = {**mk("new", dt.date(2005, 1, 1), dt.date(2026, 12, 2))}
    B = {**mk("old", dt.date(1950, 1, 1), dt.date(2004, 12, 31)), "lat": 43.005, "lon": -79.0}
    C = {**mk("far", dt.date(1950, 1, 1), dt.date(2004, 12, 31)), "lat": 44.0, "lon": -79.0}
    pr = continuation_pairs([A], [A, B, C])
    assert len(pr) == 1 and pr[0]["older"] == "old" and pr[0]["km"] < 1
    # Zusammenfassung und Bericht laufen ohne Netz
    row = {"id": "a", "name": "A", "prov": "ON", "type": "x", "has_hourly": True, "in_daily": True, "latency_days": 1, "calls": 4,
           "references": ref, "recent_days": t, "first_good_year": 1985,
           "samples": {"ref": {"year": 2005, "ok_days": 360, "flagged": 2, "missing": 3, "inverted": 0, "implausible": 0,
                               "monthly_valid_days": 363, "complete": True, "flags": {fx: {"E": 2}}}}}
    summ = summarize([row, {**row, "id": "z", "in_daily": False, "latency_days": None}], sts, [sts[0]], today, FRESH_DAYS)
    assert summ["current_daily"] == 1 and summ["references_current"]["1991-2020"] == 1 and summ["not_in_daily_collection"] == 1
    assert summ["samples"]["flagged_days"] == 4 and summ["flag_values"][fx]["E"] == 6   # je Station 1 (jüngste Tage) + 2 (Stichprobe)
    assert "Kanada" in markdown(summ, [row], ok_names) and "Data Source: Environment and Climate Change Canada" in markdown(summ, [row])
    print("Kanada-Probeabruf self-test OK")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--api-base", default=BASE, help="Basis-URL der API (nur für Tests ändern)")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--limit", type=int, default=0, help="nur die ersten N Stationen (zum Ausprobieren)")
    p.add_argument("--provinces", default="", help="nur diese Provinzen, kommagetrennt (z. B. ON,QC)")
    p.add_argument("--active-days", type=int, default=ACTIVE_DAYS)
    p.add_argument("--fresh-days", type=int, default=FRESH_DAYS)
    p.add_argument("--max-first-year", type=int, default=0, help="nur Stationen mit Tagesdaten ab spätestens diesem Jahr")
    p.add_argument("--today", default="", help="Stichtag JJJJ-MM-TT (nur für Tests)")
    p.add_argument("--report", default="canada_probe.json")
    p.add_argument("--summary", default=os.environ.get("GITHUB_STEP_SUMMARY", ""))
    args = p.parse_args(argv)
    if args.self_test:
        self_test()
        return 0
    CAPS.clear()
    base = args.api_base.rstrip("/")
    today = dt.date.fromisoformat(args.today) if args.today else utc_today()
    try:
        feats, calls = fetch_items(base, "climate-stations", None, STATION_PAGE)
    except Exception as exc:
        log(f"FEHLER: Stationsverzeichnis nicht lesbar: {type(exc).__name__}: {exc}")
        return 1
    stations = [s for s in (parse_station(f) for f in feats) if s]
    log(f"{len(stations)} Stationen im Verzeichnis ({calls} Abfragen).")
    if feats:
        names = sorted(props(feats[0]))
        gone = [n for n in REQUIRED["stations"] if n not in names]
        if gone:
            log(f"FEHLER: Pflichtfelder im Stationsverzeichnis fehlen: {gone}; vorhanden: {names}")
            return 2
    provinces = {x.strip().upper() for x in args.provinces.split(",") if x.strip()}
    cands = candidates(stations, today, args.active_days, provinces or None, args.max_first_year)
    if args.limit:
        cands = cands[:args.limit]
    log(f"{len(cands)} Stationen mit aktuellen Tagesdaten laut Verzeichnis.")
    if not cands:
        log("FEHLER: keine Kandidaten.")
        return 1
    found = discover_fields(base, cands, today)
    found["stations"] = sorted(props(feats[0])) if feats else []
    log("Felder: " + json.dumps({k: len(v) for k, v in found.items()}))
    gone = missing_fields(found)
    if gone:
        log(f"FEHLER: Pflichtfelder fehlen: {json.dumps(gone)}\nDaily: {found['daily']}\nMonthly: {found['monthly']}")
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump({"error": "Pflichtfelder fehlen", "missing": gone, "fields": found}, f, ensure_ascii=False, indent=1)
        return 2
    flags = flag_names(found["daily"])
    log(f"Flag-Spalten Tmax/Tmin: {flags}")
    CAPS["range_verified"] = verify_range(base, cands, today)
    log(f"Datumsabfrage geprüft: {CAPS['range_verified']} (Variante {CAPS.get('range')}, ignoriert: {CAPS.get('ignored', [])})")
    if not CAPS["range_verified"]:
        log("WARNUNG: Die Datumsabfrage lieferte an frischen Stationen keine Treffer; Aktualität und Verzug sind unzuverlässig.")
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        rows = list(pool.map(lambda st: probe_station(base, st, today, flags), cands))
    summary = summarize(rows, stations, candidates(stations, today, args.active_days, provinces or None, args.max_first_year),
                        today, args.fresh_days)
    summary["seconds"] = round(time.monotonic() - started)
    summary["fields"] = {k: len(v) for k, v in found.items()}
    summary["flag_columns"] = list(flags)
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "fields": found, "licence": LICENCE_NOTE, "day_definition": DAY_NOTE, "stations": rows},
                  f, ensure_ascii=False, indent=1)
    text = markdown(summary, rows, found)
    print(text)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as f:
            f.write(text)
    return 0 if summary["probed"] and summary["errors"] < summary["probed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
