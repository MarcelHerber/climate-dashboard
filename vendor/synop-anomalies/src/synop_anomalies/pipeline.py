from __future__ import annotations
import logging
import math
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import pandas as pd
from .anomaly import compute_anomalies
from .attribution import attribution_block
from .baseline import BaselineStore
from .config import Config
from .daily import compute_daily
from .dwd import IngestResult, ingest_new_files
from .http import HttpClient, RequestsClient
from .stations import StationIndex, load_overrides, parse_ghcnd_inventory, parse_ghcnd_stations
from .store import ReportStore
log = logging.getLogger(__name__)

@dataclass
class RunResult:
    ingest: IngestResult
    daily: pd.DataFrame
    anomalies: pd.DataFrame
    stations_without_baseline: list[str] = field(default_factory=list)

class Monitor:

    def __init__(self, config: Config | None=None, client: HttpClient | None=None) -> None:
        self.config = config or Config()
        self.config.data_dir = Path(self.config.data_dir)
        self.config.data_dir.mkdir(parents=True, exist_ok=True)
        self.client = client or RequestsClient(timeout=self.config.http_timeout_s, retries=self.config.http_retries, user_agent=self.config.user_agent)
        self.store = ReportStore(self.config.db_path)
        self.baselines = BaselineStore(self.client, self.config.baseline_dir, self.config.ghcnd_base_url, start_year=self.config.baseline_start_year, end_year=self.config.baseline_end_year, window_days=self.config.baseline_window_days, min_years=self.config.baseline_min_years)
        self._stations: StationIndex | None = None

    def _cached_download(self, filename: str) -> str:
        path = self.config.ghcnd_dir / filename
        max_age = self.config.station_metadata_max_age_days * 86400
        if not path.exists() or time.time() - path.stat().st_mtime > max_age:
            path.parent.mkdir(parents=True, exist_ok=True)
            data = self.client.get(self.config.ghcnd_base_url.rstrip('/') + '/' + filename)
            path.write_bytes(data)
        return path.read_text(encoding='latin-1')

    @property
    def stations(self) -> StationIndex:
        if self._stations is None:
            stations = parse_ghcnd_stations(self._cached_download('ghcnd-stations.txt'))
            try:
                inventory = parse_ghcnd_inventory(self._cached_download('ghcnd-inventory.txt'))
            except Exception as exc:
                log.warning('ghcnd-inventory.txt unavailable (%s); choosing stations without it', exc)
                inventory = {}
            overrides = load_overrides(self.config.station_overrides_csv) if self.config.station_overrides_csv else None
            self._stations = StationIndex(stations, inventory, overrides, baseline_years=(self.config.baseline_start_year, self.config.baseline_end_year))
        return self._stations

    def ingest(self, max_files: int | None=None, now: datetime | None=None) -> IngestResult:
        result = ingest_new_files(self.client, self.store, self.config.dwd_synop_url, max_files=max_files)
        if self.config.keep_reports_days:
            now = now or datetime.now(timezone.utc)
            self.store.prune(now - timedelta(days=self.config.keep_reports_days))
        return result

    def daily(self, start: date, end: date, stations: list[str] | None=None, now: datetime | None=None, complete_only: bool=True) -> pd.DataFrame:
        t0 = datetime.combine(start, datetime.min.time(), timezone.utc) - timedelta(hours=14)
        t1 = datetime.combine(end + timedelta(days=1), datetime.min.time(), timezone.utc) + timedelta(hours=14)
        reports = self.store.load_reports(t0, t1, stations)
        if reports.empty:
            return compute_daily(reports, {})
        longitudes = self.stations.longitudes(reports['station'].unique())
        daily = compute_daily(reports, longitudes, min_obs=self.config.daily_min_synoptic_obs, min_span_hours=self.config.daily_min_span_hours, allow_derived=self.config.allow_derived_extremes, complete_only=complete_only, now=now, grace_hours=self.config.daily_grace_hours)
        return daily[(daily['date'] >= start) & (daily['date'] <= end)].reset_index(drop=True)

    def baselines_for(self, wmo_ids) -> tuple[dict[str, pd.DataFrame], dict[str, str], list[str]]:
        baselines: dict[str, pd.DataFrame] = {}
        ghcnd_ids: dict[str, str] = {}
        missing: list[str] = []
        for wmo in sorted(set(wmo_ids)):
            info = self.stations.get(wmo)
            if not info.ghcnd_id:
                missing.append(wmo)
                continue
            try:
                table = self.baselines.get(info.ghcnd_id)
            except Exception as exc:
                log.error('Baseline for %s (%s) failed: %s', wmo, info.ghcnd_id, exc)
                table = None
            if table is None or table['mean'].notna().sum() == 0:
                missing.append(wmo)
                continue
            baselines[wmo] = table
            ghcnd_ids[wmo] = info.ghcnd_id
        return (baselines, ghcnd_ids, missing)

    def anomalies(self, start: date | None=None, end: date | None=None, stations: list[str] | None=None, now: datetime | None=None, include_derived: bool | None=None) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
        now = now or datetime.now(timezone.utc)
        end = end or now.date() - timedelta(days=1)
        start = start or end - timedelta(days=self.config.lookback_days - 1)
        daily = self.daily(start, end, stations, now=now)
        if daily.empty:
            return (daily, compute_anomalies(daily, {}), [])
        baselines, ghcnd_ids, missing = self.baselines_for(daily['station'].unique())
        include = self.config.allow_derived_extremes if include_derived is None else include_derived
        sources = ('reported', 'derived') if include else ('reported',)
        anomalies = compute_anomalies(daily, baselines, ghcnd_ids, z_threshold=self.config.z_threshold, allowed_sources=sources)
        return (daily, anomalies, missing)

    def run(self, now: datetime | None=None, ingest: bool=True) -> RunResult:
        ingest_result = self.ingest(now=now) if ingest else IngestResult()
        daily, anomalies, missing = self.anomalies(now=now)
        return RunResult(ingest_result, daily, anomalies, missing)

    @staticmethod
    def to_records(anomalies: pd.DataFrame, only_anomalies: bool=False) -> dict:
        df = anomalies[anomalies['is_anomaly']] if only_anomalies else anomalies
        records = []
        for row in df.to_dict(orient='records'):
            clean = {}
            for key, value in row.items():
                if isinstance(value, (date, datetime)):
                    value = value.isoformat()
                elif isinstance(value, float) and math.isnan(value):
                    value = None
                elif hasattr(value, 'item'):
                    value = value.item()
                clean[key] = value
            records.append(clean)
        return {'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'count': len(records), 'attribution': attribution_block(), 'anomalies': records}

    def close(self) -> None:
        self.store.close()
