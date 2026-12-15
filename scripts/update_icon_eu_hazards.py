#!/usr/bin/env python3
"""Build five non-overlapping 24-hour hazard maps from DWD ICON-EU GRIB2.

All severities are model-based indicators, NOT official weather warnings.
The script refuses stale/incomplete cycles and never invents missing fields.
Requires numpy and eccodes (ecCodes Python bindings).

Quelle: DWD Open Data v1 (natives ICON-EU-Gitter, Koordinaten aus CLAT/CLON, siehe dwd_icon_v1.py).
Jedes 6/12/24-h-Fenster muss lückenlos abgedeckt sein (Böen, Tmax, Tmin über die Intervalle der
GRIB-Statistik, Regen und Schnee über die Akkumulationsendpunkte). Sonst bricht der Lauf ab und die
zuletzt veröffentlichte Karte bleibt stehen. Die Sichtweite (VIS) bietet der DWD in v1 nicht mehr an;
Nebel kommt dann aus der MOSMIX-L-Sichtweite (VV) der deutschen Stationen (--mosmix, Branch mosmix-data):
Punkte statt Rasterzellen, Gelb bei < 500 m, nur Deutschland. Ohne MOSMIX bleibt die Nebelebene leer
und wird als nicht verfügbar gekennzeichnet.
"""
from __future__ import annotations
import argparse
import base64
import datetime as dt
import json
import logging
import math
import pathlib
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import eccodes

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import dwd_icon_v1 as dwd  # noqa: E402

MODEL = "icon-eu"
ROOT = dwd.ROOT
PARAMETERS = ("VMAX_10M", "TOT_PREC", "SNOW_GSP", "SNOW_CON", "TMAX_2M", "TMIN_2M", "VIS")
REQUIRED = ("VMAX_10M", "TOT_PREC", "SNOW_GSP", "SNOW_CON", "TMAX_2M", "TMIN_2M")
OPTIONAL_REASON = {"fog": "Sichtweite (VIS) stellt der DWD in der Open-Data-Struktur v1 nicht mehr bereit"}
# MOSMIX-L issues every 6 h; an older forecast than this is not combined with an ICON-EU run.
MOSMIX_MAX_AGE_H = 30
# 0.125° is the aggregation grid, not the native ICON-EU model resolution.
# It divides the older 0.25° cells into four independently classified areas.
LAT_MIN, LON_MIN, STEP, ROWS, COLS = 27.0, -26.0, 0.125, 368, 688
DURATIONS = (6, 12, 24)
WINDOWS = tuple((h, h + duration) for duration in DURATIONS
                for h in range(0, 120, duration))

RAIN_LIMITS = {1: (10, 15, 25, 40), 3: (15, 20, 30, 50),
               6: (15, 20, 35, 60), 24: (20, 30, 50, 80)}
LIMITS = {
    "wind": (65, 85, 105, 120),   # 10-m max gust, km/h
    "rain": RAIN_LIMITS,
    "snow": (5, 10, 20, 40),      # 24-h snow-water equivalent, mm

    "heat": (30, 35, 38, 40),     # max 2-m temp, Celsius
    "cold": (-5, -10, -15, -20),  # min 2-m temp, Celsius
    "fog": (500,),  # visibility below 500 m: yellow only (level 1)
}
# Experimental shorter-period snow-water-equivalent guidance (mm).
SNOW_LIMITS = {6: (2.5, 5, 10, 20), 12: (3.5, 7, 15, 30), 24: LIMITS["snow"]}
HAZARDS = tuple(LIMITS)
HTTP_HEADERS = {"User-Agent": "ClimateDashboardICONHazardMonitor/1.0 (public open-data processing)"}
log = logging.getLogger("icon-hazards")


def utcnow():
    return dt.datetime.now(dt.timezone.utc)


def request_bytes(url, retries=3):
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HTTP_HEADERS), timeout=50) as resp:
                raw = resp.read()
            if dwd.is_complete_grib(raw):
                return raw
            raise urllib.error.URLError("abgeschnittene GRIB2-Datei")
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            if isinstance(exc, urllib.error.HTTPError) and exc.code in (403, 404):
                return None
            if attempt == retries - 1:
                log.warning("Download fehlgeschlagen %s: %s", url, exc)
                return None
            time.sleep((attempt + 1) * 3)
    return None


def url_for(cycle, parameter, hour):
    return dwd.url_for(MODEL, parameter, cycle, hour)


