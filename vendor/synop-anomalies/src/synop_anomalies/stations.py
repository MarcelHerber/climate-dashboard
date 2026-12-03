from __future__ import annotations
import csv
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class StationInfo:
    wmo: str
    ghcnd_id: str | None
    lat: float | None
    lon: float | None
    elevation: float | None = None
    name: str | None = None

@dataclass(frozen=True)
class GhcndStation:
    id: str
    lat: float
    lon: float
    elevation: float | None
    name: str
    wmo: str | None

def parse_ghcnd_stations(text: str) -> list[GhcndStation]:
    stations = []
    for line in text.splitlines():
        if len(line) < 30:
            continue
        try:
            elev_raw = line[31:37].strip()
            elevation = float(elev_raw) if elev_raw else None
            if elevation is not None and elevation <= -999:
                elevation = None
            wmo = line[80:85].strip() if len(line) >= 81 else ''
            stations.append(GhcndStation(id=line[0:11].strip(), lat=float(line[12:20]), lon=float(line[21:30]), elevation=elevation, name=line[41:71].strip(), wmo=wmo or None))
        except ValueError:
            continue
    return stations

def parse_ghcnd_inventory(text: str) -> dict[tuple[str, str], tuple[int, int]]:
    inventory: dict[tuple[str, str], tuple[int, int]] = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) != 6:
            continue
        sid, _lat, _lon, element, first, last = parts
        if element in ('TMAX', 'TMIN'):
            try:
                inventory[sid, element] = (int(first), int(last))
            except ValueError:
                continue
    return inventory

def load_overrides(path: str | Path) -> dict[str, dict[str, str]]:
    with open(path, newline='', encoding='utf-8') as fh:
        return {row['wmo'].strip(): row for row in csv.DictReader(fh) if row.get('wmo')}

class StationIndex:

    def __init__(self, stations: list[GhcndStation], inventory: dict[tuple[str, str], tuple[int, int]] | None=None, overrides: dict[str, dict[str, str]] | None=None, baseline_years: tuple[int, int]=(1991, 2020)) -> None:
        self.inventory = inventory or {}
        self.overrides = overrides or {}
        self.baseline_years = baseline_years
        self.by_id = {s.id: s for s in stations}
        self.candidates: dict[str, list[GhcndStation]] = {}
        for s in stations:
            keys = set()
            if s.wmo:
                keys.add(s.wmo)
            if len(s.id) == 11 and s.id[2] == 'M' and s.id[-5:].isdigit():
                keys.add(s.id[-5:])
            for key in keys:
                self.candidates.setdefault(key, []).append(s)
        self._cache: dict[str, StationInfo] = {}

    def _coverage(self, sid: str) -> int:
        start, end = self.baseline_years
        total = 0
        for element in ('TMAX', 'TMIN'):
            first, last = self.inventory.get((sid, element), (0, -1))
            total += max(0, min(last, end) - max(first, start) + 1)
        return total

    def _choose(self, wmo: str) -> GhcndStation | None:
        cands = self.candidates.get(wmo, [])
        if not cands:
            return None

        def score(s: GhcndStation) -> tuple[int, int, int]:
            return (self._coverage(s.id), int(s.id[2] == 'M'), int(s.wmo == wmo))
        return max(cands, key=score)

    def get(self, wmo: str) -> StationInfo:
        if wmo in self._cache:
            return self._cache[wmo]
        info: StationInfo
        override = self.overrides.get(wmo)
        if override:
            gid = (override.get('ghcnd_id') or '').strip() or None
            base = self.by_id.get(gid) if gid else None
            lat = _float(override.get('lat')) if override.get('lat') else base.lat if base else None
            lon = _float(override.get('lon')) if override.get('lon') else base.lon if base else None
            info = StationInfo(wmo, gid, lat, lon, base.elevation if base else None, base.name if base else None)
        else:
            chosen = self._choose(wmo)
            if chosen is None:
                info = StationInfo(wmo, None, None, None)
            else:
                info = StationInfo(wmo, chosen.id, chosen.lat, chosen.lon, chosen.elevation, chosen.name)
        self._cache[wmo] = info
        return info

    def longitudes(self, wmo_ids) -> dict[str, float]:
        out = {}
        for w in wmo_ids:
            info = self.get(w)
            if info.lon is not None:
                out[w] = info.lon
        return out

def _float(value: str | None) -> float | None:
    try:
        return float(value) if value not in (None, '') else None
    except ValueError:
        return None
