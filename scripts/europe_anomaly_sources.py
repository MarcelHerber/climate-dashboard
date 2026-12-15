#!/usr/bin/env python3
"""Quellen des Europa-Anomalie- und Rekordmonitors (Stufen A, B1, B2.x und C).

Grundidee
---------
Die vorhandenen nationalen Adapter bleiben unverändert. Zur Laufzeit wird in ihre Parse-/Consume-Funktionen
ein Hook eingehängt, der jeden Tageswert zusätzlich in eine kompakte Stationsreihe (``Series``) schreibt.
Die Reihe liegt im selben Zwischenstand wie die Rekorddaten des Adapters (Station-Dict bzw. Teil-Zustand).
Damit gilt automatisch dieselbe Fortsetzbarkeit wie beim Adapter: Checkpoints, Einzeldatei-Caches und
Blockcaches enthalten die Reihe mit. Erst am Ende entsteht daraus der Engine-Stand
(Klimamittel, Rekorde, Messjahre).

* Qualitätsregeln: Die Hooks rufen zuerst die Originalfunktion auf und verwenden für die Wiederholung der
  Zeilenschleife ausschließlich Hilfsfunktionen und Grenzwerte des Adapters. Es gibt keine eigenen Prüfregeln.
* Eigener Cache: Alles liegt unter ``<cache-dir>/adapters_h<N>`` und ``<cache-dir>/engines``. Die Caches des
  bestehenden Europa-Rekord-Workflows werden weder gelesen noch verändert (Ausnahme: ``--chmi-cache-dir``,
  nur lesend, weil der CHMI-Cache bereits die vollständigen Tagesreihen enthält).
* Keine stillen Quellenwechsel: Fällt eine Quelle aus oder ist ihre Baseline noch im Aufbau, bleibt sie mit
  Status und Meldung in der Ergebnisliste. Ihre Stationen werden nicht durch GHCN oder eine andere Quelle ersetzt.
"""
from __future__ import annotations

import calendar
import contextlib
import csv
import datetime as dt
import gzip
import importlib
import io
import json
import math
import os
import pickle
import re
import sys
import threading
import time
import zipfile
from array import array
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

import europe_climate_engine as E
import update_europe_station_records as core

HOOK_VERSION = 1                                  # bei Änderung der Erfassung hochzählen (neuer Cache-Ordner)
BELGIUM_NORMALS_FROM_YEAR = 2000                  # ohne Uccle: vorher SYNOP-Fenstermaxima/-minima, inhomogen zu AWS
BELGIUM_UCCLE_CODE = "6447"
MIN_CAPTURE_SHARE = 0.9                           # so viele Stationen mit Rekorddaten müssen auch eine Reihe haben

# Länder mit eigener nationaler Quelle, deren GHCN-Stationen daher nicht in "GHCN Rest-Europa" auftauchen.
# (identisch zur Ausschlussliste des bestehenden Europa-Rekord-Skripts; GM/FR/SP schließt der Core selbst aus)
GHCN_EXCLUDED_CODES = {"AU", "PL", "NL", "NO", "DA", "SW", "BE", "SZ", "FI", "EZ", "HU", "EI", "EN", "SI"}


def default_log(message: str) -> None:
    print(message, flush=True)


# =========================================================================== Ergebnis-Typen
class BaselineIncomplete(RuntimeError):
    """Die historische Baseline ist noch im Aufbau (Laufzeitlimit, fehlende Teile). Nächster Lauf setzt fort."""


@dataclass
class SourceResult:
    key: str
    label: str
    stage: str
    countries: Tuple[str, ...]
    status: str = "planned"                       # ok | failed | building | planned
    message: str = ""
    stations: Dict[str, Any] = field(default_factory=dict)      # sid -> core.StationMeta
    engines: Dict[str, dict] = field(default_factory=dict)      # sid -> finaler Engine-Stand
    current: Dict[str, dict] = field(default_factory=dict)      # sid -> {"TMAX": {mmdd: (wert, datum)}, "TMIN": {...}}
    notes: List[str] = field(default_factory=list)
    # Nur bei einem Abrufausfall gesetzt: Die Quelle zeigt ihren letzten gültigen Stand (hold_last_valid), Status bleibt "ok".
    # {"reason": Fehlermeldung des heutigen Abrufs, "last_success_at": Zeitpunkt des letzten erfolgreichen Abrufs,
    #  "latest_date": jüngster Messtag des übernommenen Stands}
    stale: Optional[dict] = None


@dataclass
class Ctx:
    year: int
    cache_dir: Path
    workers: int = 6
    force: frozenset = frozenset()
    max_runtime_minutes: float = 150.0
    chmi_cache_dir: Optional[Path] = None
    baseline_only: bool = False
    log: Callable[[str], None] = default_log
    # Stufe C: GHCN-Ländercodes (FIPS), deren nationale Quelle nach erfolgreicher Prüfung freigegeben ist.
    # Nur diese Länder werden aus "GHCN Rest-Europa" herausgenommen; alle anderen Stufe-C-Quellen laufen im Prüfmodus.
    ghcn_handover: frozenset = frozenset()
    shadow: List["SourceResult"] = field(default_factory=list)   # Ergebnisse des Prüfmodus (werden nicht exportiert)
    stage_c_report: Optional[dict] = None
    _ghcn_all: Optional[dict] = None
    incremental_current: bool = False

    @property
    def cutoff(self) -> int:
        return self.year - 1

    @property
    def adapters_dir(self) -> Path:
        # Ordner trägt die Hook-Version: Nach einer Änderung der Erfassung werden keine Zwischenstände ohne Reihen wiederverwendet.
        return self.cache_dir / f"adapters_h{HOOK_VERSION}"

    @property
    def engines_dir(self) -> Path:
        return self.cache_dir / "engines"

    def forced(self, key: str) -> bool:
        return "all" in self.force or key in self.force

    def ghcn_all(self) -> Dict[str, Any]:
        """GHCN-Stationsverzeichnis (alle europäischen Codes), einmal je Lauf geladen."""
        if self._ghcn_all is None:
            countries = core.parse_countries(core.read_url_text(core.COUNTRIES_URL))
            self._ghcn_all = core.parse_ghcn_stations(core.read_url_text(core.STATIONS_URL), countries)
        return self._ghcn_all


# =========================================================================== Hook-Verwaltung
_ORIG: Dict[Tuple[str, str], Tuple[Any, Any]] = {}
_TLS = threading.local()


def _patch(module: Any, name: str, replacement: Callable) -> None:
    key = (module.__name__, name)
    if key in _ORIG:
        return
    _ORIG[key] = (module, getattr(module, name))
    setattr(module, name, replacement)


def _orig(module: Any, name: str) -> Callable:
    return _ORIG[(module.__name__, name)][1]


def uninstall_hooks() -> None:
    for (_mod, _name), (module, original) in list(_ORIG.items()):
        setattr(module, _name, original)
    _ORIG.clear()


def _tenths(value: Any, decimals: Optional[int] = None) -> Optional[int]:
    """°C -> Zehntelgrad. decimals: Rundung, die der Adapter vor dem Speichern anwendet (damit identisch zu seinen Rekorden)."""
    if value is None:
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    if decimals is not None:
        number = round(number, decimals)
    return int(round(number * 10.0))


def _merge_pk(target: dict, incoming: dict) -> None:
    for sid, state in incoming.items():
        pk = state.get("_pk") if isinstance(state, dict) else None
        if pk is None or sid not in target:
            continue
        dst = target[sid]
        have = dst.get("_pk")
        if have is None:
            dst["_pk"] = pk.copy()
        else:
            have.merge(pk)


def _carry_pk(partial: dict, out: dict) -> None:
    for sid, state in partial.items():
        pk = state.get("_pk") if isinstance(state, dict) else None
        if pk is not None and sid in out:
            out[sid]["_pk"] = pk


# =========================================================================== Reihen aus Rohdaten (reine Funktionen)
def series_from_dly(data: bytes, cutoff_year: int) -> Optional[E.Series]:
    """GHCN-Daily .dly: nur TMAX/TMIN mit leerem Qualitätsflag (wie ``core.parse_dly_station``)."""
    ser = E.Series()
    for raw in io.BytesIO(data):
        line = raw.decode("ascii", errors="ignore")
        if len(line) < 21:
            continue
        try:
            year = int(line[11:15])
            month = int(line[15:17])
        except ValueError:
            continue
        if year > cutoff_year:
            continue
        element = line[17:21]
        if element not in ("TMAX", "TMIN"):
            continue
        try:
            max_day = calendar.monthrange(year, month)[1]
        except (ValueError, calendar.IllegalMonthError):
            continue
        for day in range(1, max_day + 1):
            pos = 21 + (day - 1) * 8
            if pos + 8 > len(line):
                break
            try:
                value = int(line[pos:pos + 5])
            except ValueError:
                continue
            if value == -9999 or line[pos + 6:pos + 7].strip():
                continue
            if element == "TMAX":
                ser.add(year, month, day, value, None)
            else:
                ser.add(year, month, day, None, value)
    return ser if ser.y else None


def series_from_dwd_zip(data: bytes, cutoff_year: Optional[int]) -> Optional[E.Series]:
    """DWD KL-Produkt: TXK/TNK (wie ``core.parse_dwd_product_bytes``)."""
    ser = E.Series()
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        candidates = [n for n in zf.namelist() if re.search(r"produkt_klima_tag_.*\.txt$", n, re.I)]
        if not candidates:
            candidates = [n for n in zf.namelist() if n.lower().endswith(".txt") and "produkt" in n.lower()]
        for member in candidates:
            with zf.open(member) as raw:
                text = io.TextIOWrapper(raw, encoding="latin-1", errors="replace", newline="")
                header = text.readline()
                if not header:
                    continue
                names = [h.strip() for h in header.rstrip("\r\n").split(";")]
                if "MESS_DATUM" not in names or ("TXK" not in names and "TNK" not in names):
                    continue
                i_date = names.index("MESS_DATUM")
                i_tx = names.index("TXK") if "TXK" in names else -1
                i_tn = names.index("TNK") if "TNK" in names else -1
                for line in text:
                    parts = line.rstrip("\r\n").split(";")
                    if i_date >= len(parts):
                        continue
                    ds = parts[i_date].strip()
                    if len(ds) != 8 or not ds.isdigit():
                        continue
                    year = int(ds[:4])
                    if cutoff_year is not None and year > cutoff_year:
                        continue
                    try:
                        dt.date(year, int(ds[4:6]), int(ds[6:8]))
                    except ValueError:
                        continue
                    tx = core.dwd_float_to_tenths(parts[i_tx]) if 0 <= i_tx < len(parts) else None
                    tn = core.dwd_float_to_tenths(parts[i_tn]) if 0 <= i_tn < len(parts) else None
                    ser.add(year, int(ds[4:6]), int(ds[6:8]), tx, tn)
    return ser if ser.y else None


def series_from_mf_gz(data: bytes, cutoff_year: Optional[int]) -> Dict[str, E.Series]:
    """Météo-France Q_*_RR-T-Vent.csv.gz: TX/TN mit Qualitätscodes 0/1/9/leer (wie ``core.parse_mf_stream``)."""
    out: Dict[str, E.Series] = {}
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as gz:
        text = io.TextIOWrapper(gz, encoding="utf-8-sig", errors="replace", newline="")
        reader = csv.reader(text, delimiter=";")
        header = next(reader, None)
        if not header:
            return out
        fmap = {str(k).strip().upper(): i for i, k in enumerate(header)}
        if "NUM_POSTE" not in fmap or "AAAAMMJJ" not in fmap or not ({"TX", "TN"} & set(fmap)):
            return out                                   # der Core meldet diesen Fall selbst als Fehler
        i_id, i_date = fmap["NUM_POSTE"], fmap["AAAAMMJJ"]
        i_lat, i_lon = fmap.get("LAT"), fmap.get("LON")
        i_tx, i_qtx, i_tn, i_qtn = fmap.get("TX"), fmap.get("QTX"), fmap.get("TN"), fmap.get("QTN")

        def cell(row: list, idx: Optional[int]) -> str:
            return row[idx] if idx is not None and idx < len(row) else ""

        for row in reader:
            sid = core.mf_station_id(cell(row, i_id))
            ds = str(cell(row, i_date)).strip().replace(".0", "")
            if not sid or len(ds) != 8 or not ds.isdigit():
                continue
            year = int(ds[:4])
            if cutoff_year is not None and year > cutoff_year:
                continue
            try:
                dt.date(year, int(ds[4:6]), int(ds[6:8]))
            except ValueError:
                continue
            lat = core.mf_float(cell(row, i_lat)) if i_lat is not None else None
            lon = core.mf_float(cell(row, i_lon)) if i_lon is not None else None
            if lat is None or lon is None or not (core.LAT_MIN <= lat <= core.LAT_MAX and core.LON_MIN <= lon <= core.LON_MAX):
                continue
            tx = tn = None
            if i_tx is not None:
                v = core.mf_temp_to_tenths(cell(row, i_tx))
                if v is not None and core.mf_quality_ok(cell(row, i_qtx) if i_qtx is not None else ""):
                    tx = v
            if i_tn is not None:
                v = core.mf_temp_to_tenths(cell(row, i_tn))
                if v is not None and core.mf_quality_ok(cell(row, i_qtn) if i_qtn is not None else ""):
                    tn = v
            if tx is None and tn is None:
                continue
            ser = out.get(sid)
            if ser is None:
                ser = out[sid] = E.Series()
            ser.add(year, int(ds[4:6]), int(ds[6:8]), tx, tn)
    return out


