#!/usr/bin/env python3
"""DWD DUETT 1-km hourly sunshine -> observed daily regional totals (hours).

Uses the current 1-km EPSG:3035 product SDU (unit: minutes per synoptic
hour ending at HH:50 UTC). Only 24-hour-complete days are accepted; an
incomplete day is never silently treated as overcast. Previously processed
days can be reused from the dedicated data branch.

DWD file names, both accepted (DWD dropped the revision on 2026-12-01 12:50 UTC):
  SDU_duett_1km_DE_60min_202612011150_008.nc   (with revision)
  SDU_duett_1km_DE_60min_202612011250.nc       (without revision)
"""
from __future__ import annotations

import argparse
import calendar
import csv
import zipfile
import io
import json
import re
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import requests
import xarray as xr
from pyproj import Transformer

from build_hyras_tmean_regions import EXPECTED_STATES, build_masks, load_states

BASE = "https://opendata.dwd.de/climate_environment/CDC/grids_germany/hourly/duett/sunshine_duration/recent/"
REGIONS = ("Deutschland", *EXPECTED_STATES)
# The revision suffix is optional: findall() yields "" for files without one.
PATTERN = re.compile(r'href="(SDU_duett_1km_DE_60min_(\d{12})(?:_([A-Za-z0-9]+))?\.nc)"')
USER_AGENT = "climate-dashboard-duett-sunshine/1.0 (+GitHub Actions)"
MIN_COVERAGE = .90
SDK_BASE = "https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/kl/recent/"
SDK_MIN_STATIONS = 45
SDK_MAX_NEAREST_M = 60000
SDK_MAX_SECOND_M = 100000


def revision_rank(revision: str) -> tuple[int, str]:
    """Order of candidate files for one timestamp.

    An explicit DWD revision outranks a file without one (so already published
    days keep their source file); among explicit revisions the highest wins.
    """
    return (1, revision) if revision else (0, "")


def source_candidates(html: str, year_month: str, resolution: str = "1km") -> dict[str, list[str]]:
    """All official candidate files, preferred revision first."""
    candidates: dict[str, set[tuple[tuple[int, str], str]]] = {}
    if resolution not in ("1km", "2km"):
        raise ValueError("Unsupported DUETT resolution")
    pattern = PATTERN if resolution == "1km" else re.compile(PATTERN.pattern.replace("_1km_", "_2km_"))
    for filename, timestamp, revision in pattern.findall(html):
        if not timestamp.startswith(year_month) or timestamp[-2:] != "50":
            continue
        candidates.setdefault(timestamp, set()).add((revision_rank(revision), filename))
    return {stamp: [name for _, name in sorted(files, reverse=True)]
            for stamp, files in candidates.items()}


def source_index(html: str, year_month: str) -> dict[str, str]:
    """One file per UTC synoptic hourly timestamp, chosen by revision_rank()."""
    return {stamp: files[0] for stamp, files in source_candidates(html, year_month).items()}


def hour_keys(day: date) -> list[str]:
    return [day.strftime("%Y%m%d") + f"{hour:02d}50" for hour in range(24)]


def consecutive_days(index: dict[str, str], through: date) -> list[str]:
    current = through.replace(day=1)
    days = []
    while current <= through:
        if not all(stamp in index for stamp in hour_keys(current)):
            break
        days.append(current.isoformat())
        current += timedelta(days=1)
    return days


def get(url: str, *, timeout: int = 80, retries: int = 3) -> bytes:
    error = None
    for attempt in range(retries):
        try:
            response = requests.get(url, timeout=timeout, headers={"User-Agent": USER_AGENT})
            response.raise_for_status()
            return response.content
        except (requests.RequestException, OSError) as exc:
            error = exc
            if attempt + 1 < retries:
                time.sleep(attempt + 1)
    raise RuntimeError(f"DUETT request failed: {url}: {error}")