def choose_cycle(now):
    # Complete 120-h forecasts are required for all five 24-hour windows: every
    # window endpoint of the accumulations and the final hour of every parameter.
    endpoints = sorted({h for window in WINDOWS for h in window})
    for candidate in dwd.main_cycles(now, every=6, back=4):
        required = {"TOT_PREC": endpoints, "SNOW_GSP": endpoints, "SNOW_CON": endpoints,
                    "VMAX_10M": [120], "TMAX_2M": [120], "TMIN_2M": [120]}
        gaps = dwd.missing_steps(MODEL, candidate, required)
        if not gaps:
            return candidate
        log.info("ICON-EU %s unvollständig: %s", candidate, {k: v[:5] for k, v in gaps.items()})
    raise RuntimeError("Kein vollständiger ICON-EU-Hauptlauf mit +120 h verfügbar")


def decode(raw):
    if raw is None:
        return None
    handle = None
    try:
        data = dwd.payload(raw)
        import tempfile
        # ecCodes requires a real fileno() -- BytesIO is not supported.
        with tempfile.TemporaryFile() as source:
            source.write(data)
            source.seek(0)
            handle = eccodes.codes_grib_new_from_file(source)
            if handle is None:
                return None
            values = dwd.values(handle, np.float32)
            # DWD v1 encodes steps in minutes ("360m"); normalised to hours here.
            start_step, end_step = dwd.normalize_steps(handle)
            layout = (
                int(eccodes.codes_get(handle, "numberOfPoints")),
                str(eccodes.codes_get(handle, "gridType")),
            )
        result = (values, start_step, end_step, layout, handle)
        handle = None  # The caller releases the returned GRIB handle.
        return result
    except Exception as exc:
        log.warning("GRIB-Dekodierung: %s", exc)
        return None
    finally:
        if handle is not None:
            eccodes.codes_release(handle)


def grid_index(handle):
    # Native ICON grid: official cell centres CLAT/CLON of the same run (no lat/lon in the GRIB).
    lat, lon = dwd.coordinates_for(handle, MODEL, fetch=request_bytes, dtype=np.float32)
    r = np.floor((lat - LAT_MIN) / STEP).astype(np.int32)
    c = np.floor((lon - LON_MIN) / STEP).astype(np.int32)
    valid = (r >= 0) & (r < ROWS) & (c >= 0) & (c < COLS)
    return r[valid] * COLS + c[valid], valid


class Aggregator:
    def __init__(self):
        self.index = None
        self.mask = None
        self.layout = None
        self.size = ROWS * COLS
        # The fixed output raster is larger than the actual model domain.
        # Record geographic cells with valid ICON data, including level zero.
        self.domain_cells = np.zeros(self.size, dtype=bool)
        self.domain_initialized = False
        self.data = {key: [np.zeros(self.size, dtype=np.uint8) for _ in WINDOWS]
                     for key in HAZARDS}
        self.metrics = {key: [None for _ in WINDOWS] for key in HAZARDS}
        self.coverage = {key: [0 for _ in WINDOWS] for key in HAZARDS}
        # Statistical intervals (begin, end) actually used per window, for the completeness check.
        self.intervals = {key: [[] for _ in WINDOWS] for key in HAZARDS}

    def ingest(self, raw):
        decoded = decode(raw)
        if decoded is None:
            return None
        values, begin, end, layout, handle = decoded
        try:
            if self.layout is None:
                self.index, self.mask = grid_index(handle)
                self.layout = layout
            elif layout != self.layout:
                raise ValueError("GRIB-Raster ist nicht mit den anderen Parametern identisch")
            return values, begin, end
        finally:
            eccodes.codes_release(handle)

    def aggregate(self, values, reducer="max"):
        if len(values) != len(self.mask):
            raise ValueError("GRIB-Feld hat unerwartete Rastergröße")
        relevant = values[self.mask]
        good = np.isfinite(relevant) & (np.abs(relevant) < 1e15)
        if not self.domain_initialized and np.any(good):
            self.domain_cells[self.index[good]] = True
            self.domain_initialized = True
        out = np.full(self.size, -np.inf if reducer == "max" else np.inf, np.float32)
        if reducer == "max":
            np.maximum.at(out, self.index[good], relevant[good])
        else:
            np.minimum.at(out, self.index[good], relevant[good])
        return out

    def classify(self, key, values, duration=None):
        if key == "wind":
            arr = np.searchsorted(LIMITS["wind"], values * 3.6, side="right")
        elif key == "rain":
            arr = np.searchsorted(RAIN_LIMITS[duration], values, side="right")
        elif key == "snow":
            arr = np.searchsorted(SNOW_LIMITS[duration], values, side="right")
        elif key == "heat":
            arr = np.searchsorted(LIMITS["heat"], values - 273.15, side="right")
        elif key == "cold":
            arr = np.searchsorted((5, 10, 15, 20), 273.15 - values, side="right")
        elif key == "fog":
            # Fog is an informational yellow indicator only, regardless of visibility.
            arr = (values < LIMITS["fog"][0]).astype(np.uint8)
        else:
            raise KeyError(key)
        arr[~np.isfinite(values)] = 0
        return np.asarray(arr, dtype=np.uint8)

    def add(self, key, window, values, duration=None):
        levels = self.classify(key, values, duration)
        np.maximum(self.data[key][window], levels, out=self.data[key][window])
        self.coverage[key][window] += 1


