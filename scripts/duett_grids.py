"""Incremental, per-pixel DUETT month sums. Only complete UTC days are committed."""
import argparse
import gzip
import struct
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np
from build_hyras_tmean_regions import build_masks, load_states
from build_monthly_outlook_duett import (
    BASE, get, hour_keys, load_sdu, remap_duett_2km, source_candidates,
)

# Native centres of the SDU 1 km Germany grid in ETRS89 / LAEA Europe.
X = 3976500. + 1000 * np.arange(740)
Y = 2639500. + 1000 * np.arange(940)
SHAPE = len(Y), len(X)


def read_month(path, month):
    with np.load(path, allow_pickle=False) as pack:
        through = date.fromisoformat(str(pack["through"]))
        values = pack["minutes"]
        substitutes = json.loads(str(pack["substitutes"]))
        if (through.strftime("%Y-%m") != month or values.shape != SHAPE
                or not np.array_equal(pack["x"], X) or not np.array_equal(pack["y"], Y)
                or not np.isfinite(values).any() or np.nanmin(values) < 0
                or np.nanmax(values) > through.day * 1440):
            raise ValueError(f"Bad cache for {month}")
        return through, values, substitutes


def decode_hour(stamp, blobs, mask):
    """Try alternate revisions. Fill holes only with concurrent official DUETT."""
    field = None
    used = None
    for resolution in ("1km", "2km"):
        for filename, blob in blobs(stamp, resolution):
            try:
                x, y, part = load_sdu(blob)
                if resolution == "1km":
                    if not np.array_equal(x, X) or not np.array_equal(y, Y):
                        raise ValueError("unexpected EPSG:3035 grid")
                else:
                    part = remap_duett_2km(x, y, part, X, Y)
                if field is None:
                    field = np.full(SHAPE, np.nan, np.float32)
                add = mask & ~np.isfinite(field) & np.isfinite(part)
                if add.any():
                    field[add] = part[add]
                    if resolution == "2km":
                        used = filename
                if np.isfinite(field[mask]).all():
                    return field, used
            except (OSError, ValueError, RuntimeError) as exc:
                print(f"Rejected {filename}: {exc}", flush=True)
    if field is None or np.isfinite(field[mask]).mean() < .99:
        raise ValueError(f"No usable DUETT field for {stamp}")
    # Missing pixels propagate into the sum, never into a zero-filled estimate.
    return field, used


def update(target, previous, work, output, workers):
    month = target.strftime("%Y-%m")
    first = target.replace(day=1)
    prior = previous / (month + ".npz")
    if prior.exists():
        last, total, substitutes = read_month(prior, month)
        first = last + timedelta(days=1)
    else:
        total, substitutes = np.zeros(SHAPE, np.float32), {}
    if first > target:
        return
    work.mkdir(parents=True, exist_ok=True)
    mask = build_masks(load_states(work), X, Y)["Deutschland"]
    listing = get(BASE, timeout=120).decode()
    files = {r: source_candidates(listing, month.replace("-", ""), r) for r in ("1km", "2km")}

    def download(filename):
        try:
            return get(BASE + filename, timeout=40)
        except RuntimeError as err:
            print(err, flush=True)
            return None

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i in range((target - first).days + 1):
            day = first + timedelta(days=i)
            stamps = hour_keys(day)
            jobs = {}
            for stamp in stamps:
                options = files["1km"].get(stamp) or files["2km"].get(stamp)
                if options:
                    jobs[options[0]] = pool.submit(download, options[0])

            def blobs(stamp, resolution):
                for name in files[resolution].get(stamp, []):
                    blob = jobs[name].result() if name in jobs else download(name)
                    if blob:
                        yield name, blob

            # Decode serially: netCDF4/HDF5 is not thread safe.
            daily = np.zeros(SHAPE, np.float32)
            for stamp in stamps:
                field, replacement = decode_hour(stamp, blobs, mask)
                daily += field
                total += field
                if replacement:
                    substitutes[stamp] = replacement
            coverage = np.isfinite(total[mask]).mean()
            if coverage < .98:
                raise ValueError(f"Insufficient complete cells: {coverage:.1%}")
            # North-first, tenths of a minute, 65535 reserved for missing cells.
            folder = output / "days"
            folder.mkdir(parents=True, exist_ok=True)
            header = json.dumps({"day": day.isoformat(), "substitutes": [s for s in stamps if s in substitutes]}).encode()
            if np.nanmin(daily) < 0 or np.nanmax(daily) > 1440:
                raise ValueError(f"Bad daily total for {day}")
            body = np.where(np.isfinite(daily), np.rint(daily * 10), 65535)[::-1].astype("<u2")
            raw = struct.pack("<I", len(header)) + header + body.tobytes()
            (folder / f"{day}.gz").write_bytes(gzip.compress(raw, compresslevel=3, mtime=0))
            print(f"{day}: {coverage:.2%} coverage, {len(substitutes)} substitute hours", flush=True)
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output / (month + ".npz"), through=target.isoformat(), x=X, y=Y,
                        minutes=total, substitutes=json.dumps(substitutes, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dates", nargs="+", type=date.fromisoformat)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    for target in args.dates:
        update(target, Path("previous"), Path("work"), Path("grids"), args.workers)
