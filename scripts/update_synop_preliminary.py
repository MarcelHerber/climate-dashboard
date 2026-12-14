#!/usr/bin/env python3
"""Independent preliminary SYNOP stream. Never writes official anomaly/record/threshold data."""
from __future__ import annotations
import argparse
import json
import logging
import math
import re
import time
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from synop_anomalies import Config, Monitor, attribution_block, parse_ghcnd_station_csv
from synop_anomalies.anomaly import classify_intensity, percentile_rank
from synop_anomalies.baseline import day_of_year_366
from synop_anomalies.dwd import list_files
from synop_anomalies.tac import parse_bulletins
from synop_anomalies.http import NotFound
from synop_anomalies.stations import StationInfo

REFERENCES = [(1951, 1980), (1961, 1990), (1971, 2000), (1981, 2010), (1991, 2020)]
OVERRIDES = Path(__file__).resolve().parent.parent / 'data' / 'synop_ghcn_overrides.csv'   # geprüfte Zuordnungen
STRUCTURAL = ('no_data_1951_2020', 'not_found')   # keine Klimareihe vorhanden; alles andere wartet auf den Cache
METHOD = 'Vorläufig: SYNOP-Meldungen nach angenäherter lokaler Sonnenzeit; gemeldete Tx/Tn und aus Terminwerten abgeleitete Extreme getrennt. Keine amtlichen Tageswerte, Rekorde oder Kenntage.'


def reference_stats(values, years, doys, day, value, first, last):
    distance = np.abs(doys - day)
    mask = (years >= first) & (years <= last) & (np.minimum(distance, 366-distance) <= 7) & np.isfinite(values)
    sample = values[mask]
    n = int(np.unique(years[mask]).size)
    result = {'years': n, 'mean': None, 'anomaly': None, 'z': None, 'percentile': None, 'intensity': None}
    if n < math.ceil((last-first+1)*0.8) or len(sample) < 2:
        return result
    mean = float(sample.mean())
    std = float(sample.std(ddof=1))
    p, _ = percentile_rank(value, np.percentile(sample, np.arange(1,100)))
    result.update(mean=round(mean, 2), anomaly=round(value-mean, 2), percentile=round(float(p), 2))
    if std > 0:
        z = (value-mean)/std
        result.update(z=round(z, 3), intensity=classify_intensity(z))
    return result


def _valid_position(lat, lon):
    return lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180


def temperature_years(index, gid, first=1991, last=2020):
    """Jahre mit TMAX- bzw. TMIN-Inventar im Zeitraum (Summe beider Elemente, wie StationIndex)."""
    total = 0
    for element in ('TMAX', 'TMIN'):
        a, b = index.inventory.get((gid, element), (0, -1))
        total += max(0, min(b, last) - max(a, first) + 1)
    return total


def resolve_station(index, wmo):
    """WMO-Station -> (StationInfo oder None, Status).

    override: geprüfte Zuordnung aus data/synop_ghcn_overrides.csv (räumlicher Abgleich, match_synop_ghcn_spatial.py).
    mapped: eindeutige GHCN-Zuordnung (alle Kandidaten mit Temperaturinventar höchstens 0,25° auseinander).
    wmo_network_id: Kandidaten liegen weiter auseinander, aber GHCN führt genau eine Station, deren ID aus dieser
        WMO-Kennung gebildet ist (Netzwerkcode M, letzte fünf Zeichen = WMO-Kennung), mit Temperaturinventar.
    unmapped: keine GHCN-Station mit dieser WMO-Kennung. ambiguous: mehrdeutig und ohne eigene WMO-ID-Station.
    """
    info = index.get(wmo)
    if wmo in getattr(index, 'overrides', {}):
        return (info, 'override') if info.ghcnd_id and _valid_position(info.lat, info.lon) else (None, 'unmapped')
    candidates = index.candidates.get(wmo, [])
    # Kandidaten ohne Temperaturinventar machen nichts mehrdeutig, solange es einen mit Temperatur gibt. Ausnahme:
    # GHCNs eigene WMO-Station (Netzwerkcode M) trägt die maßgebliche Lage und bleibt immer im Vergleich.
    # Geprüft an 68920 und 71125 (14.12.2026): der Kandidat mit Temperatur lag 0,0 bzw. 1,0 km von der ISD-Lage,
    # der temperaturlose 33 bzw. 31 km daneben.
    with_temp = [s for s in candidates if (s.id, 'TMAX') in index.inventory or (s.id, 'TMIN') in index.inventory
                 or (s.id[2] == 'M' and s.id[-5:] == str(wmo))]
    if any((s.id, 'TMAX') in index.inventory or (s.id, 'TMIN') in index.inventory for s in with_temp):
        candidates = with_temp
    if not info.ghcnd_id or not _valid_position(info.lat, info.lon):
        return None, 'unmapped'
    if not any(abs(s.lat-info.lat) > 0.25 or abs(s.lon-info.lon) > 0.25 for s in candidates):
        return info, 'mapped'
    own = [s for s in candidates if len(s.id) == 11 and s.id[2] == 'M' and s.id[-5:] == str(wmo)]
    if len(own) == 1 and _valid_position(own[0].lat, own[0].lon) and temperature_years(index, own[0].id, 1951, 2020) > 0:
        s = own[0]
        return StationInfo(wmo, s.id, s.lat, s.lon, s.elevation, s.name), 'wmo_network_id'
    return None, 'ambiguous'


