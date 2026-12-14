#!/usr/bin/env python3
"""Gemeinsamer Zugriff auf die ICON-Modelle des DWD in der Open-Data-Struktur v1.

Seit Anfang Dezember 2026 gibt es die ICON-Modelle nur noch unter

    https://opendata.dwd.de/weather/nwp/v1/m/<modell>/p/<PARAMETER>/r/<JJJJ-MM-TTTHH:MM>/s/PT<HHH>H<MM>M.grib2

Die früheren Verzeichnisse (/weather/nwp/icon-eu/grib/..., /weather/nwp/icon-d2/grib/...) mit den
bz2-komprimierten Dateien auf einem regulären Breiten-/Längengitter und die Gitterbeschreibungen unter
/weather/lib/cdo/ sind entfallen. Unterschiede, die die Skripte berücksichtigen müssen:

- unkomprimiertes GRIB2 (alte .bz2-Inhalte werden weiterhin erkannt),
- natives Dreiecksgitter (Gitterdefinition 101, ICON-EU Gitter 62, ICON-D2 Gitter 47) ohne Koordinaten je
  Punkt; die Zellmittelpunkte stehen je Lauf als eigene Felder CLAT/CLON (Grad) bei +0 h bereit,
- Vorhersageschritte in Minuten codiert; ecCodes liefert startStep/endStep dann als "360m",
- ICON-D2-Felder mit Bitmap (maskierte Randzellen als Fehlwert).

Dieses Modul liefert nur Pfade, Verzeichnislisten, Koordinaten und Prüfungen. Es erfindet keine Felder:
Fehlt etwas, geben die Funktionen None zurück oder lösen eine Ausnahme aus, damit die aufrufenden Skripte
den zuletzt gültigen Datenstand stehen lassen.
"""
from __future__ import annotations

import bz2
import contextlib
import datetime as dt
import logging
import re
import tempfile
import threading
import time
import urllib.error
import urllib.request
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

try:
    import eccodes
except ImportError:  # Pfade und Listen funktionieren auch ohne ecCodes
    eccodes = None

ROOT = "https://opendata.dwd.de/weather/nwp/v1/m"
USER_AGENT = "ClimateDashboard-DWD-ICON-v1/1.0 (public open-data processing)"
MISSING_CODES = (403, 404, 410)
STEP_RE = re.compile(r'href="PT(\d{3})H(\d{2})M\.grib2"')
LOG = logging.getLogger("dwd-icon-v1")
Fetch = Callable[[str], Optional[bytes]]


def run_label(cycle: dt.datetime) -> str:
    return cycle.strftime("%Y-%m-%dT%H:%M")


def run_url(model: str, param: str, cycle: dt.datetime) -> str:
    return f"{ROOT}/{model}/p/{param}/r/{run_label(cycle)}/s/"


def url_for(model: str, param: str, cycle: dt.datetime, hour: int, minute: int = 0) -> str:
    return f"{run_url(model, param, cycle)}PT{int(hour):03d}H{int(minute):02d}M.grib2"


def http_get(url: str, retries: int = 3, timeout: float = 60, user_agent: str = USER_AGENT) -> Optional[bytes]:
    """Inhalt oder None, wenn die Datei fehlt (403/404/410) oder nach allen Versuchen nicht lesbar ist."""
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": user_agent, "Connection": "close"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code in MISSING_CODES:
                return None
            error = exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            error = exc
        if attempt < retries - 1:
            time.sleep(min(3 * 2 ** attempt, 30))
    LOG.warning("Download fehlgeschlagen %s: %s", url, error)
    return None


def list_steps(model: str, param: str, cycle: dt.datetime, fetch: Fetch = None) -> Optional[List[int]]:
    """Volle Vorhersagestunden eines Laufs laut Verzeichnisliste; None, wenn der Lauf (noch) fehlt."""
    raw = (fetch or (lambda u: http_get(u, retries=2, timeout=30)))(run_url(model, param, cycle))
    if raw is None:
        return None
    text = raw.decode("utf-8", "replace")
    return sorted({int(h) for h, m in STEP_RE.findall(text) if m == "00"})


def missing_steps(model: str, cycle: dt.datetime, required: Dict[str, Iterable[int]], fetch: Fetch = None) -> Dict[str, List[int]]:
    """Fehlende Stunden je Parameter; leeres Ergebnis heißt: Lauf vollständig für diesen Bedarf."""
    gaps = {}
    for param, hours in required.items():
        have = list_steps(model, param, cycle, fetch)
        need = sorted(set(int(h) for h in hours))
        lack = need if have is None else [h for h in need if h not in set(have)]
        if lack:
            gaps[param] = lack
    return gaps


