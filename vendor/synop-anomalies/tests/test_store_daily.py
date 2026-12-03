from datetime import date, datetime, timezone
import pandas as pd
import pytest
from synop_anomalies.daily import compute_daily
from synop_anomalies.store import ReportStore
from synop_anomalies.tac import SynopReport

def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)

def test_store_upsert_respects_correction_priority(tmp_path):
    store = ReportStore(tmp_path / 'db.sqlite')
    t = utc(2026, 12, 2, 18)
    store.upsert_reports([SynopReport('10384', t, temp=5.0, tmax=7.0, bbb='CCA')])
    store.upsert_reports([SynopReport('10384', t, temp=4.0, tmax=6.0)])
    store.upsert_reports([SynopReport('10384', t, temp=4.5, tmax=6.5, bbb='CCB')])
    df = store.load_reports(utc(2026, 12, 2), utc(2026, 12, 3))
    assert len(df) == 1
    assert df.iloc[0]['tmax'] == 6.5
    assert str(df['obs_time'].dt.tz) == 'UTC'

def test_store_processed_files_and_prune(tmp_path):
    store = ReportStore(tmp_path / 'db.sqlite')
    store.mark_processed('a.txt', utc(2026, 12, 1, 10), 5)
    assert store.is_processed('a.txt') and (not store.is_processed('b.txt'))
    assert store.last_file_time() == utc(2026, 12, 1, 10)
    store.upsert_reports([SynopReport('1', utc(2026, 10, 1)), SynopReport('1', utc(2026, 12, 1))])
    assert store.prune(utc(2026, 11, 1)) == 1

def reports_df(rows):
    df = pd.DataFrame(rows, columns=['station', 'obs_time', 'temp', 'tmax', 'tmin'])
    df['obs_time'] = pd.to_datetime(df['obs_time'], utc=True)
    return df

def europe_day(station='10384', day=2):
    rows = []
    for h in range(0, 24, 3):
        tmax = 8.0 if h == 18 else None
        tmin = -1.0 if h == 6 else None
        rows.append((station, f'2026-12-{day:02d}T{h:02d}:00Z', 2.0 + (h == 15) * 5, tmax, tmin))
    return rows

def test_daily_reported_extremes_combined_with_synoptic():
    df = reports_df(europe_day())
    daily = compute_daily(df, {'10384': 13.4}, now=utc(2026, 12, 4))
    row = daily[daily['date'] == date(2026, 12, 2)].iloc[0]
    assert row['tmax'] == 8.0 and row['tmax_source'] == 'reported'
    assert row['tmin'] == -1.0 and row['tmin_source'] == 'reported'
    assert row['utc_offset_h'] == 1.0

def test_daily_synoptic_temp_above_reported_tx_wins():
    rows = europe_day()
    rows.append(('10384', '2026-12-02T21:00Z', 9.5, None, None))
    daily = compute_daily(reports_df(rows), {'10384': 13.4}, now=utc(2026, 12, 4))
    assert daily.iloc[0]['tmax'] == 9.5

def test_daily_derived_when_no_tx_tn():
    rows = [('99999', f'2026-12-02T{h:02d}:00Z', float(h), None, None) for h in range(0, 24, 3)]
    daily = compute_daily(reports_df(rows), {}, now=utc(2026, 12, 4))
    row = daily.iloc[0]
    assert row['tmax'] == 21.0 and row['tmax_source'] == 'derived'
    assert row['tmin'] == 0.0 and row['tmin_source'] == 'derived'
    none = compute_daily(reports_df(rows), {}, now=utc(2026, 12, 4), allow_derived=False)
    assert none.empty

def test_daily_too_few_obs_not_derived():
    rows = [('99999', f'2026-12-02T{h:02d}:00Z', 1.0, None, None) for h in (6, 12)]
    assert compute_daily(reports_df(rows), {}, now=utc(2026, 12, 4)).empty

def test_daily_complete_only_and_local_date_shift():
    rows = [('94767', '2026-12-02T18:00Z', 20.0, None, 15.0)]
    lon = {'94767': 151.2}
    assert compute_daily(reports_df(rows), lon, now=utc(2026, 12, 3, 14, 30)).empty
    daily = compute_daily(reports_df(rows), lon, now=utc(2026, 12, 3, 15))
    assert daily.iloc[0]['date'] == date(2026, 12, 3)
    assert daily.iloc[0]['utc_offset_h'] == 10.0

def test_daily_qc_tmax_below_tmin():
    rows = [('1', '2026-12-02T18:00Z', None, -5.0, None), ('1', '2026-12-02T06:00Z', None, None, 3.0)]
    daily = compute_daily(reports_df(rows), {}, now=utc(2026, 12, 4))
    assert daily.iloc[0]['qc_flag'] == 'tmax_below_tmin'
    assert pd.isna(daily.iloc[0]['tmax'])
