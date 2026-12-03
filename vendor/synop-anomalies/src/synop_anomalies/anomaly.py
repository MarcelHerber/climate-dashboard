from __future__ import annotations
from collections.abc import Mapping
import numpy as np
import pandas as pd
from .baseline import QUANTILE_COLUMNS, QUANTILE_LEVELS, day_of_year_366
ANOMALY_COLUMNS = ['station', 'ghcnd_id', 'date', 'element', 'value', 'source', 'baseline_mean', 'baseline_std', 'baseline_n_years', 'anomaly', 'z', 'percentile', 'beyond_baseline_range', 'direction', 'intensity', 'is_anomaly']
INTENSITY_LEVELS = ((3.0, 'extreme'), (2.0, 'strong'), (1.5, 'notable'))

def classify_intensity(z: float) -> str | None:
    if z is None or not np.isfinite(z):
        return None
    for threshold, label in INTENSITY_LEVELS:
        if abs(z) >= threshold:
            return label
    return 'normal'

def percentile_rank(value: float, quantiles: np.ndarray) -> tuple[float, bool]:
    if not np.isfinite(value) or not np.all(np.isfinite(quantiles)):
        return (np.nan, False)
    if value < quantiles[0]:
        return (0.0, True)
    if value > quantiles[-1]:
        return (100.0, True)
    return (float(np.interp(value, quantiles, QUANTILE_LEVELS)), False)

def compute_anomalies(daily: pd.DataFrame, baselines: Mapping[str, pd.DataFrame], ghcnd_ids: Mapping[str, str] | None=None, z_threshold: float=2.0, allowed_sources: tuple[str, ...]=('reported', 'derived')) -> pd.DataFrame:
    if daily.empty or not baselines:
        return pd.DataFrame(columns=ANOMALY_COLUMNS)
    long_parts = []
    for col, element in (('tmax', 'TMAX'), ('tmin', 'TMIN')):
        part = daily[['station', 'date', col, f'{col}_source']].rename(columns={col: 'value', f'{col}_source': 'source'})
        part = part[part['value'].notna() & part['source'].isin(allowed_sources)]
        long_parts.append(part.assign(element=element))
    long = pd.concat(long_parts, ignore_index=True)
    if long.empty:
        return pd.DataFrame(columns=ANOMALY_COLUMNS)
    long['doy'] = day_of_year_366(long['date'])
    base = pd.concat([b.assign(station=wmo) for wmo, b in baselines.items() if b is not None and (not b.empty)], ignore_index=True) if baselines else pd.DataFrame()
    if base.empty:
        return pd.DataFrame(columns=ANOMALY_COLUMNS)
    merged = long.merge(base, on=['station', 'element', 'doy'], how='inner')
    merged = merged[merged['mean'].notna() & (merged['std'] > 0)]
    if merged.empty:
        return pd.DataFrame(columns=ANOMALY_COLUMNS)
    values = merged['value'].to_numpy(dtype=float)
    q = merged[QUANTILE_COLUMNS].to_numpy(dtype=float)
    ranks = [percentile_rank(v, q[i]) for i, v in enumerate(values)]
    out = pd.DataFrame({'station': merged['station'].to_numpy(), 'ghcnd_id': merged['station'].map(ghcnd_ids or {}).to_numpy(), 'date': merged['date'].to_numpy(), 'element': merged['element'].str.lower().to_numpy(), 'value': values, 'source': merged['source'].to_numpy(), 'baseline_mean': merged['mean'].to_numpy(dtype=float), 'baseline_std': merged['std'].to_numpy(dtype=float), 'baseline_n_years': merged['n_years'].to_numpy(dtype=int)})
    out['anomaly'] = out['value'] - out['baseline_mean']
    out['z'] = out['anomaly'] / out['baseline_std']
    out['percentile'] = [r[0] for r in ranks]
    out['beyond_baseline_range'] = [r[1] for r in ranks]
    out['direction'] = np.where(out['z'] >= 0, 'warm', 'cold')
    out['intensity'] = out['z'].map(classify_intensity)
    out['is_anomaly'] = out['z'].abs() >= z_threshold
    for col in ('anomaly', 'z', 'percentile', 'baseline_mean', 'baseline_std'):
        out[col] = out[col].round(2)
    return out[ANOMALY_COLUMNS].sort_values(['date', 'station', 'element']).reset_index(drop=True)
