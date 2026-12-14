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
    assert p['coverage'] == {'observed': 4, 'mapped': 2, 'mapped_via_wmo_network_id': 1, 'mapped_via_override': 0,
                             'unmapped': 1, 'ambiguous': 1, 'no_history': 0, 'history_pending': 0, 'with_history': 2,
                             'with_1991_2020': 1}, p['coverage']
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
    assert p['coverage']['no_history'] == 1 and p['coverage']['with_history'] == 1 and p['coverage']['history_pending'] == 0
    assert p['mapping']['no_history'] == [{'wmo': '27612', 'ghcnd_id': 'RSM00027612', 'reason': 'not_found'}]
    # Reihe vorhanden, aber ohne Werte 1951-2020 (beginnt nach 2020): strukturell, keine Cache-Lücke
    (hist / 'RSM00027612.csv.missing').unlink()
    pd.DataFrame(columns=['date', 'element', 'value']).to_csv(hist / 'RSM00027612.csv.gz', index=False, compression='gzip')
    out.unlink()
    export(monitor, out, budget=0, now=now)
    p = json.loads(out.read_text())
    assert p['mapping']['no_history'][0]['reason'] == 'no_data_1951_2020' and p['coverage']['history_pending'] == 0
    # Noch nicht geladen (Budget erschöpft): wartet auf den Cache
    (hist / 'RSM00027612.csv.gz').unlink()
    out.unlink()
    export(monitor, out, budget=0, now=now)
    p = json.loads(out.read_text())
    assert p['mapping']['no_history'][0]['reason'] == 'deferred' and p['coverage']['history_pending'] == 1


def test_overrides_take_precedence_and_temperatureless_candidates_do_not_block():
    from update_synop_preliminary import resolve_station
    st = [GhcndStation('SF000030320', -34.533, 20.033, 10.0, 'OHNE TEMPERATUR', '68920'),
          GhcndStation('SF000068920', -34.833, 20.017, 20.0, 'CAPE AGULHAS', '68920'),
          GhcndStation('GRE00155853', 39.06, 26.6, 5.0, 'MITILINI', None)]
    inv = {('SF000068920', 'TMAX'): (1959, 2025), ('SF000068920', 'TMIN'): (1959, 2025),
           ('GRE00155853', 'TMAX'): (1960, 2022), ('GRE00155853', 'TMIN'): (1960, 2022)}
    idx = StationIndex(st, inv, {'16667': {'wmo': '16667', 'ghcnd_id': 'GRE00155853', 'lat': '', 'lon': ''}})
    info, status = resolve_station(idx, '68920')                      # live am 14.12.2026 noch "mehrdeutig"
    assert (status, info.ghcnd_id) == ('mapped', 'SF000068920')
    info, status = resolve_station(idx, '16667')
    assert (status, info.ghcnd_id, info.lat, info.name) == ('override', 'GRE00155853', 39.06, 'MITILINI')
    assert StationIndex(st, {}, None).candidates['68920'] and resolve_station(StationIndex(st, {}), '68920')[1] == 'ambiguous'


# --------------------------------------------------------------------------- räumlicher Abgleich SYNOP -> GHCN
def _ghcn_line(gid, lat, lon, elev, name, wmo=''):
    return f"{gid:<11} {lat:>8.4f} {lon:>9.4f} {elev:>6.1f} {'':<2} {name:<30} {'':<3} {'':<3} {wmo:<5}"


def _isd(rows):
    head = '"USAF","WBAN","STATION NAME","CTRY","STATE","ICAO","LAT","LON","ELEV(M)","BEGIN","END"'
    return "\n".join([head] + [f'"{u}","99999","{n}","XX","","","{la:+.3f}","{lo:+.3f}","{el:+.1f}","19730101","{end}"'
                                for u, n, la, lo, el, end in rows]) + "\n"


def _match_fixture():
    isd = _isd([('166670', 'MITILINI', 39.057, 26.598, 18.3, '20250824'),
                ('166670', 'MITILINI ALT', 10.0, 10.0, 1.0, '19991231'),          # älterer Eintrag, wird ignoriert
                ('040970', 'DALATANGI', 65.267, -13.583, 11.0, '20250824'),
                ('483500', 'LOEI AGROMET', 17.4, 101.733, 264.0, '20250824'),
                ('042720', 'JULIANEHAAB', 61.717, -46.033, 34.0, '20250824'),
                ('042600', 'FREDERIKSHAAB', 62.0, -49.667, 26.0, '20250824'),
                ('111110', 'ORT EINS', 50.0, 10.0, 200.0, '20250824'),
                ('111120', 'ORT EINS NORD', 50.01, 10.0, 205.0, '20250824'),
                ('222220', 'GENUTZT', 45.0, 5.0, 100.0, '20250824')])
    stations = "\n".join([
        _ghcn_line('GRE00155853', 39.06, 26.6, 5.0, 'MITILINI'),
        _ghcn_line('IC000004097', 65.2681, -13.5756, 9.0, 'DALATANGI', '04197'),       # WMO-Spalte abweichend
        _ghcn_line('TH000048353', 17.45, 101.733, 254.0, 'LOEI', '48353'),            # andere WMO-Station
        _ghcn_line('GLE00147301', 61.717, -46.033, 36.0, 'QAQORTOQ'),                 # anderer Name, gleicher Ort
        _ghcn_line('GLE00147231', 62.0, -49.667, 47.0, 'MITT. PAAMIUT'),              # 21 m Höhenunterschied
        _ghcn_line('XXE00000001', 50.005, 10.0, 202.0, 'ORT EINS'),                   # von zwei WMO-Stationen gewählt
        _ghcn_line('XXE00000002', 45.0, 5.0, 100.0, 'GENUTZT'),
        _ghcn_line('XXE00000003', 45.001, 5.0, 100.0, 'OHNE TEMPERATUR')])
    inventory = "\n".join(f"{g} 0 0 {el} {a} {b}" for g, a, b in [
        ('GRE00155853', 1960, 2022), ('IC000004097', 1949, 2026), ('TH000048353', 1954, 2025), ('GLE00147301', 1961, 2021),
        ('GLE00147231', 1958, 2021), ('XXE00000001', 1990, 2025), ('XXE00000002', 1950, 2025)] for el in ('TMAX', 'TMIN'))
    return isd, stations, inventory


