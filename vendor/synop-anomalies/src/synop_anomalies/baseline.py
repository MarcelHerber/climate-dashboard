from __future__ import annotations
import gzip
import io
import logging
from pathlib import Path
import numpy as np
import pandas as pd
from .http import HttpClient, NotFound
log = logging.getLogger(__name__)
QUANTILE_LEVELS = np.arange(1, 100)
QUANTILE_COLUMNS = [f'q{int(q)}' for q in QUANTILE_LEVELS]
ELEMENTS = ('TMAX', 'TMIN')
BASELINE_COLUMNS = ['element', 'doy', 'n', 'n_years', 'mean', 'std', *QUANTILE_COLUMNS]
_LEAP_DOY = {d.month * 100 + d.day: d.dayofyear for d in pd.date_range('2000-01-01', '2000-12-31', freq='D')}

def day_of_year_366(dates) -> np.ndarray:
    dt = pd.DatetimeIndex(pd.to_datetime(dates))
    keys = dt.month * 100 + dt.day
    return np.asarray([_LEAP_DOY[k] for k in keys], dtype=int)

def parse_ghcnd_station_csv(raw: bytes) -> pd.DataFrame:
    if raw[:2] == b'\x1f\x8b':
        raw = gzip.decompress(raw)
    df = pd.read_csv(io.BytesIO(raw), header=None, names=['id', 'date', 'element', 'value', 'mflag', 'qflag', 'sflag', 'obstime'], dtype=str, keep_default_na=False)
    if not df.empty and df.iloc[0]['id'].upper() == 'ID':
        df = df.iloc[1:]
    df = df[df['element'].isin(ELEMENTS) & (df['qflag'].str.strip() == '')]
    df = df.assign(value=pd.to_numeric(df['value'], errors='coerce'))
    df = df[df['value'].notna() & (df['value'] != -9999)]
    out = pd.DataFrame({'date': pd.to_datetime(df['date'], format='%Y%m%d', errors='coerce'), 'element': df['element'].to_numpy(), 'value': df['value'].to_numpy(dtype=float) / 10.0})
    return out[out['date'].notna()].reset_index(drop=True)

def compute_baseline(obs: pd.DataFrame, start_year: int=1991, end_year: int=2020, window_days: int=7, min_years: int=20) -> pd.DataFrame:
    rows = []
    obs = obs[(obs['date'].dt.year >= start_year) & (obs['date'].dt.year <= end_year)]
    for element in ELEMENTS:
        sub = obs[obs['element'] == element]
        doy = day_of_year_366(sub['date']) if len(sub) else np.array([], dtype=int)
        years = sub['date'].dt.year.to_numpy()
        values = sub['value'].to_numpy(dtype=float)
        for d in range(1, 367):
            dist = np.abs(doy - d)
            dist = np.minimum(dist, 366 - dist)
            mask = dist <= window_days
            sample = values[mask]
            n_years = int(np.unique(years[mask]).size)
            if n_years < min_years or sample.size < 2:
                rows.append([element, d, int(sample.size), n_years, np.nan, np.nan, *[np.nan] * 99])
                continue
            rows.append([element, d, int(sample.size), n_years, float(sample.mean()), float(sample.std(ddof=1)), *np.percentile(sample, QUANTILE_LEVELS).tolist()])
    return pd.DataFrame(rows, columns=BASELINE_COLUMNS)

class BaselineStore:

    def __init__(self, client: HttpClient, cache_dir: Path, ghcnd_base_url: str, start_year: int=1991, end_year: int=2020, window_days: int=7, min_years: int=20) -> None:
        self.client = client
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.base_url = ghcnd_base_url.rstrip('/') + '/'
        self.params = dict(start_year=start_year, end_year=end_year, window_days=window_days, min_years=min_years)
        self._memory: dict[str, pd.DataFrame | None] = {}

    def _path(self, ghcnd_id: str) -> Path:
        p = self.params
        return self.cache_dir / f"{ghcnd_id}_{p['start_year']}-{p['end_year']}_w{p['window_days']}_m{p['min_years']}.csv.gz"

    def get(self, ghcnd_id: str) -> pd.DataFrame | None:
        if ghcnd_id in self._memory:
            return self._memory[ghcnd_id]
        path = self._path(ghcnd_id)
        missing_marker = path.with_suffix('.missing')
        baseline: pd.DataFrame | None
        if path.exists():
            baseline = pd.read_csv(path)
        elif missing_marker.exists():
            baseline = None
        else:
            try:
                raw = self.client.get(f'{self.base_url}by_station/{ghcnd_id}.csv.gz')
            except NotFound:
                log.warning('No GHCNd file for %s', ghcnd_id)
                missing_marker.touch()
                self._memory[ghcnd_id] = None
                return None
            obs = parse_ghcnd_station_csv(raw)
            baseline = compute_baseline(obs, **self.params)
            baseline.to_csv(path, index=False)
        self._memory[ghcnd_id] = baseline
        return baseline
