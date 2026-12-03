from __future__ import annotations
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path
DWD_SYNOP_INTERNATIONAL_URL = 'https://opendata.dwd.de/weather/weather_reports/synoptic/international/'
GHCND_BASE_URL = 'https://www.ncei.noaa.gov/pub/data/ghcn/daily/'

@dataclass
class Config:
    data_dir: Path = Path('./data')
    dwd_synop_url: str = DWD_SYNOP_INTERNATIONAL_URL
    ghcnd_base_url: str = GHCND_BASE_URL
    station_overrides_csv: Path | None = None
    station_metadata_max_age_days: int = 30
    baseline_start_year: int = 1991
    baseline_end_year: int = 2020
    baseline_window_days: int = 7
    baseline_min_years: int = 20
    daily_min_synoptic_obs: int = 6
    daily_min_span_hours: float = 15.0
    allow_derived_extremes: bool = True
    daily_grace_hours: float = 1.0
    lookback_days: int = 3
    z_threshold: float = 2.0
    http_timeout_s: float = 60.0
    http_retries: int = 3
    user_agent: str = 'synop-anomalies/0.1'
    keep_reports_days: int = 60

    @property
    def db_path(self) -> Path:
        return self.data_dir / 'synop.sqlite'

    @property
    def baseline_dir(self) -> Path:
        return self.data_dir / 'baselines'

    @property
    def ghcnd_dir(self) -> Path:
        return self.data_dir / 'ghcnd'

    @classmethod
    def from_toml(cls, path: str | Path) -> 'Config':
        with open(path, 'rb') as fh:
            raw = tomllib.load(fh)
        raw = raw.get('synop_anomalies', raw)
        known = {f.name: f for f in fields(cls)}
        unknown = set(raw) - set(known)
        if unknown:
            raise ValueError(f'Unknown config keys: {sorted(unknown)}')
        kwargs = {}
        for key, value in raw.items():
            if key in ('data_dir', 'station_overrides_csv') and value is not None:
                value = Path(value)
            kwargs[key] = value
        return cls(**kwargs)
