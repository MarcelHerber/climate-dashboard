#!/usr/bin/env python3
"""Stationsarchiv: Monatswerte von Temperatur, Niederschlag und Sonnenschein je DWD-Station.

Quellen (DWD Climate Data Center, Open Data):
  * Klimastationen   climate/monthly/kl/{historical,recent}        MO_TT, MO_RR, MO_SD_S
  * Niederschlagsnetz climate/monthly/more_precip/{historical,recent} MO_RR
  * vorläufig laufender Monat:
      Klimastationen    climate/daily/kl/recent (TMK, RSK, SDK)
      Niederschlagsnetz station_precip_current/MM.json aus diesem Repo (tägliche RS-Werte)

Ausgabe:
  station_archive_index.json           Stationsliste (Name, Land, Höhe, Lage, Netz, Zeitraum, Größen)
  station_archive/<ID>.json            Archiv je Station bis einschließlich archive_end
  station_archive_recent.json          bestätigte Monate nach archive_end und vorläufige Monate

Aufruf:
  python scripts/build_station_archive.py --voll   # Archiv komplett neu (≈150 MB Download, einmal im Jahr)
  python scripts/build_station_archive.py          # täglich: neue Monatswerte (nur wenn fällig) und vorläufiger Monat
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
import time
import urllib.request
import zipfile
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "station_archive"
INDEX = ROOT / "station_archive_index.json"
RECENT = ROOT / "station_archive_recent.json"
PRECIP_CURRENT = ROOT / "station_precip_current"
CDC = "https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/"
SRC = {
    "kl_hist": CDC + "monthly/kl/historical/",
    "kl_recent": CDC + "monthly/kl/recent/",
    "rr_hist": CDC + "monthly/more_precip/historical/",
    "rr_recent": CDC + "monthly/more_precip/recent/",
    "kl_daily": CDC + "daily/kl/recent/",
}
USER_AGENT = "climate-dashboard-stationsarchiv/1.0 (+GitHub Actions)"
PARAMS = ("temp", "rain", "sun")
MIN_MONTHS = 12          # Stationen mit weniger Monatswerten bleiben weg
PROV_MIN_DAYS = 1        # vorläufiger Monat ab einem Messtag


# ------------------------------------------------------------------ Download
def fetch(url: str, retries: int = 4, timeout: int = 60) -> bytes:
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as exc:
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"{url}: {last}")


def listing(url: str) -> list[str]:
    html = fetch(url).decode("utf-8", "replace")
    return re.findall(r'href="([^"]+\.zip)"', html)


def fetch_many(urls: list[str], workers: int = 8) -> dict[str, bytes | None]:
    def one(u):
        try:
            return u, fetch(u)
        except Exception as exc:
            print(f"  nicht geladen: {u.rsplit('/', 1)[-1]} ({exc})")
            return u, None
    out = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, (u, b) in enumerate(pool.map(one, urls), 1):
            out[u] = b
            if i % 500 == 0:
                print(f"  {i}/{len(urls)} Dateien")
    return out


def product_text(blob: bytes) -> str:
    z = zipfile.ZipFile(io.BytesIO(blob))
    name = next(n for n in z.namelist() if n.startswith("produkt"))
    return z.read(name).decode("latin-1")


def station_id(name: str) -> str:
    return re.search(r"_(\d{5})_", name).group(1)


# ------------------------------------------------------------------ Einlesen
# Grobe Plausibilitätsgrenzen für Monatswerte; offensichtliche Fehlwerte in alten Reihen fallen weg
# (z. B. ein Juli-Mittel von 29,1 °C im Jahr 1846 bei Rheda-Wiedenbrück).
PLAUSIBEL = {"temp": (-25.0, 27.5), "rain": (0.0, 1500.0), "sun": (0.0, 450.0)}


def parse_monthly(text: str, fields: dict[str, str]) -> dict[str, dict[str, float]]:
    """{'YYYY-MM': {param: wert}} aus einer produkt_*_monat-Datei."""
    lines = text.splitlines()
    head = [h.strip() for h in lines[0].split(";")]
    idx = {p: head.index(f) for p, f in fields.items() if f in head}
    out: dict[str, dict[str, float]] = {}
    for line in lines[1:]:
        parts = line.split(";")
        if len(parts) < len(head) - 1:
            continue
        ym = f"{parts[1].strip()[:4]}-{parts[1].strip()[4:6]}"
        row = {}
        for p, i in idx.items():
            try:
                v = float(parts[i])
            except ValueError:
                continue
            lo, hi = PLAUSIBEL.get(p, (-1e9, 1e9))
            if v > -999 and lo <= v <= hi:
                row[p] = v
        if row:
            out.setdefault(ym, {}).update(row)
    return out


def parse_stations(text: str) -> dict[str, dict]:
    out = {}
    for line in text.splitlines()[2:]:
        m = re.match(r"(\d{5})\s+(\d{8})\s+(\d{8})\s+(-?\d+)\s+([\d.]+)\s+([\d.]+)\s+(.+?)\s{2,}(\S.*?)\s{2,}", line)
        if m:
            out[m.group(1)] = {"name": m.group(7).strip(), "state": m.group(8).strip(), "height": int(m.group(4)),
                               "lat": round(float(m.group(5)), 4), "lon": round(float(m.group(6)), 4),
                               "from": m.group(2), "to": m.group(3)}
    return out


def month_add(ym: str, n: int) -> str:
    y, m = int(ym[:4]), int(ym[5:])
    k = y * 12 + (m - 1) + n
    return f"{k // 12:04d}-{k % 12 + 1:02d}"


def month_span(a: str, b: str) -> int:
    return (int(b[:4]) * 12 + int(b[5:])) - (int(a[:4]) * 12 + int(a[5:]))


def to_arrays(months: dict[str, dict], start: str, end: str) -> dict:
    n = month_span(start, end) + 1
    out = {"start": start}
    for p in PARAMS:
        arr = [None] * n
        any_val = False
        for ym, row in months.items():
            if p in row and start <= ym <= end:
                v = row[p]
                arr[month_span(start, ym)] = round(v, 2) if p == "temp" else round(v, 1)
                any_val = True
        if any_val:
            out[p] = arr
    return out


# ------------------------------------------------------------------ Vorläufige Monate
def provisional_kl(blobs: dict[str, bytes | None], after: dict[str, str]) -> dict[str, dict]:
    """Aus Tageswerten: Monate nach dem letzten bestätigten Monat. {id: {YYYY-MM: {...}}}"""
    out = {}
    for url, blob in blobs.items():
        if not blob:
            continue
        sid = station_id(url)
        lines = product_text(blob).splitlines()
        head = [h.strip() for h in lines[0].split(";")]
        ix = {k: head.index(k) for k in ("MESS_DATUM", "TMK", "RSK", "SDK") if k in head}
        acc: dict[str, dict] = {}
        for line in lines[1:]:
            parts = line.split(";")
            if len(parts) < len(head) - 1:
                continue
            d = parts[ix["MESS_DATUM"]].strip()
            ym = f"{d[:4]}-{d[4:6]}"
            if ym <= after.get(sid, "0000-00"):
                continue
            a = acc.setdefault(ym, {"temp": [], "rain": [], "sun": [], "last": d})
            a["last"] = max(a["last"], d)
            for p, f in (("temp", "TMK"), ("rain", "RSK"), ("sun", "SDK")):
                if f in ix:
                    try:
                        v = float(parts[ix[f]])
                    except ValueError:
                        continue
                    if v > -999:
                        a[p].append(v)
        for ym, a in acc.items():
            ndays = monthrange(int(ym[:4]), int(ym[5:]))[1]
            row = {"through": f"{a['last'][:4]}-{a['last'][4:6]}-{a['last'][6:]}", "month_days": ndays}
            for p in PARAMS:
                vals = a[p]
                if len(vals) >= PROV_MIN_DAYS:
                    row[p] = round(sum(vals) / len(vals), 2) if p == "temp" else round(sum(vals), 1)
                    row[f"{p}_days"] = len(vals)
            if any(p in row for p in PARAMS):
                out.setdefault(sid, {})[ym] = row
    return out


def provisional_rr(after: dict[str, str]) -> dict[str, dict]:
    """Niederschlagsnetz aus station_precip_current/MM.json (falls im Repo vorhanden)."""
    out = {}
    if not PRECIP_CURRENT.exists():
        return out
    for f in sorted(PRECIP_CURRENT.glob("[01][0-9].json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        ym = f"{d['year']:04d}-{d['month']:02d}"
        through = d.get("data_through", "")
        for sid, vals in d.get("stations", {}).items():
            if ym <= after.get(sid, "0000-00"):
                continue
            days = [v for v in vals if v is not None]
            if days:
                out.setdefault(sid, {})[ym] = {"rain": round(sum(days), 1), "rain_days": len(days),
                                               "through": min(through, f"{ym}-{len(vals):02d}") if through else "",
                                               "month_days": monthrange(d["year"], d["month"])[1]}
    return out


# ------------------------------------------------------------------ Hauptteile
def build_full() -> None:
    """Archiv komplett aus historical + recent neu aufbauen."""
    t0 = time.time()
    meta_kl = parse_stations(fetch(SRC["kl_hist"] + "KL_Monatswerte_Beschreibung_Stationen.txt").decode("latin-1"))
    meta_rr = parse_stations(fetch(SRC["rr_hist"] + "RR_Monatswerte_Beschreibung_Stationen.txt").decode("latin-1"))
    months: dict[str, dict[str, dict]] = {}
    nets: dict[str, set] = {}
    for key, fields, net in (("kl_hist", {"temp": "MO_TT", "rain": "MO_RR", "sun": "MO_SD_S"}, "KL"),
                             ("kl_recent", {"temp": "MO_TT", "rain": "MO_RR", "sun": "MO_SD_S"}, "KL"),
                             ("rr_hist", {"rain": "MO_RR"}, "RR"),
                             ("rr_recent", {"rain": "MO_RR"}, "RR")):
        names = listing(SRC[key])
        print(f"{key}: {len(names)} Dateien")
        blobs = fetch_many([SRC[key] + n for n in names])
        for url, blob in blobs.items():
            if not blob:
                continue
            sid = station_id(url)
            rows = parse_monthly(product_text(blob), fields)
            target = months.setdefault(sid, {})
            for ym, row in rows.items():
                cur = target.setdefault(ym, {})
                for p, v in row.items():
                    # Klimastation hat Vorrang vor dem Niederschlagsnetz
                    if net == "KL" or p not in cur:
                        cur[p] = v
            nets.setdefault(sid, set()).add(net)
    complete_through = max(max(m) for m in months.values() if m)
    archive_end = f"{int(complete_through[:4]) - 1}-12"          # Archiv bis Ende Vorjahr
    OUT_DIR.mkdir(exist_ok=True)
    keep = set()
    stations = []
    recent = {"archive_end": archive_end, "stations": {}}
    for sid, m in sorted(months.items()):
        if len(m) < MIN_MONTHS:
            continue
        meta = meta_kl.get(sid) or meta_rr.get(sid)
        if not meta:
            continue
        first, last = min(m), max(m)
        params = [p for p in PARAMS if any(p in r for r in m.values())]
        arch = {ym: r for ym, r in m.items() if ym <= archive_end}
        if arch:
            payload = {"id": sid, **to_arrays(arch, min(arch), max(arch))}
            (OUT_DIR / f"{sid}.json").write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
            keep.add(f"{sid}.json")
        rec = {ym: r for ym, r in m.items() if ym > archive_end}
        if rec:
            recent["stations"][sid] = {"confirmed": to_arrays(rec, month_add(archive_end, 1), max(rec))}
        stations.append([sid, meta["name"], meta["state"], meta["height"], meta["lat"], meta["lon"],
                         "KL" if "KL" in nets[sid] else "RR", first, last, "".join(p[0] for p in params),
                         1 if arch else 0])
    for f in OUT_DIR.glob("*.json"):
        if f.name not in keep:
            f.unlink()
    write_index(stations, archive_end, complete_through)
    recent["complete_through"] = complete_through
    RECENT.write_text(json.dumps(recent, separators=(",", ":")), encoding="utf-8")
    print(f"Archiv: {len(stations)} Stationen, bestätigt bis {complete_through}, Archiv bis {archive_end}, {time.time() - t0:.0f} s")


def write_index(stations, archive_end, complete_through) -> None:
    INDEX.write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "archive_end": archive_end, "complete_through": complete_through,
        "columns": ["id", "name", "state", "height", "lat", "lon", "net", "first", "last", "params", "archive"],
        "source": "DWD Climate Data Center: monatliche Stationswerte (KL: MO_TT, MO_RR, MO_SD_S; Niederschlagsnetz: MO_RR); "
                  "vorläufig: Tageswerte (KL: TMK, RSK, SDK; RR: RS)",
        "stations": stations,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def update_recent() -> None:
    """Täglich: neue bestätigte Monate (nur wenn fällig) und vorläufige Monate."""
    if not RECENT.exists() or not INDEX.exists():
        print("Kein Archiv vorhanden – zuerst mit --voll aufbauen.")
        sys.exit(1)
    recent = json.loads(RECENT.read_text(encoding="utf-8"))
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    archive_end = recent["archive_end"]
    today = datetime.now(timezone.utc).date()
    prev_month = month_add(f"{today.year:04d}-{today.month:02d}", -1)

    # 1) bestätigte Monate aus monthly/*/recent, solange der Vormonat noch fehlt
    if recent.get("complete_through", "") < prev_month:
        for key, fields, net in (("kl_recent", {"temp": "MO_TT", "rain": "MO_RR", "sun": "MO_SD_S"}, "KL"),
                                 ("rr_recent", {"rain": "MO_RR"}, "RR")):
            names = listing(SRC[key])
            blobs = fetch_many([SRC[key] + n for n in names])
            for url, blob in blobs.items():
                if not blob:
                    continue
                sid = station_id(url)
                rows = {ym: r for ym, r in parse_monthly(product_text(blob), fields).items() if ym > archive_end}
                if not rows:
                    continue
                entry = recent["stations"].setdefault(sid, {})
                conf = entry.get("confirmed") or {"start": month_add(archive_end, 1)}
                merged = {}
                for p in PARAMS:
                    for i, v in enumerate(conf.get(p, [])):
                        if v is not None:
                            merged.setdefault(month_add(conf["start"], i), {})[p] = v
                for ym, r in rows.items():
                    cur = merged.setdefault(ym, {})
                    for p, v in r.items():
                        if net == "KL" or p not in cur:
                            cur[p] = v
                entry["confirmed"] = to_arrays(merged, month_add(archive_end, 1), max(merged))
        lasts = [month_add(e["confirmed"]["start"], len(next(iter(v for k, v in e["confirmed"].items() if k in PARAMS))) - 1)
                 for e in recent["stations"].values() if e.get("confirmed") and any(k in PARAMS for k in e["confirmed"])]
        if lasts:
            # Stand = Monat, den die Mehrheit der aktiven Stationen schon hat
            lasts.sort()
            recent["complete_through"] = lasts[len(lasts) // 2]
        print(f"Bestätigte Monate bis {recent['complete_through']}")
    else:
        print(f"Bestätigte Monate schon bis {recent['complete_through']}, kein Monatsdownload")

    # letzter bestätigter Monat je Station
    def last_confirmed(sid):
        e = recent["stations"].get(sid, {}).get("confirmed")
        if e:
            for p in PARAMS:
                if p in e:
                    arr = e[p]
                    for i in range(len(arr) - 1, -1, -1):
                        if arr[i] is not None:
                            return month_add(e["start"], i)
        return archive_end
    after = {s[0]: last_confirmed(s[0]) for s in index["stations"]}

    # 2) vorläufige Monate
    names = listing(SRC["kl_daily"])
    blobs = fetch_many([SRC["kl_daily"] + n for n in names])
    prov = provisional_kl(blobs, after)
    rr = provisional_rr(after)
    for sid, months in rr.items():
        for ym, row in months.items():
            if sid in prov and ym in prov[sid] and "rain" in prov[sid][ym]:
                continue
            prov.setdefault(sid, {}).setdefault(ym, {}).update(row)
    for sid, e in recent["stations"].items():
        e.pop("provisional", None)
    for sid, months in prov.items():
        if sid in after:
            recent["stations"].setdefault(sid, {})["provisional"] = dict(sorted(months.items()))
    recent["stations"] = {k: v for k, v in recent["stations"].items() if v}
    recent["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
    throughs = [r.get("through", "") for m in prov.values() for r in m.values() if r.get("through")]
    recent["provisional_through"] = max(throughs) if throughs else None
    RECENT.write_text(json.dumps(recent, separators=(",", ":")), encoding="utf-8")
    print(f"Vorläufig: {len(prov)} Stationen, Daten bis {recent['provisional_through']}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--voll", action="store_true", help="Archiv komplett neu aufbauen")
    args = ap.parse_args()
    if args.voll:
        build_full()
    update_recent()
    return 0


if __name__ == "__main__":
    sys.exit(main())
