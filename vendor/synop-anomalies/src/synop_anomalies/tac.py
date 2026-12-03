from __future__ import annotations
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
__all__ = ['SynopReport', 'ParseResult', 'parse_bulletins', 'parse_report', 'resolve_obs_time', 'bbb_priority']
HEADER_RE = re.compile('^(?P<ttaaii>[A-Z]{4}\\d{2})\\s+(?P<cccc>[A-Z]{4})\\s+(?P<yygggg>\\d{6})(?:\\s+(?P<bbb>[A-Z]{3}))?\\s*$')
AAXX_RE = re.compile('^AAXX\\s+(?P<yy>\\d{2})(?P<gg>\\d{2})(?P<iw>[\\d/])(?:\\s+(?P<rest>.*))?$')
OTHER_FORM_RE = re.compile('^(BBXX|OOXX|ZZYY|TTAA|TTBB|TTCC|TTDD|PPBB|PPDD|CLIMAT|NNNN|ZCZC)\\b')
CONTROL_CHARS_RE = re.compile('[\\x00-\\x08\\x0b-\\x1f\\x7f]')
STATION_RE = re.compile('^\\d{5}$')
TEMP_MIN_C = -90.0
TEMP_MAX_C = 60.0

@dataclass(frozen=True)
class SynopReport:
    station: str
    obs_time: datetime
    temp: float | None = None
    dewpoint: float | None = None
    rh: float | None = None
    tmax: float | None = None
    tmin: float | None = None
    bulletin: str | None = None
    bbb: str | None = None
    raw: str = ''

    @property
    def priority(self) -> float:
        return bbb_priority(self.bbb)

@dataclass
class ParseResult:
    reports: list[SynopReport] = field(default_factory=list)
    nil: int = 0
    failed: int = 0
    failed_samples: list[str] = field(default_factory=list)

def bbb_priority(bbb: str | None) -> float:
    if not bbb or len(bbb) != 3:
        return 0.0
    base = {'RR': 1.0, 'AA': 2.0, 'CC': 3.0}.get(bbb[:2], 0.0)
    letter = bbb[2]
    bonus = (ord(letter) - ord('A') + 1) / 100 if 'A' <= letter <= 'Z' else 0.0
    return base + bonus

def resolve_obs_time(day: int, hour: int, reference: datetime) -> datetime | None:
    if not (1 <= day <= 31 and 0 <= hour <= 23):
        return None
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=timezone.utc)
    best: datetime | None = None
    for month_offset in (0, -1, 1):
        month_index = reference.year * 12 + (reference.month - 1) + month_offset
        year, month = divmod(month_index, 12)
        try:
            cand = datetime(year, month + 1, day, hour, tzinfo=timezone.utc)
        except ValueError:
            continue
        if cand > reference + timedelta(days=2):
            continue
        if best is None or abs(cand - reference) < abs(best - reference):
            best = cand
    return best

def _decode_temp(group: str) -> float | None:
    sign, digits = (group[1], group[2:5])
    if sign not in '01' or not digits.isdigit():
        return None
    value = int(digits) / 10.0
    if sign == '1':
        value = -value
    if not TEMP_MIN_C <= value <= TEMP_MAX_C:
        return None
    return value

def _is_section_marker(token: str) -> bool:
    return token in ('333', '444', '555') or (len(token) == 5 and token.startswith('222'))

def parse_report(text: str, obs_time: datetime, bulletin: str | None=None, bbb: str | None=None) -> SynopReport | str | None:
    tokens = text.split()
    if len(tokens) < 2 or not STATION_RE.match(tokens[0]):
        return None
    station = tokens[0]
    if tokens[1].upper().startswith('NIL'):
        return 'NIL'
    if len(tokens) < 3:
        return None
    idx = 3
    nddff = tokens[2]
    if len(nddff) == 5 and nddff[3:5] == '99' and (idx < len(tokens)) and tokens[idx].startswith('00'):
        idx += 1
    section1: list[str] = []
    while idx < len(tokens) and (not _is_section_marker(tokens[idx])):
        section1.append(tokens[idx])
        idx += 1
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for tok in tokens[idx:]:
        if _is_section_marker(tok):
            current = tok[:3]
            sections.setdefault(current, [])
            continue
        if current is not None:
            sections[current].append(tok)
    temp = dewpoint = rh = tmax = tmin = None
    previous = 0
    for group in section1:
        if len(group) != 5 or not group[0].isdigit():
            continue
        indicator = int(group[0])
        if indicator <= previous:
            continue
        previous = indicator
        if indicator == 1:
            temp = _decode_temp(group)
        elif indicator == 2:
            if group[1] == '9':
                if group[2:].isdigit() and 0 < int(group[2:]) <= 100:
                    rh = float(int(group[2:]))
            else:
                dewpoint = _decode_temp(group)
    for group in sections.get('333', []):
        if len(group) != 5 or not group[0].isdigit():
            continue
        indicator = int(group[0])
        if indicator >= 3:
            break
        if indicator == 1 and tmax is None:
            tmax = _decode_temp(group)
        elif indicator == 2 and tmin is None:
            tmin = _decode_temp(group)
    return SynopReport(station=station, obs_time=obs_time, temp=temp, dewpoint=dewpoint, rh=rh, tmax=tmax, tmin=tmin, bulletin=bulletin, bbb=bbb, raw=' '.join(tokens))

def parse_bulletins(text: str, reference_time: datetime) -> ParseResult:
    result = ParseResult()
    header: str | None = None
    bbb: str | None = None
    obs_time: datetime | None = None
    in_aaxx = False
    buffer: list[str] = []

    def emit() -> None:
        nonlocal buffer
        body = ' '.join(buffer).strip()
        buffer = []
        if not body or obs_time is None:
            return
        parsed = parse_report(body, obs_time, bulletin=header, bbb=bbb)
        if parsed == 'NIL':
            result.nil += 1
        elif parsed is None:
            result.failed += 1
            if len(result.failed_samples) < 20:
                result.failed_samples.append(body[:120])
        else:
            result.reports.append(parsed)
    for raw_line in text.splitlines():
        line = CONTROL_CHARS_RE.sub(' ', raw_line).strip()
        if not line:
            continue
        m = HEADER_RE.match(line)
        if m:
            emit()
            header = f"{m['ttaaii']} {m['cccc']} {m['yygggg']}"
            bbb = m['bbb']
            in_aaxx = False
            obs_time = None
            continue
        if line.isdigit() and len(line) != 5:
            continue
        m = AAXX_RE.match(line)
        if m:
            emit()
            obs_time = resolve_obs_time(int(m['yy']), int(m['gg']), reference_time)
            in_aaxx = obs_time is not None
            line = (m['rest'] or '').strip()
            if not line:
                continue
        if OTHER_FORM_RE.match(line):
            emit()
            in_aaxx = False
            continue
        if not in_aaxx:
            continue
        parts = line.split('=')
        for i, part in enumerate(parts):
            if part.strip():
                buffer.append(part)
            if i < len(parts) - 1:
                emit()
    emit()
    return result