def main_cycles(now: dt.datetime, every: int = 6, back: int = 4, include_current: bool = False) -> List[dt.datetime]:
    """Laufzeitpunkte rückwärts ab dem letzten Termin (ICON-EU alle 6 h mit +120 h, ICON-D2 alle 3 h)."""
    start = now.astimezone(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    start -= dt.timedelta(hours=start.hour % every)
    first = 0 if include_current else 1
    return [start - dt.timedelta(hours=every * i) for i in range(first, first + back)]


def payload(raw: Optional[bytes]) -> bytes:
    """GRIB2-Bytes; entpackt alte .bz2-Dateien und weist abgeschnittene Downloads zurück."""
    if raw is None:
        raise ValueError("GRIB2-Datei fehlt")
    if raw[:3] == b"BZh":
        raw = bz2.decompress(raw)
    if raw[:4] != b"GRIB" or raw[-4:] != b"7777":
        raise ValueError("Unvollständige oder fremde GRIB2-Datei")
    return raw


def is_complete_grib(raw: Optional[bytes]) -> bool:
    try:
        payload(raw)
        return True
    except (ValueError, OSError, EOFError):
        return False


@contextlib.contextmanager
def open_message(raw: bytes):
    """Erste GRIB-Nachricht als ecCodes-Handle (ecCodes braucht eine echte Datei)."""
    if eccodes is None:
        raise RuntimeError("ecCodes ist nicht installiert")
    with tempfile.TemporaryFile() as handle_file:
        handle_file.write(payload(raw))
        handle_file.seek(0)
        handle = eccodes.codes_grib_new_from_file(handle_file)
        if handle is None:
            raise ValueError("GRIB2-Datei enthält keine Nachricht")
        try:
            yield handle
        finally:
            eccodes.codes_release(handle)


def values(handle, dtype=np.float64) -> np.ndarray:
    """Feldwerte mit NaN für maskierte Zellen. ICON-D2 v1 liefert eine Bitmap (Randzone); ohne diese Umwandlung
    erschienen die Fehlwertkennungen (9999) als echte Werte."""
    data = np.asarray(eccodes.codes_get_values(handle), dtype=np.float64)
    with contextlib.suppress(Exception):
        if int(eccodes.codes_get(handle, "bitmapPresent")):
            data[data == float(eccodes.codes_get(handle, "missingValue"))] = np.nan
    return data.astype(dtype, copy=False)


def _hours(value) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().lower()
    for suffix, factor in (("m", 1 / 60), ("s", 1 / 3600), ("h", 1.0), ("d", 24.0)):
        if text.endswith(suffix):
            return float(text[:-1]) * factor
    return float(text)


def normalize_steps(handle) -> Tuple[float, float]:
    """Stellt die Schrittangaben des Handles auf Stunden um (v1 codiert Minuten) und gibt (Beginn, Ende) zurück.

    Danach liefern auch nachfolgende codes_get(handle, "startStep"/"endStep") ganze Stunden, wo das möglich ist.
    """
    try:
        eccodes.codes_set(handle, "stepUnits", "h")
        return float(eccodes.codes_get(handle, "startStep")), float(eccodes.codes_get(handle, "endStep"))
    except Exception:  # Viertelstundenschritte lassen sich nicht in ganze Stunden umrechnen
        return _hours(eccodes.codes_get(handle, "startStep")), _hours(eccodes.codes_get(handle, "endStep"))


def message_cycle(handle) -> dt.datetime:
    date = int(eccodes.codes_get(handle, "dataDate"))
    time_ = int(eccodes.codes_get(handle, "dataTime"))
    return dt.datetime(date // 10000, date // 100 % 100, date % 100, time_ // 100, time_ % 100, tzinfo=dt.timezone.utc)


def grid_identity(handle) -> Tuple[str, int, int, str]:
    grid = str(eccodes.codes_get(handle, "gridType"))
    points = int(eccodes.codes_get(handle, "numberOfPoints"))
    number, uuid = -1, ""
    if grid == "unstructured_grid":
        with contextlib.suppress(Exception):
            number = int(eccodes.codes_get(handle, "numberOfGridUsed"))
        with contextlib.suppress(Exception):
            uuid = str(eccodes.codes_get(handle, "uuidOfHGrid"))
    return grid, points, number, uuid


class _Coordinates:
    def __init__(self):
        self.lock = threading.Lock()
        self.cache: Dict[Tuple[str, str], Tuple[np.ndarray, np.ndarray, int, str]] = {}

    def get(self, model: str, cycle: dt.datetime, fetch: Fetch = None):
        key = (model, run_label(cycle))
        with self.lock:
            if key not in self.cache:
                self.cache[key] = self._load(model, cycle, fetch)
            return self.cache[key]

    @staticmethod
    def _load(model: str, cycle: dt.datetime, fetch: Fetch = None):
        fields = {}
        for name in ("CLAT", "CLON"):
            url = url_for(model, name, cycle, 0)
            raw = (fetch or http_get)(url)
            if not is_complete_grib(raw):
                raise RuntimeError(f"{model} {run_label(cycle)}: Koordinatenfeld {name} fehlt; keine Karte ohne echte Gitterlage")
            with open_message(raw) as handle:
                grid, points, number, uuid = grid_identity(handle)
                if grid != "unstructured_grid":
                    raise RuntimeError(f"{model} {name}: unerwartete Geometrie {grid}")
                values = np.asarray(eccodes.codes_get_values(handle), dtype=np.float64)
            if values.size != points or values.size < 1000:
                raise RuntimeError(f"{model} {name}: unplausible Punktzahl {values.size}")
            fields[name] = (values, number, uuid)
        lat, number, uuid = fields["CLAT"]
        lon, number_lon, uuid_lon = fields["CLON"]
        if lat.size != lon.size or number != number_lon or uuid != uuid_lon:
            raise RuntimeError(f"{model}: CLAT und CLON beschreiben verschiedene Gitter")
        # Die GRIB-Felder enthalten Grad (die NetCDF-Gitterbeschreibungen dagegen Bogenmaß).
        if not (np.nanmin(lat) >= -90.01 and np.nanmax(lat) <= 90.01 and np.nanmin(lon) >= -180.01
                and np.nanmax(lon) <= 360.01 and np.nanmax(np.abs(lat)) > 2):
            raise RuntimeError(f"{model}: Koordinaten nicht in Grad")
        lon = np.where(lon > 180, lon - 360, lon)
        LOG.info("%s %s: %d Gitterzellen (Gitter %s)", model, run_label(cycle), lat.size, number)
        return lat, lon, number, uuid


_COORDINATES = _Coordinates()


def coordinates(model: str, cycle: dt.datetime, fetch: Fetch = None) -> Tuple[np.ndarray, np.ndarray]:
    lat, lon, _, _ = _COORDINATES.get(model, cycle, fetch)
    return lat, lon


def coordinates_for(handle, model: str, fetch: Fetch = None, dtype=np.float64) -> Tuple[np.ndarray, np.ndarray]:
    """Breiten und Längen passend zur GRIB-Nachricht.

    Natives Gitter: CLAT/CLON desselben Laufs, nur bei gleicher Punktzahl und gleichem Gitter (Nummer, UUID).
    Reguläre Gitter (alte Produkte): Koordinaten direkt aus der Nachricht.
    """
    grid, points, number, uuid = grid_identity(handle)
    if grid != "unstructured_grid":
        lat = np.asarray(eccodes.codes_get_array(handle, "latitudes"), dtype=dtype)
        lon = np.asarray(eccodes.codes_get_array(handle, "longitudes"), dtype=dtype)
        return lat, np.where(lon > 180, lon - 360, lon)
    lat, lon, ref_number, ref_uuid = _COORDINATES.get(model, message_cycle(handle), fetch)
    if lat.size != points:
        raise RuntimeError(f"{model}: Feld mit {points} Punkten passt nicht zu {lat.size} Gitterzellen")
    if number >= 0 and ref_number >= 0 and number != ref_number:
        raise RuntimeError(f"{model}: Feld auf Gitter {number}, Koordinaten auf Gitter {ref_number}")
    if uuid and ref_uuid and uuid.strip("0") and ref_uuid.strip("0") and uuid != ref_uuid:
        raise RuntimeError(f"{model}: Gitterkennung (UUID) von Feld und Koordinaten verschieden")
    return lat.astype(dtype, copy=False), lon.astype(dtype, copy=False)


def covered(intervals: Sequence[Tuple[float, float]], start: float, stop: float, tol: float = 1e-6) -> bool:
    """True, wenn die Intervalle (innerhalb von [start, stop]) das Fenster lückenlos abdecken."""
    reach = start
    for a, b in sorted((max(a, start), min(b, stop)) for a, b in intervals if b > start and a < stop):
        if a > reach + tol:
            return False
        reach = max(reach, b)
    return reach >= stop - tol


def reset_cache() -> None:
    """Nur für Tests."""
    _COORDINATES.cache.clear()
