from __future__ import annotations
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from .http import HttpClient
from .store import ReportStore
from .tac import parse_bulletins
log = logging.getLogger(__name__)
FILE_RE = re.compile('href="(gda01-synop-(\\d{12})\\.txt)"')

@dataclass
class IngestResult:
    files_listed: int = 0
    files_processed: int = 0
    reports_stored: int = 0
    nil: int = 0
    failed: int = 0
    gap_warning: str | None = None
    errors: list[str] = field(default_factory=list)

def list_files(client: HttpClient, base_url: str) -> list[tuple[str, datetime]]:
    html = client.get(base_url).decode('utf-8', errors='replace')
    found: dict[str, datetime] = {}
    for name, stamp in FILE_RE.findall(html):
        found[name] = datetime.strptime(stamp, '%Y%m%d%H%M').replace(tzinfo=timezone.utc)
    return sorted(found.items(), key=lambda item: item[1])

def ingest_new_files(client: HttpClient, store: ReportStore, base_url: str, max_files: int | None=None) -> IngestResult:
    result = IngestResult()
    files = list_files(client, base_url)
    result.files_listed = len(files)
    last = store.last_file_time()
    if last is not None and files and (files[0][1] > last + timedelta(minutes=15)):
        result.gap_warning = f'Possible data gap: last processed file {last:%Y-%m-%d %H:%M}Z, oldest file on server {files[0][1]:%Y-%m-%d %H:%M}Z'
        log.warning(result.gap_warning)
    pending = [(n, t) for n, t in files if not store.is_processed(n)]
    if max_files is not None:
        pending = pending[:max_files]
    for name, file_time in pending:
        try:
            text = client.get(base_url + name).decode('latin-1')
        except Exception as exc:
            msg = f'{name}: {exc}'
            log.error('Download failed: %s', msg)
            result.errors.append(msg)
            continue
        parsed = parse_bulletins(text, reference_time=file_time)
        stored = store.upsert_reports(parsed.reports, source_file=name)
        store.mark_processed(name, file_time, stored)
        result.files_processed += 1
        result.reports_stored += stored
        result.nil += parsed.nil
        result.failed += parsed.failed
        if parsed.failed:
            log.debug('%s: %d undecodable reports, e.g. %s', name, parsed.failed, parsed.failed_samples[:3])
    log.info('Ingest: %d files listed, %d processed, %d reports stored, %d NIL, %d failed', result.files_listed, result.files_processed, result.reports_stored, result.nil, result.failed)
    return result