def series_from_austria_payload(payload: dict, pmax: str, pmin: str, cutoff_year: Optional[int], mod: Any) -> Dict[str, E.Series]:
    """GeoSphere Austria klima-v2-1d (wie ``parse_feature_collection`` im historischen Modus)."""
    out: Dict[str, E.Series] = {}
    timestamps = payload.get("timestamps") or payload.get("time") or []
    dates = [mod.parse_timestamp(x) for x in timestamps]
    features = payload.get("features") or []
    for feat in features:
        if not isinstance(feat, dict):
            continue
        props = feat.get("properties") if isinstance(feat.get("properties"), dict) else feat
        raw_id = mod.feature_station_raw_id(props)
        if not raw_id:
            continue
        sid = f"GSA:{raw_id}"
        params = props.get("parameters") if isinstance(props.get("parameters"), dict) else {}
        for parameter_name, element in ((pmax, "TMAX"), (pmin, "TMIN")):
            block = params.get(parameter_name)
            if block is None:
                for k, v in params.items():
                    if str(k).lower() == parameter_name.lower():
                        block = v
                        break
            if isinstance(block, dict):
                values = block.get("data") or block.get("values") or []
            elif isinstance(block, list):
                values = block
            else:
                values = []
            for date_obj, raw_value in zip(dates, values):
                if date_obj is None:
                    continue
                if cutoff_year is not None and date_obj.year > cutoff_year:
                    continue
                value = mod.temp_to_tenths(raw_value)
                if value is None:
                    continue
                ser = out.get(sid)
                if ser is None:
                    ser = out[sid] = E.Series()
                if element == "TMAX":
                    ser.add(date_obj.year, date_obj.month, date_obj.day, value, None)
                else:
                    ser.add(date_obj.year, date_obj.month, date_obj.day, None, value)
    return out


def series_from_imgw_members(raw_members: Iterable[bytes], schema: dict, cutoff_year: Optional[int], mod: Any) -> Dict[str, E.Series]:
    """IMGW k_d-CSV (wie ``parse_zip`` im historischen Modus). raw_members sind die bereits gelesenen CSV-Bytes."""
    out: Dict[str, E.Series] = {}
    indexes = [schema[key] for key in ("station", "name", "year", "month", "day", "tmax", "tmin")]
    max_index = max(index for index in indexes if index is not None)
    for raw_member in raw_members:
        text = mod.decode_polish(raw_member)
        delimiter = mod.detect_delimiter(text)
        for row in csv.reader(io.StringIO(text), delimiter=delimiter):
            if len(row) <= max_index:
                continue
            raw = row[schema["station"]].strip().replace(".0", "")
            if not raw:
                continue
            try:
                year = int(float(row[schema["year"]]))
                month = int(float(row[schema["month"]]))
                day = int(float(row[schema["day"]]))
                dt.date(year, month, day)
            except (ValueError, TypeError):
                continue
            if cutoff_year is not None and year > cutoff_year:
                continue
            tx = mod.temp_tenths(row[schema["tmax"]])
            tn = mod.temp_tenths(row[schema["tmin"]])
            if tx is None and tn is None:
                continue
            sid = f"IMGW:{raw}"
            ser = out.get(sid)
            if ser is None:
                ser = out[sid] = E.Series()
            ser.add(year, month, day, tx, tn)
    return out


def series_from_chmi_packed(record: dict, missing: int) -> Optional[E.Series]:
    """CHMI-Cache: ``ordinals`` (Tagesnummern), ``tmax_tenths``, ``tmin_tenths``; MISSING_I16 = fehlend."""
    ser = E.Series()
    for ordv, tx_raw, tn_raw in zip(record.get("ordinals", []), record.get("tmax_tenths", []), record.get("tmin_tenths", [])):
        try:
            day = dt.date.fromordinal(int(ordv))
        except (TypeError, ValueError, OverflowError):
            continue
        tx = tn = None
        try:
            v = int(tx_raw)
            tx = None if v == missing else v
        except (TypeError, ValueError):
            pass
        try:
            v = int(tn_raw)
            tn = None if v == missing else v
        except (TypeError, ValueError):
            pass
        ser.add(day.year, day.month, day.day, tx, tn)
    return ser if ser.y else None


# =========================================================================== Hooks: Core (DWD, GHCN, Météo-France)
def install_core_hooks() -> None:
    def parse_dwd(data: bytes, cutoff_year=None, exact_year=None) -> dict:
        state = _orig(core, "parse_dwd_product_bytes")(data, cutoff_year=cutoff_year, exact_year=exact_year)
        if exact_year is None:
            ser = series_from_dwd_zip(data, cutoff_year)
            if ser is not None:
                state["_pk"] = ser
        return state

    def parse_dly(stream, cutoff_year: int) -> dict:
        data = stream.read()
        state = _orig(core, "parse_dly_station")(io.BytesIO(data), cutoff_year)
        ser = series_from_dly(data, cutoff_year)
        if ser is not None:
            state["_pk"] = ser
        return state

    def parse_mf(fileobj, *, cutoff_year=None, exact_year=None):
        orig = _orig(core, "parse_mf_stream")
        if exact_year is not None:
            return orig(fileobj, cutoff_year=cutoff_year, exact_year=exact_year)
        data = fileobj.read()
        partial, current, metas = orig(io.BytesIO(data), cutoff_year=cutoff_year, exact_year=None)
        for sid, ser in series_from_mf_gz(data, cutoff_year).items():
            if sid in partial:
                partial[sid]["_pk"] = ser
        return partial, current, metas

    def merge_mf(target: dict, incoming: dict) -> None:
        _orig(core, "merge_mf_partial")(target, incoming)
        _merge_pk(target, incoming)

    def finalize_mf(partial: dict) -> dict:
        out = _orig(core, "finalize_mf_states")(partial)
        _carry_pk(partial, out)
        return out

    _patch(core, "parse_dwd_product_bytes", parse_dwd)
    _patch(core, "parse_dly_station", parse_dly)
    _patch(core, "parse_mf_stream", parse_mf)
    _patch(core, "merge_mf_partial", merge_mf)
    _patch(core, "finalize_mf_states", finalize_mf)


# =========================================================================== Hooks: Adapter-Module
def install_austria_hooks(mod: Any) -> None:
    def parse_fc(payload, pmax, pmin, cutoff_year=None, exact_year=None):
        partial, current = _orig(mod, "parse_feature_collection")(payload, pmax, pmin, cutoff_year, exact_year)
        if exact_year is None:
            for sid, ser in series_from_austria_payload(payload, pmax, pmin, cutoff_year, mod).items():
                if sid in partial:
                    partial[sid]["_pk"] = ser
        return partial, current

    def merge(target: dict, incoming: dict) -> None:
        _orig(mod, "merge_partial_states")(target, incoming)
        _merge_pk(target, incoming)

    def finalize(partial: dict) -> dict:
        out = _orig(mod, "finalize_partial_states")(partial)
        _carry_pk(partial, out)
        return out

    _patch(mod, "parse_feature_collection", parse_fc)
    _patch(mod, "merge_partial_states", merge)
    _patch(mod, "finalize_partial_states", finalize)


def install_poland_hooks(mod: Any) -> None:
    def read_member(archive_bytes, zf, member, schema):
        raw = _orig(mod, "_read_zip_member_with_crc_fallback")(archive_bytes, zf, member, schema)
        capture = getattr(_TLS, "imgw_capture", None)
        if capture is not None:
            capture.append(raw)
        return raw

    def parse_zip(data, schema, *, cutoff_year=None, exact_year=None):
        orig = _orig(mod, "parse_zip")
        if exact_year is not None:
            return orig(data, schema, cutoff_year=cutoff_year, exact_year=exact_year)
        _TLS.imgw_capture = []
        try:
            partial, current, names = orig(data, schema, cutoff_year=cutoff_year, exact_year=None)
            raws = _TLS.imgw_capture
        finally:
            _TLS.imgw_capture = None
        for sid, ser in series_from_imgw_members(raws, schema, cutoff_year, mod).items():
            if sid in partial:
                partial[sid]["_pk"] = ser
        return partial, current, names

    def merge(target: dict, incoming: dict) -> None:
        _orig(mod, "merge_partial_states")(target, incoming)
        _merge_pk(target, incoming)

    def finalize(partial: dict) -> dict:
        out = _orig(mod, "finalize_partial_states")(partial)
        _carry_pk(partial, out)
        return out

    _patch(mod, "_read_zip_member_with_crc_fallback", read_member)
    _patch(mod, "parse_zip", parse_zip)
    _patch(mod, "merge_partial_states", merge)
    _patch(mod, "finalize_partial_states", finalize)


def _attach(rec: dict, year: int, month: int, day: int, tx: Optional[int], tn: Optional[int]) -> None:
    ser = rec.get("_pk")
    if ser is None:
        ser = rec["_pk"] = E.Series()
    ser.add(year, month, day, tx, tn)


def install_aemet_hooks(mod: Any) -> None:
    def consume(payload, *, window_start, window_end, inventory, records):
        result = _orig(mod, "consume_daily_payload")(
            payload, window_start=window_start, window_end=window_end, inventory=inventory, records=records)
        rows = payload
        if isinstance(rows, dict):
            rows = rows["datos"] if isinstance(rows.get("datos"), list) else [rows]
        for raw in rows:
            if not isinstance(raw, dict):
                continue
            sid = str(raw.get("indicativo", "")).strip()
            day_text = str(raw.get("fecha", "")).strip()[:10]
            if not sid or len(day_text) != 10 or sid not in records:
                continue
            try:
                day = dt.date.fromisoformat(day_text)
            except ValueError:
                continue
            tx = _tenths(mod.parse_number(raw.get("tmax")), 1)
            tn = _tenths(mod.parse_number(raw.get("tmin")), 1)
            if tx is None and tn is None:
                continue
            _attach(records[sid], day.year, day.month, day.day, tx, tn)
        return result

    _patch(mod, "consume_daily_payload", consume)


def install_knmi_hooks(mod: Any) -> None:
    def consume(records, rows):
        n = _orig(mod, "consume_rows")(records, rows)
        for station_id, d, tn, tx in rows:
            rec = records.get(station_id)
            if rec is not None:
                _attach(rec, d.year, d.month, d.day, _tenths(tx, 1), _tenths(tn, 1))
        return n

    _patch(mod, "consume_rows", consume)


def install_belgium_hooks(mod: Any) -> None:
    def consume(records, sid, d, tmin, tmax, provenance):
        used = _orig(mod, "consume_day")(records, sid, d, tmin, tmax, provenance)
        if used:
            _attach(records[sid], d.year, d.month, d.day, _tenths(tmax, 2), _tenths(tmin, 2))
        return used

    _patch(mod, "consume_day", consume)


def install_swiss_hooks(mod: Any) -> None:
    def consume(rec, d, tmin, tmax):
        used = _orig(mod, "consume_day")(rec, d, tmin, tmax)
        if used:
            _attach(rec, d.year, d.month, d.day, _tenths(tmax), _tenths(tmin))
        return used

    _patch(mod, "consume_day", consume)


def install_frost_hooks(mod: Any) -> None:
    """Norwegen: consume_rows(records, rows) mit rows = (Station, Datum, Tmin, Tmax); der Adapter speichert round(x, 1)."""
    def consume(records, rows):
        n = _orig(mod, "consume_rows")(records, rows)
        for station_id, d, tn, tx in rows:
            rec = records.get(station_id)
            if rec is not None and (tn is not None or tx is not None):
                _attach(rec, d.year, d.month, d.day, _tenths(tx, 1), _tenths(tn, 1))
        return n

    _patch(mod, "consume_rows", consume)


def install_dmi_hooks(mod: Any) -> None:
    """Dänemark: consume_row(records, Station, Datum, Tmin, Tmax, provenance=...) für Jahrbücher, GHCN-Brücke und climateData."""
    def consume(records, station_id, d, tmin, tmax, *, provenance):
        used = _orig(mod, "consume_row")(records, station_id, d, tmin, tmax, provenance=provenance)
        if used:
            _attach(records[station_id], d.year, d.month, d.day, _tenths(tmax, 1), _tenths(tmin, 1))
        return used

    _patch(mod, "consume_row", consume)


def install_smhi_hooks(mod: Any) -> None:
    """Schweden: consume_day(records, Station, Datum, Tmin, Tmax); nach dem Qualitätsfilter des Adapters (nur G)."""
    def consume(records, sid, d, tmin, tmax):
        used = _orig(mod, "consume_day")(records, sid, d, tmin, tmax)
        if used:
            _attach(records[sid], d.year, d.month, d.day, _tenths(tmax, 1), _tenths(tmin, 1))
        return used

    _patch(mod, "consume_day", consume)


def install_rec_day_hooks(mod: Any) -> None:
    """Adapter mit consume_day(rec, Datum, Tmin, Tmax) ohne Vorrundung (FMI, Estland, Slowenien, Irland), nach der
    Plausibilitätsprüfung des jeweiligen Adapters. Irland ruft die Funktion aus Worker-Threads auf einem lokalen Datensatz auf."""
    def consume(rec, d, tmin, tmax):
        used = _orig(mod, "consume_day")(rec, d, tmin, tmax)
        if used:
            _attach(rec, d.year, d.month, d.day, _tenths(tmax), _tenths(tmin))
        return used

    _patch(mod, "consume_day", consume)


install_fmi_hooks = install_rec_day_hooks


def install_hungary_hooks(mod: Any) -> None:
    """Ungarn: consume_day(rec, Datum, Tmin, Tmax, provenance) für die zehn Original-Langreihen und die HABP-Stationen."""
    def consume(rec, d, tmin, tmax, provenance):
        used = _orig(mod, "consume_day")(rec, d, tmin, tmax, provenance)
        if used:
            _attach(rec, d.year, d.month, d.day, _tenths(tmax), _tenths(tmin))
        return used

    _patch(mod, "consume_day", consume)


