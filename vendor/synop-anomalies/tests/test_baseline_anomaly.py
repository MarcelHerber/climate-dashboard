from datetime import date
import numpy as np
import pandas as pd
import pytest
from conftest import ghcnd_inventory_line, ghcnd_station_line, synthetic_ghcnd_csv
from synop_anomalies.anomaly import classify_intensity, compute_anomalies, percentile_rank
from synop_anomalies.baseline import compute_baseline, day_of_year_366, parse_ghcnd_station_csv
from synop_anomalies.stations import StationIndex, parse_ghcnd_inventory, parse_ghcnd_stations

@pytest.fixture(scope='module')
def baseline():
    obs = parse_ghcnd_station_csv(synthetic_ghcnd_csv('GM000010384'))
    return compute_baseline(obs, 1991, 2020, window_days=7, min_years=20)

def test_parse_ghcnd_csv_filters_flags():
    obs = parse_ghcnd_station_csv(synthetic_ghcnd_csv('X', start=2000, end=2000))
    assert set(obs['element']) == {'TMAX', 'TMIN'}
    assert len(obs) == 366 * 2
    assert obs['value'].abs().max() < 40

def test_parse_ghcnd_csv_with_header_uncompressed():
    raw = b'ID,DATE,ELEMENT,DATA_VALUE,M_FLAG,Q_FLAG,S_FLAG,OBS_TIME\nX,20200101,TMAX,25,,,E,\nX,20200101,PRCP,3,,,E,\n'
    obs = parse_ghcnd_station_csv(raw)
    assert len(obs) == 1 and obs.iloc[0]['value'] == 2.5

def test_day_of_year_366_leap_day():
    assert list(day_of_year_366(['2021-02-28', '2024-02-29', '2021-03-01', '2021-12-31'])) == [59, 60, 61, 366]

def test_baseline_shape_and_values(baseline):
    assert len(baseline) == 2 * 366
    jan = baseline[(baseline['element'] == 'TMAX') & (baseline['doy'] == 15)].iloc[0]
    jul = baseline[(baseline['element'] == 'TMAX') & (baseline['doy'] == 197)].iloc[0]
    assert jan['mean'] == pytest.approx(0.0, abs=0.6)
    assert jul['mean'] == pytest.approx(20.0, abs=0.6)
    assert jan['std'] == pytest.approx(2.0, abs=0.4)
    assert jan['n_years'] == 30
    assert jan['q1'] < jan['q50'] < jan['q99']
    leap = baseline[(baseline['element'] == 'TMAX') & (baseline['doy'] == 60)].iloc[0]
    assert leap['n_years'] == 30

def test_baseline_min_years():
    obs = parse_ghcnd_station_csv(synthetic_ghcnd_csv('X', start=2011, end=2020))
    b = compute_baseline(obs, 1991, 2020, min_years=20)
    assert b['mean'].isna().all()
    b = compute_baseline(obs, 1991, 2020, min_years=5)
    assert b['mean'].notna().all()

def test_percentile_rank_and_intensity():
    q = np.linspace(-10, 10, 99)
    assert percentile_rank(0.0, q) == (pytest.approx(50.0), False)
    assert percentile_rank(-11.0, q) == (0.0, True)
    assert percentile_rank(11.0, q) == (100.0, True)
    assert classify_intensity(0.5) == 'normal'
    assert classify_intensity(-1.7) == 'notable'
    assert classify_intensity(2.4) == 'strong'
    assert classify_intensity(3.2) == 'extreme'
    assert classify_intensity(float('nan')) is None

def test_compute_anomalies(baseline):
    daily = pd.DataFrame({'station': ['10384', '10384', '99999'], 'date': [date(2026, 1, 15), date(2026, 1, 16), date(2026, 1, 15)], 'tmax': [8.0, 0.5, 5.0], 'tmax_source': ['reported', 'derived', 'reported'], 'tmin': [-3.0, None, None], 'tmin_source': ['reported', None, None]})
    out = compute_anomalies(daily, {'10384': baseline}, {'10384': 'GM000010384'}, z_threshold=2.0)
    assert set(out['station']) == {'10384'}
    warm = out[(out['date'] == date(2026, 1, 15)) & (out['element'] == 'tmax')].iloc[0]
    assert warm['z'] > 3 and warm['direction'] == 'warm' and warm['is_anomaly']
    assert warm['intensity'] == 'extreme' and warm['beyond_baseline_range']
    assert warm['ghcnd_id'] == 'GM000010384'
    normal = out[out['date'] == date(2026, 1, 16)].iloc[0]
    assert not normal['is_anomaly']
    only_reported = compute_anomalies(daily, {'10384': baseline}, allowed_sources=('reported',))
    assert date(2026, 1, 16) not in set(only_reported['date'])

def test_station_index_mapping():
    stations_txt = '\n'.join([ghcnd_station_line('GME00102380', 52.4, 13.0, 81.0, 'POTSDAM', '10379'), ghcnd_station_line('GM000010379', 52.38, 13.06, 81.0, 'POTSDAM WMO'), ghcnd_station_line('RSM00027612', 55.83, 37.62, 156.0, 'MOSKVA'), ghcnd_station_line('USW00094728', 40.78, -73.97, 39.6, 'NY CNTRL PK', '72506')])
    stations = parse_ghcnd_stations(stations_txt)
    assert stations[0].wmo == '10379' and stations[1].wmo is None
    inventory = parse_ghcnd_inventory('\n'.join([ghcnd_inventory_line('GME00102380', 52.4, 13.0, 'TMAX', 1893, 2026), ghcnd_inventory_line('GME00102380', 52.4, 13.0, 'TMIN', 1893, 2026), ghcnd_inventory_line('GM000010379', 52.38, 13.06, 'TMAX', 2005, 2026)]))
    idx = StationIndex(stations, inventory)
    assert idx.get('10379').ghcnd_id == 'GME00102380'
    assert idx.get('27612').ghcnd_id == 'RSM00027612'
    assert idx.get('72506').lon == pytest.approx(-73.97)
    assert idx.get('00000').ghcnd_id is None
    over = StationIndex(stations, inventory, overrides={'10379': {'wmo': '10379', 'ghcnd_id': 'GM000010379'}})
    assert over.get('10379').ghcnd_id == 'GM000010379'
    assert over.get('10379').lat == pytest.approx(52.38)