def hours_for(param, available=None):
    if param in ("SNOW_GSP", "SNOW_CON"):
        # Six-hour endpoints permit genuine non-overlapping 6/12/24-h sums.
        return list(range(0, 121, 6))
    if available is not None:
        # DWD v1: every published step up to +120 h (gusts are hourly maxima through +120 h;
        # extremes restart every six hours). Completeness is checked per window afterwards.
        return [h for h in sorted(available) if 0 <= h <= 120]
    if param == "VMAX_10M":
        return list(range(0, 121))
    # ICON-EU main cycles: hourly through +78 h, 3-hourly thereafter
    # (never infer one-hour rain peaks from 3-h data).
    return list(range(0, 79)) + list(range(81, 121, 3))


def download_parameter(cycle, name, available=None):
    result = {}
    hours = hours_for(name, available)
    # Four concurrent requests at most to be considerate of the public server.
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(request_bytes, url_for(cycle, name, hour)): hour for hour in hours}
        for future in as_completed(futures):
            hour = futures[future]
            raw = future.result()
            if raw:
                result[hour] = raw
    log.info("%s: %d/%d GRIB-Dateien", name, len(result), len(hours))
    return result


def cumulative_fields(raws, agg, name):
    result = {}
    for h, raw in sorted(raws.items()):
        decoded = agg.ingest(raw)
        if decoded is None:
            continue
        values, begin, end = decoded
        if end != h:
            log.warning("%s +%s: GRIB-Endstunde %s abweichend", name, h, end)
            continue
        if begin != 0:
            # Never falsely calculate accumulated precipitation differences.
            log.warning("%s +%s: StartStep %s statt 0", name, h, begin)
            continue
        result[h] = values
    return result


def difference(current, previous):
    diff = current - previous
    # A significant reset or change in accumulation convention is unsafe.
    good = np.isfinite(diff)
    if np.count_nonzero(good) == 0:
        return None
    if np.count_nonzero(diff[good] < -0.3) > max(50, int(diff.size * .001)):
        return None
    return np.maximum(diff, 0)


def add_wind(agg, raws):
    for h, raw in sorted(raws.items()):
        if h == 0:
            continue
        decoded = agg.ingest(raw)
        if decoded is None:
            continue
        val, begin, end = decoded
        if end != h or begin < 0 or begin >= h:
            continue
        coarse = agg.aggregate(val)
        for wi, (a, b) in enumerate(WINDOWS):
            if begin >= a and end <= b:
                agg.add("wind", wi, coarse)
                agg.intervals["wind"][wi].append((begin, end))


def add_accum_rain(agg, totals):
    for wi, (start, stop) in enumerate(WINDOWS):
        for duration in RAIN_LIMITS:
            if duration > stop - start:
                continue
            for end in range(start + duration, stop + 1):
                begin = end - duration
                if begin not in totals or end not in totals:
                    continue
                diff = difference(totals[end], totals[begin])
                if diff is None:
                    continue
                agg.add("rain", wi, agg.aggregate(diff), duration=duration)
        if start not in totals or stop not in totals:
            raise RuntimeError("ICON-EU Regen +%d..+%d: benötigte Akkumulation fehlt" % (start, stop))