# =========================================================================== Engine-Cache je Quelle
def _atomic_pickle(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(tmp, "wb", compresslevel=5) as handle:
        pickle.dump(obj, handle, protocol=pickle.HIGHEST_PROTOCOL)
    tmp.replace(path)


def _load_pickle(path: Path) -> Any:
    with gzip.open(path, "rb") as handle:
        return pickle.load(handle)


def engine_cache_path(ctx: Ctx, key: str, cutoff: Optional[int] = None) -> Path:
    cutoff = ctx.cutoff if cutoff is None else cutoff
    return ctx.engines_dir / f"{key}_through_{cutoff}_e{E.ENGINE_VERSION}_h{HOOK_VERSION}.pkl.gz"


def read_engine_cache(ctx: Ctx, key: str, cutoff: int) -> Optional[dict]:
    """Engine-Cache eines bestimmten Stichtags, ohne --force-baseline zu beachten (für den Jahresabschluss)."""
    path = engine_cache_path(ctx, key, cutoff)
    if not path.exists():
        return None
    try:
        payload = _load_pickle(path)
    except Exception as exc:
        ctx.log(f"{key}: Engine-Cache {path.name} unlesbar ({exc}).")
        return None
    if (payload.get("engine_version") != E.ENGINE_VERSION or payload.get("hook_version") != HOOK_VERSION
            or payload.get("cutoff_year") != cutoff or not payload.get("engines")):
        return None
    return payload


def load_engine_cache(ctx: Ctx, key: str) -> Optional[dict]:
    if ctx.forced(key):
        return None
    return read_engine_cache(ctx, key, ctx.cutoff)


def building_marker_path(ctx: Ctx, key: str, cutoff: int) -> Path:
    return ctx.engines_dir / f"{key}_building_through_{cutoff}.json"


def save_engine_cache(ctx: Ctx, key: str, engines: dict, stations: dict, notes: List[str],
                      closing: Optional[dict] = None) -> None:
    payload = {
        "engine_version": E.ENGINE_VERSION, "hook_version": HOOK_VERSION, "cutoff_year": ctx.cutoff,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(), "engines": engines,
        "stations": stations, "notes": notes,
    }
    if closing:
        payload["closing"] = closing
    _atomic_pickle(engine_cache_path(ctx, key), payload)
    building_marker_path(ctx, key, ctx.cutoff).unlink(missing_ok=True)


def _check_capture(label: str, with_records: int, with_series: int) -> None:
    if with_records and with_series < MIN_CAPTURE_SHARE * with_records:
        raise RuntimeError(
            f"{label}: Nur {with_series} von {with_records} Stationen haben eine Tageswertreihe. Die Baseline wurde vermutlich "
            "ohne Erfassung gebaut (alter Cache?). Mit --force-baseline neu aufbauen.")


def _engines_from_holders(label: str, holders: Dict[str, dict], sid_of: Callable[[str], str],
                          normals_from: Callable[[str], Optional[int]] = lambda raw: None) -> Dict[str, dict]:
    """holders: raw_id -> Dict mit '_pk'. Der Holder gibt die Reihe frei, sobald der Engine-Stand berechnet ist."""
    engines: Dict[str, dict] = {}
    for raw_id in list(holders):
        holder = holders[raw_id]
        ser = holder.pop("_pk", None) if isinstance(holder, dict) else None
        if ser is None:
            continue
        final = ser.to_final(normals_from(raw_id))
        if final is not None:
            engines[sid_of(raw_id)] = final
    _check_capture(label, len(holders), len(engines))
    return engines


# =========================================================================== Quellen
def _import(name: str) -> Any:
    return importlib.import_module(name)


def _allsrc() -> Any:
    """Stationsmetadaten-Konverter des bestehenden Europa-Skripts (gleiche Namen, Koordinaten, Länder)."""
    return _import("update_europe_station_records_all_sources")


def _finish(res: SourceResult, ctx: Ctx, engines: dict, stations: dict, current: dict, notes: List[str]) -> SourceResult:
    res.engines, res.stations, res.current, res.notes = engines, stations, current, notes
    res.status = "ok"
    res.message = (f"{len(stations)} Stationen, {len(engines)} mit Tageswertreihe, "
                   f"{len(current)} mit Daten für {ctx.year}")
    return res


def _status_summary(mod: Any, ctx: Ctx) -> str:
    try:
        data = json.loads(mod.status_path(ctx.adapters_dir, ctx.cutoff).read_text(encoding="utf-8"))
    except Exception:
        return ""
    parts = []
    for key, label in (("processed_windows", "Fenster"), ("processed_years", "Jahre"), ("stage", "Stufe"),
                       ("station_count", "Stationsreihen")):
        if data.get(key) is not None:
            parts.append(f"{label} {data[key]}" + (f"/{data['total_windows']}" if key == "processed_windows" and data.get("total_windows") else "")
                         + (f"/{data['total_years']}" if key == "processed_years" and data.get("total_years") else ""))
    return " | ".join(parts)


# ---- Deutschland (DWD CDC)
def run_dwd(ctx: Ctx, res: SourceResult) -> SourceResult:
    stations_text = core.decode_text_smart(core.read_url_bytes(core.DWD_STATIONS_URL))
    stations = core.parse_dwd_stations(stations_text)
    if not stations:
        raise RuntimeError("Keine DWD-KL-Stationsmetadaten gefunden.")
    cached = load_engine_cache(ctx, res.key)
    if cached:
        engines = cached["engines"]
    else:
        install_core_hooks()
        cache_file = ctx.adapters_dir / f"dwd_kl_baseline_through_{ctx.cutoff}_core{core.DWD_BASELINE_FORMAT_VERSION}_h{HOOK_VERSION}.pkl.gz"
        base = core.load_or_build_dwd_baseline(cache_file, stations, ctx.cutoff, ctx.forced(res.key), max(1, ctx.workers))
        engines = _engines_from_holders("DWD", base["states"], lambda raw: raw)
        save_engine_cache(ctx, res.key, engines, {}, [])
    if ctx.baseline_only:
        return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, {}, [])
    current = core.parse_current_dwd_year(ctx.year, stations, workers=max(4, ctx.workers))
    if not current:
        raise RuntimeError(f"Keine aktuellen DWD-KL-Daten für {ctx.year}.")
    notes = ["Tmean = (Tmax+Tmin)/2 aus DWD TXK/TNK, einheitlich zu allen anderen Ländern (nicht der offizielle DWD-TMK)."]
    return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, current, notes)


# ---- Frankreich (Météo-France)
def run_meteofrance(ctx: Ctx, res: SourceResult) -> SourceResult:
    cached = load_engine_cache(ctx, res.key)
    stations: Dict[str, Any] = dict(cached["stations"]) if cached else {}
    if cached:
        engines = cached["engines"]
    else:
        install_core_hooks()
        cache_file = ctx.adapters_dir / f"meteofrance_baseline_through_{ctx.cutoff}_core{core.MF_BASELINE_FORMAT_VERSION}_h{HOOK_VERSION}.pkl.gz"
        base = core.load_or_build_mf_baseline(cache_file, ctx.cutoff, ctx.forced(res.key), max(1, ctx.workers))
        stations = dict(base.get("stations", {}))
        engines = _engines_from_holders("Météo-France", base["states"], lambda raw: raw)
        save_engine_cache(ctx, res.key, engines, stations, [])
    if ctx.baseline_only:
        return _finish(res, ctx, engines, stations, {}, [])
    current, cur_stations = core.parse_current_mf_year(ctx.year, workers=max(4, ctx.workers))
    if not current:
        raise RuntimeError(f"Keine aktuellen Météo-France-Daten für {ctx.year}.")
    stations.update(cur_stations)
    return _finish(res, ctx, engines, stations, current, [])


# ---- Rest-Europa (GHCN-Daily)
def ghcn_rest_stations(all_stations: Dict[str, Any], handover: Iterable[str] = ()) -> Dict[str, Any]:
    excluded = GHCN_EXCLUDED_CODES | set(handover)
    return {sid: meta for sid, meta in all_stations.items() if meta.country_code not in excluded}


def ghcn_rest_note(handover: Iterable[str]) -> str:
    """Hinweis im Index, welche Stufe-C-Länder GHCN noch liefert (ISO-Codes wie in den Quellenangaben)."""
    handed = set(handover)
    pending, done = set(), set()
    for spec in SPECS:
        if spec.stage == "C" and spec.ghcn_codes:
            (done if stage_c_live(spec, handed) else pending).update(spec.countries)
    pending.update(iso for fips, iso in STAGE_C_GHCN_ONLY if fips not in handed)
    parts = []
    if pending:
        parts.append(f"Enthält derzeit auch {', '.join(sorted(pending))} "
                     "(Stufe C ersetzt diese nach erfolgreicher Prüfung durch nationale Quellen).")
    if done:
        parts.append(f"An nationale Quellen übergeben: {', '.join(sorted(done))}.")
    return " ".join(parts)


def run_ghcn_rest(ctx: Ctx, res: SourceResult) -> SourceResult:
    stations = ghcn_rest_stations(ctx.ghcn_all(), ctx.ghcn_handover)
    if not stations:
        raise RuntimeError("Keine GHCN-Stationen für Rest-Europa gefunden.")
    cached = load_engine_cache(ctx, res.key)
    if cached:
        engines = cached["engines"]
    else:
        install_core_hooks()
        cache_file = ctx.adapters_dir / f"ghcn_rest_baseline_through_{ctx.cutoff}_core{core.GHCN_BASELINE_FORMAT_VERSION}_h{HOOK_VERSION}.pkl.gz"
        base = core.load_or_build_ghcn_baseline(cache_file, stations, ctx.cutoff, ctx.forced(res.key))
        states = {sid: st for sid, st in base["states"].items() if sid in stations}
        engines = _engines_from_holders("GHCN", states, lambda raw: raw)
        save_engine_cache(ctx, res.key, engines, {}, [])
    if ctx.baseline_only:
        return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, {}, [])
    current = core.parse_current_ghcn_year(ctx.year, stations)
    note = ghcn_rest_note(ctx.ghcn_handover)
    return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, current, [note] if note else [])


# ---- Tschechien (CHMI; der vorhandene Cache enthält die vollständigen Tagesreihen)
def run_chmi(ctx: Ctx, res: SourceResult) -> SourceResult:
    allsrc = _allsrc()
    chmi_hist = allsrc.chmi_hist
    chmi_cur = allsrc.chmi_current_mod
    cached = load_engine_cache(ctx, res.key)
    if cached:
        stations = dict(cached["stations"])
        engines = cached["engines"]
    else:
        if ctx.chmi_cache_dir:
            # Fremdes Verzeichnis (Cache des bestehenden Workflows): nur lesen, nie bauen oder erzwingen.
            base = chmi_hist.load_baseline(Path(ctx.chmi_cache_dir), ctx.cutoff)
        else:
            chmi_hist.build_baseline(ctx.adapters_dir, ctx.cutoff, force=ctx.forced(res.key), workers=max(1, ctx.workers))
            base = chmi_hist.load_baseline(ctx.adapters_dir, ctx.cutoff)
        stations = allsrc.chmi_inventory_to_meta(allsrc.chmi_payload_inventory(base))
        missing = int(getattr(chmi_hist, "MISSING_I16", -32768))
        engines = {}
        rec_count = 0
        for raw_id, record in base.get("stations", {}).items():
            if not isinstance(record, dict):
                continue
            rec_count += 1
            ser = series_from_chmi_packed(record, missing)
            final = ser.to_final() if ser is not None else None
            if final is not None:
                engines[f"CHMI:{raw_id}"] = final
        _check_capture("CHMI", rec_count, len(engines))
        save_engine_cache(ctx, res.key, engines, stations, [])
    if ctx.baseline_only:
        return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, {}, [])
    with history_fallback(ctx, res.key, ctx.year):
        chmi_cur.build_current(ctx.adapters_dir, ctx.year, workers=max(1, ctx.workers))
    cur_payload = chmi_cur.load_current(ctx.adapters_dir, ctx.year)
    stations.update(allsrc.chmi_inventory_to_meta(allsrc.chmi_payload_inventory({}, cur_payload)))
    current = allsrc.chmi_packed_to_core_current(cur_payload.get("stations", {}))
    if not current:
        raise RuntimeError(f"CHMI lieferte für {ctx.year} keine aktuellen Stationsdaten.")
    # CHMI can temporarily withdraw the preceding month's recent files during
    # monthly rollover. Recover only gaps from the identical national source.
    fresh_latest = _year_days(current, ctx.year)[1]
    kept, recovered_latest = restore_chmi_missing_months(ctx, current, stations)
    notes = []
    if kept:
        note = (f"ČHMÚ: {kept} bereits gespeicherte Messwerte aus vorübergehend fehlenden Monatsdateien "
                f"beibehalten (neuer Abruf bis {_stamp_iso(fresh_latest)}, übernommene Werte bis "
                f"{_stamp_iso(recovered_latest)}). Keine Schätzung oder Fremdquelle.")
        notes.append(note)
        ctx.log("::warning::" + note)
    return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, current, notes)


# ---- Österreich (GeoSphere Austria)
def run_geosphere(ctx: Ctx, res: SourceResult) -> SourceResult:
    austria = _import("update_geosphere_austria_station_cache")
    cached = load_engine_cache(ctx, res.key)
    if cached:
        stations = dict(cached["stations"])
        engines = cached["engines"]
    else:
        install_austria_hooks(austria)
        base = austria.load_or_build_baseline(ctx.adapters_dir, ctx.cutoff, force=ctx.forced(res.key))
        stations = dict(base.get("stations", {}))
        engines = _engines_from_holders("GeoSphere Austria", base["states"], lambda raw: raw)
        save_engine_cache(ctx, res.key, engines, stations, [])
    if ctx.baseline_only:
        return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, {}, [])
    current = austria.parse_current_year(ctx.year, stations)
    if not current:
        raise RuntimeError(f"GeoSphere Austria lieferte für {ctx.year} keine aktuellen Stationsdaten.")
    return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, current, [])


# ---- Polen (IMGW-PIB)
def run_imgw(ctx: Ctx, res: SourceResult) -> SourceResult:
    poland = _import("update_imgw_poland_station_cache")
    cached = load_engine_cache(ctx, res.key)
    if cached:
        stations = dict(cached["stations"])
        engines = cached["engines"]
    else:
        install_poland_hooks(poland)
        path = poland.baseline_path(ctx.adapters_dir, ctx.cutoff)
        if ctx.forced(res.key) or not path.exists():
            poland.build_baseline(current_year=ctx.year, cache_dir=ctx.adapters_dir, workers=max(1, ctx.workers),
                                  force=ctx.forced(res.key))
        if not path.exists():
            detail = ""
            status = ctx.adapters_dir / f"imgw_poland_status_through_{ctx.cutoff}.json"
            if status.exists():
                try:
                    s = json.loads(status.read_text(encoding="utf-8"))
                    detail = f" ({s.get('available', 0)}/{s.get('resource_count', 0)} Ressourcen verfügbar, {s.get('missing', 0)} fehlen)"
                except Exception:
                    pass
            raise BaselineIncomplete(f"IMGW-Polen-Baseline unvollständig{detail}; nächster Lauf setzt fort.")
        base = poland.load_baseline(ctx.adapters_dir, ctx.cutoff)
        stations = dict(base.get("stations", {}))
        engines = _engines_from_holders("IMGW Polen", base["states"], lambda raw: raw)
        save_engine_cache(ctx, res.key, engines, stations, [])
    if ctx.baseline_only:
        return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, {}, [])
    current, latest_month = poland.parse_current_year(ctx.year, stations, workers=max(4, ctx.workers))
    if not current:
        raise RuntimeError(f"IMGW lieferte für {ctx.year} keine aktuellen Stationsdaten.")
    notes = [f"IMGW veröffentlicht Tageswerte monatsweise; aktuell bis Monat {latest_month:02d}."] if latest_month else []
    return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, current, notes)


