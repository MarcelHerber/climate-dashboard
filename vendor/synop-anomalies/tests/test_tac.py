from datetime import datetime, timezone
import pytest
from synop_anomalies.tac import bbb_priority, parse_bulletins, parse_report, resolve_obs_time
REF = datetime(2026, 12, 3, 9, 18, tzinfo=timezone.utc)

def by_station(result):
    return {r.station: r for r in result.reports}

def test_parses_land_reports_and_skips_ship(sample_synop):
    res = parse_bulletins(sample_synop, REF)
    stations = by_station(res)
    assert set(stations) == {'29874', '29580', '23909', '28116', '15420', '15421', '15422'}
    assert res.nil == 1
    assert 'SHIP1' not in stations

def test_temperature_dewpoint_and_time(sample_synop):
    r = by_station(parse_bulletins(sample_synop, REF))['29874']
    assert r.temp == pytest.approx(-11.8)
    assert r.dewpoint == pytest.approx(-18.2)
    assert r.obs_time == datetime(2026, 12, 3, 9, tzinfo=timezone.utc)
    assert r.bulletin == 'SIRA21 RUNW 030900'
    assert r.bbb == 'RRD'

def test_multiline_report_and_333_without_extremes(sample_synop):
    r = by_station(parse_bulletins(sample_synop, REF))['29580']
    assert r.temp == pytest.approx(-13.2)
    assert r.tmax is None and r.tmin is None

def test_tx_tn_from_section_333(sample_synop):
    r = by_station(parse_bulletins(sample_synop, REF))['15420']
    assert r.obs_time.hour == 6
    assert r.temp == pytest.approx(-4.3)
    assert r.tmax == pytest.approx(-4.3)
    assert r.tmin == pytest.approx(-10.3)

def test_humidity_group_missing_temp_and_radiation_not_misread(sample_synop):
    r = by_station(parse_bulletins(sample_synop, REF))['15421']
    assert r.temp is None
    assert r.rh == 85
    assert r.dewpoint is None
    assert r.tmax == pytest.approx(5.2)
    assert r.tmin == pytest.approx(1.1)

def test_wind_99_extra_group(sample_synop):
    r = by_station(parse_bulletins(sample_synop, REF))['15422']
    assert r.temp == pytest.approx(5.5)
    assert r.dewpoint == pytest.approx(-1.0)

def test_parse_report_invalid():
    t = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert parse_report('ABCDE 12345', t) is None
    assert parse_report('12345 NIL', t) == 'NIL'
    assert parse_report('12345 41598 81512 19999', t).temp is None

@pytest.mark.parametrize('day,hour,ref,expected', [(3, 9, REF, datetime(2026, 12, 3, 9, tzinfo=timezone.utc)), (30, 18, datetime(2026, 12, 1, 0, 10, tzinfo=timezone.utc), datetime(2026, 11, 30, 18, tzinfo=timezone.utc)), (1, 0, datetime(2026, 12, 31, 23, 50, tzinfo=timezone.utc), datetime(2027, 1, 1, 0, tzinfo=timezone.utc)), (28, 18, datetime(2027, 3, 1, 0, 20, tzinfo=timezone.utc), datetime(2027, 2, 28, 18, tzinfo=timezone.utc))])
def test_resolve_obs_time(day, hour, ref, expected):
    assert resolve_obs_time(day, hour, ref) == expected

def test_resolve_obs_time_invalid():
    assert resolve_obs_time(0, 6, REF) is None
    assert resolve_obs_time(3, 24, REF) is None

def test_bbb_priority_order():
    assert bbb_priority(None) < bbb_priority('RRA') < bbb_priority('RRB') < bbb_priority('AAA') < bbb_priority('CCA')
