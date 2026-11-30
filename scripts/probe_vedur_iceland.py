#!/usr/bin/env python3
"""Probeabruf Island (Veðurstofa Íslands, api.vedur.is): Wie weit reichen tägliche Tmax/Tmin je Station zurück?

Zweck: Entscheidungsgrundlage für einen Stufe-C-Adapter. Es wird nichts in den Monitor übernommen.
Ergebnis: Bericht je Station (Typ, Betreiber, Laufzeit, Monatsabdeckung, geschätzte Klimareferenzen nach der
80-%-Regel, Aktualität der Tageswerte, Stichprobe echter Tageswerte) und eine Zusammenfassung.

API (OpenAPI: https://api.vedur.is/weather/openapi.json; Lizenz laut Datenkatalog island.is: Open Data Commons Attribution)
  /stations                      station, name, abbr, type, lat, lon, ele, wigos, owner, start, ending
                                 type: sj = automatisch, sk = SYNOP (bemannt), vf = Klimastation, ur = Niederschlag
  /observations/aws/{day|month}  automatische Stationen. Tageswerte tx/tn; tx_time/tn_time sind Stunden 0–23, der Tag
                                 läuft also 00–24 UTC (Island hat ganzjährig UTC); unvollständige Tage kommen mit
                                 tx/tn = null (z. B. t_missing 14 von 24). Monatswerte mit count_measurements (Tage).
  /observations/synop/{day|month}  SYNOP-Stationen. Tageswerte txx/tnn, Monatswerte tx/tn (ohne Zähler).
  Parameter station_id, day_from, day_to (inklusive), order, count; ohne Datumsbereich kommt die älteste Beobachtung.
  Am 30.11.2026 geprüft: SYNOP Reykjavík (1) ab 1949-01-01 mit txx/tnn; AWS Reykjavík-Bústaðavegur (1475) ab 1996-07-17.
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

BASE = "https://api.vedur.is/weather"
UA = "climate-dashboard-iceland-probe/1.0 (+GitHub Actions; Europa-Stationsanomalien)"
HTTP_TIMEOUT = 120
TRIES = 4
CHUNK_YEARS = 20                     # Rückfall, falls ein langer Monatsbereich abgelehnt wird
REFERENCES = ((1951, 1980), (1961, 1990), (1971, 2000), (1981, 2010), (1991, 2020))
MIN_REF_YEARS = 24                   # 80 % von 30 Jahren (wie die Engine)
MIN_GOOD_MONTHS = 11                 # ein Jahr zählt, wenn mindestens 11 Monate verwertbar sind
MONTH_SHARE = 0.8                    # AWS: Monat verwertbar ab 80 % Tagen mit Messwerten
DAILY_OK_DAYS = 330                  # Stichprobenjahr: so viele Tage mit Tmax und Tmin gelten als vollständig
FRESH_DAYS = 3                       # aktuell = letzter vollständiger Tag höchstens so alt
PAIR_KM = 2.0                        # SYNOP- und AWS-Station am selben Ort (für eine spätere Kombination)
TYPES = {"sj": "aws", "sk": "synop", "vf": "synop"}
TYPE_LABEL = {"sj": "automatisch", "sk": "SYNOP (bemannt)", "vf": "Klimastation", "ur": "Niederschlag"}
FIELDS = {"aws": ("tx", "tn"), "synop": ("txx", "tnn")}      # Tageswerte; Monatswerte heißen bei beiden tx/tn


class ProbeHTTPError(RuntimeError):
    def __init__(self, code: int, url: str, body: str):
        super().__init__(f"HTTP {code}: {url}: {body[:200]}")
        self.code = code


def log(msg: str) -> None:
    print(msg, flush=True)


def utc_today() -> dt.date:
    return dt.datetime.now(dt.timezone.utc).date()


# =========================================================================== HTTP
def get_json(path: str, params: Optional[dict] = None) -> Any:
    url = f"{BASE}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
    last: Optional[Exception] = None
    for attempt in range(1, TRIES + 1):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace") if hasattr(exc, "read") else ""
            if exc.code == 404:
                return []
            last = ProbeHTTPError(exc.code, url, body)
            if exc.code not in (408, 425, 429, 500, 502, 503, 504):
                raise last
        except Exception as exc:                                   # Netzfehler: begrenzt wiederholen
            last = exc
        if attempt < TRIES:
            time.sleep(min(30, 3 * attempt * attempt))
    raise last if last else RuntimeError(url)


def records(obj: Any) -> List[dict]:
    if isinstance(obj, list):
        return [r for r in obj if isinstance(r, dict)]
    if isinstance(obj, dict):
        for key in ("data", "results", "observations", "items"):
            if isinstance(obj.get(key), list):
                return [r for r in obj[key] if isinstance(r, dict)]
    return []


# =========================================================================== Abrufe
def fetch_stations() -> List[dict]:
    stations = records(get_json("/stations"))
    if not stations:
        raise RuntimeError("Stationsverzeichnis leer.")
    return stations


def fetch_months(kind: str, sid: int, first_year: int, today: dt.date) -> Tuple[List[dict], int]:
    """Alle Monatswerte einer Station; Rückgabe (Datensätze, Anzahl Abfragen). Lange Bereiche notfalls in Blöcken."""
    params = {"station_id": sid, "day_from": f"{first_year}-01-01", "day_to": today.isoformat()}
    try:
        return records(get_json(f"/observations/{kind}/month", params)), 1
    except ProbeHTTPError as exc:
        if exc.code not in (400, 413, 422, 500, 502, 503, 504):
            raise
    out, calls = [], 1
    for y0 in range(first_year, today.year + 1, CHUNK_YEARS):
        y1 = min(today.year, y0 + CHUNK_YEARS - 1)
        params.update(day_from=f"{y0}-01-01", day_to=(today if y1 == today.year else dt.date(y1, 12, 31)).isoformat())
        out += records(get_json(f"/observations/{kind}/month", params))
        calls += 1
    return out, calls


def fetch_days(kind: str, sid: int, first: dt.date, last: dt.date) -> List[dict]:
    return records(get_json(f"/observations/{kind}/day",
                            {"station_id": sid, "day_from": first.isoformat(), "day_to": last.isoformat()}))


# =========================================================================== Auswertung
def _num(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _date(rec: dict) -> Optional[dt.date]:
    try:
        return dt.date.fromisoformat(str(rec.get("time"))[:10])
    except ValueError:
        return None


def month_ok(rec: dict, kind: str) -> bool:
    """Monat verwertbar: mittleres Tagesmaximum und -minimum vorhanden; AWS zusätzlich >= 80 % Tage mit Messwerten."""
    d = _date(rec)
    if d is None or _num(rec.get("tx")) is None or _num(rec.get("tn")) is None:
        return False
    if kind == "aws":
        n = _num(rec.get("count_measurements"))
        if n is not None and n < MONTH_SHARE * calendar.monthrange(d.year, d.month)[1]:
            return False
    return True


def good_years(months: Iterable[dict], kind: str) -> Dict[int, int]:
    per: Dict[int, set] = {}
    for rec in months:
        if month_ok(rec, kind):
            d = _date(rec)
            per.setdefault(d.year, set()).add(d.month)
    return {y: len(m) for y, m in sorted(per.items())}


def reference_eligibility(years: Dict[int, int]) -> Dict[str, dict]:
    out = {}
    for y0, y1 in REFERENCES:
        n = sum(1 for y in range(y0, y1 + 1) if years.get(y, 0) >= MIN_GOOD_MONTHS)
        out[f"{y0}-{y1}"] = {"years": n, "eligible": n >= MIN_REF_YEARS}
    return out


def complete_days(days: Iterable[dict], kind: str) -> List[dt.date]:
    fx, fn = FIELDS[kind]
    return sorted(d for d, rec in ((_date(r), r) for r in days)
                  if d is not None and _num(rec.get(fx)) is not None and _num(rec.get(fn)) is not None)


def km(a: dict, b: dict) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (float(a["lat"]), float(a["lon"]), float(b["lat"]), float(b["lon"])))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(min(1.0, h)))


def sample_year(years: Dict[int, int]) -> Optional[int]:
    """Stichprobenjahr für echte Tageswerte: ein vollständiges Jahr möglichst mitten in 1961–1990, sonst das früheste."""
    full = [y for y, n in years.items() if n == 12]
    if not full:
        return None
    pref = [y for y in full if 1961 <= y <= 1990]
    return min(pref, key=lambda y: abs(y - 1975)) if pref else min(full)


def probe_station(st: dict, today: dt.date) -> dict:
    sid, typ = int(st["station"]), str(st.get("type") or "")
    kind = TYPES.get(typ)
    row = {"station": sid, "name": st.get("name"), "type": typ, "type_label": TYPE_LABEL.get(typ, typ),
           "owner": st.get("owner"), "wigos": st.get("wigos"), "lat": st.get("lat"), "lon": st.get("lon"),
           "ele": st.get("ele"), "start": st.get("start"), "ending": st.get("ending"), "endpoint": kind, "calls": 0}
    if kind is None:
        row["error"] = "kein Temperaturendpunkt für diesen Stationstyp"
        return row
    try:
        first_year = max(1900, int(st.get("start") or 1900))
        months, calls = fetch_months(kind, sid, first_year, today)
        row["calls"] += calls
        years = good_years(months, kind)
        row["months"] = len(months)
        row["first_good_year"] = min(years) if years else None
        row["last_good_year"] = max(years) if years else None
        row["good_years_total"] = sum(1 for n in years.values() if n >= MIN_GOOD_MONTHS)
        row["references"] = reference_eligibility(years)
        recent = complete_days(fetch_days(kind, sid, today - dt.timedelta(days=14), today), kind)
        row["calls"] += 1
        row["latest_daily"] = recent[-1].isoformat() if recent else None
        row["latency_days"] = (today - recent[-1]).days if recent else None
        sy = sample_year(years)
        if sy is not None and (row["first_good_year"] or 9999) < 1991:
            days = complete_days(fetch_days(kind, sid, dt.date(sy, 1, 1), dt.date(sy, 12, 31)), kind)
            row["calls"] += 1
            row["daily_sample"] = {"year": sy, "complete_days": len(days), "ok": len(days) >= DAILY_OK_DAYS}
    except Exception as exc:
        row["error"] = f"{type(exc).__name__}: {exc}"
    return row


def summarize(rows: List[dict], all_stations: List[dict], today: dt.date) -> dict:
    by_type: Dict[str, Dict[str, int]] = {}
    for st in all_stations:
        t = str(st.get("type") or "?")
        e = by_type.setdefault(t, {"total": 0, "open": 0})
        e["total"] += 1
        e["open"] += st.get("ending") in (None, "")
    fresh = [r for r in rows if r.get("latency_days") is not None and r["latency_days"] <= FRESH_DAYS]
    refs = {}
    for y0, y1 in REFERENCES:
        key = f"{y0}-{y1}"
        el = [r for r in fresh if r.get("references", {}).get(key, {}).get("eligible")]
        refs[key] = {"aktuell_und_referenz": len(el), "davon_synop": sum(r["endpoint"] == "synop" for r in el),
                     "davon_aws": sum(r["endpoint"] == "aws" for r in el)}
    synop = [r for r in rows if r["endpoint"] == "synop" and r.get("lat") is not None]
    aws = [r for r in rows if r["endpoint"] == "aws" and r.get("lat") is not None]
    pairs = []
    for s in synop:
        near = min(((km(s, a), a) for a in aws), key=lambda x: x[0], default=None)
        if near and near[0] <= PAIR_KM:
            pairs.append({"synop": s["station"], "synop_name": s["name"], "aws": near[1]["station"],
                          "aws_name": near[1]["name"], "km": round(near[0], 2),
                          "synop_first": s.get("first_good_year"), "aws_first": near[1].get("first_good_year")})
    samples = [r["daily_sample"] for r in rows if r.get("daily_sample")]
    return {"date": today.isoformat(), "stations_by_type": by_type, "probed": len(rows),
            "errors": sum(1 for r in rows if r.get("error")), "requests": sum(r.get("calls", 0) for r in rows),
            "current_daily": {"total": len(fresh), "aws": sum(r["endpoint"] == "aws" for r in fresh),
                              "synop": sum(r["endpoint"] == "synop" for r in fresh)},
            "latency_median_days": (sorted(r["latency_days"] for r in fresh)[len(fresh) // 2] if fresh else None),
            "references": refs, "same_site_pairs": pairs,
            "daily_samples": {"checked": len(samples), "complete": sum(s["ok"] for s in samples)}}


def markdown(summary: dict, rows: List[dict]) -> str:
    s = summary
    lines = [f"## Island · Probeabruf Veðurstofa Íslands ({s['date']})", "",
             f"Abgefragt: {s['probed']} Stationen ohne Enddatum (Typen sj/sk/vf), {s['requests']} Abfragen, "
             f"{s['errors']} mit Fehler.", "", "| Typ | Stationen | ohne Enddatum |", "|---|---|---|"]
    for t, e in sorted(s["stations_by_type"].items()):
        lines.append(f"| {TYPE_LABEL.get(t, t)} ({t}) | {e['total']} | {e['open']} |")
    c = s["current_daily"]
    lines += ["", f"**Aktuelle Tageswerte** (letzter vollständiger Tag höchstens {FRESH_DAYS} Tage alt): {c['total']} Stationen "
              f"({c['aws']} automatisch, {c['synop']} SYNOP), Median {s['latency_median_days']} Tage. Zum Vergleich: GHCN hat 4 Stationen.", "",
              "| Referenz | aktuell und mit Klimamittel | SYNOP | automatisch |", "|---|---|---|---|"]
    for key, v in s["references"].items():
        lines.append(f"| {key} | {v['aktuell_und_referenz']} | {v['davon_synop']} | {v['davon_aws']} |")
    ds = s["daily_samples"]
    lines += ["", f"Stichprobe echter Tageswerte vor 1991: {ds['complete']} von {ds['checked']} Stationen mit mindestens "
              f"{DAILY_OK_DAYS} vollständigen Tagen im Stichprobenjahr."]
    if s["same_site_pairs"]:
        lines += ["", "SYNOP- und automatische Station am selben Ort (mögliche spätere Kombination mit Überlappungstest):"]
        for p in s["same_site_pairs"][:15]:
            lines.append(f"- {p['synop_name']} ({p['synop']}, ab {p['synop_first']}) ↔ {p['aws_name']} ({p['aws']}, ab {p['aws_first']}), {p['km']} km")
    longest = sorted((r for r in rows if r.get("latency_days") is not None and r["latency_days"] <= FRESH_DAYS and r.get("first_good_year")),
                     key=lambda r: r["first_good_year"])[:15]
    if longest:
        lines += ["", "Längste aktuelle Reihen:", "", "| Station | Typ | Betreiber | ab | Referenzen | Stichprobe |", "|---|---|---|---|---|---|"]
        for r in longest:
            ok = ", ".join(k for k, v in r.get("references", {}).items() if v["eligible"]) or "–"
            ds = r.get("daily_sample")
            lines.append(f"| {r['name']} ({r['station']}) | {r['type_label']} | {r.get('owner') or ''} | {r['first_good_year']} | {ok} | "
                         f"{'' if not ds else str(ds['year']) + ': ' + str(ds['complete_days']) + ' Tage'} |")
    errs = [r for r in rows if r.get("error")]
    if errs:
        lines += ["", f"Fehler ({len(errs)}), erste fünf:"] + [f"- {r['name']} ({r['station']}): {r['error']}" for r in errs[:5]]
    return "\n".join(lines) + "\n"


# =========================================================================== Selbsttest / CLI
def self_test() -> None:
    # Monatswerte wie von der API (SYNOP ohne Zähler, AWS mit count_measurements)
    syn = [{"time": f"{y}-{m:02d}-01", "tx": 0.45, "tn": -6.85} for y in range(1955, 2021) for m in range(1, 13)]
    syn = [r for r in syn if not (r["time"].startswith("1966") and r["time"][5:7] in ("01", "02"))]   # 1966: 10 Monate
    yrs = good_years(syn, "synop")
    assert yrs[1966] == 10 and yrs[1967] == 12
    ref = reference_eligibility(yrs)
    assert ref["1951-1980"] == {"years": 25, "eligible": True} and ref["1961-1990"] == {"years": 29, "eligible": True}
    aws = [{"time": "2000-08-01", "tx": 13.32, "tn": 8.62, "count_measurements": 31},
           {"time": "2000-02-01", "tx": 1.0, "tn": -3.0, "count_measurements": 20},
           {"time": "2000-03-01", "tx": None, "tn": -3.0, "count_measurements": 31}]
    assert [month_ok(r, "aws") for r in aws] == [True, False, False]
    assert not reference_eligibility(good_years(aws, "aws"))["1991-2020"]["eligible"]
    # Tageswerte: unvollständiger heutiger Tag hat tx/tn = null
    days = [{"time": "2026-11-29", "tx": 3.1, "tn": -1.0}, {"time": "2026-11-30", "tx": None, "tn": None, "t_missing": 14}]
    assert complete_days(days, "aws") == [dt.date(2026, 11, 29)]
    assert complete_days([{"time": "1949-01-01", "txx": -3.8, "tnn": -8.2}], "synop") == [dt.date(1949, 1, 1)]
    assert sample_year({1950: 12, 1975: 12, 1990: 11}) == 1975 and sample_year({1996: 12, 1997: 12}) == 1996
    assert sample_year({1996: 11}) is None
    assert records({"data": [{"a": 1}]}) == [{"a": 1}] and records([{"a": 1}, 3]) == [{"a": 1}]
    a, b = {"lat": 64.1289, "lon": -21.9082}, {"lat": 64.12755, "lon": -21.902}
    assert km(a, b) < 0.5
    rows = [{"station": 1, "name": "Reykjavík", "type": "sk", "type_label": "SYNOP (bemannt)", "endpoint": "synop", "owner": "VÍ",
             "lat": 64.1289, "lon": -21.9082, "first_good_year": 1949, "latency_days": 1, "references": ref, "calls": 3,
             "daily_sample": {"year": 1975, "complete_days": 365, "ok": True}},
            {"station": 1475, "name": "Reykjavík - Bústaðavegur", "type": "sj", "type_label": "automatisch", "endpoint": "aws",
             "lat": 64.12755, "lon": -21.902, "first_good_year": 1997, "latency_days": 1, "calls": 2,
             "references": reference_eligibility({y: 12 for y in range(1997, 2026)})}]
    summ = summarize(rows, [{"type": "sk"}, {"type": "sj"}, {"type": "sj", "ending": 2001}], dt.date(2026, 11, 30))
    assert summ["current_daily"] == {"total": 2, "aws": 1, "synop": 1} and summ["references"]["1991-2020"]["aktuell_und_referenz"] == 2
    assert summ["references"]["1961-1990"] == {"aktuell_und_referenz": 1, "davon_synop": 1, "davon_aws": 0}
    assert summ["same_site_pairs"][0]["aws"] == 1475 and summ["stations_by_type"]["sj"] == {"total": 2, "open": 1}
    assert "Reykjavík (1)" in markdown(summ, rows)
    print("Island-Probeabruf self-test OK")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--types", default="sj,sk,vf", help="Stationstypen (sj, sk, vf)")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--limit", type=int, default=0, help="nur die ersten N Stationen (zum Ausprobieren)")
    p.add_argument("--report", default="iceland_probe.json")
    p.add_argument("--summary", default=os.environ.get("GITHUB_STEP_SUMMARY", ""))
    args = p.parse_args(argv)
    if args.self_test:
        self_test()
        return 0
    today = utc_today()
    all_stations = fetch_stations()
    wanted = set(t.strip() for t in args.types.split(",") if t.strip())
    cands = [s for s in all_stations if str(s.get("type")) in wanted and s.get("ending") in (None, "") and s.get("station") is not None]
    cands.sort(key=lambda s: (str(s.get("type")) != "sk", int(s.get("start") or 9999)))
    if args.limit:
        cands = cands[:args.limit]
    log(f"{len(all_stations)} Stationen im Verzeichnis, {len(cands)} werden abgefragt.")
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        rows = list(pool.map(lambda st: probe_station(st, today), cands))
    summary = summarize(rows, all_stations, today)
    summary["seconds"] = round(time.monotonic() - started)
    with open(args.report, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "stations": rows}, f, ensure_ascii=False, indent=1)
    text = markdown(summary, rows)
    print(text)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as f:
            f.write(text)
    return 0 if summary["probed"] and summary["errors"] < summary["probed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
