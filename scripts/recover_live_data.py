"""Restart stale live imports, without interrupting or duplicating active runs."""
import json
import os
import subprocess
import argparse
from datetime import date, datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor

from build_data_status import fetch_archive_json, MTG_PRODUCTS, finite


# Ordered by operational urgency. Cooldowns are minutes between starts.
SOURCES = (
    ('fast_live', 'fast-live/fast_state.json', 'update-fast-live.yml', 25),
    # DWD-CDC-10-Minuten-Werte (Tagesextreme): Der 10-Minuten-Plan lief im Dez. 2026 nur ~2-mal täglich.
    ('current_10min', 'live-data/current_index.json', 'update-current-10min.yml', 25),
    ('opera', 'opera-radar-data/data/opera/current.json', 'update-opera-europe-radar.yml', 25),
    ('satellite_mtg', 'main/data/satellite_wms_times.json', 'check-satellite-wms.yml', 45),
    # GitHub startet die geplanten Läufe dieser beiden kaum (Dez. 2026: SYNOP ca. 2 von 96, Europa ca. 1,5 von 4 je Tag).
    ('synop_preliminary', 'main/synop_preliminary/index.json', 'update-synop-preliminary.yml', 50),
    ('icon_hazards', 'icon-hazards-data/data/icon-hazards/current.json', 'update-icon-eu-hazards.yml', 180),
    ('europe_anomaly', 'main/europe_anomaly/index.json', 'update-europe-anomaly-map.yml', 330),
    ('mosmix', 'mosmix-data/data/mosmix/manifest.json', 'update-mosmix.yml', 180),
    ('europe_tmax', 'europe-tmax-lab-data/data/europe-tmax-lab/current.json', 'update-europe-tmax-lab.yml', 180),
    ('monthly_precip', 'state-monthly-precip/state_monthly_precip.json', 'update-state-monthly-precip.yml', 180),
    # DWD erneuert die HYRAS-Jahresdateien gegen 9–11 UTC; der 10:45-Plan startete im Dez. 2026 erst gegen 2 UTC.
    ('hyras', 'hyras-data/tmean/regions/index.json', 'update-hyras.yml', 360),
    ('monthly_temperature', 'state-monthly-ensemble/state_monthly_ensemble.json', 'update-state-monthly-ensemble.yml', 180),
    ('snow_eurasia', 'main/eurasia_snow/index.json', 'update-eurasia-snow.yml', 480),
    ('snow_europe', 'main/eurasia_snow/europe_index.json', 'update-europe-snow-area.yml', 480),
    ('snow_maps', 'main/eurasia_snow/maps/index.json', 'update-snow-maps.yml', 480),
    ('dmi_greenland', 'main/data/dmi_greenland_stations.json', 'update-dmi-greenland-stations.yml', 720),
    ('wind_reference', 'main/era5_stratosphere/backfill_status.json', 'update-era5-stratosphere.yml', 360),
    # ECMWF stellt den ENS-00-UTC-Lauf gegen 07:40 UTC bereit und hält drei Tage vor.
    ('ecmwf_nao_ao', 'main/data/nao_ao_forecast/ecmwf_indices.json', 'update-ecmwf-nao-ao-indices.yml', 360),
    # Zweimal täglich geplant; bündelt bestehende Produkte, daher nur nach einem ausgefallenen Tag nachstarten.
    ('record_overview', 'main/data/rekorduebersicht/index.json', 'build-record-overview.yml', 720),
)


def expected_10min_measurement(now, grace_minutes=4):
    """Newest measurement time the DWD CDC 10-minute now files must contain at `now`."""
    t = now - timedelta(minutes=grace_minutes)
    slot = t.replace(minute=50 if t.minute >= 50 else 20 if t.minute >= 20 else 50, second=0, microsecond=0)
    if t.minute < 20:
        slot -= timedelta(hours=1)
    return slot - timedelta(minutes=30)


def timestamp(value, now):
    if not isinstance(value, str) or 'T' not in value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt if dt.tzinfo and dt <= now else None
    except ValueError:
        return None


