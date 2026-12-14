#!/usr/bin/env python3
"""Validierung von NOAA GSOD als ergänzende Klimareferenz der SYNOP-Weltkarte gegen GHCN-Daily.

Vergleich je Station, getrennt für Tmax und Tmin und für jeden Kalendermonat, Zeitraum 1991–2020:

- GHCN-Daily: nur Werte ohne Qualitätskennzeichen und NICHT aus GSOD (Quellenkennung "S"). GHCN übernimmt für viele
  WMO-Stationen GSOD-Werte; ein Vergleich dagegen wäre zirkulär.
- GSOD (°F -> °C, 9999.9 fehlt): Regel A je Station und Element. Ist höchstens die Hälfte der Werte aus Einzelmeldungen
  abgeleitet (Kennzeichen "*"), zählen alle Werte, sonst nur gemeldete.
- Monatsnormal je Quelle nur mit Werten aus mindestens 10 Jahren und 150 Tagen.
- bias: Normal GSOD minus Normal GHCN, so wie die Klimabasis verwendet würde.
  paired_bias: mittlerer Unterschied an Tagen mit Werten in beiden Quellen (trennt Mess-/Ableitungsunterschiede von
  unterschiedlichen Stichproben).

Zusätzlich: Abdeckung einer Stichprobe der Zielstationen (gemeldet, ohne Klimabasis 1991–2020), die mit Regel A für alle
zwölf Monate und beide Elemente mindestens 24 Jahre erreichen.

Die Validierungsstationen (mit nicht-GSOD-GHCN-Daten) liegen überwiegend in Europa, Nordamerika und Australien, die
Zielstationen überwiegend in Asien und Afrika. Der Bericht weist beide Verteilungen aus.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import math
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
GHCN_URL = "https://www.ncei.noaa.gov/pub/data/ghcn/daily/by_station/{gid}.csv.gz"
GSOD_URL = "https://www.ncei.noaa.gov/data/global-summary-of-the-day/access/{year}/{wmo}099999.csv"
FIRST, LAST = 1991, 2020
DERIVED_LIMIT = 0.5
MIN_YEARS_MONTH, MIN_DAYS_MONTH, BASE_YEARS = 10, 150, 24
ACCEPT_C = 0.5
ELEMENTS = {"TMAX": ("MAX", "MAX_ATTRIBUTES"), "TMIN": ("MIN", "MIN_ATTRIBUTES")}
REGIONS = {"0": "Europa Nord/West", "1": "Europa", "2": "Russland, Nordasien", "3": "Russland, Zentralasien",
           "4": "Nahost, Süd- und Ostasien", "5": "China", "6": "Afrika", "7": "Nordamerika", "8": "Südamerika",
           "9": "Südostasien, Ozeanien"}
CLASSES = (("abgeleitet ≤ 10 %", 0.10), ("abgeleitet 10–30 %", 0.30), ("abgeleitet 30–50 %", 0.50),
           ("abgeleitet > 50 %: nur gemeldete", 1.01))


# --------------------------------------------------------------------------------------------------- Einlesen
def parse_ghcn(raw: bytes) -> Tuple[Dict[str, Dict[str, float]], Dict[str, float]]:
    """-> ({element: {YYYYMMDD: °C}} ohne QC-Kennzeichen und ohne GSOD-Quelle, {element: Anteil GSOD-Quelle})."""
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    seen: Counter = Counter()
    rows = []
    s_count: Counter = Counter()
    total: Counter = Counter()
    for f in csv.reader(io.StringIO(raw.decode("ascii", "replace"))):
        if len(f) < 7 or f[2] not in ELEMENTS or not f[1][:4].isdigit() or not FIRST <= int(f[1][:4]) <= LAST:
            continue
        if f[5].strip():
            continue
        total[f[2]] += 1
        if f[6].strip() == "S":
            s_count[f[2]] += 1
            continue
        try:
            value = int(f[3]) / 10
        except ValueError:
            continue
        if value == -999.9 or not -90 <= value <= 60:
            continue
        seen[(f[1], f[2])] += 1
        rows.append((f[1], f[2], value))
    out: Dict[str, Dict[str, float]] = {e: {} for e in ELEMENTS}
    for date, element, value in rows:
        if seen[(date, element)] == 1:                 # wie der Export: doppelte Tage verwerfen
            out[element][date] = value
    return out, {e: (s_count[e] / total[e] if total[e] else 0.0) for e in ELEMENTS}


def parse_gsod(text: str) -> Dict[str, Dict[str, Tuple[float, bool]]]:
    """-> {element: {YYYYMMDD: (°C, abgeleitet)}}; 9999.9 = fehlt."""
    out: Dict[str, Dict[str, Tuple[float, bool]]] = {e: {} for e in ELEMENTS}
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        date = (row.get("DATE") or "").replace("-", "")
        if len(date) != 8 or not FIRST <= int(date[:4]) <= LAST:
            continue
        for element, (col, attr) in ELEMENTS.items():
            try:
                f = float((row.get(col) or "").strip())
            except ValueError:
                continue
            if f >= 9999:
                continue
            c = round((f - 32) / 1.8, 2)
            if -90 <= c <= 60:
                out[element][date] = (c, (row.get(attr) or "").strip() == "*")
    return out


def rule_a(values: Dict[str, Tuple[float, bool]]) -> Tuple[Dict[str, float], str, float]:
    """Regel A: alle Werte, wenn höchstens DERIVED_LIMIT abgeleitet ist, sonst nur gemeldete."""
    if not values:
        return {}, "keine", 0.0
    share = sum(1 for _, d in values.values() if d) / len(values)
    if share <= DERIVED_LIMIT:
        return {k: v for k, (v, _) in values.items()}, "alle", share
    return {k: v for k, (v, d) in values.items() if not d}, "gemeldete", share


def monthly_normals(series: Dict[str, float]) -> Dict[int, Tuple[float, int, int]]:
    """{Monat: (Mittel, Jahre, Tage)} nur für Monate mit ausreichender Abdeckung."""
    by: Dict[int, list] = defaultdict(list)
    years: Dict[int, set] = defaultdict(set)
    for date, value in series.items():
        m = int(date[4:6])
        by[m].append(value)
        years[m].add(date[:4])
    return {m: (statistics.fmean(v), len(years[m]), len(v)) for m, v in by.items()
            if len(years[m]) >= MIN_YEARS_MONTH and len(v) >= MIN_DAYS_MONTH}


def years_per_month(series: Dict[str, float]) -> Dict[int, int]:
    years: Dict[int, set] = defaultdict(set)
    for date in series:
        years[int(date[4:6])].add(date[:4])
    return {m: len(y) for m, y in years.items()}


def compare_station(wmo: str, gid: str, ghcn: Dict[str, Dict[str, float]], gsod: Dict[str, Dict[str, Tuple[float, bool]]]) -> List[dict]:
    rows = []
    for element in ELEMENTS:
        used, mode, share = rule_a(gsod.get(element, {}))
        g_norm, s_norm = monthly_normals(ghcn.get(element, {})), monthly_normals(used)
        for m in sorted(set(g_norm) & set(s_norm)):
            common = [used[d] - ghcn[element][d] for d in used if int(d[4:6]) == m and d in ghcn[element]]
            rows.append({"wmo": wmo, "ghcnd_id": gid, "element": element, "month": m, "mode": mode,
                         "derived_share": round(share, 3), "ghcn_normal": round(g_norm[m][0], 2),
                         "gsod_normal": round(s_norm[m][0], 2), "bias": round(s_norm[m][0] - g_norm[m][0], 2),
                         "paired_bias": round(statistics.fmean(common), 2) if len(common) >= 30 else None,
                         "paired_days": len(common), "ghcn_years": g_norm[m][1], "gsod_years": s_norm[m][1]})
    return rows


def covered(gsod: Dict[str, Dict[str, Tuple[float, bool]]]) -> Dict[str, bool]:
    """Erreicht die Station mit Regel A in allen zwölf Monaten mindestens BASE_YEARS Jahre (je Element)?"""
    out = {}
    for element in ELEMENTS:
        used, _, _ = rule_a(gsod.get(element, {}))
        ypm = years_per_month(used)
        out[element] = all(ypm.get(m, 0) >= BASE_YEARS for m in range(1, 13))
    return out


# --------------------------------------------------------------------------------------------------- Auswertung
def _stats(values: List[float]) -> dict:
    if not values:
        return {"n": 0}
    a = sorted(abs(v) for v in values)
    p90 = a[min(len(a) - 1, math.ceil(0.9 * len(a)) - 1)]
    return {"n": len(values), "median": round(statistics.median(values), 2), "mean_abs": round(statistics.fmean(a), 2),
            "p90_abs": round(p90, 2), "within_0_5": round(sum(1 for v in a if v <= ACCEPT_C) / len(a), 3),
            "within_1_0": round(sum(1 for v in a if v <= 1.0) / len(a), 3)}


def derived_class(row: dict) -> str:
    if row["mode"] == "gemeldete":
        return CLASSES[-1][0]
    return next(label for label, limit in CLASSES if row["derived_share"] <= limit)


def summarize(rows: List[dict], coverage: List[dict]) -> dict:
    out: dict = {"elements": {}, "months": {}, "classes": {}, "regions": {}, "paired": {}}
    for element in ELEMENTS:
        sub = [r for r in rows if r["element"] == element]
        out["elements"][element] = _stats([r["bias"] for r in sub])
        out["paired"][element] = _stats([r["paired_bias"] for r in sub if r["paired_bias"] is not None])
        out["months"][element] = {m: _stats([r["bias"] for r in sub if r["month"] == m]) for m in range(1, 13)}
        out["classes"][element] = {label: _stats([r["bias"] for r in sub if derived_class(r) == label]) for label, _ in CLASSES}
        out["regions"][element] = {REGIONS[k]: _stats([r["bias"] for r in sub if r["wmo"][0] == k])
                                   for k in sorted(REGIONS) if any(r["wmo"][0] == k for r in sub)}
    out["stations"] = len({r["wmo"] for r in rows})
    out["station_regions"] = Counter(REGIONS[w[0]] for w in {r["wmo"] for r in rows})
    out["worst"] = sorted(rows, key=lambda r: -abs(r["bias"]))[:15]
    cov = [c for c in coverage if c.get("gsod_files")]
    out["coverage"] = {"sample": len(coverage), "with_gsod": len(cov),
                       "both_24_years": sum(1 for c in coverage if c["TMAX"] and c["TMIN"]),
                       "tmax_24_years": sum(1 for c in coverage if c["TMAX"]),
                       "tmin_24_years": sum(1 for c in coverage if c["TMIN"]),
                       "regions": Counter(REGIONS[c["wmo"][0]] for c in coverage)}
    return out


def markdown(summary: dict) -> str:
    def row(label, s):
        if not s.get("n"):
            return f"| {label} | 0 | – | – | – | – | – |"
        return (f"| {label} | {s['n']} | {s['median']:+.2f} | {s['mean_abs']:.2f} | {s['p90_abs']:.2f} | "
                f"{s['within_0_5'] * 100:.0f} % | {s['within_1_0'] * 100:.0f} % |")
    head = ["| | Stations-Monate | Median | mittlerer Betrag | 90 % der Beträge ≤ | Anteil ≤ 0,5 °C | Anteil ≤ 1,0 °C |", "|---|---|---|---|---|---|---|"]
    names = {"TMAX": "Tmax", "TMIN": "Tmin"}
    L = ["## GSOD gegen GHCN-Daily (ohne GSOD-Quelle), 1991–2020", "",
         f"{summary['stations']} Validierungsstationen; Abweichung = Normal GSOD − Normal GHCN in °C (Regel A).", "",
         "### Gesamt", ""] + head
    for e in ELEMENTS:
        L.append(row(names[e], summary["elements"][e]))
    L += ["", "Gleiche Tage in beiden Quellen (ohne Stichprobeneffekte):", ""] + head
    for e in ELEMENTS:
        L.append(row(names[e] + " gepaart", summary["paired"][e]))
    for e in ELEMENTS:
        L += ["", f"### {names[e]} je Monat", ""] + head
        L += [row(f"{m:02d}", summary["months"][e][m]) for m in range(1, 13)]
    for e in ELEMENTS:
        L += ["", f"### {names[e]} nach Anteil abgeleiteter GSOD-Werte", ""] + head
        L += [row(label, s) for label, s in summary["classes"][e].items()]
    for e in ELEMENTS:
        L += ["", f"### {names[e]} nach WMO-Region (erste Ziffer der Kennung)", ""] + head
        L += [row(label, s) for label, s in summary["regions"][e].items()]
    c = summary["coverage"]
    L += ["", "### Abdeckung der Zielstationen (Stichprobe ohne Klimabasis 1991–2020)", "",
          f"Stichprobe {c['sample']}, mit GSOD-Daten {c['with_gsod']}; Regel A, alle zwölf Monate ≥ {BASE_YEARS} Jahre: "
          f"Tmax {c['tmax_24_years']}, Tmin {c['tmin_24_years']}, beide {c['both_24_years']} "
          f"({(c['both_24_years'] / c['sample'] * 100 if c['sample'] else 0):.0f} %).", "",
          "Regionen der Validierungsstationen: " + ", ".join(f"{k} {v}" for k, v in summary["station_regions"].most_common()),
          "", "Regionen der Zielstichprobe: " + ", ".join(f"{k} {v}" for k, v in c["regions"].most_common()), "",
          "### Größte Abweichungen", "", "| WMO | GHCN | Element | Monat | Abw. | gepaart | Regel | abgeleitet |", "|---|---|---|---|---|---|---|---|"]
    for r in summary["worst"]:
        L.append(f"| {r['wmo']} | {r['ghcnd_id']} | {names[r['element']]} | {r['month']:02d} | {r['bias']:+.2f} | "
                 f"{'–' if r['paired_bias'] is None else format(r['paired_bias'], '+.2f')} | {r['mode']} | {r['derived_share'] * 100:.0f} % |")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------------------------------- Auswahl, Abruf
def stratified(items: Iterable[Tuple[str, str]], limit: int) -> List[Tuple[str, str]]:
    """Reihum über WMO-Blöcke (erste zwei Ziffern), damit alle Regionen vertreten sind."""
    by: Dict[str, list] = defaultdict(list)
    for wmo, gid in sorted(set(items)):
        by[wmo[:2]].append((wmo, gid))
    out: List[Tuple[str, str]] = []
    while len(out) < limit and any(by.values()):
        for block in sorted(by):
            if by[block] and len(out) < limit:
                out.append(by[block].pop(len(by[block]) // 2))
    return out


def candidates(synop: dict) -> Tuple[List[Tuple[str, str]], List[str]]:
    """(validierbare Stationen mit GHCN-Basis 1991–2020, Zielstationen ohne Basis 1991–2020)."""
    base, seen = {}, set()
    for r in synop.get("records", []):
        seen.add(r["wmo"])
        if (r.get("references") or {}).get("1991-2020", {}).get("mean") is not None:
            base[r["wmo"]] = r["ghcnd_id"]
    mapping = synop.get("mapping") or {}
    target = set(mapping.get("unmapped", [])) | {x["wmo"] for x in mapping.get("no_history", [])} | (seen - set(base))
    return sorted(base.items()), sorted(target)


class Fetcher:
    def __init__(self, cache: Path, workers: int = 8):
        self.cache, self.workers = cache, workers

    def get(self, url: str, path: Path) -> Optional[bytes]:
        missing = path.with_name(path.name + ".missing")
        if path.is_file():
            return path.read_bytes()
        if missing.is_file():
            return None
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "climate-dashboard-gsod-validation/1"})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    data = resp.read()
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                return data
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    missing.parent.mkdir(parents=True, exist_ok=True)
                    missing.touch()
                    return None
            except (urllib.error.URLError, TimeoutError, OSError):
                pass
            time.sleep(2 * (attempt + 1))
        return None

    def ghcn(self, gid: str) -> Optional[bytes]:
        return self.get(GHCN_URL.format(gid=gid), self.cache / "ghcn" / f"{gid}.csv.gz")

    def gsod(self, wmo: str) -> Tuple[Dict[str, Dict[str, Tuple[float, bool]]], int]:
        out: Dict[str, Dict[str, Tuple[float, bool]]] = {e: {} for e in ELEMENTS}
        files = 0
        def one(year):
            return self.get(GSOD_URL.format(year=year, wmo=wmo), self.cache / "gsod" / str(year) / f"{wmo}.csv")
        with ThreadPoolExecutor(self.workers) as pool:
            for data in pool.map(one, range(FIRST, LAST + 1)):
                if data:
                    files += 1
                    for e, values in parse_gsod(data.decode("utf-8", "replace")).items():
                        out[e].update(values)
        return out, files


def run(synop: dict, fetcher: Fetcher, target_stations: int, max_candidates: int, target_sample: int, log=print) -> dict:
    valid, target = candidates(synop)
    rows: List[dict] = []
    used = 0
    pool = stratified(valid, max_candidates)
    for i in range(0, len(pool), 24):
        if used >= target_stations:
            break
        batch = pool[i:i + 24]
        with ThreadPoolExecutor(fetcher.workers) as ex:
            raws = list(ex.map(lambda p: fetcher.ghcn(p[1]), batch))
        for (wmo, gid), raw in zip(batch, raws):
            if used >= target_stations or not raw:
                continue
            ghcn, _ = parse_ghcn(raw)
            if not any(monthly_normals(ghcn[e]) for e in ELEMENTS):
                continue                                   # GHCN-Werte fast nur aus GSOD: nicht unabhängig prüfbar
            gsod, files = fetcher.gsod(wmo)
            station_rows = compare_station(wmo, gid, ghcn, gsod) if files else []
            if station_rows:
                rows.extend(station_rows)
                used += 1
        log(f"Validierung: {used} Stationen nach {min(i + 24, len(pool))} Kandidaten")
    coverage = []
    for wmo in [w for w, _ in stratified([(w, "") for w in target], target_sample)]:
        gsod, files = fetcher.gsod(wmo)
        coverage.append(dict(wmo=wmo, gsod_files=files, **covered(gsod)))
    log(f"Abdeckung: {len(coverage)} Zielstationen geprüft")
    return {"rows": rows, "coverage": coverage, "summary": summarize(rows, coverage)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--synop", default=str(ROOT / "synop_preliminary" / "index.json"))
    ap.add_argument("--cache", default=".cache/gsod-validation")
    ap.add_argument("--stations", type=int, default=150, help="Validierungsstationen mit Vergleich")
    ap.add_argument("--max-candidates", type=int, default=600)
    ap.add_argument("--target-sample", type=int, default=120, help="Zielstationen für die Abdeckungsschätzung")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--json-out", default="gsod_validation.json")
    ap.add_argument("--csv-out", default="gsod_validation.csv")
    ap.add_argument("--markdown-out", default="")
    args = ap.parse_args(argv)
    synop = json.loads(Path(args.synop).read_text(encoding="utf-8"))
    result = run(synop, Fetcher(Path(args.cache), args.workers), args.stations, args.max_candidates, args.target_sample)
    text = markdown(result["summary"])
    Path(args.json_out).write_text(json.dumps({"summary": result["summary"], "coverage": result["coverage"]},
                                              ensure_ascii=False, indent=1, default=list), encoding="utf-8")
    with open(args.csv_out, "w", newline="", encoding="utf-8") as fh:
        fields = ["wmo", "ghcnd_id", "element", "month", "mode", "derived_share", "ghcn_normal", "gsod_normal", "bias",
                  "paired_bias", "paired_days", "ghcn_years", "gsod_years"]
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(result["rows"])
    if args.markdown_out:
        with open(args.markdown_out, "a", encoding="utf-8") as fh:
            fh.write(text)
    print(text)
    return 0 if result["summary"]["stations"] else 1


if __name__ == "__main__":
    sys.exit(main())
