#!/usr/bin/env python3
"""Ensemble forecast for a white Christmas at the DWD snow-depth stations.

For every KL snow station (station_snow_height_index.json) this asks the
Open-Meteo Ensemble API for the hourly snow depth of each ensemble member on
24-26 December at 06 UTC (the time of the DWD morning reading) and stores,
per model, the share of members with at least 1 cm.

Only models whose range reaches Christmas are queried:
  GEFS (ncep_gefs_seamless, 35 days), ECMWF IFS ENS and AIFS ENS (15 days),
  ICON-EU-EPS (5 days).

Writes weisse_weihnachten_prognose.json. Outside 20 Nov - 26 Dec the script
does nothing unless --force is given. A model that fails is kept from the
previous file for up to two days and marked as stale.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "weisse_weihnachten_prognose.json"
INDEX = ROOT / "station_snow_height_index.json"
API = "https://ensemble-api.open-meteo.com/v1/ensemble"
USER_AGENT = "climate-dashboard-white-christmas/1.0 (+GitHub Actions)"
THRESHOLD_CM = 1.0
BATCH = 50
DAYS = (24, 25, 26)
MODELS = {
    "gefs": {"label": "GFS-Ensemble (NOAA)", "api_model": "ncep_gefs_seamless", "days": 35, "members": 31},
    "ifs": {"label": "ECMWF IFS ENS", "api_model": "ecmwf_ifs025_ensemble", "days": 15, "members": 51},
    "aifs": {"label": "ECMWF AIFS ENS", "api_model": "ecmwf_aifs025_ensemble", "days": 15},
    "icon_eu": {"label": "DWD ICON-EU-EPS", "api_model": "dwd_icon_eu_eps", "days": 5, "members": 40},
}


class QuotaExhausted(RuntimeError):
    pass


def fetch(params: dict[str, str], retries: int = 3) -> Any:
    import requests

    last: Exception | None = None
    for attempt in range(retries):
        try:
            r = requests.get(API, params=params, timeout=90,
                             headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            if r.status_code == 429:
                raise QuotaExhausted(f"HTTP 429: {r.text[:200]}")
            if r.status_code == 400:
                raise ValueError(f"HTTP 400: {r.text[:200]}")
            if r.status_code >= 500:
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
            r.raise_for_status()
            return r.json()
        except (QuotaExhausted, ValueError):
            raise
        except Exception as exc:  # network trouble, 5xx
            last = exc
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"Ensemble-API nicht erreichbar: {last}")


def member_keys(hourly: dict[str, Any], base: str = "snow_depth") -> list[str]:
    return sorted(k for k, v in hourly.items()
                  if isinstance(v, list) and (k == base or k.startswith(base + "_member")))


def value_at(times: list[str], values: list[Any], stamp: str) -> float | None:
    """Only use the actual target timestamp, not nearby hours."""
    if stamp not in times:
        return None
    i = times.index(stamp)
    if i >= len(values):
        return None
    v = values[i]
    return float(v) if isinstance(v,(int,float)) and math.isfinite(v) and v >= 0 else None


def summarize(location: dict[str, Any], year: int, days: tuple[int, ...], expected: int = 1) -> list[Any] | None:
    hourly = location.get("hourly") or {}
    unit = (location.get("hourly_units") or {}).get("snow_depth")
    if unit != "m":
        raise ValueError(f"Unerwartete Einheit für snow_depth: {unit!r}")
    times = [str(t) for t in hourly.get("time", [])]
    per_member = []
    for key in member_keys(hourly):
        cm = []
        for d in days:
            v = value_at(times, hourly[key], f"{year}-12-{d:02d}T06:00")
            cm.append(None if v is None else max(v, 0.0) * 100)
        if cm[0] is not None:
            per_member.append(cm)
    if len(per_member) < math.ceil(expected * 0.8):
        return None
    n = len(per_member)
    d24 = [m[0] for m in per_member]
    p24 = sum(v >= THRESHOLD_CM for v in d24) / n
    full = [m for m in per_member if len(m) == 3 and all(v is not None for v in m)]
    p3 = round(sum(all(v >= THRESHOLD_CM for v in m) for m in full) / len(full), 3) if len(days) == 3 and len(full) == n else None
    def stats(values):
        if len(values) != n or None in values:
            return [None, None]
        return [round(sum(v >= THRESHOLD_CM for v in values) / n, 3),
                round(statistics.median(values), 1)]

    day25 = stats([m[1] for m in per_member if len(m) >= 2])
    day26 = stats([m[2] for m in per_member if len(m) >= 3])
    any_day = stats([max(m) for m in full])
    all_days = stats([min(m) for m in full])
    return [n, round(p24, 3), p3, round(statistics.median(d24), 1),
            None if location.get("elevation") is None else round(location["elevation"]),
            *day25, *day26, *any_day, all_days[1]]


def run_model(key: str, stations: list[dict[str, Any]], year: int, today: date) -> dict[str, Any] | None:
    cfg = MODELS[key]
    last_day = today + timedelta(days=cfg["days"] - 1)
    days = tuple(d for d in DAYS if date(year, 12, d) <= last_day)
    if not days or days[0] != 24:
        print(f"{key}: Weihnachten außerhalb der Reichweite ({cfg['days']} Tage)")
        return None
    out: dict[str, list[Any]] = {}
    members = 0
    for i in range(0, len(stations), BATCH):
        batch = stations[i:i + BATCH]
        params = {
            "latitude": ",".join(f"{s['lat']:.4f}" for s in batch),
            "longitude": ",".join(f"{s['lon']:.4f}" for s in batch),
            "hourly": "snow_depth",
            "models": cfg["api_model"],
            "start_date": f"{year}-12-24",
            "end_date": f"{year}-12-{days[-1]:02d}",
            "timezone": "GMT",
            "cell_selection": "land",
        }
        data = fetch(params)
        locations = data if isinstance(data, list) else [data]
        if len(locations) != len(batch):
            raise ValueError(f"{key}: {len(locations)} Antworten für {len(batch)} Orte")
        for st, loc in zip(batch, locations):
            row = summarize(loc, year, days, cfg["members"])
            if row:
                out[st["id"]] = row
                members = max(members, row[0])
        time.sleep(1.5)
    if len(out) < math.ceil(len(stations)*0.8):
        print(f"{key}: zu wenige Stationen mit gültigen Membern ({len(out)}/{len(stations)})")
        return None
    print(f"{key}: {len(out)} Stationen, {members} Member, Tage {days}")
    return {"label": cfg["label"], "members": members, "days": list(days),
            "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="minutes"),
            "stale": False, "stations": out}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="auch außerhalb 20.11.–26.12. rechnen")
    ap.add_argument("--models", default=",".join(MODELS))
    args = ap.parse_args()

    today = datetime.now(timezone.utc).date()
    year = today.year
    if not args.force and not (date(year, 11, 20) <= today <= date(year, 12, 26)):
        print("Außerhalb des Prognosefensters, nichts zu tun.")
        return 0

    index = json.loads(INDEX.read_text(encoding="utf-8"))
    stations = [{"id": s["id"], "lat": s["lat"], "lon": s["lon"]} for s in index["stations"]]

    previous: dict[str, Any] = {}
    if OUT.exists():
        try:
            prev = json.loads(OUT.read_text(encoding="utf-8"))
            if prev.get("target_year") == year:
                previous = prev.get("models", {})
        except ValueError:
            pass

    models: dict[str, Any] = {}
    stop = None
    for key in [k for k in args.models.split(",") if k in MODELS]:
        result = None
        if not stop:
            try:
                result = run_model(key, stations, year, today)
            except QuotaExhausted as exc:
                stop = str(exc)
                print(f"Kontingent erschöpft, Abbruch: {exc}")
            except Exception as exc:
                print(f"{key}: fehlgeschlagen: {exc}")
        if result:
            models[key] = result
            continue
        old = previous.get(key)
        if old:
            age = datetime.now(timezone.utc) - datetime.fromisoformat(old["retrieved_at"])
            if age <= timedelta(days=2):
                models[key] = {**old, "stale": True}

    if not models or all(m.get("stale") for m in models.values()):
        print("Keine frische Prognose verfügbar; vorhandene Datei bleibt unverändert.")
        return 1

    payload = {
        "version": 2,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "target_year": year,
        "threshold_cm": THRESHOLD_CM,
        "valid_time_utc": "06:00",
        "columns": ["members", "p24", "p_all3", "median_cm_24", "grid_elevation_m",
                    "p25", "median_cm_25", "p26", "median_cm_26",
                    "p_any3", "median_cm_max3", "median_cm_min3"],
        "source_note": "Open-Meteo Ensemble API (CC BY 4.0): Schneehöhe je Ensemble-Member am 24.–26.12. um 06 UTC, nächster Landgitterpunkt.",
        "models": models,
    }
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(OUT)
    print(f"{OUT.name}: Modelle {', '.join(models)}")
    return 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        fixture={"hourly_units":{"snow_depth":"m"},"hourly":{"time":["2026-12-24T06:00","2026-12-25T06:00","2026-12-26T06:00"],"snow_depth":[0.01,0.02,0.01],"snow_depth_member01":[0,0.02,0.03]}}
        assert summarize(fixture,2026,(24,25,26),2)[:3]==[2,0.5,0.5]
        assert summarize(fixture,2026,(24,25,26),31) is None
        assert value_at(["2026-12-24T05:00"],[0.01],"2026-12-24T06:00") is None
        assert summarize(fixture,2026,DAYS,2)[5:]==[1,2,1,2,1,2.5,0.5]
        assert summarize(fixture,2026,(24,25),2)[5:]==[1,2,None,None,None,None,None]
        fixture["hourly"]["snow_depth_member01"]=[0,0,0]
        assert summarize(fixture,2026,DAYS,2)[9]==0.5
        print("White Christmas forecast self-test OK")
    else:
        sys.exit(main())
