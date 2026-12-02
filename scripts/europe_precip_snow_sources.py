#!/usr/bin/env python3
"""Nationale Quellen für „Europa · Niederschlag und Schnee“ (Tagesniederschlag und Schneehöhe).

Grundsätze
----------
* Es werden die bestehenden nationalen Adapter des Repositorys wiederverwendet (Endpunkte,
  HTTP-Wiederholungen, User-Agent, Parser für Stationsmetadaten und FMI-XML). Neu ist nur die
  Auswahl der Messgrößen Niederschlag und Schneehöhe.
* Jede Quelle liefert Rohwerte pro Station und Datum, ohne Mittelwerte oder Lücken-Auffüllung.
* Einheitliche Datumskonvention für den Tagesniederschlag: Das Datum ist der Tag, an dem das
  24-Stunden-Messfenster BEGINNT (06 UTC des Tages bis 06 UTC des Folgetags). DWD, GeoSphere, SMHI und
  FMI liefern so (bei SMHI wird das Datum unabhängig vom Feld ``ref`` aus dem Fensterbeginn ``from``
  bestimmt, bei FMI mit Stundensummen gegengeprüft). Die Schneehöhe gehört zum Morgentermin des
  Datums (um 06 UTC).
* Eine Zunahme der Schneehöhe ist kein Neuschnee. Neuschnee wird hier nicht abgeleitet.

Werte
-----
``rr[sid][iso] = (zehntel_mm, flags)`` und ``sd[sid][iso] = (cm, flags)`` mit den Flags
``FLAG_CODED_ZERO`` (die Quelle meldet „kein Niederschlag“ bzw. „kein Schnee“ als Code −1; gespeichert
wird 0) und ``FLAG_PROVISIONAL`` (vorläufig/nicht endgültig geprüft, z. B. SMHI-Qualität Y).
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
import time
import urllib.parse
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

FLAG_CODED_ZERO = 1
FLAG_PROVISIONAL = 2

RR_MAX_MM = 600.0          # Tagesniederschlag oberhalb gilt als unplausibel (Rekorde der Länder liegen deutlich darunter)
SD_MAX_CM = 2000.0         # Schneehöhe oberhalb gilt als unplausibel

Log = Callable[[str], None]


def default_log(message: str) -> None:
    print(message, flush=True)


@dataclass
class Station:
    id: str
    name: str
    country: str                 # ISO 3166-1 alpha-2
    lat: float
    lon: float
    elev: Optional[float]
    network: str = ""


@dataclass
class SourceData:
    key: str
    label: str
    countries: Tuple[str, ...]
    public_url: str
    license: str
    windows: Dict[str, str]
    stations: Dict[str, Station] = field(default_factory=dict)
    rr: Dict[str, Dict[str, Tuple[int, int]]] = field(default_factory=dict)
    sd: Dict[str, Dict[str, Tuple[int, int]]] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    counters: Dict[str, int] = field(default_factory=dict)

    def bump(self, name: str, n: int = 1) -> None:
        self.counters[name] = self.counters.get(name, 0) + n

    # ---------------------------------------------------------------- Werte eintragen (mit Plausibilität)
    def put_rr(self, sid: str, day: date, mm: Optional[float], flags: int = 0) -> bool:
        if mm is None or not math.isfinite(mm):
            return False
        if abs(mm + 1.0) < 1e-9:                     # Code −1: kein Niederschlag gefallen (FMI, GeoSphere-Handmessung)
            mm, flags = 0.0, flags | FLAG_CODED_ZERO
        if mm < 0 or mm > RR_MAX_MM:
            self.bump("rr_rejected")
            return False
        self.rr.setdefault(sid, {})[day.isoformat()] = (int(round(mm * 10.0)), flags)
        return True

    def put_sd(self, sid: str, day: date, cm: Optional[float], flags: int = 0) -> bool:
        if cm is None or not math.isfinite(cm):
            return False
        if abs(cm + 1.0) < 1e-9:                     # Code −1: kein Schnee (FMI, GeoSphere-Handmessung)
            cm, flags = 0.0, flags | FLAG_CODED_ZERO
        if cm < 0 or cm > SD_MAX_CM:
            self.bump("sd_rejected")
            return False
        self.sd.setdefault(sid, {})[day.isoformat()] = (int(round(cm)), flags)
        return True

    def restrict(self, start: date, end: date) -> None:
        lo, hi = start.isoformat(), end.isoformat()
        for table in (self.rr, self.sd):
            for sid in list(table):
                days = {k: v for k, v in table[sid].items() if lo <= k <= hi}
                if days:
                    table[sid] = days
                else:
                    del table[sid]
        used = set(self.rr) | set(self.sd)
        self.stations = {k: v for k, v in self.stations.items() if k in used}

    def latest(self, table: str) -> Optional[str]:
        values = getattr(self, table).values()
        return max((max(days) for days in values if days), default=None)

    # ---------------------------------------------------------------- Cache (JSON, damit kein Pickle aus Fremdcode gelesen wird)
    def to_json(self) -> dict:
        return {
            "key": self.key, "label": self.label, "countries": list(self.countries), "public_url": self.public_url,
            "license": self.license, "windows": self.windows, "notes": self.notes, "counters": self.counters,
            "stations": {k: asdict(v) for k, v in self.stations.items()},
            "rr": {s: {d: list(v) for d, v in days.items()} for s, days in self.rr.items()},
            "sd": {s: {d: list(v) for d, v in days.items()} for s, days in self.sd.items()},
        }

    @classmethod
    def from_json(cls, obj: dict) -> "SourceData":
        out = cls(obj["key"], obj["label"], tuple(obj["countries"]), obj["public_url"], obj["license"], dict(obj["windows"]))
        out.notes = list(obj.get("notes") or [])
        out.counters = dict(obj.get("counters") or {})
        out.stations = {k: Station(**v) for k, v in (obj.get("stations") or {}).items()}
        out.rr = {s: {d: (int(v[0]), int(v[1])) for d, v in days.items()} for s, days in (obj.get("rr") or {}).items()}
        out.sd = {s: {d: (int(v[0]), int(v[1])) for d, v in days.items()} for s, days in (obj.get("sd") or {}).items()}
        return out


def as_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        number = float(str(value).strip().replace(",", "."))
    except ValueError:
        return None
    return number if math.isfinite(number) else None


# =========================================================================== Deutschland · DWD CDC
DWD_KEY = "dwd"
DWD_WINDOWS = {
    "rr": "05:50 UTC des Tages bis 05:50 UTC des Folgetags (DWD RS, Morgenablesung 06:50 MEZ)",
    "sd": "Morgentermin des Tages, 05:50 UTC (DWD SH_TAG/SHK_TAG; Gesamtschneehöhe, kein Neuschnee)",
}


def parse_dwd_zip(raw: bytes) -> Tuple[Optional[str], List[Tuple[date, Optional[float], Optional[float], Optional[int]]]]:
    """Liest RS/RSK und SH_TAG/SHK_TAG aus einem DWD-Tageswerte-ZIP (RR- oder KL-Netz).

    Rückgabe: (Stations-ID, [(Datum, Niederschlag mm, Schneehöhe cm, Qualitätsniveau)]). −999 ist fehlend.
    """
    rows: List[Tuple[date, Optional[float], Optional[float], Optional[int]]] = []
    station_id: Optional[str] = None
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        product = None
        for name in archive.namelist():
            if not name.lower().endswith(".txt") or "produkt" not in name.lower():
                continue
            with archive.open(name) as handle:
                head = {part.strip().upper() for part in handle.readline().decode("latin-1", "replace").split(";")}
            if {"STATIONS_ID", "MESS_DATUM"}.issubset(head) and (head & {"RS", "RSK", "SH_TAG", "SHK_TAG"}):
                product = name
                break
        if product is None:
            raise ValueError("keine auswertbare Produktdatei mit RS/SH_TAG")
        with archive.open(product) as handle:
            reader = csv.reader(io.TextIOWrapper(handle, encoding="latin-1", newline=""), delimiter=";")
            header = [col.strip().upper() for col in next(reader)]
            pos = {col: i for i, col in enumerate(header)}
            i_id, i_day = pos["STATIONS_ID"], pos["MESS_DATUM"]
            i_rr = pos.get("RS", pos.get("RSK"))
            i_sd = pos.get("SH_TAG", pos.get("SHK_TAG"))
            i_qn = next((pos[c] for c in header if c.startswith("QN")), None)
            for row in reader:
                if len(row) <= max(i for i in (i_id, i_day, i_rr, i_sd, i_qn) if i is not None):
                    continue
                try:
                    day = datetime.strptime(row[i_day].strip(), "%Y%m%d").date()
                except ValueError:
                    continue
                station_id = station_id or row[i_id].strip().zfill(5)

                def val(i: Optional[int]) -> Optional[float]:
                    if i is None:
                        return None
                    x = as_float(row[i])
                    return None if x is None or x <= -999 else x

                qn = val(i_qn)
                rows.append((day, val(i_rr), val(i_sd), None if qn is None else int(qn)))
    return station_id, rows


def fetch_dwd(start: date, end: date, *, log: Log = default_log, workers: int = 8) -> SourceData:
    import update_station_records as dwd                           # vorhandener DWD-Adapter (Listen, Metadaten, ZIP-Download)

    src = SourceData(DWD_KEY, "DWD CDC", ("DE",), "https://opendata.dwd.de/climate_environment/CDC/",
                     "DWD, CC BY 4.0", dict(DWD_WINDOWS))
    id_from = re.compile(r"tageswerte_(?:RR|KL)_(\d{5})_", re.IGNORECASE)
    meta_rr = dwd.parse_metadata(dwd.download(dwd.RR_METADATA_URL, timeout=120))
    meta_kl = dwd.parse_metadata(dwd.download(dwd.METADATA_URL, timeout=120))
    files_rr = dwd.list_station_files(dwd.RR_RECENT_URL, dwd.RR_RECENT_PATTERN, minimum=500)
    files_kl = dwd.list_station_files(dwd.RECENT_URL, dwd.RECENT_PATTERN, minimum=200)
    rr_ids = {id_from.search(f).group(1) for f in files_rr if id_from.search(f)}
    kl_only = [f for f in files_kl if id_from.search(f) and id_from.search(f).group(1) not in rr_ids]
    jobs = [(dwd.RR_RECENT_URL, f, meta_rr, "Niederschlagsnetz (more_precip)") for f in files_rr] + \
           [(dwd.RECENT_URL, f, meta_kl, "Klimanetz (kl)") for f in kl_only]
    log(f"DWD: {len(files_rr)} RR-Stationen, zusätzlich {len(kl_only)} KL-Stationen ohne RR-Datei")

    def one(job):
        base, filename, meta, network = job
        return job, parse_dwd_zip(dwd.download_station_zip(base, filename))

    failures = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one, job) for job in jobs]
        for n, fut in enumerate(as_completed(futures), 1):
            try:
                (base, filename, meta, network), (raw_id, rows) = fut.result()
            except Exception as exc:                                  # einzelne Station: protokollieren, nicht abbrechen
                failures += 1
                if failures <= 10:
                    log(f"  DWD-Datei übersprungen: {exc}")
                continue
            raw_id = raw_id or id_from.search(filename).group(1)
            sid = "DWD:" + raw_id
            got = False
            for day, rr, sd, qn in rows:
                if not start <= day <= end:
                    continue
                got |= src.put_rr(sid, day, rr)
                got |= src.put_sd(sid, day, sd)
            if got:
                seg = meta.segment_for(raw_id, end)
                if seg.latitude is not None and seg.longitude is not None:
                    src.stations[sid] = Station(sid, seg.name, "DE", float(seg.latitude), float(seg.longitude),
                                                None if seg.height is None else float(seg.height), network)
                else:
                    src.bump("no_coordinates")
            if n % 500 == 0:
                log(f"  DWD: {n}/{len(jobs)} Dateien gelesen")
    src.counters["files_failed"] = failures
    if failures > 0.2 * max(1, len(jobs)):
        raise RuntimeError(f"DWD: {failures} von {len(jobs)} Stationsdateien nicht lesbar.")
    return src


# =========================================================================== Österreich · GeoSphere Austria
GSA_KEY = "geosphere"
GSA_RR, GSA_SH, GSA_SH_MANU = "rr", "sh", "sh_manu"
GSA_WINDOWS = {
    "rr": "06:01 UTC des Tages bis 06:00 UTC des Folgetags (GeoSphere klima-v2-1d, rr)",
    "sd": "Beobachtungstermin I, 06 UTC (Handmessung sh_manu, sonst Schneepegel sh)",
}


def parse_geosphere(payload: dict, src: SourceData, start: date, end: date) -> None:
    import update_geosphere_austria_station_cache as gsa

    dates = [gsa.parse_timestamp(x) for x in (payload.get("timestamps") or [])]
    for feat in payload.get("features") or []:
        props = feat.get("properties") if isinstance(feat.get("properties"), dict) else feat
        raw_id = gsa.feature_station_raw_id(props)
        if not raw_id:
            continue
        sid = f"GSA:{raw_id}"
        params = {str(k).lower(): v for k, v in (props.get("parameters") or {}).items()}

        def series(name: str) -> list:
            block = params.get(name)
            if isinstance(block, dict):
                return block.get("data") or block.get("values") or []
            return block if isinstance(block, list) else []

        rr, sh, shm = series(GSA_RR), series(GSA_SH), series(GSA_SH_MANU)
        for i, day in enumerate(dates):
            if day is None or not start <= day <= end:
                continue
            src.put_rr(sid, day, as_float(rr[i]) if i < len(rr) else None)
            manual = as_float(shm[i]) if i < len(shm) else None
            auto = as_float(sh[i]) if i < len(sh) else None
            if not src.put_sd(sid, day, manual):
                src.put_sd(sid, day, auto)


def fetch_geosphere(start: date, end: date, *, log: Log = default_log) -> SourceData:
    import update_geosphere_austria_station_cache as gsa

    src = SourceData(GSA_KEY, "GeoSphere Austria", ("AT",), gsa.PUBLIC_URL, "GeoSphere Austria, CC BY 4.0", dict(GSA_WINDOWS))
    md = gsa.metadata()
    names = {str(p.get("name", "")).lower() for p in (md.get("parameters") or []) if isinstance(p, dict)}
    missing = [p for p in (GSA_RR, GSA_SH, GSA_SH_MANU) if p not in names]
    if missing:
        raise RuntimeError(f"GeoSphere klima-v2-1d: Parameter {missing} fehlen in den Metadaten.")
    stations, availability, raw_ids = gsa.parse_stations(md, end.year)
    active = [sid for sid, (_s, e) in availability.items() if e >= start.year]
    days = (end - start).days + 1
    per_request = max(1, gsa.REQUEST_VALUE_BUDGET // (3 * days))
    chunks = [active[i:i + per_request] for i in range(0, len(active), per_request)]
    log(f"GeoSphere: {len(active)} Stationen, {days} Tage, {len(chunks)} Anfrage(n)")
    for chunk in chunks:
        query = urllib.parse.urlencode({
            "parameters": ",".join((GSA_RR, GSA_SH, GSA_SH_MANU)),
            "station_ids": ",".join(raw_ids[sid] for sid in chunk),
            "start": start.isoformat(), "end": end.isoformat(),
        })
        parse_geosphere(gsa.api_json(gsa.API_BASE + "?" + query, attempts=5, timeout=240), src, start, end)
    for sid in set(src.rr) | set(src.sd):
        meta = stations.get(sid)
        if meta is not None:
            src.stations[sid] = Station(sid, meta.name, "AT", float(meta.lat), float(meta.lon),
                                        None if meta.elev is None else float(meta.elev), "klima-v2-1d")
    return src


# =========================================================================== Schweden · SMHI
SMHI_KEY = "smhi"
SMHI_PARAM_RR = 5      # Nederbördsmängd, summa 1 dygn, 1 gång/dygn kl 06 (mm)
SMHI_PARAM_SD = 8      # Snödjup, momentanvärde, 1 gång/dygn kl 06 (Meter!)
SMHI_ACCEPTED = {"G": 0, "Y": FLAG_PROVISIONAL}
SMHI_WINDOWS = {
    "rr": "06 UTC des Tages bis 06 UTC des Folgetags (SMHI, Datum aus dem Fensterbeginn; Mehrtagessummen verworfen)",
    "sd": "Momentanwert um 06 UTC (SMHI liefert Meter, hier in cm)",
}


def _utc(ms: Any) -> Optional[datetime]:
    try:
        return datetime.fromtimestamp(int(ms) / 1000.0, tz=timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def parse_smhi_values(raw: bytes, kind: str, src: SourceData, sid: str, start: date, end: date) -> int:
    """kind = "rr" (Intervallwerte mit from/to) oder "sd" (Momentanwerte mit date, in Metern)."""
    payload = json.loads(raw.decode("utf-8"))
    got = 0
    for item in payload.get("value") or []:
        if not isinstance(item, dict):
            continue
        quality = str(item.get("quality") or "").strip()
        if quality not in SMHI_ACCEPTED:
            src.bump(f"{kind}_quality_{quality or 'leer'}")
            continue
        flags = SMHI_ACCEPTED[quality]
        value = as_float(item.get("value"))
        if kind == "rr":
            t0, t1 = _utc(item.get("from")), _utc(item.get("to"))
            if t0 is None or t1 is None:
                src.bump("rr_without_window")
                continue
            hours = (t1 - t0).total_seconds() / 3600.0
            if not 23.0 <= hours <= 25.0:                    # über mehrere Tage aggregierte Summe: keine Tageswerte
                src.bump("rr_multi_day_sum")
                continue
            day = t0.date()                                   # Fensterbeginn 06:00:01 UTC -> Datum des Beginns
            if start <= day <= end and src.put_rr(sid, day, value, flags):
                got += 1
        else:
            t = _utc(item.get("date"))
            if t is None:
                continue
            day = t.date()
            if start <= day <= end and src.put_sd(sid, day, None if value is None else value * 100.0, flags):
                got += 1
    return got


def smhi_active_stations(smhi: Any, parameter: int) -> Dict[str, dict]:
    payload = smhi.request_json(smhi.parameter_url(parameter))
    out: Dict[str, dict] = {}
    for row in payload.get("station") or []:
        if isinstance(row, dict) and row.get("active") and str(row.get("key", "")).strip():
            out[str(row["key"]).strip()] = row
    return out


def fetch_smhi(start: date, end: date, *, log: Log = default_log) -> SourceData:
    import update_smhi_sweden_station_cache as smhi

    src = SourceData(SMHI_KEY, "SMHI Open Data", ("SE",), smhi.PUBLIC_URL, "SMHI, CC BY 4.0", dict(SMHI_WINDOWS))
    lists = {"rr": smhi_active_stations(smhi, SMHI_PARAM_RR), "sd": smhi_active_stations(smhi, SMHI_PARAM_SD)}
    params = {"rr": SMHI_PARAM_RR, "sd": SMHI_PARAM_SD}
    meta: Dict[str, dict] = {**lists["sd"], **lists["rr"]}
    jobs = [(kind, sid) for kind in ("rr", "sd") for sid in sorted(lists[kind])]
    log(f"SMHI: {len(lists['rr'])} aktive Niederschlags- und {len(lists['sd'])} aktive Schneestationen (nacheinander, wie von SMHI erbeten)")
    failures = 0
    for n, (kind, sid) in enumerate(jobs, 1):
        url = f"{smhi.BASE}/parameter/{params[kind]}/station/{sid}/period/latest-months/data.json"
        try:
            raw = smhi.request_bytes(url, allow_404=True)
        except Exception as exc:
            failures += 1
            if failures <= 10:
                log(f"  SMHI {kind} {sid} übersprungen: {exc}")
            continue
        if raw:
            parse_smhi_values(raw, kind, src, "SMHI:" + sid, start, end)
        if n % 200 == 0:
            log(f"  SMHI: {n}/{len(jobs)} Abrufe")
    for key in set(src.rr) | set(src.sd):
        row = meta.get(key.split(":", 1)[1], {})
        lat, lon = as_float(row.get("latitude")), as_float(row.get("longitude"))
        if lat is None or lon is None:
            src.bump("no_coordinates")
            continue
        src.stations[key] = Station(key, str(row.get("name") or key).strip(), "SE", lat, lon, as_float(row.get("height")),
                                    str(row.get("measuringStations") or "").strip())
    src.counters["requests_failed"] = failures
    if failures > 0.2 * max(1, len(jobs)):
        raise RuntimeError(f"SMHI: {failures} von {len(jobs)} Abrufen fehlgeschlagen.")
    return src


# =========================================================================== Finnland · FMI
FMI_KEY = "fmi"
FMI_RR, FMI_SD = "rrday", "snow"
FMI_WINDOWS = {
    "rr": "06 UTC des Tages bis 06 UTC des Folgetags (FMI rrday; mit Stundensummen geprüft)",
    "sd": "Morgentermin des Tages (FMI snow, cm)",
}


def parse_fmi(raw: bytes, src: SourceData, start: date, end: date) -> None:
    import update_fmi_finland_station_cache as fmi

    root = fmi.parse_xml(raw)
    locations, fields = fmi.parse_locations(root), fmi.parse_fields(root)
    positions, values = fmi.parse_positions(root), fmi.parse_tuple_rows(root, fields)
    if not positions and not values:
        return
    if FMI_RR not in fields and FMI_SD not in fields:
        raise RuntimeError(f"FMI: Felder {FMI_RR}/{FMI_SD} fehlen, vorhanden: {fields}")
    if len(positions) != len(values) or not locations or len(positions) % len(locations):
        raise RuntimeError(f"FMI: Coverage passt nicht (positions={len(positions)}, values={len(values)}, locations={len(locations)})")
    per_station = len(positions) // len(locations)
    for index, loc in enumerate(locations):
        raw_id = str(loc.get("id") or "").strip()
        if not raw_id:
            continue
        block = slice(index * per_station, (index + 1) * per_station)
        pos_block, val_block = positions[block], values[block]
        if loc.get("lat") is not None and pos_block and not fmi.close_coord(float(loc["lat"]), pos_block[0][0]):
            raise RuntimeError(f"FMI: Reihenfolge von Location und Werten stimmt nicht ({raw_id}).")
        sid = "FMI:" + raw_id
        got = False
        for (_lat, _lon, epoch), row in zip(pos_block, val_block):
            day = datetime.fromtimestamp(epoch, tz=timezone.utc).date()
            if not start <= day <= end:
                continue
            got |= src.put_rr(sid, day, row.get(FMI_RR))
            got |= src.put_sd(sid, day, row.get(FMI_SD))
        if got and sid not in src.stations:
            lat = loc.get("lat") if loc.get("lat") is not None else (pos_block[0][0] if pos_block else None)
            lon = loc.get("lon") if loc.get("lon") is not None else (pos_block[0][1] if pos_block else None)
            if lat is not None and lon is not None:
                src.stations[sid] = Station(sid, str(loc.get("name") or raw_id), "FI", float(lat), float(lon), None, "FMI")


def fetch_fmi(start: date, end: date, *, log: Log = default_log, block_days: int = 31) -> SourceData:
    import update_fmi_finland_station_cache as fmi

    src = SourceData(FMI_KEY, "FMI Open Data", ("FI",), fmi.PUBLIC_URL, "FMI, CC BY 4.0", dict(FMI_WINDOWS))
    a = start
    while a <= end:
        b = min(end, a + timedelta(days=block_days - 1))
        raw = fmi.request_bytes({"starttime": fmi.iso_start(a), "endtime": fmi.iso_end(b),
                                 "parameters": f"{FMI_RR},{FMI_SD}", "timestep": 1440, "bbox": fmi.FINLAND_BBOX})
        parse_fmi(raw, src, start, end)
        log(f"FMI: {a} bis {b} | {len(src.stations)} Stationen")
        a = b + timedelta(days=1)
    return src


# =========================================================================== Register
FETCHERS: Dict[str, Callable[..., SourceData]] = {
    DWD_KEY: fetch_dwd,
    GSA_KEY: fetch_geosphere,
    SMHI_KEY: fetch_smhi,
    FMI_KEY: fetch_fmi,
}

# Geplante Quellen: erscheinen auf der Seite ausdrücklich als „geplant“, nie durch eine andere Quelle ersetzt.
PLANNED = [
    {"key": "meteoswiss", "label": "MeteoSchweiz", "countries": ["CH"]},
    {"key": "frost", "label": "MET Norway Frost", "countries": ["NO"]},
    {"key": "meteofrance", "label": "Météo-France", "countries": ["FR"]},
    {"key": "dmi", "label": "DMI", "countries": ["DK"]},
]
