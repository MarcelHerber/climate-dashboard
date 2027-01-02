#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib
import hashlib
import time
from functools import lru_cache
import requests
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import xarray as xr

try:
    from hyras_temperature_rank import (
        season_start, PRODUCTS, date_codes, dequantize_temperature, extract_products, quantize_temperature,
    )
except ModuleNotFoundError:
    from scripts.hyras_temperature_rank import (
        season_start, PRODUCTS, date_codes, dequantize_temperature, extract_products, quantize_temperature,
    )

PARAM_MODULES = {
    "tmean": "build_hyras_tmean_regions",
    "tmax": "build_hyras_tmax_regions",
    "tmin": "build_hyras_tmin_regions",
}
DEFAULT_FACTOR = 1


def historical_dates_for_target(year: int, target: date) -> np.ndarray:
    start = np.datetime64(season_start(target.replace(year=year)))
    end = np.datetime64(f"{year:04d}-{target.month:02d}-{target.day:02d}") + np.timedelta64(1, "D")
    return np.arange(start, end, dtype="datetime64[D]")


def _source_module(parameter: str):
    if parameter not in PARAM_MODULES:
        raise ValueError(f"Unbekannter HYRAS-Temperaturparameter: {parameter}")
    return importlib.import_module(PARAM_MODULES[parameter])


def _unpack_prepared(module: Any, ds: xr.Dataset):
    prepared = module.prepare_da(ds)
    if len(prepared) == 6:
        da, td, ydim, xdim, x, y = prepared
    elif len(prepared) == 4:
        da, td, x, y = prepared
        dims = [d for d in da.dims if d != td]
        if len(dims) != 2:
            raise RuntimeError(f"Unerwartete Raumdimensionen: {da.dims}")
        ydim, xdim = dims
    else:
        raise RuntimeError(f"Unerwartete prepare_da-Rückgabe ({len(prepared)} Elemente)")
    return da, td, ydim, xdim, np.asarray(x, dtype=float), np.asarray(y, dtype=float)


def _year_cache_path(cache_root: Path, parameter: str, factor: int, year: int) -> Path:
    return cache_root / parameter / f"factor{factor}" / f"days_{year}.npz"


def _load_year_cache(path: Path, *, year: int, factor: int):
    if not path.exists():
        return None
    try:
        with np.load(path, allow_pickle=False) as data:
            cached_year = int(np.asarray(data["year"]).item())
            cached_factor = int(np.asarray(data["factor"]).item())
            codes = np.asarray(data["date_codes"], dtype=np.uint16)
            values = np.asarray(data["values"], dtype=np.int16)
            x = np.asarray(data["x"], dtype=float)
            y = np.asarray(data["y"], dtype=float)
    except Exception:
        return None
    if cached_year != year or cached_factor != factor or values.ndim != 3:
        return None
    if values.shape[0] != codes.size or values.shape[1:] != (y.size, x.size):
        return None
    if not codes.size:
        return None
    return codes, values, x, y


def _save_year_cache(path: Path, *, year: int, factor: int, codes, values, x, y) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        year=np.asarray(year, dtype=np.int16),
        factor=np.asarray(factor, dtype=np.int16),
        date_codes=np.asarray(codes, dtype=np.uint16),
        values=np.asarray(values, dtype=np.int16),
        x=np.asarray(x, dtype=np.float64),
        y=np.asarray(y, dtype=np.float64),
    )


def _retry(operation):
    for attempt in range(5):
        try:
            return operation()
        except (requests.RequestException, OSError, ValueError) as error:
            if attempt == 4:
                raise
            print(f"HYRAS Übertragung erneut versuchen: {error}", flush=True)
            time.sleep(2**attempt)


@lru_cache(maxsize=1)
def _archive_index():
    def read():
        response = requests.get("https://raw.githubusercontent.com/MarcelHerber/"
                                "climate-dashboard/hyras-data/daily_archive_1km/index.json",
                                timeout=(15,60))
        response.raise_for_status()
        return response.json()["parameters"]
    return _retry(read)


def _download_checked(url, path, checksum=None):
    def fetch():
        digest = hashlib.sha256()
        start = time.monotonic()
        part = path.with_suffix(".part")
        with requests.get(url, stream=True, timeout=(15,60)) as response:
            response.raise_for_status()
            with part.open("wb") as stream:
                for block in response.iter_content(256*1024):
                    if time.monotonic() - start > 240:
                        raise TimeoutError(url)
                    digest.update(block)
                    stream.write(block)
        if checksum and digest.hexdigest() != checksum:
            raise ValueError(f"Checksum mismatch: {path.name}")
        part.replace(path)
    _retry(fetch)