def needs_recovery(kind, manifest, now):
    def stale(value, hours):
        dt = timestamp(value, now)
        return dt is not None and (now - dt).total_seconds() > hours * 3600

    def day(value):
        try:
            d = date.fromisoformat(value)
            return d if d <= now.date() else None
        except (TypeError, ValueError):
            return None

    def stale_day(values, days):
        dates = [d for v in values if (d := day(v)) is not None]
        return bool(dates) and (now.date() - max(dates)).days > days

    if not isinstance(manifest, dict):
        return False
    if kind == 'fast_live':
        count = manifest.get('station_count')
        return type(count) is int and count > 0 and stale(manifest.get('latest_measurement_utc'), .75)
    if kind == 'current_10min':
        # DWD erneuert die CDC-10-Minuten-now-Dateien alle 30 Minuten (:20 und :50 UTC); jede Lieferung reicht
        # bis 30 Minuten vor ihrer Veröffentlichung. Nachstarten, sobald eine neuere Lieferung vorliegen muss.
        count = manifest.get('station_count')
        latest = timestamp(manifest.get('latest_measurement_utc'), now)
        return (manifest.get('schema_version') == 5 and type(count) is int and count > 0
                and latest is not None and latest < expected_10min_measurement(now))
    if kind == 'opera':
        products = manifest.get('products')
        if not isinstance(products, dict):
            return False
        for key, limit in (('dbzh', .75), ('rate', 1)):
            product = products.get(key)
            frames = product.get('frames') if isinstance(product, dict) else None
            if not isinstance(frames, list):
                continue
            dates = [timestamp(frame.get('utc'), now) for frame in frames if isinstance(frame, dict)]
            dates = [date for date in dates if date is not None]
            if dates and (now - max(dates)).total_seconds() > limit * 3600:
                return True
    if kind == 'satellite_mtg':
        products = manifest.get('products')
        if not isinstance(products, dict):
            return False
        core = [products.get(key) for key in MTG_PRODUCTS]
        if not all(isinstance(p, dict) and p.get('map_ok') is True and timestamp(p.get('latest_verified_time'), now) for p in core):
            return False
        return any(stale(p['latest_verified_time'], 2) for p in core)
    if kind == 'synop_preliminary':
        # Planned hourly; the workflow itself exports once the last export is at least 55 minutes old.
        records = manifest.get('records')
        return (manifest.get('provisional') is True and isinstance(records, list) and bool(records)
                and stale(manifest.get('generated_at'), 1.25))
    if kind == 'europe_anomaly':
        # Planned every 6 h. A default dispatch equals a scheduled run (FULL_PUBLISH, all sources).
        count = manifest.get('station_count')
        return (manifest.get('ready') is True and not manifest.get('synthetic') and type(count) is int and count > 0
                and stale(manifest.get('generated_at'), 6.5))
    if kind == 'icon_hazards':
        return bool(manifest.get('periods')) and stale(manifest.get('run_utc'), 12)
    if kind == 'mosmix':
        count = manifest.get('station_count')
        return type(count) is int and count >= 100 and stale(manifest.get('issue_time'), 12)
    if kind == 'monthly_precip':
        if (manifest.get('schema_version') != 1 or manifest.get('parameter') != 'precipitation'
                or manifest.get('unit') != 'mm' or not timestamp(manifest.get('generated_at'), now)):
            return False
        obs = day(manifest.get('observation_data_through'))
        regions, dates = manifest.get('regions'), manifest.get('dates')
        if not obs or not isinstance(regions, dict) or not isinstance(dates, list):
            return False
        region = regions.get('Deutschland')
        if not isinstance(region, dict) or not finite(region.get('observed_current')) or region['observed_current'] < 0:
            return False
        if (manifest.get('year'), manifest.get('month')) != (now.year, now.month):
            return now.day >= 3 and obs < now.date().replace(day=1)
        if (now.date()-obs).days > 2:
            return True
        if obs.isoformat() not in dates:
            return False
        index = dates.index(obs.isoformat()) + 1
        if index == len(dates):
            return False  # All days observed; no further forecast needed.
        models = region.get('models')
        if not isinstance(models, dict):
            return True
        for key in ('gefs','ifs','aifs','icon_eu'):
            model = models.get(key)
            if not isinstance(model, dict) or model.get('retained') or not timestamp(model.get('run'), now) or stale(model.get('run'), 18):
                return True
            mean = model.get('stats', {}).get('mean') if isinstance(model.get('stats'), dict) else None
            if not isinstance(mean, list) or len(mean) != len(dates) or not finite(mean[index]) or model.get('forecast_from') != dates[index]:
                return True
        return False
    if kind == 'hyras':
        # The DWD file carries the previous day from about 11 UTC; older than the day before yesterday is stale.
        through = day(manifest.get('data_through'))
        return (manifest.get('parameter') == 'tmean' and now.hour >= 11
                and through is not None and (now.date() - through).days > 2)
    if kind == 'monthly_temperature':
        # Planned every 6 h. Runs that cannot anchor to HYRAS stop early and publish nothing,
        # so an old generated_at means: no successful update for a while.
        return (manifest.get('schema_version') == 2
                and manifest.get('product') == 'state_monthly_ensemble_temperature'
                and stale(manifest.get('generated_at'), 8))
    if kind == 'europe_tmax':
        # This product deliberately uses only the 00 UTC cycle and five complete future days.
        # Do not start before the morning input files can be available.
        if now.hour < 5 or manifest.get('schema') != 2:
            return False
        try:
            cycle = datetime.strptime(manifest.get('icon_cycle'), '%Y%m%d%H').replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            return False
        days, stations = manifest.get('days'), manifest.get('stations_catalog_count')
        if (cycle.hour != 0 or cycle >= now or now - cycle <= timedelta(hours=24)
                or type(stations) is not int or stations < 1000 or not isinstance(days, list) or len(days) != 5):
            return False
        return all(isinstance(d, dict) and d.get('date') == (cycle + timedelta(days=i)).date().isoformat()
                   and finite(d.get('coverage')) and d['coverage'] >= .8
                   and d.get('icon_png') and d.get('icon_raw_png')
                   and isinstance(d.get('stations'), list)
                   and sum(isinstance(s, dict) and finite(s.get('tmax_c')) for s in d['stations']) >= 25
                   for i, d in enumerate(days))
    if kind in ('snow_europe', 'snow_eurasia'):
        daily = manifest.get('daily')
        if not isinstance(daily, dict):
            return False
        dates = [key for key, value in daily.items() if finite(value) and day(key)]
        return bool(dates) and max(dates) == manifest.get('observed_latest') and stale_day(dates, 3)
    if kind == 'snow_maps':
        maps = manifest.get('maps')
        if not isinstance(maps, list):
            return False
        dates = [m['date'] for m in maps if isinstance(m, dict) and day(m.get('date'))
                 and all(isinstance(m.get(key), str) and m[key] for key in ('cover','anomaly','europe_cover','europe_anomaly'))]
        return bool(dates) and max(dates) == manifest.get('latest') and stale_day(dates, 3)
    if kind == 'dmi_greenland':
        stations, latest = manifest.get('stations'), manifest.get('latest')
        if not isinstance(stations, list) or not isinstance(latest, dict):
            return False
        active = {s['id'] for s in stations if isinstance(s, dict) and s.get('status') == 'Active' and isinstance(s.get('id'), str)}
        dates = [v.get('date') for sid, values in latest.items() if sid in active and isinstance(values, dict)
                 for v in values.values() if isinstance(v, dict) and finite(v.get('value'))]
        return stale_day(dates, 3)
    if kind == 'ecmwf_nao_ao':
        # Yesterday's run is always published; from 10 UTC today's run is expected as well.
        run = day(str(manifest.get('run_utc', ''))[:10])
        if manifest.get('schema') != 1 or run is None:
            return False
        age = (now.date() - run).days
        return age >= 2 or (age >= 1 and now.hour >= 10)
    if kind == 'record_overview':
        years = manifest.get('years')
        return (manifest.get('version') == 1 and isinstance(years, list) and bool(years)
                and stale(manifest.get('generated_at'), 26))
    if kind == 'wind_reference':
        ref = manifest.get('reference_1991_2020')
        if manifest.get('schema_version') != 1 or not isinstance(ref, dict):
            return False
        years, days = ref.get('years_complete_four_winds'), ref.get('complete_wind_calendar_days')
        return (ref.get('years_complete_four_temperatures') == 30 and ref.get('complete_temperature_calendar_days') == 366
                and type(years) is int and 0 <= years <= 30 and type(days) is int and 0 <= days <= 366
                and (years < 30 or days < 366))
    return False


