import json
from datetime import date, datetime, timezone
from conftest import FakeClient, ghcnd_inventory_line, ghcnd_station_line, synthetic_ghcnd_csv
from synop_anomalies import Config, Monitor
from synop_anomalies.cli import main as cli_main
DWD = 'https://dwd.test/synop/international/'
GHCND = 'https://ghcnd.test/daily/'

def synop_file(day: int, hour: int, reports: list[str], header='SMDL01 EDZW', bbb='') -> str:
    head = f'{header} {day:02d}{hour:02d}00 {bbb}'.strip()
    return '0000012345\n001\n' + head + f'\nAAXX {day:02d}{hour:02d}1\n' + '\n'.join((r + '=' for r in reports)) + '\n'

def build_routes():
    files = {'gda01-synop-202601150605.txt': synop_file(15, 6, ['10384 41598 82402 10012 20010 39880 40300 52010 333 21012']), 'gda01-synop-202601151205.txt': synop_file(15, 12, ['10384 41598 82402 10110 20010 39880 40300 52010']), 'gda01-synop-202601151805.txt': synop_file(15, 18, ['10384 41598 82402 10100 20010 39880 40300 52010 333 10140', '99999 41598 82402 10100 20010', '88888 41598 82402 10100 20010 333 10120']), 'gda01-synop-202601151820.txt': synop_file(15, 18, ['10384 41598 82402 10100 20010 39880 40300 52010 333 10145'], bbb='CCA')}
    links = ''.join((f'<a href="{n}">{n}</a>\n' for n in files))
    links += '<a href="gda01-synop-latest.txt">gda01-synop-latest.txt</a>'
    routes = {DWD: f'<html><body>{links}</body></html>'.encode()}
    routes.update({DWD + n: t.encode('latin-1') for n, t in files.items()})
    routes[GHCND + 'ghcnd-stations.txt'] = ghcnd_station_line('GMM00010384', 52.4667, 13.4, 48.0, 'BERLIN-TEMPELHOF', '10384').encode()
    routes[GHCND + 'ghcnd-inventory.txt'] = '\n'.join([ghcnd_inventory_line('GMM00010384', 52.4667, 13.4, 'TMAX', 1948, 2026), ghcnd_inventory_line('GMM00010384', 52.4667, 13.4, 'TMIN', 1948, 2026)]).encode()
    routes[GHCND + 'by_station/GMM00010384.csv.gz'] = synthetic_ghcnd_csv('GMM00010384')
    return routes

def make_monitor(tmp_path, routes):
    cfg = Config(data_dir=tmp_path / 'data', dwd_synop_url=DWD, ghcnd_base_url=GHCND, lookback_days=1, keep_reports_days=0)
    return Monitor(cfg, client=FakeClient(routes))

def test_full_run(tmp_path):
    routes = build_routes()
    monitor = make_monitor(tmp_path, routes)
    now = datetime(2026, 1, 16, 8, tzinfo=timezone.utc)
    result = monitor.run(now=now)
    assert result.ingest.files_processed == 4
    assert '99999' not in set(result.daily['station'])
    assert result.stations_without_baseline == ['88888']
    day = result.daily[result.daily['station'] == '10384'].iloc[0]
    assert day['date'] == date(2026, 1, 15)
    assert day['tmax'] == 14.5 and day['tmax_source'] == 'reported'
    assert day['tmin'] == -1.2
    tmax = result.anomalies[result.anomalies['element'] == 'tmax'].iloc[0]
    assert tmax['is_anomaly'] and tmax['intensity'] == 'extreme' and (tmax['direction'] == 'warm')
    payload = monitor.to_records(result.anomalies, only_anomalies=True)
    json.dumps(payload)
    assert payload['count'] >= 1
    assert 'Deutscher Wetterdienst' in payload['attribution']['observations']
    client = monitor.client
    calls_before = len(client.calls)
    again = monitor.run(now=now)
    assert again.ingest.files_processed == 0
    assert not any(('by_station' in c for c in client.calls[calls_before:]))
    monitor.close()

def test_cli_anomalies(tmp_path, monkeypatch, capsys):
    routes = build_routes()
    monitor = make_monitor(tmp_path, routes)
    monitor.ingest()
    monitor.close()
    import synop_anomalies.cli as cli

    class PatchedMonitor(Monitor):

        def __init__(self, config):
            config.dwd_synop_url, config.ghcnd_base_url = (DWD, GHCND)
            config.keep_reports_days = 0
            super().__init__(config, client=FakeClient(routes))
    monkeypatch.setattr(cli, 'Monitor', PatchedMonitor)
    out = tmp_path / 'out.json'
    code = cli_main(['--data-dir', str(tmp_path / 'data'), 'anomalies', '--start', '2026-01-15', '--end', '2026-01-15', '--only-anomalies', '--out', str(out)])
    assert code == 0
    data = json.loads(out.read_text())
    assert data['anomalies'][0]['station'] == '10384'