def history_marker(monitor, gid):
    return monitor.config.data_dir / 'history-v1' / (gid+'.csv.missing')


def station_history(monitor, gid, allow_download):
    # GHCN-IDs: Ländercode und neun Zeichen; brasilianische nationale IDs enthalten Bindestriche (BR00E3-0520)
    if not re.fullmatch(r'[A-Z]{2}[A-Z0-9-]{9}', gid):
        return None, False
    folder = monitor.config.data_dir / 'history-v1'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (gid+'.csv.gz')
    if path.exists():
        return pd.read_csv(path, parse_dates=['date']), False
    marker = path.with_suffix('.missing')
    if marker.exists() and time.time()-marker.stat().st_mtime < 7*86400:
        return None, False
    if not allow_download:
        return None, False
    try:
        raw = monitor.client.get(monitor.config.ghcnd_base_url.rstrip('/')+'/by_station/'+gid+'.csv.gz')
    except NotFound:
        marker.touch()
        return None, True
    obs = parse_ghcnd_station_csv(raw)
    obs = obs[obs.date.dt.year.between(1951,2020)].drop_duplicates(['date','element'], keep=False)
    obs = obs[obs.value.between(-90,60)]
    tmp = path.with_suffix('.tmp.gz')
    obs.to_csv(tmp,index=False,compression='gzip')
    tmp.replace(path)
    return obs, True


def smoke(monitor):
    files = list_files(monitor.client, monitor.config.dwd_synop_url)
    if not files:
        raise RuntimeError('No DWD SYNOP text files listed')
    total = failed = with_temp = 0
    for name, stamp in files[-24:]:
        parsed = parse_bulletins(monitor.client.get(monitor.config.dwd_synop_url+name).decode('latin-1'),stamp)
        total += len(parsed.reports)
        failed += parsed.failed
        with_temp += sum(r.temp is not None or r.tmax is not None or r.tmin is not None for r in parsed.reports)
    print(f'LIVE DWD: listed={len(files)} decoded={total} failed={failed} with_temperature={with_temp}')
    if with_temp < 30 or failed > total*0.1:
        raise RuntimeError('DWD decoding smoke test failed')
    obs, _ = station_history(monitor,'USW00094728',True)
    if obs is None or obs.empty or obs.date.dt.year.nunique() < 24:
        raise RuntimeError('NOAA station history failed')
    print(f'LIVE NOAA: {len(obs)} valid historical rows; {obs.date.dt.year.nunique()} years')
    print(f'LIVE metadata: {len(monitor.stations.by_id)} GHCN stations')
    if len(monitor.stations.by_id) < 1000:
        raise RuntimeError('NOAA station metadata incomplete')


def ingest(monitor):
    result = monitor.ingest()
    print(json.dumps(asdict(result),default=str))
    if not result.files_listed or (result.files_processed and result.reports_stored == 0) or (result.failed > max(10,result.reports_stored*0.1)):
        raise RuntimeError('DWD ingest quality gate failed')
    if result.errors:
        raise RuntimeError('Some DWD files could not be downloaded; retry next run')
    if result.gap_warning:
        logging.warning(result.gap_warning)
    return result