@lru_cache(maxsize=3)
def _daily_files(module):
    return module.latest_daily_files(_retry(module.daily_listing))


def _build_year_cache(module: Any, parameter: str, year: int, factor: int, cache_root: Path, work: Path, quarter):
    path = _year_cache_path(cache_root / str(quarter), parameter, factor, year)
    cached = _load_year_cache(path, year=year, factor=factor)
    if cached is not None:
        print(f"Cache: {parameter} {year}", flush=True)
        return cached

    work.mkdir(parents=True, exist_ok=True)
    meta = _archive_index()[parameter].get(str(year), {})
    if meta.get("complete_year"):
        archive = work / meta["archive_file"]
        if not archive.exists():
            _download_checked(meta["release_asset_url"], archive, meta["archive_sha256"])
        with np.load(archive, allow_pickle=False) as data:
            days = data["date_codes"]
            keep = days // 100 // 3 == quarter
            codes = days[keep]
            packed = data["values"][keep, ::factor, ::factor]
            sx, sy = data["x"][::factor], data["y"][::factor]
        _save_year_cache(path, year=year, factor=factor, codes=codes, values=packed, x=sx, y=sy)
        return codes, packed, sx, sy
    files = _daily_files(module)
    filename = files.get(year)
    if not filename:
        raise RuntimeError(f"HYRAS-{parameter}: Tagesdatei für {year} fehlt")
    work.mkdir(parents=True, exist_ok=True)
    nc_path = work / filename
    if not nc_path.exists():
        _download_checked(f"{module.DAILY_BASE}/{filename}", nc_path)

    with xr.open_dataset(nc_path, decode_times=True) as ds:
        da, td, ydim, xdim, x, y = _unpack_prepared(module, ds)
        times = np.asarray(da[td].values).astype("datetime64[D]")
        codes_all = date_codes(times)
        keep = (codes_all // 100 // 3 == quarter)
        indices = np.flatnonzero(keep)
        if not indices.size:
            raise RuntimeError(f"HYRAS-{parameter} {year}: Saisondaten unvollständig ({indices.size} Tage)")
        sampled = da.isel({td: indices, ydim: slice(None, None, factor), xdim: slice(None, None, factor)})
        arr = np.asarray(sampled.values, dtype=np.float32)
        arr[~np.isfinite(arr)] = np.nan
        sx = x[::factor]
        sy = y[::factor]
        codes = codes_all[keep]

    packed = quantize_temperature(arr)
    _save_year_cache(path, year=year, factor=factor, codes=codes, values=packed, x=sx, y=sy)

    print(f"Neu gecacht: {parameter} {year} · {arr.shape[1]}×{arr.shape[2]} · {path.stat().st_size/1024/1024:.1f} MB", flush=True)
    return codes, packed, sx, sy


def _times_from_codes(year: int, codes: np.ndarray) -> np.ndarray:
    return np.asarray(
        [f"{year:04d}-{int(code)//100:02d}-{int(code)%100:02d}" for code in codes],
        dtype="datetime64[D]",
    )


def _collect_shard_fields(*, parameter: str, start_year: int, end_year: int,
                          targets: list[date], factor: int,
                          cache_root: Path, work: Path):
    if not targets:
        raise ValueError("Mindestens ein Zieldatum ist erforderlich")
    module = _source_module(parameter)
    years = np.arange(start_year, end_year + 1, dtype=int)
    target_fields = {
        target: {key: [] for key in PRODUCTS}
        for target in targets
    }
    x_ref = y_ref = None

    from calendar import monthrange
    for year in years.tolist():
        for target in targets:
            day = min(target.day, monthrange(year, target.month)[1])
            hist_target = date(year, target.month, day)
            start = season_start(hist_target)
            missing_dec = start.year < 1951
            pieces, axes = [], []
            for source_year in range(max(start.year, 1951), year+1):
                quarter = 4 if source_year < year else target.month // 3
                codes, packed, x, y = _build_year_cache(
                    module, parameter, source_year, factor, cache_root, work, quarter)
                if x_ref is None:
                    x_ref, y_ref = x, y
                elif not np.allclose(x, x_ref) or not np.allclose(y, y_ref):
                    raise RuntimeError(f"HYRAS-{parameter}: Rasterabweichung {source_year}")
                axes.append(_times_from_codes(source_year, codes))
                pieces.append(dequantize_temperature(packed))
            if missing_dec:
                axes.insert(0, np.arange('1950-12-01','1951-01-01',dtype='datetime64[D]'))
                pieces.insert(0, np.full((31,len(y),len(x)),np.nan,dtype=np.float32))
            products = extract_products(np.concatenate(axes), np.concatenate(pieces), hist_target)
            if missing_dec:
                products["season_to_date"][:] = np.nan
            if day != target.day:
                products["day"][:] = np.nan
            for key in PRODUCTS:
                target_fields[target][key].append(np.asarray(products[key], dtype=np.float32))

    assert x_ref is not None and y_ref is not None
    return years, x_ref, y_ref, target_fields


def _save_shard(*, parameter: str, target: date, years, x, y,
                product_fields, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output,
        parameter=np.asarray(parameter),
        target_date=np.asarray(target.isoformat()),
        years=years,
        x=np.asarray(x, dtype=np.float64),
        y=np.asarray(y, dtype=np.float64),
        **{
            key: np.stack(product_fields[key], axis=0).astype(np.float32)
            for key in PRODUCTS
        },
    )
    print(
        f"Shard fertig: {parameter} {int(years[0])}–{int(years[-1])} · "
        f"{target.isoformat()} · {output}",
        flush=True,
    )


def build_shard(*, parameter: str, start_year: int, end_year: int, target: date,
                factor: int, cache_root: Path, work: Path, output: Path) -> None:
    years, x, y, fields = _collect_shard_fields(
        parameter=parameter,
        start_year=start_year,
        end_year=end_year,
        targets=[target],
        factor=factor,
        cache_root=cache_root,
        work=work,
    )
    _save_shard(
        parameter=parameter,
        target=target,
        years=years,
        x=x,
        y=y,
        product_fields=fields[target],
        output=output,
    )


def build_shards(*, parameter: str, start_year: int, end_year: int,
                 targets: list[date], factor: int, cache_root: Path,
                 work: Path, output_dir: Path) -> None:
    years, x, y, fields = _collect_shard_fields(
        parameter=parameter,
        start_year=start_year,
        end_year=end_year,
        targets=targets,
        factor=factor,
        cache_root=cache_root,
        work=work,
    )
    for target in targets:
        output = output_dir / (
            f"{parameter}_{start_year}_{end_year}_{target.isoformat()}.npz"
        )
        _save_shard(
            parameter=parameter,
            target=target,
            years=years,
            x=x,
            y=y,
            product_fields=fields[target],
            output=output,
        )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parameter", choices=sorted(PARAM_MODULES), required=True)
    ap.add_argument("--start-year", type=int, required=True)
    ap.add_argument("--end-year", type=int, required=True)
    ap.add_argument("--target-date")
    ap.add_argument(
        "--target-dates",
        help="Kommagetrennte Zieldaten; Caches werden pro Jahr nur einmal geladen.",
    )
    ap.add_argument("--factor", type=int, default=DEFAULT_FACTOR)
    ap.add_argument("--cache-root", default="/tmp/hyras-temperature-rank-history")
    ap.add_argument("--work", default="/tmp/hyras-temperature-rank-work")
    ap.add_argument("--output")
    ap.add_argument("--output-dir")
    args = ap.parse_args()

    if args.factor < 1:
        raise SystemExit("--factor muss >= 1 sein")
    if bool(args.target_date) == bool(args.target_dates):
        raise SystemExit("Genau eines von --target-date oder --target-dates angeben")

    common = dict(
        parameter=args.parameter,
        start_year=args.start_year,
        end_year=args.end_year,
        factor=args.factor,
        cache_root=Path(args.cache_root),
        work=Path(args.work) / args.parameter,
    )

    if args.target_dates:
        if not args.output_dir:
            raise SystemExit("--output-dir ist mit --target-dates erforderlich")
        targets = [
            date.fromisoformat(value.strip())
            for value in args.target_dates.split(",")
            if value.strip()
        ]
        if not targets:
            raise SystemExit("--target-dates enthält kein gültiges Datum")
        build_shards(
            **common,
            targets=targets,
            output_dir=Path(args.output_dir),
        )
    else:
        if not args.output:
            raise SystemExit("--output ist mit --target-date erforderlich")
        build_shard(
            **common,
            target=date.fromisoformat(args.target_date),
            output=Path(args.output),
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
