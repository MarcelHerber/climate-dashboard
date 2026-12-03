from __future__ import annotations
import sqlite3
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
from .tac import SynopReport
TIME_FMT = '%Y-%m-%dT%H:%MZ'
SCHEMA = '\nCREATE TABLE IF NOT EXISTS reports (\n    station     TEXT NOT NULL,\n    obs_time    TEXT NOT NULL,\n    temp        REAL,\n    dewpoint    REAL,\n    rh          REAL,\n    tmax        REAL,\n    tmin        REAL,\n    bulletin    TEXT,\n    bbb         TEXT,\n    priority    REAL NOT NULL DEFAULT 0,\n    source_file TEXT,\n    raw         TEXT,\n    ingested_at TEXT NOT NULL,\n    PRIMARY KEY (station, obs_time)\n);\nCREATE INDEX IF NOT EXISTS idx_reports_obs_time ON reports (obs_time);\nCREATE TABLE IF NOT EXISTS processed_files (\n    name         TEXT PRIMARY KEY,\n    file_time    TEXT,\n    processed_at TEXT NOT NULL,\n    n_reports    INTEGER NOT NULL\n);\n'
UPSERT = '\nINSERT INTO reports (station, obs_time, temp, dewpoint, rh, tmax, tmin,\n                     bulletin, bbb, priority, source_file, raw, ingested_at)\nVALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)\nON CONFLICT (station, obs_time) DO UPDATE SET\n    temp = excluded.temp, dewpoint = excluded.dewpoint, rh = excluded.rh,\n    tmax = excluded.tmax, tmin = excluded.tmin, bulletin = excluded.bulletin,\n    bbb = excluded.bbb, priority = excluded.priority,\n    source_file = excluded.source_file, raw = excluded.raw,\n    ingested_at = excluded.ingested_at\nWHERE excluded.priority >= reports.priority\n'

def _fmt(ts: datetime) -> str:
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc).strftime(TIME_FMT)

class ReportStore:

    def __init__(self, path: str | Path) -> None:
        path = Path(path)
        if str(path) != ':memory:':
            path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def upsert_reports(self, reports: Iterable[SynopReport], source_file: str | None=None) -> int:
        now = _fmt(datetime.now(timezone.utc))
        rows = [(r.station, _fmt(r.obs_time), r.temp, r.dewpoint, r.rh, r.tmax, r.tmin, r.bulletin, r.bbb, r.priority, source_file, r.raw, now) for r in reports]
        with self.conn:
            self.conn.executemany(UPSERT, rows)
        return len(rows)

    def load_reports(self, start: datetime, end: datetime, stations: Iterable[str] | None=None) -> pd.DataFrame:
        sql = 'SELECT station, obs_time, temp, dewpoint, rh, tmax, tmin, bbb FROM reports WHERE obs_time >= ? AND obs_time < ?'
        params: list = [_fmt(start), _fmt(end)]
        if stations is not None:
            stations = list(stations)
            if not stations:
                return _empty_reports()
            sql += f" AND station IN ({','.join('?' * len(stations))})"
            params += stations
        df = pd.read_sql_query(sql, self.conn, params=params)
        if df.empty:
            return _empty_reports()
        df['obs_time'] = pd.to_datetime(df['obs_time'], format=TIME_FMT, utc=True)
        return df

    def prune(self, older_than: datetime) -> int:
        with self.conn:
            cur = self.conn.execute('DELETE FROM reports WHERE obs_time < ?', (_fmt(older_than),))
            self.conn.execute('DELETE FROM processed_files WHERE file_time < ?', (_fmt(older_than),))
        return cur.rowcount

    def is_processed(self, name: str) -> bool:
        cur = self.conn.execute('SELECT 1 FROM processed_files WHERE name = ?', (name,))
        return cur.fetchone() is not None

    def mark_processed(self, name: str, file_time: datetime | None, n_reports: int) -> None:
        with self.conn:
            self.conn.execute('INSERT OR REPLACE INTO processed_files (name, file_time, processed_at, n_reports) VALUES (?, ?, ?, ?)', (name, _fmt(file_time) if file_time else None, _fmt(datetime.now(timezone.utc)), n_reports))

    def last_file_time(self) -> datetime | None:
        cur = self.conn.execute('SELECT MAX(file_time) FROM processed_files')
        value = cur.fetchone()[0]
        if not value:
            return None
        return datetime.strptime(value, TIME_FMT).replace(tzinfo=timezone.utc)

def _empty_reports() -> pd.DataFrame:
    df = pd.DataFrame(columns=['station', 'obs_time', 'temp', 'dewpoint', 'rh', 'tmax', 'tmin', 'bbb'])
    df['obs_time'] = pd.to_datetime(df['obs_time'], utc=True)
    for col in ('temp', 'dewpoint', 'rh', 'tmax', 'tmin'):
        df[col] = df[col].astype(float)
    return df