def load_sdu(blob: bytes) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Read decoded SDU minutes, preserving CF missing-value masking."""
    with tempfile.NamedTemporaryFile(suffix=".nc") as file:
        file.write(blob)
        file.flush()
        with xr.open_dataset(file.name, mask_and_scale=True, decode_times=False) as ds:
            if "SDU" not in ds.data_vars:
                raise ValueError(f"DUETT SDU missing: {list(ds.data_vars)}")
            da = ds["SDU"].squeeze(drop=True)
            if da.ndim != 2:
                raise ValueError(f"DUETT SDU has unexpected dimensions {da.dims}")
            units = str(da.attrs.get("units", "")).lower().strip()
            if units not in ("min", "minutes", "minute"):
                raise ValueError(f"Unexpected DUETT SDU units: {units!r}")
            ydim = next((d for d in da.dims if d.lower() == "y"), None)
            xdim = next((d for d in da.dims if d.lower() == "x"), None)
            if not xdim or not ydim:
                raise ValueError(f"DUETT grid coordinates missing: {da.dims}")
            da = da.transpose(ydim, xdim)
            x = np.asarray(da[xdim].values, dtype=np.float64)
            y = np.asarray(da[ydim].values, dtype=np.float64)
            arr = np.asarray(da.values, dtype=np.float32)
            if arr.shape != (len(y), len(x)):
                raise ValueError("DUETT grid mismatch")
            # Physically impossible positive values and missing codes are invalid.
            arr[~np.isfinite(arr) | (arr < 0) | (arr > 60.01)] = np.nan
            return x, y, arr


def describe_sdu(blob: bytes) -> str:
    """Raw NetCDF metadata for rejected hours, without altering any values."""
    try:
        with tempfile.NamedTemporaryFile(suffix=".nc") as file:
            file.write(blob)
            file.flush()
            with xr.open_dataset(file.name, mask_and_scale=False, decode_times=False) as ds:
                da = ds["SDU"]
                raw = np.asarray(da.values)
                finite = raw[np.isfinite(raw)]
                values, counts = np.unique(finite, return_counts=True)
                top = np.argsort(counts)[-6:][::-1]
                common = [(float(values[i]), int(counts[i])) for i in top]
                attrs = {k: str(v) for k, v in da.attrs.items()
                         if k in ("units", "_FillValue", "missing_value", "scale_factor",
                                  "add_offset", "valid_range", "valid_min", "valid_max")}
                return (f"bytes={len(blob)} dims={dict(da.sizes)} dtype={raw.dtype} "
                        f"finite={finite.size}/{raw.size} common_raw={common} attrs={attrs}")
    except Exception as exc:
        return f"bytes={len(blob)} metadata unavailable: {exc}"


def area_hourly_minutes(field: np.ndarray, masks: dict[str, np.ndarray], coverage: float = MIN_COVERAGE) -> dict[str, float]:
    result: dict[str, float] = {}
    valid = np.isfinite(field)
    for region, mask in masks.items():
        if field.shape != mask.shape:
            raise ValueError(f"DUETT mask mismatch: {region}")
        spatial = mask & valid
        fraction = int(spatial.sum()) / max(1, int(mask.sum()))
        if fraction < coverage:
            raise ValueError(f"DUETT {region} spatial coverage {fraction:.1%} < {coverage:.0%}")
        result[region] = float(np.mean(field[spatial]))
    return result


def remap_duett_2km(x, y, field, target_x, target_y):
    """DWD 2-km EPSG:3034 -> 1-km EPSG:3035 grid, nearest cell, no extrapolation.

    The two official DUETT products use different CRSs. Never treat their
    coordinates or regional masks as interchangeable. Preserve missing cells.
    """
    axes = []
    for axis in (x, y):
        axis = np.asarray(axis, dtype=float)
        if axis.ndim != 1 or len(axis) < 2 or not np.all(np.isfinite(axis)):
            raise ValueError("Invalid DUETT 2-km axis")
        delta = np.diff(axis)
        if not (np.all(delta > 0) or np.all(delta < 0)):
            raise ValueError("Nonmonotonic DUETT 2-km axis")
        spacing = float(np.median(np.abs(delta)))
        if np.isclose(spacing, 2.0, rtol=.01):
            axis = axis * 1000.0
        elif not np.isclose(spacing, 2000.0, rtol=.01):
            raise ValueError(f"Unexpected DUETT 2-km axis spacing: {spacing}")
        if not np.allclose(np.abs(np.diff(axis)), 2000., rtol=.01):
            raise ValueError("Irregular DUETT 2-km grid")
        axes.append(axis)
    sx, sy = axes
    if field.shape != (len(sy), len(sx)):
        raise ValueError("DUETT 2-km grid shape mismatch")
    xx, yy = np.meshgrid(target_x, target_y)
    tx, ty = Transformer.from_crs(3035, 3034, always_xy=True).transform(xx, yy)
    def nearest(axis, values):
        step = float(axis[1] - axis[0])
        frac = (values - axis[0]) / step
        valid = np.isfinite(frac) & (frac >= -.5) & (frac < len(axis)-.5)
        idx = np.clip(np.floor(np.where(valid, frac, 0.) + .5).astype(int), 0, len(axis)-1)
        return idx, valid
    ix, vx = nearest(sx, tx)
    iy, vy = nearest(sy, ty)
    return np.where(vx & vy, field[iy, ix], np.nan)


def sdk_day_value(blob: bytes, day: str) -> float | None:
    """DWD daily SDK, hours. Whitespace in legacy CSV headers is intentional."""
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        member = next((name for name in archive.namelist()
                       if "produkt_klima_tag" in name.lower() and name.lower().endswith(".txt")), None)
        if member is None:
            return None
        reader = csv.DictReader(io.StringIO(archive.read(member).decode("latin-1")), delimiter=";")
        for raw in reader:
            row = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
            if row.get("MESS_DATUM") != day.replace("-", ""):
                continue
            try:
                value = float(row.get("SDK", "").replace(",", "."))
            except ValueError:
                continue
            if np.isfinite(value) and 0 <= value <= 24:
                return value
    return None


def sdk_interpolate(x, y, masks, positions, readings):
    """Provisional daily area estimate from actual DWD stations, not a DUETT raster.

    Use the verified DUETT grid and all region cells (including small states).
    Require 3 nearest station candidates, at least 2 within 100 km, nearest <=60 km,
    and >=90% valid area in EVERY region. Distances are EPSG:3035 metres.
    """
    if len(readings) < SDK_MIN_STATIONS:
        raise ValueError(f"Too few SDK stations: {len(readings)} < {SDK_MIN_STATIONS}")
    names = sorted(readings)
    transform = Transformer.from_crs(4326, 3035, always_xy=True)
    sx, sy = transform.transform([positions[k][1] for k in names],
                                 [positions[k][0] for k in names])
    coords = np.column_stack((sx, sy))
    values = np.asarray([readings[k] for k in names], dtype=float)
    if not np.all(np.isfinite(coords)) or not np.all(np.isfinite(values)) or np.any((values < 0) | (values > 24)):
        raise ValueError("Invalid SDK station data")
    union = np.logical_or.reduce(list(masks.values()))
    iy, ix = np.nonzero(union)
    points = np.column_stack((np.asarray(x)[ix], np.asarray(y)[iy]))
    field = np.full(union.shape, np.nan, dtype=np.float64)
    interpolated = np.full(len(points), np.nan)
    for start in range(0, len(points), 800):
        end = min(start + 800, len(points))
        dist2 = np.square(points[start:end, None, :] - coords[None, :, :]).sum(axis=2)
        nearest = np.argpartition(dist2, 2, axis=1)[:, :3]
        d2 = np.take_along_axis(dist2, nearest, axis=1)
        nearby = d2 <= SDK_MAX_SECOND_M ** 2
        w = np.where(nearby, 1 / np.maximum(d2, 1000 ** 2), 0.0)
        valid = (nearby.sum(axis=1) >= 2) & (d2.min(axis=1) <= SDK_MAX_NEAREST_M ** 2)
        interpolated[start:end][valid] = ((values[nearest[valid]] * w[valid]).sum(axis=1)
                                          / w[valid].sum(axis=1))
    field[iy, ix] = interpolated
    result, coverage = {}, {}
    for region, mask in masks.items():
        valid = mask & np.isfinite(field)
        fraction = int(valid.sum()) / max(1, int(mask.sum()))
        if fraction < MIN_COVERAGE:
            raise ValueError(f"SDK {region} coverage {fraction:.1%} < {MIN_COVERAGE:.0%}")
        result[region] = round(float(field[valid].mean()), 4)
        coverage[region] = round(fraction, 4)
    return result, coverage


def sdk_fallback(day, x, y, masks, workers):
    """Obtain independent daily SDK station data for a rejected DUETT day."""
    listing = get(SDK_BASE, timeout=120).decode("latin-1")
    ids = set(re.findall(r"tageswerte_KL_(\d{5})_akt\.zip", listing))
    metadata = get(SDK_BASE + "KL_Tageswerte_Beschreibung_Stationen.txt").decode("latin-1")
    positions = {}
    stamp = day.replace("-", "")
    pattern = re.compile(r"^\s*(\d{5})\s+(\d{8})\s+(\d{8})\s+-?\d+\s+([\d.]+)\s+([\d.]+)")
    for line in metadata.splitlines():
        m = pattern.match(line)
        if m and m[2] <= stamp <= m[3]:
            lat, lon = float(m[4]), float(m[5])
            if 46 < lat < 56 and 5 < lon < 16:
                positions[m[1]] = (lat, lon)
    selected = sorted(ids.intersection(positions))
    readings = {}
    with ThreadPoolExecutor(max_workers=min(workers, 12)) as pool:
        futures = {pool.submit(get, SDK_BASE + f"tageswerte_KL_{station}_akt.zip"): station
                   for station in selected}
        for future in as_completed(futures):
            try:
                value = sdk_day_value(future.result(), day)
                if value is not None:
                    readings[futures[future]] = value
            except (ValueError, RuntimeError, OSError, zipfile.BadZipFile):
                continue
    values, coverage = sdk_interpolate(x, y, masks, positions, readings)
    return values, {"kind": "dwd_sdk_idw", "stations": len(readings),
                    "min_area_coverage": min(coverage.values()), "coverage": coverage,
                    "method": "DWD daily SDK station readings, 1 km EPSG:3035 grid, 3-nearest IDW; provisional estimate, not DUETT"}


def validate_previous(previous: dict, month: str) -> tuple[list[str], dict[str, list[float]]]:
    if not previous or previous.get("month") != month:
        return [], {name: [] for name in REGIONS}
    if previous.get("schema_version") != 1 or previous.get("forecast") is not False:
        raise ValueError("Unexpected cached DUETT schema")
    days = previous.get("dates", [])
    if not isinstance(days, list) or any(not isinstance(d, str) for d in days):
        raise ValueError("Invalid cached DUETT dates")
    start = date.fromisoformat(month + "-01")
    expected = [(start + timedelta(days=i)).isoformat() for i in range(len(days))]
    if days != expected or previous.get("data_through") != (days[-1] if days else None):
        raise ValueError("Non-contiguous cached DUETT sunshine observations")
    results = {}
    for region in REGIONS:
        d = previous.get("regions", {}).get(region, {}).get("daily", [])
        if len(d) != len(days) or any(v is None or not 0 <= float(v) <= 24 for v in d):
            raise ValueError(f"Invalid cached DUETT region {region}")
        results[region] = [float(v) for v in d]
    return days, results


def build(*, today: date, previous: dict | None, work: Path, workers: int = 8) -> dict:
    target_day = today - timedelta(days=1)
    month = target_day.strftime("%Y-%m")
    listing = get(BASE, timeout=120).decode("utf-8", errors="replace")
    candidates = source_candidates(listing, target_day.strftime("%Y%m"))
    candidates_2km = source_candidates(listing, target_day.strftime("%Y%m"), "2km")
    index = {stamp: files[0] for stamp, files in candidates.items()}
    available = consecutive_days(index, target_day)
    existing_days, daily = validate_previous(previous or {}, month)
    if len(available) < len(existing_days) or not available:
        # No complete first day yet is a legitimate observation-free outlook.
        # Keep verified observations if a temporary listing omission occurs.
        print(f"Incomplete DUETT listing in {month}; retaining {len(existing_days)} verified days", flush=True)
        available = existing_days
    # Only reuse prior days fully within the currently complete contiguous range.
    keep = 0
    while keep < len(existing_days) and keep < len(available) and existing_days[keep] == available[keep]:
        keep += 1
    for name in REGIONS:
        daily[name] = daily[name][:keep]

    cached_sources = (previous or {}).get("day_sources", {}) if (previous or {}).get("month") == month else {}
    day_sources = {day: cached_sources[day] for day in existing_days[:keep]
                   if cached_sources.get(day, {}).get("kind") in ("dwd_sdk_idw", "duett_2km_hours")}
    # Recheck previously estimated days when the official hours are listed again.
    # Do not re-download days already verified from DUETT.
    process_days = [day for day in available[:keep]
                    if day in day_sources and all(stamp in candidates for stamp in hour_keys(date.fromisoformat(day)))]
    process_days += available[keep:]
    masks = None
    expected_x = expected_y = None
    def aggregate(blob: bytes, stamp: str) -> dict[str, float]:
        nonlocal expected_x, expected_y, masks
        x, y, field = load_sdu(blob)
        if expected_x is None:
            new_masks = build_masks(load_states(work), x, y)
        elif (x.shape != expected_x.shape or y.shape != expected_y.shape
              or not np.array_equal(x, expected_x) or not np.array_equal(y, expected_y)):
            raise ValueError(f"DUETT spatial grid changed for {stamp}")
        else:
            new_masks = masks
        result = area_hourly_minutes(field, new_masks)
        if expected_x is None:
            expected_x, expected_y, masks = x, y, new_masks
        return result

    for day in process_days:
        stamps = hour_keys(date.fromisoformat(day))
        failures = []
        with ThreadPoolExecutor(max_workers=min(workers, 12)) as pool:
            futures = {pool.submit(get, BASE + index[stamp]): stamp for stamp in stamps}
            grids = {}
            for future in as_completed(futures):
                stamp = futures[future]
                for i, filename in enumerate(candidates[stamp]):
                    blob = None
                    try:
                        blob = future.result() if i == 0 else get(BASE + filename)
                        grids[stamp] = aggregate(blob, stamp)
                        if i:
                            print(f"DUETT valid alternate revision: {stamp} {filename}", flush=True)
                        break
                    except (ValueError, RuntimeError, OSError) as exc:
                        detail = describe_sdu(blob) if blob is not None else "download failed"
                        print(f"DUETT rejected {stamp} {filename}: {exc}; {detail}", flush=True)
                if stamp not in grids:
                    failures.append(stamp)
        # Replace ONLY rejected 1-km hours with the parallel official DWD
        # 2-km product. All 24 hours and the same 90% area checks still apply.
        replacements = {}
        if failures and masks is not None:
            for stamp in sorted(failures):
                for filename in candidates_2km.get(stamp, []):
                    try:
                        x, y, field = load_sdu(get(BASE + filename))
                        remapped = remap_duett_2km(x, y, field, expected_x, expected_y)
                        grids[stamp] = area_hourly_minutes(remapped, masks)
                        replacements[stamp] = filename
                        print(f"DUETT valid 2km substitute: {stamp} {filename}", flush=True)
                        break
                    except (ValueError, RuntimeError, OSError) as exc:
                        print(f"DUETT 2km rejected {stamp} {filename}: {exc}", flush=True)
        failures = [stamp for stamp in failures if stamp not in grids]
        day_index = available.index(day)
        if len(grids) != 24:
            failed = ", ".join(sorted(failures))
            if day_index < keep and day in day_sources:
                print(f"DUETT still incomplete {day}; retaining previously verified substitute day", flush=True)
                continue
            if masks is None:
                raise ValueError(f"Not all DUETT hours valid for {day}; failed UTC timestamps: {failed}; no verified grid")
            try:
                day_values, provenance = sdk_fallback(day, expected_x, expected_y, masks, workers)
            except Exception as exc:
                raise ValueError(f"Not all DUETT hours valid for {day}; failed UTC timestamps: {failed}; SDK fallback unavailable: {exc}") from exc
            provenance["failed_duett_hours"] = sorted(failures)
            day_sources[day] = provenance
            print(f"DUETT {day}: provisional SDK area estimate ({provenance['stations']} stations, min coverage {provenance['min_area_coverage']:.1%}); failed hours {failed}", flush=True)
        else:
            day_values = {name: round(sum(grids[stamp][name] for stamp in stamps) / 60, 4)
                          for name in REGIONS}
            if replacements:
                day_sources[day] = {"kind": "duett_2km_hours",
                                    "hours": replacements,
                                    "method": "Official DWD DUETT 2km EPSG:3034, nearest-cell remapped to EPSG:3035; 90% regional coverage"}
            else:
                day_sources.pop(day, None)
            print(f"DUETT day complete: {day} (2km substitute hours: {len(replacements)})", flush=True)
        for name in REGIONS:
            if day_index < len(daily[name]):
                daily[name][day_index] = day_values[name]
            else:
                daily[name].append(day_values[name])

    dates = available
    return {
        "schema_version": 1,
        "product": "state_monthly_duett_sunshine_observations",
        "source": ("DWD DUETT SDU 1km + flagged official 2km substitute hours and/or provisional SDK station estimates"
                   if day_sources else "DWD DUETT SDU 1km synoptic 60min (satellite + stations)"),
        "day_sources": day_sources,
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "month": month,
        "data_through": dates[-1] if dates else None,
        "dates": dates,
        "days_in_month": calendar.monthrange(target_day.year, target_day.month)[1],
        "regions_order": list(REGIONS),
        "regions": {
            name: {
                "daily": daily[name],
                "running": [round(sum(daily[name][:i+1]), 3) for i in range(len(dates))],
            }
            for name in REGIONS
        },
        "unit": "h",
        "forecast": False,
        "complete": len(dates) == calendar.monthrange(target_day.year, target_day.month)[1],
        "method": "24 UTC synoptic hours (00:50-23:50) per DUETT day; SDU minutes/60; area mean EPSG:3035, min 90% coverage each hour; flagged official DUETT 2km hours are remapped EPSG:3034 to EPSG:3035; flagged SDK days are whole-day provisional station IDW estimates (different daily observation convention possible), min 90% spatial coverage in every region; no zero-filled missing hours",
        "station_note": "DUETT already blends stations and satellite; independent station checks should not be added again to the area mean.",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--work", type=Path, default=Path("/tmp/duett-work"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.workers <= 12:
        parser.error("--workers must be between 1 and 12")
    previous = json.loads(args.previous.read_text()) if args.previous and args.previous.is_file() else None
    args.work.mkdir(parents=True, exist_ok=True)
    payload = build(today=datetime.now(timezone.utc).date(), previous=previous, work=args.work, workers=args.workers)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("DUETT current-month sunshine hours:", payload["month"], payload["data_through"], "regions:", len(payload["regions"]))


if __name__ == "__main__":
    main()