# ---- Spanien (AEMET OpenData)
def run_aemet(ctx: Ctx, res: SourceResult) -> SourceResult:
    api_key = os.environ.get("AEMET_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("AEMET_API_KEY fehlt.")
    aemet = _import("update_aemet_spain_station_cache")
    cur_mod = _import("update_aemet_spain_current")
    allsrc = _allsrc()
    cached = load_engine_cache(ctx, res.key)
    if cached:
        stations = dict(cached["stations"])
        engines = cached["engines"]
        inventory = {}
    else:
        install_aemet_hooks(aemet)
        progress = aemet.build_baseline(api_key=api_key, cutoff_year=ctx.cutoff, cache_dir=ctx.adapters_dir,
                                        force=ctx.forced(res.key), max_runtime_minutes=ctx.max_runtime_minutes)
        if not progress.get("complete"):
            raise BaselineIncomplete("AEMET-Baseline im Aufbau: " + (_status_summary(aemet, ctx) or "Fortschritt gespeichert")
                                     + "; nächster Lauf setzt fort.")
        base = aemet.load_baseline(ctx.adapters_dir, ctx.cutoff)
        inventory = dict(base.get("inventory", {}))
        stations = allsrc.aemet_inventory_to_meta(inventory)
        engines = _engines_from_holders("AEMET", base["records"], lambda raw: f"AEMET:{raw}")
        save_engine_cache(ctx, res.key, engines, stations, [])
    if ctx.baseline_only:
        return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, {}, [])
    uninstall_hooks()                                   # laufendes Jahr: unveränderte Adapter, keine Reihen-Erfassung
    with history_fallback(ctx, res.key, ctx.year):
        cur_path = cur_mod.build_current(api_key=api_key, year=ctx.year, cache_dir=ctx.adapters_dir, incremental=ctx.incremental_current)
    cur_payload = aemet._load_pickle_gz(cur_path)
    inventory = dict(inventory)
    inventory.update(cur_payload.get("inventory", {}))
    stations.update(allsrc.aemet_inventory_to_meta(inventory))
    current = allsrc.compact_records_to_core_current(cur_payload.get("records", {}), prefix="AEMET")
    if not current:
        raise RuntimeError(f"AEMET lieferte für {ctx.year} keine aktuellen Stationsdaten.")
    return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, current, [])


# ---- Niederlande (KNMI)
def run_knmi(ctx: Ctx, res: SourceResult) -> SourceResult:
    knmi = _import("update_knmi_netherlands_station_cache")
    cur_mod = _import("update_knmi_netherlands_current")
    allsrc = _allsrc()
    ghcn_nl = {sid: m for sid, m in ctx.ghcn_all().items() if m.country_code == "NL"}
    cached = load_engine_cache(ctx, res.key)
    inventory: dict = {}
    record_ids: set = set()
    if cached:
        stations = dict(cached["stations"])
        engines = cached["engines"]
    else:
        install_knmi_hooks(knmi)
        path = knmi.build_baseline(ctx.adapters_dir, ctx.cutoff, force=ctx.forced(res.key),
                                   max_runtime_minutes=ctx.max_runtime_minutes)
        if not knmi.valid_final_baseline(path, ctx.cutoff):
            raise BaselineIncomplete("KNMI-Baseline im Aufbau: " + (_status_summary(knmi, ctx) or "Fortschritt gespeichert")
                                     + "; nächster Lauf setzt fort.")
        base = knmi.load_pickle_gzip(path)
        inventory = dict(base.get("inventory", {}))
        record_ids = set(str(x) for x in base.get("records", {}))
        stations = allsrc.knmi_inventory_to_meta(inventory, record_ids=record_ids, ghcn_nl_stations=ghcn_nl)
        engines = _engines_from_holders("KNMI", base["records"], lambda raw: f"KNMI:{raw}")
        save_engine_cache(ctx, res.key, engines, stations, [])
    if ctx.baseline_only:
        return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, {}, [])
    uninstall_hooks()                                   # laufendes Jahr: unveränderte Adapter, keine Reihen-Erfassung
    with history_fallback(ctx, res.key, ctx.year):
        cur_path = cur_mod.build_current(ctx.adapters_dir, ctx.year)
    cur_payload = knmi.load_pickle_gzip(cur_path)
    inventory.update(cur_payload.get("inventory", {}))
    record_ids.update(str(x) for x in cur_payload.get("records", {}))
    stations.update(allsrc.knmi_inventory_to_meta(inventory, record_ids=record_ids, ghcn_nl_stations=ghcn_nl))
    current = allsrc.compact_records_to_core_current(cur_payload.get("records", {}), prefix="KNMI")
    if not current:
        raise RuntimeError(f"KNMI lieferte für {ctx.year} keine aktuellen Stationsdaten.")
    return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, current, [])


# ---- Belgien (KMI/RMI; Uccle = GHCN-Brücke vor 2000, übrige = SYNOP 1952-1999, ab 2000 AWS)
def run_belgium(ctx: Ctx, res: SourceResult) -> SourceResult:
    belgium = _import("update_rmi_belgium_station_cache")
    cur_mod = _import("update_rmi_belgium_current")
    allsrc = _allsrc()
    uccle = str(getattr(belgium, "UCCLE_CODE", BELGIUM_UCCLE_CODE))
    cached = load_engine_cache(ctx, res.key)
    inventory: dict = {}
    if cached:
        stations = dict(cached["stations"])
        engines = cached["engines"]
    else:
        install_belgium_hooks(belgium)
        path = belgium.build_baseline(ctx.adapters_dir, ctx.cutoff, force=ctx.forced(res.key),
                                      max_runtime_minutes=ctx.max_runtime_minutes)
        if not belgium.valid_final(path, ctx.cutoff):
            raise BaselineIncomplete("KMI/RMI-Baseline im Aufbau: " + (_status_summary(belgium, ctx) or "Fortschritt gespeichert")
                                     + "; nächster Lauf setzt fort.")
        base = belgium.load_baseline(ctx.adapters_dir, ctx.cutoff)
        inventory = dict(base.get("inventory", {}))
        stations = allsrc.belgium_inventory_to_meta(inventory)
        engines = _engines_from_holders(
            "KMI/RMI", base["records"], lambda raw: f"RMI:{raw}",
            normals_from=lambda raw: None if str(raw) == uccle else BELGIUM_NORMALS_FROM_YEAR)
        save_engine_cache(ctx, res.key, engines, stations, [])
    if ctx.baseline_only:
        return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, {}, [])
    uninstall_hooks()                                   # laufendes Jahr: unveränderte Adapter, keine Reihen-Erfassung
    with history_fallback(ctx, res.key, ctx.year):
        cur_path = cur_mod.build_current(ctx.adapters_dir, ctx.year)
    cur_payload = belgium.load_pickle_gzip(cur_path)
    inventory.update(cur_payload.get("inventory", {}))
    stations.update(allsrc.belgium_inventory_to_meta(inventory))
    current = allsrc.compact_records_to_core_current(cur_payload.get("records", {}), prefix="RMI")
    if not current:
        raise RuntimeError(f"KMI/RMI lieferte für {ctx.year} keine aktuellen Stationsdaten.")
    notes = [f"Klimamittel: Außer Uccle nur aus AWS-Daten ab {BELGIUM_NORMALS_FROM_YEAR} (die SYNOP-Fenstermaxima/-minima "
             "1952-1999 sind nicht homogen zu AWS). Rekorde und Messjahre nutzen wie bisher alle Jahre."]
    return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, current, notes)


# ---- Schweiz (MeteoSwiss SwissMetNet)
def run_meteoswiss(ctx: Ctx, res: SourceResult) -> SourceResult:
    swiss = _import("update_meteoswiss_switzerland_station_cache")
    cur_mod = _import("update_meteoswiss_switzerland_current")
    allsrc = _allsrc()
    cached = load_engine_cache(ctx, res.key)
    inventory: dict = {}
    if cached:
        stations = dict(cached["stations"])
        engines = cached["engines"]
    else:
        install_swiss_hooks(swiss)
        path = swiss.build_baseline(ctx.adapters_dir, ctx.cutoff, force=ctx.forced(res.key),
                                    max_runtime_minutes=ctx.max_runtime_minutes)
        if not swiss.valid_final(path, ctx.cutoff):
            raise BaselineIncomplete("MeteoSwiss-Baseline im Aufbau: " + (_status_summary(swiss, ctx) or "Fortschritt gespeichert")
                                     + "; nächster Lauf setzt fort.")
        base = swiss.load_baseline(ctx.adapters_dir, ctx.cutoff)
        inventory = dict(base.get("inventory", {}))
        stations = allsrc.swiss_inventory_to_meta(inventory)
        if not any(f"METEOSWISS:{raw}" in stations for raw in base.get("records", {})):
            inventory.update(swiss.load_station_metadata())
            stations = allsrc.swiss_inventory_to_meta(inventory)
        engines = _engines_from_holders("MeteoSwiss", base["records"], lambda raw: f"METEOSWISS:{raw}")
        save_engine_cache(ctx, res.key, engines, stations, [])
    if ctx.baseline_only:
        return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, {}, [])
    uninstall_hooks()                                   # laufendes Jahr: unveränderte Adapter, keine Reihen-Erfassung
    with history_fallback(ctx, res.key, ctx.year):
        cur_path = cur_mod.build_current(ctx.adapters_dir, ctx.year)
    cur_payload = swiss.load_pickle_gzip(cur_path)
    inventory.update(cur_payload.get("inventory", {}))
    stations.update(allsrc.swiss_inventory_to_meta(inventory))
    current = allsrc.compact_records_to_core_current(cur_payload.get("records", {}), prefix="METEOSWISS")
    if not current:
        raise RuntimeError(f"MeteoSwiss lieferte für {ctx.year} keine aktuellen Stationsdaten.")
    return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, current, [])


# =========================================================================== Stufe B2.2: Dänemark, Schweden, Norwegen, Finnland
def _run_compact_source(ctx: Ctx, res: SourceResult, *, label: str, prefix: str,
                        install: Callable[[], None], build: Callable[[], Any],
                        load_base: Callable[[], dict], to_meta: Callable[[dict, set], dict],
                        build_current: Callable[[], dict], notes: Iterable[str] = (),
                        filter_records: Callable[[dict], dict] = lambda records: records) -> SourceResult:
    """Gemeinsamer Ablauf der Adapter mit kompaktem Baseline-Zustand (``records`` + ``inventory``):
    Baseline mit Reihen-Erfassung -> Engine-Cache -> aktuelles Jahr mit unveränderten Adaptern -> Metadaten wie im bestehenden Skript."""
    allsrc = _allsrc()
    cached = load_engine_cache(ctx, res.key)
    inventory: dict = {}
    record_ids: set = set()
    if cached:
        stations = dict(cached["stations"])
        engines = cached["engines"]
    else:
        install()
        build()                                         # wirft BaselineIncomplete, solange die Baseline nicht fertig ist
        base = load_base()
        inventory = dict(base.get("inventory", {}))
        record_ids = set(str(x) for x in base.get("records", {}))
        stations = to_meta(inventory, record_ids)
        engines = _engines_from_holders(label, filter_records(base["records"]), lambda raw: f"{prefix}:{raw}")
        save_engine_cache(ctx, res.key, engines, stations, [])
    if ctx.baseline_only:
        return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, {}, [])
    uninstall_hooks()                                   # laufendes Jahr: unveränderte Adapter, keine Reihen-Erfassung
    with history_fallback(ctx, res.key, ctx.year):                # Adapter-Baseline bis year-1 fehlt nach Jahresabschluss
        cur_payload = build_current()
    inventory.update(cur_payload.get("inventory", {}))
    record_ids.update(str(x) for x in cur_payload.get("records", {}))
    stations.update(to_meta(inventory, record_ids))
    current = allsrc.compact_records_to_core_current(filter_records(cur_payload.get("records", {})), prefix=prefix)
    if not current:
        raise RuntimeError(f"{label} lieferte für {ctx.year} keine aktuellen Stationsdaten.")
    return _finish(res, ctx, {s: e for s, e in engines.items() if s in stations}, stations, current, list(notes))


def _baseline_progress(mod: Any, ctx: Ctx) -> str:
    return _status_summary(mod, ctx) or "Fortschritt gespeichert"


# ---- Dänemark (DMI: Jahrbücher bis 1983, GHCN-Brücke, climateData ab 2011)
def run_dmi(ctx: Ctx, res: SourceResult) -> SourceResult:
    dmi = _import("update_dmi_denmark_station_cache")
    cur_mod = _import("update_dmi_denmark_current")
    allsrc = _allsrc()
    ghcn_dk = {sid: m for sid, m in ctx.ghcn_all().items() if m.country_code == "DA"}

    def build():
        path = dmi.build_baseline(ctx.adapters_dir, ctx.cutoff, force=ctx.forced(res.key),
                                  max_runtime_minutes=ctx.max_runtime_minutes)
        if not dmi.valid_final(dmi.baseline_path(ctx.adapters_dir, ctx.cutoff), ctx.cutoff):
            raise BaselineIncomplete("DMI-Baseline im Aufbau: " + _baseline_progress(dmi, ctx) + "; nächster Lauf setzt fort.")
        return path

    return _run_compact_source(
        ctx, res, label="DMI", prefix="DMI",
        install=lambda: install_dmi_hooks(dmi), build=build,
        load_base=lambda: dmi.load_baseline(ctx.adapters_dir, ctx.cutoff),
        to_meta=lambda inv, ids: allsrc.dmi_inventory_to_meta(inv, record_ids=ids, ghcn_dk_stations=ghcn_dk),
        build_current=lambda: dmi.load_pickle_gzip(cur_mod.build_current(ctx.adapters_dir, ctx.year)),
        notes=["Reihe: digitalisierte Jahrbücher bis 1983 (DMI weist auf mögliche Digitalisierungsfehler hin), 1971-1978 und "
               "1984-2010 über die dokumentierte GHCN-Daily-Brücke, ab 2011 DMI climateData (dänischer Lokaltag)."])