def can_dispatch(runs, now, cooldown_minutes=45):
    if not isinstance(runs, list) or not runs:
        return False
    if any(not isinstance(run, dict) or run.get('status') != 'completed' for run in runs):
        return False
    dates = [timestamp(run.get('createdAt'), now) for run in runs]
    if not all(d is not None for d in dates):
        return False
    i = max(range(len(dates)), key=lambda i: dates[i])
    age = (now - dates[i]).total_seconds()
    if age < cooldown_minutes * 60:
        return False
    if runs[i].get('conclusion') not in (None, 'success'):
        updated = timestamp(runs[i].get('updatedAt'), now)
        return updated is not None and (now - updated).total_seconds() >= max(60, cooldown_minutes) * 60
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true', help='Read real manifests without dispatching workflows')
    args = parser.parse_args()
    repo = os.environ['GITHUB_REPOSITORY']
    base = f'https://raw.githubusercontent.com/{repo}/'
    failures = 0
    def fetch(source):
        try:
            return fetch_archive_json(base + source[1]), None
        except Exception as exc:
            return None, type(exc).__name__

    with ThreadPoolExecutor(max_workers=4) as pool:
        manifests = list(pool.map(fetch, SOURCES))
    for (kind, path, workflow, cooldown), (manifest, error) in zip(SOURCES, manifests):
        try:
            now = datetime.now(timezone.utc)
            if error:
                print(f'{kind}: manifest unavailable ({error})')
                failures += 1
                continue
            if not needs_recovery(kind, manifest, now):
                print(f'{kind}: no verified stale timestamp')
                continue
            if args.dry_run:
                print(f'{kind}: recovery candidate (no dispatch)')
                continue
            runs = subprocess.run(['gh', 'run', 'list', '-R', repo, '-w', workflow,
                                   '--limit', '20', '--json', 'status,createdAt,updatedAt,conclusion'],
                                  check=True, capture_output=True, text=True, timeout=30)
            if not can_dispatch(json.loads(runs.stdout), now, cooldown):
                print(f'{kind}: active/recent/unknown run, skip')
                continue
            subprocess.run(['gh', 'workflow', 'run', workflow, '-R', repo, '--ref', 'main'],
                           check=True, capture_output=True, text=True, timeout=30)
            print(f'{kind}: recovery dispatched')
        except Exception as exc:
            print(f'{kind}: recovery unavailable ({type(exc).__name__})')
            failures += 1
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
