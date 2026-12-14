#!/usr/bin/env python3
"""Räumlicher Abgleich nicht zugeordneter SYNOP-Stationen mit GHCN-Daily (Stationsidentität, keine Nachbarstationen).

Ausgangspunkt sind die WMO-Kennungen, die der SYNOP-Export unter mapping.unmapped führt (GHCN kennt sie nicht als WMO-
Kennung). Ihre Lage kommt aus NOAAs ISD-Stationsliste (USAF = WMO-Kennung + "0", jüngster Eintrag). Gesucht wird
dieselbe Station unter anderer GHCN-ID (national, ECA&D, WBAN), nicht eine Nachbarstation:

- Kandidaten: GHCN-Stationen mit TMAX- oder TMIN-Inventar im Umkreis von 15 km.
- Ausgeschlossen: Stationen, die GHCN einer anderen WMO-Kennung zuordnet (WMO-Spalte gesetzt und weder sie noch die
  letzten fünf Zeichen der ID gleich dieser Kennung), und Stationen, die schon eine andere WMO-Station nutzt.
- sicher (wird angewendet): höchstens 5 km, Höhenunterschied höchstens 50 m (falls beide bekannt) und zusätzlich
  ähnlicher Name, die WMO-Kennung in den letzten fünf Zeichen der GHCN-ID oder höchstens 1 km bei höchstens 20 m.
- prüfen (nur Liste): höchstens 10 km und 100 m. Wer einen Fall bestätigt, trägt ihn mit source=manuell in die
  Override-Datei ein; manuelle Zeilen bleiben bei jedem neuen Abgleich erhalten.
Unter mehreren passenden Kandidaten gewinnt die längste Reihe 1991–2020, dann der kleinere Abstand.

Kalibriert am Export vom 14.12.2026: von 1.441 nicht zugeordneten Stationen hatten 118 keine ISD-Lage und 1.129
keine GHCN-Temperaturstation im Umkreis von 15 km; 47 sicher, 27 zu prüfen.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
OVERRIDES = ROOT / "data" / "synop_ghcn_overrides.csv"
REVIEW = ROOT / "data" / "synop_ghcn_review.csv"
FIELDS = ["wmo", "ghcnd_id", "lat", "lon", "source", "isd_name", "ghcn_name", "distance_km", "delta_elev_m",
          "name_similarity", "years_1991_2020", "note"]
RADIUS_KM, SURE_KM, SURE_DH, CLOSE_KM, CLOSE_DH, REVIEW_KM, REVIEW_DH, NAME_SIM = 15, 5, 50, 1, 20, 10, 100, 0.5
STOP = set("A AP AB AFB AWS AERO AEROPORT AEROPUERTO AEROPORTO AEROPORTUL AIRPORT AIRFIELD INTL INTERNATIONAL AGROMET "
           "MITTARFIA MITT LUFTHAVN LUFTHAVNEN AIR BASE STATION OBS OBSERVATORY CITY METROPOLIS REGIONAL MUNICIPAL "
           "ARPT RS UA HO".split())


@dataclass(frozen=True)
class Place:
    lat: float
    lon: float
    elev: Optional[float]
    name: str


def normalize(name: str) -> str:
    tokens = re.sub(r"[^A-Z ]+", " ", re.sub(r"\(.*?\)", " ", name.upper())).split()
    return "".join(t for t in tokens if t not in STOP)


def name_similarity(a: str, b: str) -> float:
    """Dice-Koeffizient der Zeichen-Bigramme normalisierter Namen (ohne Flughafen-/Stationszusätze)."""
    a, b = normalize(a), normalize(b)
    if len(a) < 2 or len(b) < 2:
        return 0.0
    def bigrams(s: str) -> Counter:
        return Counter(s[i:i + 2] for i in range(len(s) - 1))
    x, y = bigrams(a), bigrams(b)
    return 2 * sum((x & y).values()) / (len(a) - 1 + len(b) - 1)


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = math.pi / 180
    return 6371 * math.hypot((lon2 - lon1) * r * math.cos((lat1 + lat2) / 2 * r), (lat2 - lat1) * r)


def parse_isd_history(text: str) -> Dict[str, Place]:
    """WMO-Kennung -> Lage des jüngsten ISD-Eintrags (USAF = Kennung + "0"); Einträge ohne Lage entfallen."""
    out: Dict[str, Tuple[str, Place]] = {}
    for row in csv.DictReader(io.StringIO(text)):
        usaf = (row.get("USAF") or "").strip()
        if not re.fullmatch(r"\d{5}0", usaf):
            continue
        try:
            lat, lon = float(row["LAT"]), float(row["LON"])
        except (TypeError, ValueError):
            continue
        if lat == 0 and lon == 0 or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        try:
            elev = float(row.get("ELEV(M)") or "nan")
        except ValueError:
            elev = float("nan")
        end = (row.get("END") or "").strip()
        wmo = usaf[:5]
        if wmo not in out or end > out[wmo][0]:
            out[wmo] = (end, Place(lat, lon, elev if math.isfinite(elev) and elev > -999 else None, (row.get("STATION NAME") or "").strip()))
    return {w: p for w, (_, p) in out.items()}


def years_1991_2020(inventory: dict, gid: str) -> int:
    total = 0
    for element in ("TMAX", "TMIN"):
        first, last = inventory.get((gid, element), (0, -1))
        total += max(0, min(last, 2020) - max(first, 1991) + 1)
    return total


def match(unmapped: Iterable[str], isd: Dict[str, Place], stations, inventory: dict, used: Iterable[str]) -> dict:
    """-> {"sure": [row], "review": [row], "stats": Counter}. stations: GhcndStation (synop_anomalies)."""
    used = set(used)
    grid: Dict[Tuple[int, int], list] = {}
    for s in stations:
        if (s.id, "TMAX") in inventory or (s.id, "TMIN") in inventory:
            grid.setdefault((math.floor(s.lat * 2), math.floor(s.lon * 2)), []).append(s)
    stats: Counter = Counter()
    sure: List[dict] = []
    review: List[dict] = []
    for wmo in sorted(set(unmapped)):
        place = isd.get(wmo)
        if place is None:
            stats["ohne_isd_lage"] += 1
            continue
        found = []
        nearby = 0
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for s in grid.get((math.floor(place.lat * 2) + dy, math.floor(place.lon * 2) + dx), []):
                    d = km(place.lat, place.lon, s.lat, s.lon)
                    if d > RADIUS_KM:
                        continue
                    nearby += 1
                    if s.wmo and s.wmo != wmo and s.id[-5:] != wmo:
                        stats["kandidat_andere_wmo"] += 1
                        continue
                    if s.id in used:
                        stats["kandidat_schon_genutzt"] += 1
                        continue
                    dh = abs(place.elev - s.elevation) if place.elev is not None and s.elevation is not None else None
                    found.append((s, d, dh, name_similarity(place.name, s.name), s.id[-5:] == wmo))
        if not found:
            # Ohne Kandidat im Umkreis = GHCN-Abdeckung; mit Kandidaten = nur Nachbarstationen oder schon genutzt
            stats["ohne_kandidat" if not nearby else "nur_andere_wmo_oder_genutzt"] += 1
            continue
        strong = [f for f in found if f[1] <= SURE_KM and (f[2] is None or f[2] <= SURE_DH)
                  and (f[3] >= NAME_SIM or f[4] or (f[1] <= CLOSE_KM and f[2] is not None and f[2] <= CLOSE_DH))]
        weak = [f for f in found if f[1] <= REVIEW_KM and (f[2] is None or f[2] <= REVIEW_DH)]
        pool = strong or weak
        if not pool:
            stats["kein_passender_kandidat"] += 1
            continue
        s, d, dh, sim, _ = sorted(pool, key=lambda f: (-years_1991_2020(inventory, f[0].id), f[1], f[0].id))[0]
        row = {"wmo": wmo, "ghcnd_id": s.id, "lat": "", "lon": "", "source": "automatisch", "isd_name": place.name,
               "ghcn_name": s.name, "distance_km": f"{d:.2f}", "delta_elev_m": "" if dh is None else f"{dh:.0f}",
               "name_similarity": f"{sim:.2f}", "years_1991_2020": years_1991_2020(inventory, s.id), "note": ""}
        (sure if strong else review).append(row)
    # Eine GHCN-Station gehört höchstens zu einer WMO-Station: bei Doppelungen gewinnt die nähere, der Rest wird geprüft
    by_gid: Dict[str, List[dict]] = {}
    for row in sure:
        by_gid.setdefault(row["ghcnd_id"], []).append(row)
    for gid, rows in by_gid.items():
        if len(rows) > 1:
            rows.sort(key=lambda r: float(r["distance_km"]))
            for r in rows[1:]:
                sure.remove(r)
                review.append(dict(r, note=f"Konflikt: {gid} näher an WMO {rows[0]['wmo']}"))
    stats["sicher"], stats["pruefen"] = len(sure), len(review)
    return {"sure": sure, "review": sorted(review, key=lambda r: r["wmo"]), "stats": stats}


def read_rows(path: Path) -> List[dict]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return [row for row in csv.DictReader(fh) if (row.get("wmo") or "").strip()]


def write_rows(path: Path, rows: List[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for row in sorted(rows, key=lambda r: r["wmo"]):
            w.writerow({k: row.get(k, "") for k in FIELDS})


def run(synop: dict, isd_text: str, stations_text: str, inventory_text: str, overrides: Path, review: Path) -> dict:
    from synop_anomalies.stations import parse_ghcnd_inventory, parse_ghcnd_stations
    mapping = synop.get("mapping") or {}
    still_unmapped = set(mapping.get("unmapped", []))
    # Behalten: alle manuellen Zeilen und automatische, deren Station inzwischen zugeordnet ist (Override wirkt).
    # Neu bewertet werden nur automatische Zeilen, deren Station trotz Eintrag noch nicht zugeordnet ist.
    kept = [r for r in read_rows(overrides)
            if (r.get("source") or "").strip() == "manuell" or r["wmo"] not in still_unmapped]
    used = {r.get("ghcnd_id") for r in synop.get("records", [])} | {x.get("ghcnd_id") for x in mapping.get("no_history", [])}
    used |= {r["ghcnd_id"] for r in kept}
    unmapped = still_unmapped - {r["wmo"] for r in kept}
    result = match(unmapped, parse_isd_history(isd_text), parse_ghcnd_stations(stations_text),
                   parse_ghcnd_inventory(inventory_text), used)
    write_rows(overrides, kept + result["sure"])
    write_rows(review, result["review"])
    result["manual"] = sum(1 for r in kept if (r.get("source") or "").strip() == "manuell")
    result["kept"] = len(kept)
    result["unmapped"] = len(mapping.get("unmapped", []))
    return result


def summary(result: dict) -> str:
    s = result["stats"]
    lines = ["## Räumlicher Abgleich SYNOP → GHCN", "",
             f"Nicht zugeordnete Stationen im Export: {result['unmapped']}", "",
             "| Ergebnis | Stationen |", "|---|---|",
             f"| sicher, wird angewendet | {s['sicher']} |",
             f"| davon laut GHCN-Inventar mit Reihe für 1991–2020 (≥ 48 Elementjahre; Lücken möglich) | {sum(1 for r in result['sure'] if int(r['years_1991_2020']) >= 48)} |",
             f"| zu prüfen (data/synop_ghcn_review.csv) | {s['pruefen']} |",
             f"| bereits in der Override-Datei (bleibt erhalten, davon manuell {result['manual']}) | {result['kept']} |",
             f"| ohne ISD-Lage | {s['ohne_isd_lage']} |",
             f"| ohne GHCN-Temperaturstation im Umkreis von {RADIUS_KM} km | {s['ohne_kandidat']} |",
             f"| nur Stationen anderer WMO-Kennungen oder bereits genutzte | {s['nur_andere_wmo_oder_genutzt']} |",
             f"| Kandidaten zu weit entfernt oder Höhe zu verschieden | {s['kein_passender_kandidat']} |", "",
             "Die Spalte years_1991_2020 stammt aus dem GHCN-Inventar (erstes und letztes Jahr) und kann Lücken überdecken.", ""]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--synop", default=str(ROOT / "synop_preliminary" / "index.json"))
    ap.add_argument("--isd", required=True, help="isd-history.csv")
    ap.add_argument("--stations", required=True, help="ghcnd-stations.txt")
    ap.add_argument("--inventory", required=True, help="ghcnd-inventory.txt")
    ap.add_argument("--overrides", default=str(OVERRIDES))
    ap.add_argument("--review", default=str(REVIEW))
    ap.add_argument("--summary", default="")
    ap.add_argument("--min-sure", type=int, default=1, help="Abbruch, wenn weniger sichere Treffer (Datenquelle defekt)")
    args = ap.parse_args(argv)
    read = lambda p: Path(p).read_text(encoding="utf-8", errors="replace")
    result = run(json.loads(read(args.synop)), read(args.isd), read(args.stations), read(args.inventory),
                 Path(args.overrides), Path(args.review))
    text = summary(result)
    print(text)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as fh:
            fh.write(text)
    if result["stats"]["sicher"] < args.min_sure and not result["kept"]:
        print("Zu wenige sichere Treffer; Eingangsdaten prüfen.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