# ---- Schweden (SMHI, nur Qualität G)
def run_smhi(ctx: Ctx, res: SourceResult) -> SourceResult:
    smhi = _import("update_smhi_sweden_station_cache")
    cur_mod = _import("update_smhi_sweden_current")
    allsrc = _allsrc()

    def build():
        smhi.build_baseline(ctx.adapters_dir, ctx.cutoff, force=ctx.forced(res.key), max_runtime_minutes=ctx.max_runtime_minutes)
        if not smhi.valid_final(smhi.baseline_path(ctx.adapters_dir, ctx.cutoff), ctx.cutoff):
            raise BaselineIncomplete("SMHI-Baseline im Aufbau: " + _baseline_progress(smhi, ctx) + "; nächster Lauf setzt fort.")

    return _run_compact_source(
        ctx, res, label="SMHI", prefix="SMHI",
        install=lambda: install_smhi_hooks(smhi), build=build,
        load_base=lambda: smhi.load_baseline(ctx.adapters_dir, ctx.cutoff),
        to_meta=lambda inv, ids: allsrc.smhi_inventory_to_meta(inv),
        build_current=lambda: cur_mod.load_pickle_gzip(cur_mod.build_current(ctx.adapters_dir, ctx.year)),
        notes=["Historische Reihe: nur geprüfte SMHI-Werte (Qualität G); laufendes Jahr nach den Regeln des bestehenden Adapters."])


# ---- Norwegen (MET Norway Frost; Stationshalter MET.NO)
def run_frost(ctx: Ctx, res: SourceResult) -> SourceResult:
    client_id = os.environ.get("FROST_CLIENT_ID", "").strip()
    if not client_id:
        raise RuntimeError("FROST_CLIENT_ID fehlt.")
    frost = _import("update_frost_norway_station_cache")
    cur_mod = _import("update_frost_norway_current")
    allsrc = _allsrc()

    def build():
        frost.build_baseline(client_id, ctx.adapters_dir, ctx.cutoff, force=ctx.forced(res.key),
                             max_runtime_minutes=ctx.max_runtime_minutes)
        if not frost.valid_final(frost.baseline_path(ctx.adapters_dir, ctx.cutoff), ctx.cutoff):
            raise BaselineIncomplete("Frost-Baseline im Aufbau: " + _baseline_progress(frost, ctx) + "; nächster Lauf setzt fort.")

    return _run_compact_source(
        ctx, res, label="Frost", prefix="FROST",
        install=lambda: install_frost_hooks(frost), build=build,
        load_base=lambda: frost.load_pickle_gzip(frost.baseline_path(ctx.adapters_dir, ctx.cutoff)),
        to_meta=lambda inv, ids: allsrc.frost_inventory_to_meta(inv),
        build_current=lambda: frost.load_pickle_gzip(cur_mod.build_current(client_id, ctx.adapters_dir, ctx.year)),
        notes=["Nur Stationen mit Halter MET.NO, Tageswerte max/min(air_temperature P1D), Qualitätscodes 0-4."])


# ---- Finnland (FMI)
def run_fmi(ctx: Ctx, res: SourceResult) -> SourceResult:
    fmi = _import("update_fmi_finland_station_cache")
    cur_mod = _import("update_fmi_finland_current")
    allsrc = _allsrc()

    def build():
        fmi.build_baseline(ctx.adapters_dir, ctx.cutoff, force=ctx.forced(res.key), max_runtime_minutes=ctx.max_runtime_minutes)
        if not fmi.valid_final(fmi.baseline_path(ctx.adapters_dir, ctx.cutoff), ctx.cutoff):
            raise BaselineIncomplete("FMI-Baseline im Aufbau: " + _baseline_progress(fmi, ctx) + "; nächster Lauf setzt fort.")

    return _run_compact_source(
        ctx, res, label="FMI", prefix="FMI",
        install=lambda: install_fmi_hooks(fmi), build=build,
        load_base=lambda: fmi.load_baseline(ctx.adapters_dir, ctx.cutoff),
        to_meta=lambda inv, ids: allsrc.fmi_inventory_to_meta(inv),
        build_current=lambda: fmi.load_pickle_gzip(cur_mod.build_current(ctx.adapters_dir, ctx.year)),
        notes=["Plausibilitätsprüfung wie im bestehenden FMI-Adapter (veröffentlichte finnische Messrekorde, Tmin > Tmax verworfen)."])


# =========================================================================== Stufe B2.3: Ungarn, Irland, Estland, Slowenien
def _complete_or_raise(payload: Any, label: str, year: int) -> dict:
    if not isinstance(payload, dict) or payload.get("complete") is not True:
        raise RuntimeError(f"{label}-Current für {year} unvollständig.")
    return payload


# ---- Ungarn (HungaroMet: zehn Original-Langreihen ab 1901 + HABP-Automatenstationen)
def run_hungary(ctx: Ctx, res: SourceResult) -> SourceResult:
    hu = _import("update_hungaromet_hungary_station_cache")
    cur_mod = _import("update_hungaromet_hungary_current")
    allsrc = _allsrc()

    def build():
        hu.build_baseline(ctx.adapters_dir, ctx.cutoff, force=ctx.forced(res.key), workers=max(1, ctx.workers),
                          max_runtime_minutes=ctx.max_runtime_minutes)
        if not hu.valid_final(hu.baseline_path(ctx.adapters_dir, ctx.cutoff), ctx.cutoff):
            raise BaselineIncomplete("HungaroMet-Baseline im Aufbau: " + _baseline_progress(hu, ctx) + "; nächster Lauf setzt fort.")

    def current():
        cur_mod.build_current(ctx.adapters_dir, ctx.year, workers=max(1, ctx.workers))
        return cur_mod.load_current(ctx.adapters_dir, ctx.year)

    return _run_compact_source(
        ctx, res, label="HungaroMet", prefix="HUNGAROMET",
        install=lambda: install_hungary_hooks(hu), build=build,
        load_base=lambda: hu.load_baseline(ctx.adapters_dir, ctx.cutoff),
        to_meta=lambda inv, ids: allsrc.hungary_inventory_to_meta(inv, record_ids=ids), build_current=current,
        notes=["Kontrollierte, nicht homogenisierte Original-Langreihen ab 1901 (zehn Orte) plus HABP-Automatenstationen; "
               "die Langreihen erscheinen als eigene Stationen."])


# ---- Irland (Met Éireann; ohne Nordirland, Grasminimum ignoriert)
def run_ireland(ctx: Ctx, res: SourceResult) -> SourceResult:
    ie = _import("update_met_eireann_ireland_station_cache")
    cur_mod = _import("update_met_eireann_ireland_current")
    allsrc = _allsrc()

    def build():
        ie.build_baseline(ctx.adapters_dir, ctx.cutoff, force=ctx.forced(res.key), workers=max(1, ctx.workers),
                          batch_size=100, max_runtime_minutes=ctx.max_runtime_minutes)
        if not ie.valid_final(ie.baseline_path(ctx.adapters_dir, ctx.cutoff), ctx.cutoff):
            raise BaselineIncomplete("Met-Éireann-Baseline im Aufbau: " + _baseline_progress(ie, ctx) + "; nächster Lauf setzt fort.")

    def current():
        path = cur_mod.build_current(ctx.adapters_dir, ctx.year, workers=max(1, ctx.workers))
        return _complete_or_raise(ie.load_pickle_gzip(path), "Met Éireann", ctx.year)

    return _run_compact_source(
        ctx, res, label="Met Éireann", prefix="METEIREANN",
        install=lambda: install_rec_day_hooks(ie), build=build,
        load_base=lambda: ie.load_pickle_gzip(ie.baseline_path(ctx.adapters_dir, ctx.cutoff)),
        to_meta=lambda inv, ids: allsrc.ireland_inventory_to_meta(inv, record_ids=ids), build_current=current,
        notes=["Tägliche Lufttemperatur maxtp/mintp; Nordirland ausgeschlossen."])


# ---- Estland (Keskkonnaagentuur; öffentliche Tageswerte erst ab 1991)
def run_estonia(ctx: Ctx, res: SourceResult) -> SourceResult:
    ee = _import("update_ilmateenistus_estonia_station_cache")
    cur_mod = _import("update_ilmateenistus_estonia_current")
    allsrc = _allsrc()

    def build():
        ee.build_baseline(ctx.adapters_dir, ctx.cutoff, force=ctx.forced(res.key), max_runtime_minutes=ctx.max_runtime_minutes)
        if not ee.valid_final(ee.baseline_path(ctx.adapters_dir, ctx.cutoff), ctx.cutoff):
            raise BaselineIncomplete("Estland-Baseline im Aufbau: " + _baseline_progress(ee, ctx) + "; nächster Lauf setzt fort.")

    def current():
        path = cur_mod.build_current(ctx.adapters_dir, ctx.year)
        return _complete_or_raise(ee.load_pickle_gzip(path), "Estland", ctx.year)

    return _run_compact_source(
        ctx, res, label="Estland", prefix="ILMATEENISTUS",
        install=lambda: install_rec_day_hooks(ee), build=build,
        load_base=lambda: ee.load_pickle_gzip(ee.baseline_path(ctx.adapters_dir, ctx.cutoff)),
        to_meta=lambda inv, ids: allsrc.estonia_inventory_to_meta(inv), build_current=current,
        notes=["Öffentliche Tageswerte beginnen 1991 (Roomassaare 2007): ältere Klimamittel und Rekordjahre fehlen daher."])


# ---- Slowenien (ARSO Agromet; ID 346 bewusst ausgeschlossen)
def run_slovenia(ctx: Ctx, res: SourceResult) -> SourceResult:
    slo = _import("update_arso_slovenia_station_cache")
    cur_mod = _import("update_arso_slovenia_current")
    allsrc = _allsrc()
    metadata: Dict[str, Any] = {}

    def build():
        # Das bestehende Skript baut die Baseline als eigenes Programm (main()); hier läuft es im selben Prozess,
        # damit die Reihen-Erfassung greift. argv wird nur für diesen Aufruf ersetzt.
        argv = ["update_arso_slovenia_station_cache.py", "--cutoff-year", str(ctx.cutoff), "--cache-dir", str(ctx.adapters_dir),
                "--workers", str(max(1, ctx.workers)), "--batch-size", "600", "--max-runtime-minutes", str(ctx.max_runtime_minutes)]
        if ctx.forced(res.key):
            argv.append("--force")
        saved = sys.argv
        sys.argv = argv
        try:
            slo.main()
        except SystemExit as exc:                               # SystemExit ist kein Exception: sonst bräche es den ganzen Lauf ab
            if exc.code not in (0, None):
                raise RuntimeError(f"ARSO-Baseline abgebrochen: {exc.code}") from None
        finally:
            sys.argv = saved
        if not slo.valid_baseline(slo.baseline_path(ctx.adapters_dir, ctx.cutoff), ctx.cutoff):
            raise BaselineIncomplete("ARSO-Baseline im Aufbau: " + _baseline_progress(slo, ctx) + "; nächster Lauf setzt fort.")

    def current():
        path = cur_mod.build_current(ctx.adapters_dir, ctx.year, workers=max(1, ctx.workers))
        return _complete_or_raise(slo.load_pickle_gz(path), "ARSO Slowenien", ctx.year)

    def to_meta(inv, ids):
        if not metadata:
            try:
                metadata.update(allsrc._load_slovenia_map_metadata())
            except (json.JSONDecodeError, allsrc.SloveniaMetadataUnavailable) as exc:
                # The official GIS endpoint can return an HTML error with HTTP 200 or HTTP 503
                # (maintenance page since December 2026). Reuse only the already verified,
                # same-source station coordinates from the committed Europe records export,
                # never temperature data.
                ctx.log(f"ARSO-Metadaten nicht abrufbar ({exc}); prüfe vorhandene ARSO-Koordinaten.")
                path = Path(__file__).resolve().parent.parent / "europe_stations" / "index.json"
                payload = json.loads(path.read_text(encoding="utf-8"))
                expected = set(str(x) for x in inv) - allsrc.SLOVENIA_IGNORED_IDS
                if len(expected) != 73 or "346" in expected:
                    raise RuntimeError("ARSO-Fallback: unerwartetes Quellinventar") from exc
                verified = {}
                for row in payload["stations"]:
                    sid = str(row.get("id", ""))
                    if not sid.startswith("ARSO:"):
                        continue
                    raw = sid.split(":", 1)[1]
                    if (raw in verified or raw not in expected or row.get("country_code") != "SI"
                            or row.get("source") != slo.SOURCE):
                        raise RuntimeError("ARSO-Fallback: unerwartete Stationskennung oder Quelle: " + sid) from exc
                    lat, lon = row.get("lat"), row.get("lon")
                    if not (isinstance(lat, (int, float)) and isinstance(lon, (int, float))
                            and 45.0 <= lat <= 47.2 and 13.0 <= lon <= 17.0):
                        raise RuntimeError("ARSO-Fallback: ungültige Koordinate: " + sid) from exc
                    verified[raw] = {"name": row["name"], "lat": lat, "lon": lon, "elevation_m": row.get("elevation")}
                if set(verified) != expected:
                    raise RuntimeError("ARSO-Fallback: nicht exakt die 73 freigegebenen IDs; fehlend: "
                                       + ", ".join(sorted(expected - set(verified)))) from exc
                metadata.update(verified)
                ctx.log("ARSO: 73 verifizierte Koordinaten aus bestehendem Europa-Rekordexport übernommen.")
        return allsrc.slovenia_metadata_to_meta(metadata)

    return _run_compact_source(
        ctx, res, label="ARSO", prefix="ARSO",
        install=lambda: install_rec_day_hooks(slo), build=build,
        load_base=lambda: slo.load_pickle_gz(slo.baseline_path(ctx.adapters_dir, ctx.cutoff)),
        to_meta=to_meta, build_current=current, filter_records=allsrc._slovenia_filter_records,
        notes=["73 von 74 ARSO-Stationen: ID 346 (Turški Vrh) ist wegen fehlender verifizierter Koordinate ausgeschlossen."])