def export(monitor, out, budget, now=None):
    now = now or datetime.now(timezone.utc)
    end = now.date()-timedelta(days=1)
    daily = monitor.daily(end-timedelta(days=2),end,now=now)
    rows = []
    missing = 0
    attempts = 0
    deadline = time.monotonic()+360
    # Zuordnung und Klimabasis getrennt zählen (bisher zusammen in missing_baseline_or_mapping, bezogen auf "stations")
    coverage = {'observed': 0, 'mapped': 0, 'mapped_via_wmo_network_id': 0, 'mapped_via_override': 0, 'unmapped': 0,
                'ambiguous': 0, 'no_history': 0, 'history_pending': 0, 'with_history': 0, 'with_1991_2020': 0}
    mapping = {'unmapped': [], 'ambiguous': [], 'no_history': []}
    for wmo, group in daily.groupby('station',sort=True):
        coverage['observed'] += 1
        info, status = resolve_station(monitor.stations, wmo)
        if info is None:
            missing += 1
            coverage[status] += 1
            if status == 'unmapped':
                mapping['unmapped'].append(str(wmo))
            else:
                mapping['ambiguous'].append({'wmo': str(wmo), 'candidates': [
                    [c.id, round(c.lat, 3), round(c.lon, 3), temperature_years(monitor.stations, c.id, 1951, 2020)]
                    for c in monitor.stations.candidates.get(wmo, [])[:8]]})
            continue
        coverage['mapped'] += 1
        coverage['mapped_via_wmo_network_id'] += status == 'wmo_network_id'
        coverage['mapped_via_override'] += status == 'override'
        hist = None
        allowed = attempts<budget and time.monotonic()<deadline
        error = None
        try:
            hist, used = station_history(monitor,info.ghcnd_id,allowed)
            attempts += int(used)
        except Exception as exc:
            attempts += 1
            error = type(exc).__name__
            logging.warning('History %s: %s',info.ghcnd_id,exc)
        if hist is None or hist.empty:
            missing += 1
            coverage['no_history'] += 1
            reason = (error or ('no_data_1951_2020' if hist is not None else       # Reihe ohne Werte 1951-2020
                                'not_found' if history_marker(monitor, info.ghcnd_id).exists() else
                                'deferred' if not allowed else 'unavailable'))
            coverage['history_pending'] += reason not in STRUCTURAL
            mapping['no_history'].append({'wmo': str(wmo), 'ghcnd_id': info.ghcnd_id, 'reason': reason})
        else:
            coverage['with_history'] += 1
        base_1991 = False
        arrays = {}
        if hist is not None and not hist.empty:
            for element in ('TMAX','TMIN'):
                h = hist[hist.element==element]
                arrays[element] = (h.value.to_numpy(float),h.date.dt.year.to_numpy(),day_of_year_366(h.date))
        for d in group.itertuples(index=False):
            if d.qc_flag is not None or d.n_obs<4:
                continue
            for param in ('tmax','tmin'):
                value=getattr(d,param)
                source=getattr(d,param+'_source')
                if pd.isna(value) or source not in ('reported','derived'):
                    continue
                refs={}
                if param.upper() in arrays:
                    doy=int(day_of_year_366([d.date])[0])
                    for first,last in REFERENCES:
                        refs[f'{first}-{last}']=reference_stats(*arrays[param.upper()],doy,float(value),first,last)
                    base_1991 |= refs['1991-2020']['mean'] is not None
                rows.append(dict(wmo=wmo,ghcnd_id=info.ghcnd_id,name=info.name,lat=info.lat,lon=info.lon,date=d.date.isoformat(),element=param,value=round(float(value),1),source=source,n_obs=int(d.n_obs),references=refs))
        coverage['with_1991_2020'] += base_1991
    if not rows:
        raise RuntimeError('No usable preliminary station values; preserve existing export')
    latest=max(r['date'] for r in rows)
    last_file=monitor.store.last_file_time()
    if last_file is None or now-last_file>timedelta(hours=3):
        raise RuntimeError('DWD ingest stale; preserve previous export')
    if (now.date()-date.fromisoformat(latest)).days>2:
        raise RuntimeError('Preliminary export stale; preserve previous data')
    payload={'version':1,'provisional':True,'generated_at':now.isoformat(),'latest_date':latest,'last_file_utc':last_file.isoformat(),'stations':len({r['wmo'] for r in rows}),'missing_baseline_or_mapping':missing,'baseline_download_attempts':attempts,'coverage':coverage,'mapping':mapping,'method':METHOD,'references':[f'{a}-{b}' for a,b in REFERENCES],'attribution':attribution_block(),'records':rows}
    out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists():
        previous=json.loads(out.read_text())
        if latest<previous['latest_date']:
            raise RuntimeError('Date regression; preserve previous export')
    tmp=out.with_suffix('.tmp')
    tmp.write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf-8')
    tmp.replace(out)
    print(f"Preliminary export: {payload['stations']} stations, {len(rows)} rows, {latest}, {missing} missing baseline/mapping; {attempts} downloads")
    print("Coverage: " + ", ".join(f"{k}={v}" for k, v in coverage.items()))


def main():
    p=argparse.ArgumentParser(description=METHOD)
    p.add_argument('mode',choices=('smoke','ingest','export'))
    p.add_argument('--cache',type=Path,default=Path('.cache/synop-preliminary'))
    p.add_argument('--out',type=Path,default=Path('synop_preliminary/index.json'))
    p.add_argument('--budget',type=int,default=40)
    a=p.parse_args()
    if a.budget<0 or a.budget>100:
        p.error('budget 0..100')
    logging.basicConfig(level=logging.INFO)
    m=Monitor(Config(data_dir=a.cache,baseline_min_years=24,lookback_days=3,keep_reports_days=7,http_timeout_s=20,http_retries=1,
                     station_overrides_csv=OVERRIDES if OVERRIDES.is_file() else None))
    try:
        if a.mode=='smoke': smoke(m)
        elif a.mode=='ingest': ingest(m)
        else: export(m,a.out,a.budget)
    finally: m.close()

if __name__=='__main__': main()
