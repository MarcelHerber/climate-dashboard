from __future__ import annotations
from collections.abc import Mapping
from datetime import datetime, timezone
import numpy as np
import pandas as pd
DAILY_COLUMNS = ['station', 'date', 'tmax', 'tmax_source', 'tmin', 'tmin_source', 'n_obs', 'utc_offset_h', 'qc_flag']
TEMP_RANGE = (-90.0, 60.0)

def compute_daily(reports: pd.DataFrame, longitudes: Mapping[str, float], min_obs: int=6, min_span_hours: float=15.0, allow_derived: bool=True, complete_only: bool=True, now: datetime | None=None, grace_hours: float=1.0) -> pd.DataFrame:
    if reports.empty:
        return pd.DataFrame(columns=DAILY_COLUMNS)
    df = reports.copy()
    for col in ('temp', 'tmax', 'tmin'):
        df[col] = pd.to_numeric(df[col], errors='coerce').astype(float)
    df['utc_offset_h'] = df['station'].map(lambda s: round(longitudes.get(s, 0.0) / 15.0 * 4) / 4)
    df['local_time'] = df['obs_time'] + pd.to_timedelta(df['utc_offset_h'], unit='h')
    df['date'] = df['local_time'].dt.date
    grouped = df.groupby(['station', 'date'], sort=True)
    agg = grouped.agg(rep_tmax=('tmax', 'max'), rep_tmin=('tmin', 'min'), obs_max=('temp', 'max'), obs_min=('temp', 'min'), n_obs=('temp', 'count'), utc_offset_h=('utc_offset_h', 'first'))
    with_temp = df[df['temp'].notna()]
    span = with_temp.groupby(['station', 'date'])['local_time'].agg(lambda s: (s.max() - s.min()).total_seconds() / 3600.0)
    agg['span_h'] = span.reindex(agg.index).fillna(0.0)
    derived_ok = allow_derived & (agg['n_obs'] >= min_obs) & (agg['span_h'] >= min_span_hours)
    has_tx = agg['rep_tmax'].notna()
    agg['tmax'] = np.where(has_tx, np.fmax(agg['rep_tmax'], agg['obs_max']), np.where(derived_ok, agg['obs_max'], np.nan))
    agg['tmax_source'] = np.where(has_tx, 'reported', np.where(derived_ok & agg['obs_max'].notna(), 'derived', None))
    has_tn = agg['rep_tmin'].notna()
    agg['tmin'] = np.where(has_tn, np.fmin(agg['rep_tmin'], agg['obs_min']), np.where(derived_ok, agg['obs_min'], np.nan))
    agg['tmin_source'] = np.where(has_tn, 'reported', np.where(derived_ok & agg['obs_min'].notna(), 'derived', None))
    agg['qc_flag'] = None
    for col in ('tmax', 'tmin'):
        bad = agg[col].notna() & ((agg[col] < TEMP_RANGE[0]) | (agg[col] > TEMP_RANGE[1]))
        agg.loc[bad, col] = np.nan
        agg.loc[bad, f'{col}_source'] = None
        agg.loc[bad, 'qc_flag'] = 'out_of_range'
    inconsistent = agg['tmax'].notna() & agg['tmin'].notna() & (agg['tmax'] < agg['tmin'])
    agg.loc[inconsistent, ['tmax', 'tmin']] = np.nan
    agg.loc[inconsistent, ['tmax_source', 'tmin_source']] = None
    agg.loc[inconsistent, 'qc_flag'] = 'tmax_below_tmin'
    out = agg.reset_index()
    if complete_only:
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        day_end_utc = pd.to_datetime(out['date']).dt.tz_localize('UTC') + pd.Timedelta(days=1) - pd.to_timedelta(out['utc_offset_h'], unit='h') + pd.Timedelta(hours=grace_hours)
        out = out[day_end_utc <= pd.Timestamp(now)]
    out = out[out['tmax'].notna() | out['tmin'].notna() | out['qc_flag'].notna()]
    return out[DAILY_COLUMNS].reset_index(drop=True)