# =========================================================================== Stufe C: Luxemburg, Vereinigtes Königreich
# Die Abläufe liegen in europe_anomaly_stage_c.py (Historie mit Jahresabschluss, UK-Überlappungstest, Prüfbericht).
def run_meteolux(ctx: Ctx, res: SourceResult) -> SourceResult:
    return _import("europe_anomaly_stage_c").run_meteolux(ctx, res)


def run_metoffice_uk(ctx: Ctx, res: SourceResult) -> SourceResult:
    return _import("europe_anomaly_stage_c").run_metoffice_uk(ctx, res)


def run_anm_romania(ctx: Ctx, res: SourceResult) -> SourceResult:
    return _import("europe_anomaly_stage_c").run_anm_romania(ctx, res)


def run_vedur_iceland(ctx: Ctx, res: SourceResult) -> SourceResult:
    return _import("update_vedur_iceland_daily").run(ctx, res)


# =========================================================================== Registry
@dataclass(frozen=True)
class Spec:
    key: str
    label: str
    stage: str
    countries: Tuple[str, ...]
    run: Optional[Callable[[Ctx, SourceResult], SourceResult]] = None
    ghcn_codes: Tuple[str, ...] = ()          # Stufe C: GHCN-Ländercodes (FIPS), die diese Quelle nach Freigabe ersetzt


SPECS: Tuple[Spec, ...] = (
    Spec("dwd_de", "DWD CDC Deutschland", "A", ("DE",), run_dwd),
    Spec("meteofrance_fr", "Météo-France Frankreich", "A", ("FR",), run_meteofrance),
    Spec("chmi_cz", "ČHMÚ Tschechien", "A", ("CZ",), run_chmi),
    Spec("ghcn_rest", "GHCN-Daily Rest-Europa", "A", ("*",), run_ghcn_rest),
    Spec("geosphere_at", "GeoSphere Austria", "B1", ("AT",), run_geosphere),
    Spec("imgw_pl", "IMGW-PIB Polen", "B1", ("PL",), run_imgw),
    Spec("meteoswiss_ch", "MeteoSwiss Schweiz", "B2.1", ("CH",), run_meteoswiss),
    Spec("knmi_nl", "KNMI Niederlande", "B2.1", ("NL",), run_knmi),
    Spec("rmi_be", "KMI/RMI Belgien", "B2.1", ("BE",), run_belgium),
    Spec("aemet_es", "AEMET Spanien", "B2.1", ("ES",), run_aemet),
    Spec("dmi_dk", "DMI Dänemark", "B2.2", ("DK",), run_dmi),
    Spec("smhi_se", "SMHI Schweden", "B2.2", ("SE",), run_smhi),
    Spec("frost_no", "MET Norway Frost", "B2.2", ("NO",), run_frost),
    Spec("fmi_fi", "FMI Finnland", "B2.2", ("FI",), run_fmi),
    Spec("hungaromet_hu", "HungaroMet Ungarn", "B2.3", ("HU",), run_hungary),
    Spec("meteireann_ie", "Met Éireann Irland", "B2.3", ("IE",), run_ireland),
    Spec("ilmateenistus_ee", "Ilmateenistus Estland", "B2.3", ("EE",), run_estonia),
    Spec("arso_si", "ARSO Slowenien", "B2.3", ("SI",), run_slovenia),
    Spec("meteolux_lu", "MeteoLux Luxemburg", "C", ("LU",), run_meteolux, ghcn_codes=("LU",)),
    Spec("metoffice_uk", "Met Office Vereinigtes Königreich", "C", ("GB",), run_metoffice_uk, ghcn_codes=("UK",)),
    Spec("anm_ro", "ANM Rumänien", "C", ("RO",), run_anm_romania, ghcn_codes=("RO",)),
    Spec("vedur_is", "Veðurstofa Íslands", "C", ("IS",), run_vedur_iceland, ghcn_codes=("IC",)),
)
SPEC_BY_KEY = {s.key: s for s in SPECS}
STAGE_ORDER = ("A", "B1", "B2.1", "B2.2", "B2.3", "C")
DEFAULT_STAGES = ("A", "B1", "B2.1", "B2.2", "B2.3")
STAGE_C_GHCN_ONLY = (("PO", "PT"),)               # Stufe C ohne nationalen Adapter: (GHCN/FIPS-Code, ISO-Code)


def stage_c_live(spec: Spec, handover: Iterable[str]) -> bool:
    """Eine Stufe-C-Quelle wird nur exportiert, wenn alle ihre GHCN-Länder freigegeben sind (sonst Prüfmodus)."""
    handed = set(handover)
    return spec.stage == "C" and bool(spec.ghcn_codes) and set(spec.ghcn_codes) <= handed


def select_specs(selection: Optional[Iterable[str]], handover: Iterable[str] = ()) -> List[Spec]:
    """Auswahl nach Stufen (A, B1, B2.1 …) oder Quellenschlüsseln.

    Standard = A bis B2.3 plus die freigegebenen Stufe-C-Quellen (deren Länder liefert GHCN dann nicht mehr)."""
    handover = frozenset(handover)
    wanted = list(selection) if selection else list(DEFAULT_STAGES) + [s.key for s in SPECS if stage_c_live(s, handover)]
    out: List[Spec] = []
    for token in wanted:
        token = token.strip()
        if token in STAGE_ORDER:
            out.extend(s for s in SPECS if s.stage == token)
        elif token in SPEC_BY_KEY:
            out.append(SPEC_BY_KEY[token])
        elif token == "all":
            out.extend(SPECS)
        else:
            raise ValueError(f"Unbekannte Quelle/Stufe: {token}")
    seen, ordered = set(), []
    for s in out:
        if s.key not in seen:
            seen.add(s.key)
            ordered.append(s)
    return ordered


def classify_error(exc: BaseException) -> str:
    text = str(exc).lower()
    if isinstance(exc, YearCloseFailed):
        return "failed"
    if (isinstance(exc, BaselineIncomplete) or "unvollständig" in text or "setzt fort" in text
            or "laufzeitgrenze" in text or "zwischenstand gespeichert" in text):
        return "building"
    return "failed"


# =========================================================================== Jahreswechsel ohne Neuberechnung
# Alle Referenzperioden enden 2020. Ein späteres Jahr verändert im Engine-Stand nur die Zahl der Messjahre je Kalendertag
# und die Rekordtabellen; beides liegt im Endstand roh vor. Deshalb entsteht der Stand "bis Y" exakt aus dem Stand
# "bis Y-1" plus den Tageswerten von Y (E.append_year). Die Tageswerte von Y sammelt der Jahresvorrat aus den normalen
# Läufen und dem unveränderten Quellenlauf mit ctx.year = Y (der den Engine-Cache bis Y-1 nutzt, ohne Historie neu zu laden).
CLOSE_GRACE_DAYS = 31        # danach wird ein Jahr auch ohne Werte bis zum 31.12. endgültig abgeschlossen
# Monatsweise veröffentlichende Quellen liefern den Dezember oft erst im Laufe des Januars: längere Frist, damit der
# Abschluss nicht vor der Dezember-Lieferung endgültig wird (der Abruf des alten Jahres ist bei ihnen günstig).
CLOSE_GRACE_DAYS_BY_KEY = {"imgw_pl": 62, "arso_si": 62, "meteolux_lu": 62}


def close_deadline(key: str, year: int) -> dt.date:
    """Ab diesem Tag wird der Abschluss von ``year`` auch ohne vollständiges Jahresende endgültig."""
    return dt.date(year + 1, 1, 1) + dt.timedelta(days=CLOSE_GRACE_DAYS_BY_KEY.get(key, CLOSE_GRACE_DAYS))


class YearCloseFailed(RuntimeError):
    """Jahresabschluss aus dem Vorjahres-Cache gescheitert; kein automatischer Neuaufbau (nur mit --force-baseline)."""


# Vollständigkeit: Ein Jahr gilt erst als vollständig geliefert, wenn mindestens 95 % der zum Jahresende aktiven Stationen
# (ein Wert zwischen 1.11. und 24.12.) an jedem Tag vom 25. bis 31.12. einen Wert haben. Eine einzelne Station mit
# einem Wert vom 31.12. reicht nicht mehr.
CLOSE_COVERAGE_SHARE = 0.95
CLOSE_ACTIVE_FROM, CLOSE_ACTIVE_TO = 1101, 1224
CLOSE_TAIL_FROM = 1225
YEAR_STORE_VERSION = 1
HISTORY_MAX_AGE = 10         # so viele Jahre zurück wird eine Adapter-Baseline als Stationsverzeichnis gesucht


def _today() -> dt.date:
    return dt.datetime.now(dt.timezone.utc).date()


def _stamp_iso(stamp: int) -> str:
    return f"{stamp // 10000:04d}-{stamp // 100 % 100:02d}-{stamp % 100:02d}" if stamp else ""