def test_spatial_match_rules(tmp_path):
    import match_synop_ghcn_spatial as m
    isd, stations, inventory = _match_fixture()
    synop = {'records': [{'ghcnd_id': 'XXE00000002'}], 'mapping': {'no_history': [], 'unmapped': [
        '16667', '04097', '48350', '04272', '04260', '11111', '11112', '22222', '99999']}}
    over, rev = tmp_path / 'overrides.csv', tmp_path / 'review.csv'
    result = m.run(synop, isd, stations, inventory, over, rev)
    sure = {r['wmo']: r['ghcnd_id'] for r in result['sure']}
    assert sure == {'16667': 'GRE00155853', '04097': 'IC000004097', '04272': 'GLE00147301', '11111': 'XXE00000001'}, sure
    review = {r['wmo']: r for r in result['review']}
    assert set(review) == {'04260', '11112'} and review['11112']['note'].startswith('Konflikt: XXE00000001')
    st = result['stats']
    assert (st['ohne_isd_lage'], st['kandidat_andere_wmo'], st['kandidat_schon_genutzt']) == (1, 1, 1)
    assert (st['nur_andere_wmo_oder_genutzt'], st['ohne_kandidat']) == (2, 0), st     # Loei (fremde WMO), 22222 (genutzt)
    rows = m.read_rows(over)
    assert [r['wmo'] for r in rows] == ['04097', '04272', '11111', '16667'] and rows[0]['lat'] == '' and rows[0]['source'] == 'automatisch'
    assert float(review['04260']['delta_elev_m']) == 21 and m.name_similarity('MITILINI', 'MITILINI') == 1.0
    # Die Override-Datei ist direkt vom Export lesbar
    from synop_anomalies.stations import load_overrides
    assert load_overrides(over)['16667']['ghcnd_id'] == 'GRE00155853'


def test_spatial_match_keeps_applied_and_manual_rows(tmp_path):
    import match_synop_ghcn_spatial as m
    isd, stations, inventory = _match_fixture()
    over, rev = tmp_path / 'overrides.csv', tmp_path / 'review.csv'
    m.write_rows(over, [
        {'wmo': '04260', 'ghcnd_id': 'GLE00147231', 'source': 'manuell'},             # bestätigter Prüffall
        {'wmo': '16667', 'ghcnd_id': 'GRE00155853', 'source': 'automatisch'},          # wirkt bereits (nicht mehr unmapped)
        {'wmo': '04097', 'ghcnd_id': 'XXE00000009', 'source': 'automatisch'}])         # wirkt nicht -> neu bewerten
    synop = {'records': [{'ghcnd_id': 'GRE00155853'}], 'mapping': {'no_history': [], 'unmapped': ['04260', '04097', '04272']}}
    result = m.run(synop, isd, stations, inventory, over, rev)
    rows = {r['wmo']: (r['ghcnd_id'], r['source']) for r in m.read_rows(over)}
    assert rows == {'04260': ('GLE00147231', 'manuell'), '16667': ('GRE00155853', 'automatisch'),
                    '04097': ('IC000004097', 'automatisch'), '04272': ('GLE00147301', 'automatisch')}, rows
    assert result['kept'] == 2 and result['manual'] == 1 and not m.read_rows(rev)
    assert '| sicher, wird angewendet | 2 |' in m.summary(result)


def test_history_accepts_hyphenated_ghcn_ids(tmp_path):
    from update_synop_preliminary import station_history
    monitor = SimpleNamespace(config=SimpleNamespace(data_dir=tmp_path))
    (tmp_path / 'history-v1').mkdir()
    _history_csv(tmp_path / 'history-v1' / 'BR00E3-0520.csv.gz', 2019, 2020)      # Brasilien, live am 14.12.2026
    hist, used = station_history(monitor, 'BR00E3-0520', False)
    assert hist is not None and not hist.empty and used is False
    for bad in ('../../etc/x', 'BR00E3/0520', '-R00E3-0520', 'br00e3-0520'):
        assert station_history(monitor, bad, True) == (None, False)
