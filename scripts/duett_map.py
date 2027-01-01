"""Pack complete DUETT YTD cells and matching DWD climate normals, north first."""
import argparse
import calendar
import gzip
import json
import struct
from datetime import date
from pathlib import Path

import numpy as np
from pyproj import Transformer
from build_hyras_tmean_regions import build_masks, load_states
from build_monthly_outlook_climatology import (
    SUPPORTED_REFERENCES, SUN_URL, ascii_grid, download, sunshine_filename,
)
from duett_grids import X, Y, SHAPE, read_month


def observed(folder, end):
    total = np.zeros(SHAPE, np.float64)
    replacements = []
    for m in range(1, end.month + 1):
        key = f"{end.year}-{m:02}"
        last, minutes, subs = read_month(folder / (key + ".npz"), key)
        if last != min(end, date(end.year, m, calendar.monthrange(end.year, m)[1])):
            raise ValueError(f"Incomplete or inconsistent month: {key}")
        total += minutes
        replacements.extend(subs)
    return total / 60, sorted(replacements)


def month_fraction(daily, period, end):
    if daily["reference_period"] != period:
        raise ValueError("Wrong daily reference")
    # Completed months always use the full DWD monthly normal (including February).
    if end.day == calendar.monthrange(end.year, end.month)[1]:
        return 1.
    curve = daily["months"][f"{end.month:02}"]["regions"]["Deutschland"]["running_h"]
    if len(curve) < end.day or not np.isfinite(curve).all() or min(curve) < 0 or np.any(np.diff(curve) < 0) or curve[-1] <= 0:
        raise ValueError("Invalid daily sunshine reference")
    return curve[end.day-1] / curve[-1]


def normal(work, period, end, first=1):
    daily = json.loads((work / ("daily_sun_reference_" + period.replace("-", "_") + ".json")).read_text())
    fraction = month_fraction(daily, period, end)
    total = None
    for m in range(first, end.month + 1):
        name = sunshine_filename(m, period)
        sx, sy, hours = ascii_grid(download(SUN_URL + name, work / name))
        if total is None:
            x, y = sx, sy
            total = np.zeros_like(hours, dtype=np.float64)
        elif not np.array_equal(x, sx) or not np.array_equal(y, sy):
            raise ValueError("DWD reference grid changed")
        total += hours * (fraction if m == end.month else 1)
    # ESRI rows run north to south, while DUETT y increases northwards.
    tx, ty = Transformer.from_crs(3035, 31467, always_xy=True).transform(*np.meshgrid(X, Y))
    ix = np.rint((tx - x[0]) / (x[1] - x[0])).astype(int)
    iy = np.rint((ty - y[0]) / (y[1] - y[0])).astype(int)
    valid = (ix >= 0) & (ix < len(x)) & (iy >= 0) & (iy < len(y))
    field = np.full(SHAPE, np.nan)
    field[valid] = total[iy[valid], ix[valid]]
    return field, fraction


def geography(states, stations):
    project = Transformer.from_crs(4326, 3035, always_xy=True)
    def xy(lon, lat):
        east, north = project.transform(lon, lat)
        return (east-X[0])/1000 + .5, (Y[-1]-north)/1000 + .5

    borders = []
    for f in states.values():
        g = f["geometry"]
        groups = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for polygon in groups:
            for ring in polygon:
                borders.append([[round(v, 1) for v in xy(*pair[:2])] for pair in ring])
    places = []
    for row in json.loads(stations.read_text())["stations"]:
        code, name, state, _, lat, lon = row[:6]
        if lat is not None and lon is not None:
            x, y = xy(float(lon), float(lat))
            if 0 <= x < len(X) and 0 <= y < len(Y):
                places.append([name, code, state, int(x), int(y)])
    # A sparse geographic mesh supports bilinear coordinate readout in the browser.
    lon, lat = Transformer.from_crs(3035, 4326, always_xy=True).transform(
        *np.meshgrid(X[0] - 500 + np.arange(38)*20000, Y[-1] + 500 - np.arange(48)*20000))
    return dict(borders=borders, places=places, coords=np.stack([lon,lat], axis=2).round(5).tolist())


