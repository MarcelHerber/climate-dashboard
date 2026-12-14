from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from update_synop_preliminary import reference_stats, REFERENCES

def test_80_percent_rule():
    for first,last in REFERENCES:
        years=np.arange(first,first+24)
        doys=np.ones(24,dtype=int)
        values=np.linspace(0,23,24)
        assert reference_stats(values[:-1],years[:-1],doys[:-1],1,20,first,last)['mean'] is None
        r=reference_stats(values,years,doys,1,20,first,last)
        assert r['years']==24 and r['anomaly']==8.5

def test_circular_window_and_leap_day():
    years=np.arange(1991,2021)
    values=np.arange(30,dtype=float)
    assert reference_stats(values,years,np.full(30,366),1,0,1991,2020)['years']==30
    assert reference_stats(values,years,np.full(30,8),60,0,1991,2020)['mean'] is None

def test_history_seed_does_not_overwrite(tmp_path):
    from build_synop_history import seed_history
    source=tmp_path/'bootstrap'
    target=tmp_path/'live'
    source.mkdir()
    target.mkdir()
    (source/'A.csv.gz').write_bytes(b'old')
    (target/'A.csv.gz').write_bytes(b'new')
    (source/'B.csv.gz').write_bytes(b'fresh')
    (source/'C.tmp.gz').write_bytes(b'incomplete')
    seed_history(source,target)
    assert (target/'A.csv.gz').read_bytes()==b'new'
    assert (target/'B.csv.gz').read_bytes()==b'fresh'
    assert not (target/'C.tmp.gz').exists()


# --------------------------------------------------------------------------- Zuordnung SYNOP -> GHCN und Abdeckung
import json
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pandas as pd
from synop_anomalies.stations import GhcndStation, StationIndex


def _index():
    st = [GhcndStation('GME00111445', 52.6, 13.3, 50.0, 'TEGEL', '10384'),                 # eindeutig
          GhcndStation('RSN00027612', 59.9, 30.3, 5.0, 'FALSCH ZUGEORDNET', '27612'),      # fern, langes Inventar
          GhcndStation('RSM00027612', 55.83, 37.62, 156.0, 'MOSKVA', None),                # eigene WMO-ID-Station
          GhcndStation('XXN00000001', 10.0, 10.0, 1.0, 'A', '40001'),                      # mehrdeutig ohne M-Station
          GhcndStation('XXN00000002', 12.0, 12.0, 1.0, 'B', '40001'),
          GhcndStation('YYM00040002', 20.0, 20.0, 1.0, 'OHNE TEMP', None),                 # M-Station ohne Temperatur
          GhcndStation('YYN00000003', 25.0, 25.0, 1.0, 'C', '40002')]
    inv = {('GME00111445', 'TMAX'): (1951, 2025), ('GME00111445', 'TMIN'): (1951, 2025),
           ('RSN00027612', 'TMAX'): (1881, 2025), ('RSN00027612', 'TMIN'): (1881, 2025),
           ('RSM00027612', 'TMAX'): (1948, 2025), ('RSM00027612', 'TMIN'): (1948, 2025),
           ('YYN00000003', 'TMAX'): (1960, 2020)}
    return StationIndex(st, inv)


def test_resolve_station_rules():
    from update_synop_preliminary import resolve_station
    idx = _index()
    info, status = resolve_station(idx, '10384')
    assert (status, info.ghcnd_id) == ('mapped', 'GME00111445')
    info, status = resolve_station(idx, '27612')                       # bisher verworfen (Kandidaten 0,25° auseinander)
    assert (status, info.ghcnd_id, info.lat, info.name) == ('wmo_network_id', 'RSM00027612', 55.83, 'MOSKVA')
    assert resolve_station(idx, '40001') == (None, 'ambiguous')
    assert resolve_station(idx, '40002') == (None, 'ambiguous')        # M-Station ohne Temperaturinventar zählt nicht
    assert resolve_station(idx, '99999') == (None, 'unmapped')


def test_history_bootstrap_uses_same_mapping():
    from build_synop_history import eligible_ids
    assert eligible_ids(_index(), ['10384', '27612', '40001', '99999']) == ['GME00111445', 'RSM00027612']


def _history_csv(path, first=1991, last=2020):
    days = pd.date_range(f'{first}-01-01', f'{last}-12-31', freq='D')
    frame = pd.concat([pd.DataFrame({'date': days, 'element': 'TMAX', 'value': 5.0}),
                       pd.DataFrame({'date': days, 'element': 'TMIN', 'value': -1.0})])
    frame.to_csv(path, index=False, compression='gzip')


def test_export_reports_mapping_and_baseline_separately(tmp_path):
    from update_synop_preliminary import export
    now = datetime(2026, 12, 14, 6, 0, tzinfo=timezone.utc)
    hist = tmp_path / 'history-v1'
    hist.mkdir()
    _history_csv(hist / 'GME00111445.csv.gz')                          # Berlin: vollständige Basis 1991-2020
    _history_csv(hist / 'RSM00027612.csv.gz', 2008, 2020)              # Moskau: Historie, aber zu kurz für 1991-2020
    days = [date(2026, 12, 12), date(2026, 12, 13)]
    rows = [dict(station=w, date=d, tmax=4.0, tmin=-2.0, tmax_source='reported', tmin_source='derived', qc_flag=None, n_obs=8)
            for w in ('10384', '27612', '40001', '99999') for d in days]
    monitor = SimpleNamespace(
        stations=_index(), config=SimpleNamespace(data_dir=tmp_path, ghcnd_base_url='https://unused'),
        client=None, daily=lambda start, end, now=None: pd.DataFrame(rows),
        store=SimpleNamespace(last_file_time=lambda: now - timedelta(minutes=30)))
    out = tmp_path / 'index.json'
    export(monitor, out, budget=0, now=now)
    p = json.loads(out.read_text())
    assert p['stations'] == 2 and p['missing_baseline_or_mapping'] == 2       # bisherige Felder unverändert berechnet
    assert p['coverage'] == {'observed': 4, 'mapped': 2, 'mapped_via_wmo_network_id': 1, 'unmapped': 1, 'ambiguous': 1,
                             'no_history': 0, 'with_history': 2, 'with_1991_2020': 1}, p['coverage']
    assert p['mapping']['unmapped'] == ['99999']
    assert p['mapping']['ambiguous'][0]['wmo'] == '40001' and len(p['mapping']['ambiguous'][0]['candidates']) == 2
    berlin = next(r for r in p['records'] if r['wmo'] == '10384')
    assert berlin['references']['1991-2020']['mean'] == 5.0 or berlin['element'] == 'tmin'
    # Zugeordnet, aber ohne Historie: Grund wird ausgewiesen (hier: bekannter 404-Marker)
    (hist / 'RSM00027612.csv.gz').unlink()
    (hist / 'RSM00027612.csv.missing').touch()
    out.unlink()
    export(monitor, out, budget=0, now=now)
    p = json.loads(out.read_text())
    assert p['coverage']['no_history'] == 1 and p['coverage']['with_history'] == 1
    assert p['mapping']['no_history'] == [{'wmo': '27612', 'ghcnd_id': 'RSM00027612', 'reason': 'not_found'}]