def add_snow(agg, snow_gsp, snow_con):
    for wi, (start, stop) in enumerate(WINDOWS):
        if not all(h in arr for h in (start, stop) for arr in (snow_gsp, snow_con)):
            raise RuntimeError("ICON-EU Schnee +%d..+%d: benötigte Akkumulation fehlt" % (start, stop))
        a = difference(snow_gsp[stop], snow_gsp[start])
        b = difference(snow_con[stop], snow_con[start])
        if a is None or b is None:
            raise RuntimeError("ICON-EU Schnee +%d..+%d: Akkumulation unplausibel" % (start, stop))
        agg.add("snow", wi, agg.aggregate(a + b), duration=stop - start)


def add_extreme(agg, raws, key):
    for h, raw in sorted(raws.items()):
        decoded = agg.ingest(raw)
        if decoded is None:
            continue
        values, begin, end = decoded
        if end != h or begin < 0 or begin >= h and key != "fog":
            continue
        coarse = agg.aggregate(values, "min" if key in ("cold", "fog") else "max")
        for wi, (a, b) in enumerate(WINDOWS):
            if a < end <= b and (key == "fog" or begin >= a):
                agg.add(key, wi, coarse)
                agg.intervals[key][wi].append((begin, end))


def check_complete(agg, keys=("wind", "heat", "cold")):
    """Every window must be covered without gaps by the statistical intervals actually used."""
    gaps = []
    for key in keys:
        for wi, (a, b) in enumerate(WINDOWS):
            if not dwd.covered(agg.intervals[key][wi], a, b):
                gaps.append("%s +%d..+%d" % (key, a, b))
    if gaps:
        raise RuntimeError("ICON-EU-Zeitfenster unvollständig: " + ", ".join(gaps[:12]))