def encode(field):
    if np.nanmin(field) < 0 or np.nanmax(field) >= 6553.5:
        raise ValueError("Out of range")
    return np.where(np.isfinite(field), np.rint(field * 10), 65535)[::-1].astype("<u2").tobytes()


def publish_months(folder, work, output, dates):
    """Publish each calendar month independently. Replace the open month daily."""
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    manifest = output / "months.json"
    done = json.loads(manifest.read_text()) if manifest.exists() else {}
    mask = build_masks(load_states(work), X, Y)["Deutschland"]
    for key, through in sorted(dates.items()):
        path = output / (key + ".bin.gz")
        if done.get(key) == through and path.exists():
            continue
        end, minutes, subs = read_month(folder / (key + ".npz"), key)
        if end.isoformat() != through or through < done.get(key, ""):
            raise ValueError(f"Stale month: {key}")
        fields = [minutes / 60.]
        fractions = {}
        for period in SUPPORTED_REFERENCES:
            field, fractions[period] = normal(work, period, end, first=end.month)
            fields.append(field)
        for field in fields:
            field[~mask] = np.nan
            if np.isfinite(field[mask]).mean() < .95:
                raise ValueError(f"Insufficient coverage: {key}")
        meta = dict(version=1, through=through, start=key + "-01", width=len(X), height=len(Y),
                    periods=SUPPORTED_REFERENCES, substitutes=sorted(subs), fractions=fractions)
        header = json.dumps(meta, separators=(",", ":")).encode()
        stream = struct.pack("<I", len(header)) + header + b"".join(map(encode, fields))
        path.write_bytes(gzip.compress(stream, compresslevel=5, mtime=0))
        done[key] = through
        print("Month", key, through, flush=True)
    manifest.write_text(json.dumps(done, sort_keys=True))


def publish(folder, work, output, stations, end):
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    catalog = output / "index.json"
    years = json.loads(catalog.read_text()) if catalog.exists() else {}
    key = str(end.year)
    if years.get(key, "") > end.isoformat():
        raise ValueError("Cannot replace a newer map")
    values, replacements = observed(folder, end)
    states = load_states(work)
    mask = build_masks(states, X, Y)["Deutschland"]
    values[~mask] = np.nan
    fields = [values]
    fractions = {}
    for period in SUPPORTED_REFERENCES:
        base, fractions[period] = normal(work, period, end)
        base[~mask] = np.nan
        fields.append(base)
    for field in fields:
        if np.isfinite(field[mask]).mean() < .95 or np.nanmean(field) <= 0:
            raise ValueError("Insufficient grid coverage")
    meta = dict(version=1, through=end.isoformat(), width=len(X), height=len(Y),
                periods=SUPPORTED_REFERENCES, substitutes=replacements, fractions=fractions,
                **geography(states, stations))
    header = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode()
    stream = struct.pack("<I", len(header)) + header + b"".join(map(encode, fields))
    (output / (key + ".bin.gz")).write_bytes(gzip.compress(stream, compresslevel=6, mtime=0))
    years[key] = end.isoformat()
    catalog.write_text(json.dumps(years, sort_keys=True))
    print(end, len(replacements), "substitutions,", [round(np.nanmean(f), 2) for f in fields], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--grids", type=Path, default=Path("grids"))
    p.add_argument("--work", type=Path, default=Path("refs"))
    p.add_argument("--output", type=Path, default=Path("maps"))
    p.add_argument("--stations", type=Path, default=Path("station_archive_index.json"))
    args = p.parse_args()
    dates = json.loads((args.grids / "through.json").read_text())
    publish_months(args.grids, args.work, args.output, dates)
    existing = args.output / "index.json"
    years = json.loads(existing.read_text()) if existing.exists() else {}
    for year in sorted({k[:4] for k in dates}):
        through = max(d for d in dates.values() if d.startswith(year + "-"))
        if through > years.get(year, "") or year == max(dates)[:4]:
            publish(args.grids, args.work, args.output, args.stations, date.fromisoformat(through))