def _year_days(current: Dict[str, dict], year: int) -> Tuple[Dict[str, List[tuple]], int]:
    """SourceResult.current -> {sid: [(Monat, Tag, tx, tn)]} nur für ``year``, dazu der jüngste Datumsstempel."""
    out: Dict[str, List[tuple]] = {}
    latest = 0
    for sid, cur in current.items():
        by_day: Dict[int, list] = {}
        for idx, el in enumerate(("TMAX", "TMIN")):
            for _mmdd, (value, stamp) in cur.get(el, {}).items():
                if stamp // 10000 != year or value is None:
                    continue
                by_day.setdefault(stamp, [None, None])[idx] = int(value)
                latest = max(latest, stamp)
        if by_day:
            out[sid] = [((s // 100) % 100, s % 100, v[0], v[1]) for s, v in sorted(by_day.items())]
    return out, latest


# ---- Jahresvorrat: alle Tageswerte des laufenden Jahres je Quelle, über alle Läufe gesammelt
# Rollierende "recent"-Dateien (MeteoSwiss, HungaroMet) oder eine Abrufpanne im Januar können Werte des alten Jahres
# verlieren. Der Vorrat verliert nie einen Wert: Ein neuer Wert ersetzt den alten (Korrektur der Quelle), ein im neuen
# Abruf fehlender Wert lässt den bisherigen derselben Quelle stehen. Werte anderer Quellen kommen nie hinein.
def year_store_path(ctx: Ctx, key: str, year: int) -> Path:
    return ctx.engines_dir / f"{key}_days_{year}_s{YEAR_STORE_VERSION}.pkl.gz"


def load_year_store(ctx: Ctx, key: str, year: int) -> dict:
    path = year_store_path(ctx, key, year)
    obj = None
    if path.is_file():
        try:
            obj = _load_pickle(path)
        except Exception as exc:
            ctx.log(f"{key}: Jahresvorrat {year} unlesbar ({type(exc).__name__}); er wird neu begonnen.")
    if isinstance(obj, dict) and obj.get("key") == key and obj.get("year") == year and obj.get("version") == YEAR_STORE_VERSION:
        return obj
    return {"key": key, "year": year, "version": YEAR_STORE_VERSION, "stations": {}, "fetches": 0}


def merge_year_store(store: dict, current: Dict[str, dict]) -> Tuple[int, int]:
    """Tageswerte eines Abrufs übernehmen; Rückgabe (neue Werte, geänderte Werte)."""
    stations = store["stations"]
    added = changed = 0
    for sid, rows in _year_days(current, store["year"])[0].items():
        arr = stations.get(sid)
        if arr is None:
            arr = stations[sid] = array("h", [E.NA]) * 732
        for month, day, tx, tn in rows:
            pos = E.pos_of(f"{month:02d}-{day:02d}")
            if pos is None:
                continue
            for off, value in ((0, tx), (1, tn)):
                if value is None:
                    continue
                old = arr[2 * pos + off]
                if old == E.NA:
                    added += 1
                elif old != value:
                    changed += 1
                arr[2 * pos + off] = value
    store["fetches"] = int(store.get("fetches", 0)) + 1
    return added, changed


def save_year_store(ctx: Ctx, store: dict) -> None:
    store["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    _atomic_pickle(year_store_path(ctx, store["key"], store["year"]), store)


def update_year_store(ctx: Ctx, key: str, year: int, current: Dict[str, dict],
                      stations: Optional[Dict[str, Any]] = None, notes: Optional[List[str]] = None) -> Tuple[int, int]:
    """stations/notes: Metadaten und Hinweise des erfolgreichen Abrufs, damit hold_last_valid den Stand bei einem
    späteren Ausfall auch für Quellen ohne Metadaten im Engine-Cache (DWD, GHCN) vollständig zeigen kann."""
    store = load_year_store(ctx, key, year)
    counts = merge_year_store(store, current)
    if stations is not None:
        fresh = {sid: stations[sid] for sid in current if sid in stations}
        try:
            pickle.dumps(fresh)                         # Metadaten sind Zusatz: nie den Vorrat der Tageswerte gefährden
        except Exception as exc:
            ctx.log(f"{key}: Metadaten nicht im Jahresvorrat gespeichert ({type(exc).__name__}).")
        else:
            store.setdefault("meta", {}).update(fresh)
    if notes is not None:
        store["notes"] = [n for n in notes if not n.startswith(STALE_NOTE_PREFIX)]
    save_year_store(ctx, store)
    return counts


def store_days(store: dict, sids: Iterable[str]) -> Tuple[Dict[str, List[tuple]], int]:
    """Vorrat -> {sid: [(Monat, Tag, tx, tn)]} für die angegebenen Stationen, dazu der jüngste Datumsstempel."""
    year = store["year"]
    out: Dict[str, List[tuple]] = {}
    latest = 0
    for sid in sids:
        arr = store["stations"].get(sid)
        if arr is None:
            continue
        rows = []
        for pos in range(366):
            tx, tn = arr[2 * pos], arr[2 * pos + 1]
            if tx == E.NA and tn == E.NA:
                continue
            month, day = int(E.CYCLE[pos][:2]), int(E.CYCLE[pos][3:])
            rows.append((month, day, None if tx == E.NA else tx, None if tn == E.NA else tn))
            latest = max(latest, year * 10000 + month * 100 + day)
        if rows:
            out[sid] = rows
    return out, latest


STALE_NOTE_PREFIX = "Letzter gültiger Stand:"


def hold_last_valid(ctx: Ctx, spec: "Spec", reason: str) -> Optional[SourceResult]:
    """Vorübergehender Ausfall einer Quelle: ihr letzter gültiger Stand statt eines Abbruchs der ganzen Europa-Karte.

    Werte stammen ausschließlich aus dem Jahresvorrat DIESER Quelle (alle in diesem Jahr erfolgreich abgerufenen
    Tageswerte), Klimamittel und Rekorde aus ihrem Engine-Cache bis ctx.cutoff, Metadaten aus beiden. Nichts kommt aus
    einer anderen Quelle. Fehlt eines davon, gibt es keinen Ersatz (None): Die Quelle bleibt 'failed', und die
    Veröffentlichungsprüfung hält wie bisher den alten Export fest. Der Status bleibt "ok", damit Stationsverzeichnis,
    Tagesdateien und Kenntage denselben Stand zeigen; ``stale`` kennzeichnet den Ersatz im Index und auf der Seite."""
    cached = load_engine_cache(ctx, spec.key)
    if not cached or not year_store_path(ctx, spec.key, ctx.year).is_file():
        return None
    store = load_year_store(ctx, spec.key, ctx.year)
    meta = dict(cached.get("stations") or {})
    meta.update(store.get("meta") or {})
    days, latest = store_days(store, [sid for sid in store["stations"] if sid in meta])
    if not days:
        return None
    current: Dict[str, dict] = {}
    for sid, rows in days.items():
        cur = current[sid] = {"TMAX": {}, "TMIN": {}}
        for month, day, tx, tn in rows:
            mmdd, stamp = f"{month:02d}-{day:02d}", ctx.year * 10000 + month * 100 + day
            if tx is not None:
                cur["TMAX"][mmdd] = (tx, stamp)
            if tn is not None:
                cur["TMIN"][mmdd] = (tn, stamp)
    latest_iso = _stamp_iso(latest)
    since = str(store.get("updated_at") or "")
    res = SourceResult(spec.key, spec.label, spec.stage, spec.countries, status="ok")
    res.stations = meta
    res.engines = {sid: e for sid, e in cached["engines"].items() if sid in meta}
    res.current = current
    res.stale = {"reason": reason, "last_success_at": since or None, "latest_date": latest_iso}
    res.message = (f"Aktueller Abruf fehlgeschlagen ({reason}). Gezeigt wird der letzte gültige Stand dieser Quelle "
                   f"bis {latest_iso}" + (f" (erfolgreicher Abruf {since[:16].replace('T', ' ')} UTC)" if since else "") +
                   f"; {len(current)} Stationen.")
    res.notes = [f"{STALE_NOTE_PREFIX} Abruf fehlgeschlagen, Werte bis {latest_iso} aus früheren Abrufen derselben Quelle; "
                 "keine andere Quelle eingesetzt."] + list(store.get("notes") or [])
    return res


def restore_chmi_missing_months(ctx: Ctx, current: dict, stations: dict) -> Tuple[int, int]:
    """Recover whole absent months only; never override returned values or invent dates."""
    store = load_year_store(ctx, "chmi_cz", ctx.year)
    present_months = {m for rows in _year_days(current, ctx.year)[0].values() for m, _, _, _ in rows}
    previous, _ = store_days(store, stations.keys())
    kept, latest = 0, 0
    for sid, rows in previous.items():
        for month, day, tx, tn in rows:
            if month in present_months:
                continue
            mmdd = f"{month:02d}-{day:02d}"
            stamp = ctx.year * 10000 + month * 100 + day
            for element, value in (("TMAX", tx), ("TMIN", tn)):
                if value is not None:
                    values = current.setdefault(sid, {}).setdefault(element, {})
                    if mmdd not in values:
                        values[mmdd] = (value, stamp)
                        kept += 1
                        latest = max(latest, stamp)
    return kept, latest


def drop_year_stores(ctx: Ctx, key: str, through: int) -> None:
    """Jahresvorräte bis einschließlich ``through`` löschen (nach endgültigem Abschluss nicht mehr nötig)."""
    pattern = re.compile(rf"^{re.escape(key)}_days_(\d{{4}})_s{YEAR_STORE_VERSION}\.pkl\.gz$")
    for path in ctx.engines_dir.glob(f"{key}_days_*.pkl.gz"):
        m = pattern.match(path.name)
        if m and int(m.group(1)) <= through:
            path.unlink(missing_ok=True)


def year_coverage(days: Dict[str, List[tuple]], year: int) -> dict:
    """Abdeckung des Jahresendes durch die zum Jahresende aktiven Stationen."""
    lo, hi = year * 10000 + CLOSE_ACTIVE_FROM, year * 10000 + CLOSE_ACTIVE_TO
    tail = [year * 10000 + 1200 + d for d in range(CLOSE_TAIL_FROM % 100, 32)]
    hits = dict.fromkeys(tail, 0)
    active = 0
    for rows in days.values():
        stamps = {year * 10000 + m * 100 + d for m, d, tx, tn in rows if tx is not None or tn is not None}
        if not any(lo <= s <= hi for s in stamps):
            continue
        active += 1
        for t in tail:
            if t in stamps:
                hits[t] += 1
    share = min(hits.values()) / active if active else 0.0
    return {"active_stations": active, "tail_min_share": round(share, 4),
            "complete": active > 0 and share >= CLOSE_COVERAGE_SHARE}


def day_counts(days: Dict[str, List[tuple]]) -> List[int]:
    counts = [0] * 366
    for rows in days.values():
        for m, d, tx, tn in rows:
            if tx is not None or tn is not None:
                counts[E.pos_of(f"{m:02d}-{d:02d}")] += 1
    return counts


def _regressed(old: dict, latest_iso: str, counts: List[int], stations: int) -> Optional[str]:
    """Gegenüber dem vorläufigen Abschluss weniger Daten? Datum, Stationen und jeder einzelne Tag werden geprüft."""
    if latest_iso < (old.get("latest") or ""):
        return f"Datenstand {latest_iso} statt {old.get('latest')}"
    if stations < int(old.get("stations_appended", 0)):
        return f"{stations} statt {old.get('stations_appended')} Stationen"
    if sum(counts) < int(old.get("days_appended", 0)):
        return f"{sum(counts)} statt {old.get('days_appended')} Stationstage"
    prev_counts = old.get("day_counts")
    if isinstance(prev_counts, list) and len(prev_counts) == 366:
        fewer = [E.CYCLE[i] for i, (n, o) in enumerate(zip(counts, prev_counts)) if n < o]
        if fewer:
            return f"an {len(fewer)} Tagen weniger Stationswerte (ab {fewer[0]})"
    return None


# ---- Adapter-Historie im laufenden Jahr
# Zehn Current-Adapter lesen ihre eigene Baseline "bis year-1" (Stationsverzeichnis, eigene Rekordereignisse). Nach einem
# Jahresabschluss existiert für year-1 nur der Engine-Stand, keine neu gebaute Adapter-Baseline. Für den Abruf des
# laufenden Jahres genügt die jüngste vorhandene Adapter-Baseline als Stationsverzeichnis: Engine-Stationen stammen alle
# daraus, neue Kennungen ergänzen die Adapter ohnehin aus dem Live-Inventar. Ihre Rekordereignisse nutzt der Monitor nicht.
# Es entsteht keine umbenannte Datei; ein späteres --force-baseline baut die echte Baseline bis year-1.
HISTORY_MODULES = {
    "aemet_es": "update_aemet_spain_station_cache",
    "chmi_cz": "update_chmi_czechia_station_cache",
    "dmi_dk": "update_dmi_denmark_station_cache",
    "fmi_fi": "update_fmi_finland_station_cache",
    "frost_no": "update_frost_norway_station_cache",
    "ilmateenistus_ee": "update_ilmateenistus_estonia_station_cache",
    "knmi_nl": "update_knmi_netherlands_station_cache",
    "meteoswiss_ch": "update_meteoswiss_switzerland_station_cache",
    "rmi_be": "update_rmi_belgium_station_cache",
    "smhi_se": "update_smhi_sweden_station_cache",
}
HISTORY_FUNCS = ("baseline_path", "load_baseline", "valid_final", "valid_final_baseline", "valid_baseline")
# Adapter mit eigenen Zwischenständen (für die Erkennung eines über Neujahr unterbrochenen Aufbaus)
BUILD_MODULES = dict(HISTORY_MODULES, geosphere_at="update_geosphere_austria_station_cache",
                     imgw_pl="update_imgw_poland_station_cache", hungaromet_hu="update_hungaromet_hungary_station_cache",
                     meteireann_ie="update_met_eireann_ireland_station_cache", arso_si="update_arso_slovenia_station_cache")
CORE_BUILD_PREFIXES = {"dwd_de": "dwd_kl_baseline", "meteofrance_fr": "meteofrance_baseline", "ghcn_rest": "ghcn_rest_baseline"}


def _history_valid(hist: Any, path: Path, cutoff: int) -> bool:
    if not path.is_file():
        return False
    for name in ("valid_final", "valid_final_baseline", "valid_baseline"):
        check = getattr(hist, name, None)
        if check is not None:
            try:
                return bool(check(path, cutoff))
            except Exception:
                return False
    return True


def adapter_history_cutoff(ctx: Ctx, key: str, wanted: int) -> Optional[int]:
    """Jüngster Stichtag <= wanted, für den die Adapter-Baseline dieser Quelle vollständig vorliegt."""
    name = HISTORY_MODULES.get(key)
    if not name:
        return None
    hist = _import(name)
    for cutoff in range(wanted, wanted - HISTORY_MAX_AGE, -1):
        if _history_valid(hist, Path(hist.baseline_path(ctx.adapters_dir, cutoff)), cutoff):
            return cutoff
    return None


def _remap_cutoff(fn: Callable, wanted: int, found: int) -> Callable:
    def wrapper(*args, **kwargs):
        if len(args) >= 2 and isinstance(args[1], int) and args[1] == wanted:
            args = (args[0], found) + tuple(args[2:])
        if kwargs.get("cutoff_year") == wanted:
            kwargs["cutoff_year"] = found
        return fn(*args, **kwargs)
    wrapper.__wrapped__ = fn
    return wrapper


@contextlib.contextmanager
def history_fallback(ctx: Ctx, key: str, year: int):
    """Abruf des Jahres ``year``: fehlt die Adapter-Baseline bis year-1, liest der Adapter die jüngste ältere."""
    name = HISTORY_MODULES.get(key)
    wanted = year - 1
    found = adapter_history_cutoff(ctx, key, wanted) if name else None
    if not name or found is None or found == wanted:
        yield found
        return
    hist = _import(name)
    ctx.log(f"{key}: Adapter-Baseline bis {wanted} gibt es nicht (Jahresabschluss über den Engine-Stand); "
            f"der Abruf {year} nutzt die Adapter-Baseline bis {found} als Stationsverzeichnis.")
    saved: Dict[str, Callable] = {}
    try:
        for fn_name in HISTORY_FUNCS:
            fn = getattr(hist, fn_name, None)
            if fn is not None:
                saved[fn_name] = fn
                setattr(hist, fn_name, _remap_cutoff(fn, wanted, found))
        yield found
    finally:
        for fn_name, fn in saved.items():
            setattr(hist, fn_name, fn)


def adapter_build_started(ctx: Ctx, key: str, cutoff: int) -> bool:
    """Wurde für ``cutoff`` ein Baseline-Aufbau begonnen? Merker des Monitors oder Zwischenstände des Adapters selbst
    (diese gibt es auch für Läufe, die vor Einführung des Merkers gestartet wurden, etwa der laufende Spanien-Aufbau)."""
    if building_marker_path(ctx, key, cutoff).exists():
        return True
    name = BUILD_MODULES.get(key)
    if name:
        try:
            mod = _import(name)
        except Exception:
            mod = None
        for fn_name in ("progress_path", "status_path", "baseline_path", "resource_dir"):
            fn = getattr(mod, fn_name, None) if mod is not None else None
            if fn is None:
                continue
            try:
                if Path(fn(ctx.adapters_dir, cutoff)).exists():
                    return True
            except Exception:
                continue
    prefix = CORE_BUILD_PREFIXES.get(key)
    return bool(prefix and ctx.adapters_dir.is_dir() and any(ctx.adapters_dir.glob(f"{prefix}_through_{cutoff}_*")))


def engine_cutoffs(ctx: Ctx, key: str) -> List[int]:
    pattern = re.compile(rf"^{re.escape(key)}_through_(\d{{4}})_e{E.ENGINE_VERSION}_h{HOOK_VERSION}\.pkl\.gz$")
    if not ctx.engines_dir.is_dir():
        return []
    return sorted(int(m.group(1)) for p in ctx.engines_dir.glob(f"{key}_through_*.pkl.gz") if (m := pattern.match(p.name)))


def prune_engine_caches(ctx: Ctx, key: str, keep_from: int) -> None:
    """Engine-Caches dieser Quelle mit Stichtag vor ``keep_from`` löschen (aktueller und Vorjahresstand bleiben)."""
    for cutoff in engine_cutoffs(ctx, key):
        if cutoff < keep_from:
            engine_cache_path(ctx, key, cutoff).unlink(missing_ok=True)


def _incomplete(message: str, cutoff: int) -> BaselineIncomplete:
    exc = BaselineIncomplete(message)
    exc.cutoff = cutoff                                   # Merker gilt dem Stichtag des unterbrochenen Aufbaus
    return exc


def close_year(ctx: Ctx, spec: Spec) -> Optional[str]:
    """Engine-Cache bis ctx.cutoff aus dem Stand bis ctx.cutoff-1 und dem Jahresvorrat von ctx.cutoff bilden.

    Rückgabe: Hinweis für den Index oder None (nichts zu tun: Stand vorhanden, erzwungener Neuaufbau, neue Quelle).
    Ablauf: Der unveränderte Quellenlauf ruft das abgeschlossene Jahr ab, die Werte fließen in den Jahresvorrat (der seit
    der Einführung in jedem Lauf mitgeschrieben wird), und das Jahr wird aus dem Vorrat an den Vorjahresstand angehängt.
    Solange das Jahresende nicht vollständig geliefert ist (year_coverage) und die Frist läuft, bleibt der Abschluss
    vorläufig und wird in jedem Lauf neu gebildet; er wird nie durch einen Stand mit weniger Daten ersetzt.
    """
    key, year = spec.key, ctx.cutoff
    if spec.run is None or ctx.forced(key):
        return None
    existing = read_engine_cache(ctx, key, year)
    if existing is not None and not (existing.get("closing") or {}).get("provisional"):
        drop_year_stores(ctx, key, through=year)
        return None
    prev_ctx = replace(ctx, year=year, baseline_only=False, force=frozenset(), shadow=[], stage_c_report=None)
    prev = read_engine_cache(ctx, key, year - 1)
    if prev is None:
        if existing is not None:
            return None
        if not adapter_build_started(ctx, key, year - 1):
            older = [c for c in engine_cutoffs(ctx, key) if c < year - 1]
            if older:
                raise YearCloseFailed(f"Engine-Stand nur bis {older[-1]}; ein Abschluss über mehrere Jahre ist nicht vorgesehen. "
                                      f"Neuaufbau mit --force-baseline {key}.")
            return None                                    # neue Quelle: normaler Aufbau bis ctx.cutoff
        ctx.log(f"{spec.label}: Jahreswechsel – setze den unterbrochenen Aufbau bis {year - 1} fort.")
        res_b = SourceResult(spec.key, spec.label, spec.stage, spec.countries)
        try:
            spec.run(replace(prev_ctx, baseline_only=True), res_b)
        except Exception as exc:
            if classify_error(exc) == "building":
                raise _incomplete(f"Baseline bis {year - 1} im Aufbau ({exc}); danach folgt der Abschluss {year}.", year - 1) from exc
            raise YearCloseFailed(f"Fortsetzung des Aufbaus bis {year - 1} gescheitert: {type(exc).__name__}: {exc}") from exc
        finally:
            uninstall_hooks()
        prev = read_engine_cache(ctx, key, year - 1)
        if prev is None:
            raise _incomplete(f"Baseline bis {year - 1} noch nicht vollständig; danach folgt der Abschluss {year}.", year - 1)

    engines = prev["engines"]
    already = [sid for sid, e in engines.items() if E.last_record_year(e) >= year]
    if already:
        raise YearCloseFailed(f"Engine-Stand bis {year - 1} enthält schon Werte aus {year} ({len(already)} Stationen).")

    ctx.log(f"{spec.label}: Jahreswechsel – hänge {year} an den Engine-Stand bis {year - 1} an.")
    store = load_year_store(ctx, key, year)
    res_c = SourceResult(spec.key, spec.label, spec.stage, spec.countries)
    fetch_error: Optional[BaseException] = None
    fetched_values = 0
    try:
        res_c = spec.run(prev_ctx, res_c)
    except Exception as exc:
        fetch_error = exc
    finally:
        uninstall_hooks()
    if fetch_error is None:
        fetched_days, _ = _year_days(res_c.current, year)
        fetched_values = sum(int(tx is not None) + int(tn is not None)
                             for sid, rows in fetched_days.items() if sid in engines for _m, _d, tx, tn in rows)
        merge_year_store(store, res_c.current)
        save_year_store(ctx, store)

    days, latest = store_days(store, engines)
    if not days:
        if fetch_error is not None:
            raise YearCloseFailed(f"Abruf des Jahres {year} gescheitert: {type(fetch_error).__name__}: {fetch_error}") from fetch_error
        raise YearCloseFailed(f"Für {year} liegen keine Tageswerte vorhandener Stationen vor.")
    latest_iso = _stamp_iso(latest)
    coverage = year_coverage(days, year)
    counts = day_counts(days)
    values = sum(int(tx is not None) + int(tn is not None) for rows in days.values() for _m, _d, tx, tn in rows)
    retained = max(0, values - fetched_values)
    provisional = not coverage["complete"] and _today() < close_deadline(key, year)
    old = (existing or {}).get("closing") or {}
    why = _regressed(old, latest_iso, counts, len(days)) if old.get("provisional") else None
    if why:
        # Sicherheitsnetz (der Vorrat wächst nur): fehlt er etwa nach einem älteren Cache-Stand, bleibt der bessere Abschluss.
        ctx.log(f"{spec.label}: neuer Abschluss {year} hätte weniger Daten ({why}); der vorläufige Abschluss bleibt.")
        if not provisional:
            existing["closing"] = dict(old, provisional=False, finalized_at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
            _atomic_pickle(engine_cache_path(ctx, key), existing)
            prune_engine_caches(ctx, key, keep_from=year - 1)
            drop_year_stores(ctx, key, through=year)
        return next((n for n in reversed(existing.get("notes", [])) if n.startswith(f"Jahr {year} an den Engine-Stand")), None)

    new = dict(engines)
    for sid, rows in days.items():
        new[sid] = E.append_year(engines[sid], year, rows)
    store_only = sum(1 for sid in store["stations"] if sid not in engines)
    state = ("vollständig" if coverage["complete"] else
             "vorläufig bis zur vollständigen Lieferung des Jahresendes" if provisional else "nach Ablauf der Frist abgeschlossen")
    parts = [f"{len(days)} Stationen", f"Datenstand {latest_iso}",
             f"Jahresende von {coverage['tail_min_share']:.0%} der {coverage['active_stations']} aktiven Stationen geliefert", state]
    if retained:
        parts.append(f"{retained} Werte aus früheren Abrufen derselben Quelle gehalten")
    if fetch_error is not None:
        parts.append(f"Abruf im neuen Jahr gescheitert ({type(fetch_error).__name__}), Stand aus dem Jahresvorrat")
    if store_only:
        parts.append(f"{store_only} Stationen ohne Vorgeschichte erst beim nächsten Neuaufbau")
    note = f"Jahr {year} an den Engine-Stand bis {year - 1} angehängt ({'; '.join(parts)})."
    stations = dict(prev.get("stations", {}))
    stations.update({sid: m for sid, m in res_c.stations.items() if sid in stations})
    notes = [n for n in prev.get("notes", []) if not n.startswith(f"Jahr {year} an den Engine-Stand")] + [note]
    save_engine_cache(ctx, key, new, stations, notes, closing={
        "year": year, "from_cutoff": year - 1, "provisional": provisional, "latest": latest_iso,
        "stations_appended": len(days), "days_appended": sum(counts), "values": values, "values_retained": retained,
        "coverage": coverage, "day_counts": counts,
        "fetch_error": None if fetch_error is None else f"{type(fetch_error).__name__}: {fetch_error}",
        "closed_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
    # The optional annual count cache must be written before the daily year store is dropped.
    try:
        import europe_kenntage_history as kenntage
        kenntage.append_closed_year(ctx, key, year, days, provisional)
    except Exception as exc:
        ctx.log(f"{spec.label}: Kenntage-Jahresabschluss nicht gespeichert ({exc}).")
    if not provisional:
        prune_engine_caches(ctx, key, keep_from=year - 1)
        drop_year_stores(ctx, key, through=year)
    ctx.log(f"{spec.label}: {note}")
    return note


def run_sources(ctx: Ctx, specs: List[Spec]) -> List[SourceResult]:
    """Alle bekannten Quellen. Ausgewählte werden ausgeführt; Fehler eines Landes stoppen die anderen nicht.
    Nicht ausgewählte oder noch nicht angebundene Quellen bleiben als 'planned' sichtbar (fehlt, nicht ersetzt).

    Stufe C ohne Freigabe (Prüfmodus): Die Quelle läuft nur, wenn sie ausgewählt ist, und landet in ``ctx.shadow``
    statt in der Ergebnisliste. Sie erscheint weder als Quelle noch als fehlend, weil GHCN ihr Land weiter liefert."""
    chosen = {s.key for s in specs}
    results: List[SourceResult] = []
    ctx.shadow = []
    for spec in SPECS:
        shadow = spec.stage == "C" and bool(spec.ghcn_codes) and not stage_c_live(spec, ctx.ghcn_handover)
        if shadow and spec.key not in chosen:
            continue
        res = SourceResult(spec.key, spec.label, spec.stage, spec.countries)
        if spec.key not in chosen:
            res.status = "planned"
            res.message = "noch nicht angebunden" if spec.run is None else "in diesem Lauf nicht ausgewählt"
        elif spec.run is None:
            res.status = "planned"
            res.message = "Adapter noch nicht angebunden (geplant)"
        else:
            started = time.monotonic()
            ctx.log(f"=== {spec.label} ({spec.stage}) ===")
            building_cutoff = ctx.cutoff
            try:
                close_note = close_year(ctx, spec)                     # Jahreswechsel: Vorjahresstand + abgeschlossenes Jahr
                res = spec.run(ctx, res)
                if close_note:
                    res.notes = list(res.notes) + [close_note]
            except Exception as exc:                                  # bewusst breit: ein Land darf die anderen nicht stoppen
                res.status = classify_error(exc)
                res.message = f"{type(exc).__name__}: {exc}"
                building_cutoff = int(getattr(exc, "cutoff", ctx.cutoff))
                if isinstance(exc, YearCloseFailed):
                    res.message += " Nächster Lauf versucht es erneut; Neuaufbau nur mit --force-baseline."
                res.stations, res.engines, res.current = {}, {}, {}
                ctx.log(f"{spec.label}: {res.status.upper()} – {res.message}")
                # Reiner Abrufausfall im laufenden Betrieb: letzter gültiger Stand derselben Quelle, gekennzeichnet.
                # Nicht bei Baseline-Aufbau, Jahresabschluss oder Stufe-C-Prüfmodus (dort zählt nur der echte Abruf).
                may_hold = (res.status == "failed" and not ctx.baseline_only and not shadow
                            and not isinstance(exc, YearCloseFailed))
            else:
                may_hold = False
            finally:
                uninstall_hooks()
            if may_hold:
                try:
                    held = hold_last_valid(ctx, spec, res.message)
                except Exception as hold_exc:                         # Ersatz ist Vorsorge; ohne ihn bleibt 'failed'
                    held = None
                    ctx.log(f"{spec.label}: letzter gültiger Stand nicht lesbar ({type(hold_exc).__name__}: {hold_exc}).")
                if held is not None:
                    res = held
                    ctx.log(f"{spec.label}: STALE – {res.message}")
            if res.status == "ok" and ctx.baseline_only:
                try:
                    import europe_kenntage_history as kenntage
                    kenntage.load_history(ctx, spec.key, ctx.cutoff)
                except Exception as exc:
                    ctx.log(f"{spec.label}: Kenntage-Historie nicht berechnet ({exc}).")
            if res.status == "ok" and res.current and not ctx.baseline_only and res.stale is None:
                try:                                                  # Jahresvorrat für den nächsten Jahreswechsel
                    update_year_store(ctx, spec.key, ctx.year, res.current, res.stations, res.notes)
                except Exception as exc:                              # der Vorrat ist Vorsorge, kein Grund für einen Abbruch
                    ctx.log(f"{spec.label}: Jahresvorrat {ctx.year} nicht gespeichert ({type(exc).__name__}: {exc}).")
            if res.status == "building":                              # Merker: am Jahreswechsel diesen Aufbau fortsetzen
                marker = building_marker_path(ctx, spec.key, building_cutoff)
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_text(json.dumps({"key": spec.key, "cutoff": building_cutoff, "message": res.message,
                                              "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")},
                                             ensure_ascii=False), encoding="utf-8")
            ctx.log(f"{spec.label}: {res.status} ({time.monotonic() - started:.0f} s) {res.message}")
        if shadow:
            res.notes = ["Prüfmodus: nicht exportiert, GHCN liefert dieses Land bis zur Freigabe weiter."] + list(res.notes)
            ctx.shadow.append(res)
            continue
        results.append(res)
    if ctx.shadow:
        ghcn = next((r for r in results if r.key == "ghcn_rest"), None)
        try:
            ctx.stage_c_report = _import("europe_anomaly_stage_c").stage_c_report(ctx, ctx.shadow, ghcn)
        except Exception as exc:                                      # Bericht ist Information, kein Abbruchgrund
            ctx.stage_c_report = {"error": f"{type(exc).__name__}: {exc}"}
            ctx.log(f"Stufe-C-Prüfbericht nicht erstellt: {exc}")
    return results


def _isolated_source(ctx: Ctx, key: str) -> SourceResult:
    """Process isolation is necessary because historical adapters install module-global hooks."""
    return next(r for r in run_sources(ctx, [SPEC_BY_KEY[key]]) if r.key == key)


def run_sources_parallel(ctx: Ctx, specs: List[Spec], jobs: int = 2) -> List[SourceResult]:
    """Only warm, live-source updates are parallel; baseline and year-close stay serial."""
    from concurrent.futures import ProcessPoolExecutor, as_completed
    import multiprocessing
    chosen = {s.key for s in specs}
    if (jobs < 2 or ctx.baseline_only or ctx.force or not specs or
        any(not s.run or (s.stage == "C" and not stage_c_live(s,ctx.ghcn_handover)) or
            not engine_cache_path(ctx,s.key).is_file() for s in specs)):
        ctx.log("Parallel refresh not eligible (cold baseline, shadow, or maintenance); using serial path.")
        return run_sources(ctx,specs)
    # A provisional year closure may need the adapter cache even if an engine file exists.
    if _today().month == 1:
        return run_sources(ctx,specs)
    ctx.shadow = []
    ctx.stage_c_report = None
    results = {}
    child = replace(ctx, workers=max(2,ctx.workers//jobs), log=default_log, shadow=[], _ghcn_all=None)
    with ProcessPoolExecutor(max_workers=jobs, mp_context=multiprocessing.get_context("spawn")) as pool:
        futures = {pool.submit(_isolated_source,child,s.key):s.key for s in specs}
        for f in as_completed(futures):
            key = futures[f]
            # Do not silently publish an incomplete result if a worker crashes.
            results[key] = f.result()
    ordered = []
    for spec in SPECS:
        if spec.key in chosen:
            ordered.append(results[spec.key])
        elif not (spec.stage == "C" and spec.ghcn_codes and not stage_c_live(spec,ctx.ghcn_handover)):
            r = SourceResult(spec.key,spec.label,spec.stage,spec.countries)
            r.message = "noch nicht angebunden" if spec.run is None else "in diesem Lauf nicht ausgewählt"
            ordered.append(r)
    return ordered