def pack_levels(arr):
    """Store two levels (0..4) in each byte to halve transfer and decode cost."""
    if np.any(arr > 4):
        raise ValueError("Gefahrenstufe ausserhalb 0..4")
    packed = np.zeros((arr.size + 1) // 2, dtype=np.uint8)
    packed[:] = arr[::2]
    packed[:arr[1::2].size] |= arr[1::2] << 4
    return base64.b64encode(packed.tobytes()).decode("ascii")


def encode_rle_levels(arr):
    """Compact lossless per-cell hazard severity in 3-byte (value, uint16-run) tuples.

    Unlike blurring/interpolation, this preserves every classified grid cell.
    Base64 payloads shrink dramatically for the large level-zero regions.
    """
    if arr.ndim != 1 or np.any(arr > 4):
        raise ValueError("Ungueltige Gefahrenstufen fuer RLE")
    changes = np.flatnonzero(arr[1:] != arr[:-1]) + 1
    stops = np.concatenate(([0], changes, [arr.size]))
    output = bytearray()
    for start, end in zip(stops[:-1], stops[1:]):
        remaining = int(end - start)
        value = int(arr[start])
        while remaining:
            count = min(remaining, 65535)
            output.extend((value, count & 255, count >> 8))
            remaining -= count
    return base64.b64encode(output).decode("ascii")


def mosmix_fog_points(root, cycle, windows=WINDOWS, limit_m=LIMITS["fog"][0], max_age_h=MOSMIX_MAX_AGE_H):
    """Stations with MOSMIX-L visibility below `limit_m` per ICON-EU window (Germany only).

    Each window (a, b] in model hours collects the hourly MOSMIX values valid after a and up to b,
    like the grid hazards. Returns (result, reason); result is None if MOSMIX cannot be used.
    """
    root = pathlib.Path(root)
    try:
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return None, "MOSMIX-Daten nicht lesbar (%s)" % type(exc).__name__
    stations = manifest.get("stations") or []
    frames = (manifest.get("modes") or {}).get("visibility") or []
    if manifest.get("product") != "DWD MOSMIX-L" or len(stations) < 100 or not frames:
        return None, "MOSMIX-Sichtweite fehlt oder ist unvollständig"
    try:
        issue = dt.datetime.fromisoformat(manifest["issue_time"].replace("Z", "+00:00"))
    except (KeyError, TypeError, ValueError):
        return None, "MOSMIX-Ausgabezeit fehlt"
    if abs((cycle - issue).total_seconds()) > max_age_h * 3600:
        return None, "MOSMIX-Lauf %s passt nicht zum ICON-EU-Lauf" % issue.strftime("%d.%m. %H UTC")
    chunks, hourly = {}, {}
    for frame in frames:
        try:
            valid = dt.datetime.fromisoformat(frame["valid"].replace("Z", "+00:00"))
            hour = (valid - cycle).total_seconds() / 3600
            if hour != int(hour):
                continue
            path = frame["path"]
            if path not in chunks:
                chunks[path] = json.loads((root / path).read_text(encoding="utf-8"))["values"]
            values = chunks[path][frame["slot"]]
        except (KeyError, TypeError, ValueError, IndexError, OSError):
            continue
        if isinstance(values, list) and len(values) == len(stations):
            hourly[int(hour)] = values
    result = []
    for start, stop in windows:
        hours = [h for h in range(start + 1, stop + 1) if h in hourly]
        points = []
        for index, station in enumerate(stations):
            series = [hourly[h][index] for h in hours]
            series = [v for v in series if isinstance(v, (int, float)) and not isinstance(v, bool)
                      and math.isfinite(v) and 0 <= v <= 100]
            if not series or min(series) * 1000 >= limit_m:
                continue
            try:
                lat, lon = float(station["lat"]), float(station["lon"])
            except (KeyError, TypeError, ValueError):
                continue
            points.append([round(lat, 3), round(lon, 3), int(round(min(series) * 1000)), str(station.get("name") or "")])
        # Ohne eine einzige MOSMIX-Stunde im Fenster gibt es keine Aussage: None statt leerer Liste,
        # damit die Karte nicht "keine Nebelstationen" (falsche Entwarnung) anzeigt.
        result.append({"points": points if hours else None, "hours": len(hours)})
    meta = {"product": "DWD MOSMIX-L", "parameter": "VV", "issue_time": manifest["issue_time"],
            "stations": len(stations), "region": "Deutschland", "bounds": manifest.get("bounds"),
            "criterion": "Sichtweite < %d m in mindestens einer Stunde des Fensters" % limit_m}
    return {"meta": meta, "windows": result}, None


def build(cycle, output, mosmix_root=None):
    agg = Aggregator()
    steps = {name: dwd.list_steps(MODEL, name, cycle) for name in PARAMETERS}
    missing = [name for name in REQUIRED if not steps.get(name)]
    if missing:
        raise RuntimeError("ICON-EU %s: Parameter fehlen: %s" % (cycle, ", ".join(missing)))
    wind = download_parameter(cycle, "VMAX_10M", steps["VMAX_10M"])
    add_wind(agg, wind)
    rain = cumulative_fields(download_parameter(cycle, "TOT_PREC", steps["TOT_PREC"]), agg, "TOT_PREC")
    add_accum_rain(agg, rain)
    gs = cumulative_fields(download_parameter(cycle, "SNOW_GSP"), agg, "SNOW_GSP")
    cs = cumulative_fields(download_parameter(cycle, "SNOW_CON"), agg, "SNOW_CON")
    add_snow(agg, gs, cs)
    for parameter, key in (("TMAX_2M", "heat"), ("TMIN_2M", "cold")):
        add_extreme(agg, download_parameter(cycle, parameter, steps[parameter]), key)
    unavailable = {}
    fog_points = None
    if steps.get("VIS"):
        add_extreme(agg, download_parameter(cycle, "VIS", steps["VIS"]), "fog")
    else:
        reason = None
        if mosmix_root:
            fog_points, reason = mosmix_fog_points(mosmix_root, cycle)
        if fog_points:
            log.info("Nebel aus MOSMIX-L %s: %d Stationen", fog_points["meta"]["issue_time"],
                     fog_points["meta"]["stations"])
        else:
            unavailable["fog"] = OPTIONAL_REASON["fog"] + (" · " + reason if reason else "")
            log.warning("Nebel: %s", unavailable["fog"])
    for wi, (start, stop) in enumerate(WINDOWS):
        if not agg.coverage["wind"][wi] or not agg.coverage["rain"][wi]:
            raise RuntimeError("Wind/Regen im Zeitfenster %s–%s h nicht verfügbar" % (start, stop))
    check_complete(agg)
    # Bounding rectangle of VALID meteorological model points, not the
    # raster envelope and never the extent of non-zero warning colours.
    if not agg.domain_initialized:
        raise RuntimeError("Keine gültigen ICON-EU-Rasterpunkte für den Kartenausschnitt")
    occupied = np.flatnonzero(agg.domain_cells)
    row, col = np.divmod(occupied, COLS)
    coverage_bounds = {
        "south": LAT_MIN + int(row.min()) * STEP,
        "north": LAT_MIN + (int(row.max()) + 1) * STEP,
        "west": LON_MIN + int(col.min()) * STEP,
        "east": LON_MIN + (int(col.max()) + 1) * STEP,
    }
    log.info("ICON-EU Rasterabdeckung: %s", coverage_bounds)
    generated = utcnow().isoformat().replace("+00:00", "Z")
    for duration in DURATIONS:
        manifest = {
            "schema": 2,
            "product": "DWD ICON-EU Europa-Gefahrenmonitor",
            "run_utc": cycle.isoformat().replace("+00:00", "Z"),
            "generated_utc": generated,
            "duration_h": duration,
            "not_official_warning": True,
            "grid": {"lat_min": LAT_MIN, "lon_min": LON_MIN, "step": STEP,
                     "rows": ROWS, "cols": COLS, "encoding": "rle-u8-base64",
                     "coverage_bounds": coverage_bounds},
            "thresholds": {**LIMITS, "snow_by_duration": SNOW_LIMITS},
            "source": {"layout": "DWD Open Data v1, natives ICON-EU-Gitter",
                       "root": ROOT + "/" + MODEL,
                       "steps": {name: len(steps[name] or []) for name in PARAMETERS}},
            "unavailable": unavailable,
            "fog_source": fog_points["meta"] if fog_points else None,
            "periods": [],
            "notes": {
                "wind": "Maximale 10-m-Böen über verfügbare Modell-Ausgabeintervalle",
                "rain": "Aus TOT_PREC differenzierte exakt verfügbare 1/3/6/24-h-Mengen; Intervalle dürfen nicht länger als das dargestellte Fenster sein",
                "snow": "SNOW_GSP + SNOW_CON, echtes Schneewasseräquivalent über gewählte Fensterlänge, keine Neuschneehöhe",
                "heat": "ICON-EU TMAX_2M, Maximum der verfügbaren Ausgabeintervalle",
                "cold": "ICON-EU TMIN_2M, Minimum der verfügbaren Ausgabeintervalle",
                "fog": unavailable.get("fog") or (
                    "DWD MOSMIX-L Sichtweite an Stationen in Deutschland, Gelb bei < 500 m (maximal Stufe 1); "
                    "Punkte statt Rasterflächen, außerhalb Deutschlands keine Nebelangabe" if fog_points else
                    "ICON-EU Sichtweite, Gelb bei < 500 m (maximal Stufe 1)"),
                "convective": "Gewitter- und Hagelwarnungen werden nicht aus CAPE allein abgeleitet",
            },
        }
        for wi, (start, stop) in enumerate(WINDOWS):
            if stop - start != duration:
                continue
            samples = {key: agg.coverage[key][wi] for key in HAZARDS}
            period_points = {}
            if fog_points:
                samples["fog"] = fog_points["windows"][wi]["hours"]
                period_points["fog"] = fog_points["windows"][wi]["points"]
            manifest["periods"].append({
                "start_h": start,
                "end_h": stop,
                "layers": {key: encode_rle_levels(agg.data[key][wi])
                           if agg.coverage[key][wi] else None for key in HAZARDS},
                "samples": samples,
                "points": period_points,
                "rain_intervals_available": {str(d): sum(
                    1 for h in range(start + d, stop + 1)
                    if h - d in rain and h in rain) if d <= duration else 0
                    for d in RAIN_LIMITS},
            })
        target = output if duration == 24 else output.with_name(
            output.stem + "_" + str(duration) + "h" + output.suffix)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")),
                          encoding="utf-8")
        log.info("%s-h Gefahrenkarte: %s (%.1f KiB)", duration, target,
                 target.stat().st_size / 1024)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument("--cycle", default=None, help="YYYYMMDDHH, sonst neuester vollständiger Hauptlauf")
    parser.add_argument("--mosmix", default=None, type=pathlib.Path,
                        help="Ordner mit manifest.json und maps/visibility aus dem Branch mosmix-data (Nebel)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cycle = (dt.datetime.strptime(args.cycle, "%Y%m%d%H").replace(tzinfo=dt.timezone.utc)
             if args.cycle else choose_cycle(utcnow()))
    log.info("ICON-EU Hauptlauf: %s UTC", cycle)
    build(cycle, args.output, args.mosmix)


if __name__ == "__main__":
    main()
