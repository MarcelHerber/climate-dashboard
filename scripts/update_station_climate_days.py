from __future__ import annotations

import argparse
import csv
import io
import json
import os
import tempfile
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from typing import Any

from dwd_common import atomic_write_json, download, read_json
from station_calendar_frequency import build_calendar_frequency_payload
from station_threshold_history import build_temperature_history
from update_station_records import (
    previous_year_tail,
    HISTORICAL_PATTERN,
    HISTORICAL_URL,
    METADATA_URL,
    RECENT_PATTERN,
    RECENT_URL,
    STATION_ID_PATTERN,
    MetadataIndex,
    NoUsableProductFileError,
    download_station_zip,
    list_station_files,
    parse_metadata,
    parse_station_zip,
)

STATE_VERSION = 14
MIN_PROFILE_COUNT = 150
MIN_CURRENT_STATIONS = 100
CURRENT_DAY_FRACTION = 0.65
HISTORICAL_REBUILD_DAYS = 45
MIN_PERIOD_COVERAGE = 0.98
REFERENCE_START = 1991
REFERENCE_END = 2020

TEMPERATURE_SUMS: list[dict[str, Any]] = [
    {
        "id": "gts",
        "label": "Grünlandtemperatursumme",
        "short_label": "GTS",
        "unit": "K",
        "threshold": 200.0,
        "definition": (
            "Summe der positiven DWD-Tagesmitteltemperaturen (TMK): "
            "Januar × 0,5, Februar × 0,75, ab März × 1,0."
        ),
        "month_factors": {"1": 0.5, "2": 0.75, "3-12": 1.0},
    },
    {
        "id": "warmth",
        "label": "Wärmesumme",
        "short_label": "Wärmesumme",
        "unit": "K",
        "threshold_temperature": 10.0,
        "definition": "Summe der DWD-Tagesmitteltemperaturen (TMK) an Tagen mit TMK > 10 °C.",
        "period": "Kalenderjahr",
    },
    {
        "id": "cold",
        "label": "Kältesumme",
        "short_label": "Kältesumme",
        "unit": "K",
        "threshold_temperature": 0.0,
        "definition": (
            "Summe der Absolutbeträge negativer DWD-Tagesmitteltemperaturen (TMK) "
            "vom 1. November bis 31. März."
        ),
        "period": "Winter 1. November bis 31. März",
    },
]

# Die Namen entsprechen der gewünschten Dashboard-Terminologie. Bei 30, 35
# und 40 °C werden zusätzlich die DWD-Bezeichnungen im Hinweis genannt.
CLIMATE_DAYS: list[dict[str, Any]] = [
    {
        "id": "frost",
        "label": "Frosttage",
        "short_label": "Frosttag",
        "field": "tn",
        "operator": "lt",
        "threshold": 0.0,
        "definition": "Tmin < 0 °C",
        "bit": 0,
        "color": "#4f74c8",
    },
    {
        "id": "ice",
        "label": "Eistage",
        "short_label": "Eistag",
        "field": "tx",
        "operator": "lt",
        "threshold": 0.0,
        "definition": "Tmax < 0 °C",
        "bit": 1,
        "color": "#7450a8",
    },
    {
        "id": "summer",
        "label": "Sommertage",
        "short_label": "Sommertag",
        "field": "tx",
        "operator": "ge",
        "threshold": 25.0,
        "definition": "Tmax ≥ 25 °C",
        "bit": 2,
        "color": "#e7a62b",
    },
    {
        "id": "hot",
        "label": "Hitzetage",
        "short_label": "Hitzetag",
        "field": "tx",
        "operator": "ge",
        "threshold": 30.0,
        "definition": "Tmax ≥ 30 °C",
        "dwd_name": "Heißer Tag",
        "bit": 3,
        "color": "#df6b2f",
    },
    {
        "id": "desert",
        "label": "Wüstentage",
        "short_label": "Wüstentag",
        "field": "tx",
        "operator": "ge",
        "threshold": 35.0,
        "definition": "Tmax ≥ 35 °C",
        "dwd_name": "Sehr heißer Tag",
        "bit": 4,
        "color": "#c63d2f",
    },
    {
        "id": "extreme_hot",
        "label": "Extrem heiße Tage",
        "short_label": "Extrem heißer Tag",
        "field": "tx",
        "operator": "ge",
        "threshold": 40.0,
        "definition": "Tmax ≥ 40 °C",
        "dwd_name": "Extrem heißer Tag",
        "bit": 5,
        "color": "#7f1717",
    },
    {
        "id": "tropical_night",
        "label": "Tropennächte",
        "short_label": "Tropennacht",
        "field": "tn",
        "operator": "ge",
        "threshold": 20.0,
        "definition": "Tmin ≥ 20 °C",
        "bit": 6,
        "color": "#b32f75",
    },
]

PERIODS: list[dict[str, Any]] = [
    {"id": "year", "label": "Gesamtjahr", "expected_days": 365},
    {"id": "winter", "label": "Winter (DJF)", "expected_days": 90},
    {"id": "spring", "label": "Frühling (MAM)", "expected_days": 92},
    {"id": "summer", "label": "Sommer (JJA)", "expected_days": 92},
    {"id": "autumn", "label": "Herbst (SON)", "expected_days": 91},
]
PERIOD_EXPECTED = {item["id"]: int(item["expected_days"]) for item in PERIODS}

CLIMATE_VALUE_PARAMETERS: list[dict[str, Any]] = [
    {"id": "tmax", "label": "Tmax-Mittel", "unit": "°C", "aggregation": "mean", "value_index": 0, "coverage": MIN_PERIOD_COVERAGE},
    {"id": "tmin", "label": "Tmin-Mittel", "unit": "°C", "aggregation": "mean", "value_index": 1, "coverage": MIN_PERIOD_COVERAGE},
    {"id": "tmean", "label": "Tmed-Mittel", "unit": "°C", "aggregation": "mean", "value_index": 2, "coverage": MIN_PERIOD_COVERAGE},
    {"id": "rain", "label": "Niederschlag", "unit": "mm", "aggregation": "sum", "value_index": 3, "coverage": 1.0},
    {"id": "sun", "label": "Sonnenscheindauer", "unit": "h", "aggregation": "sum", "value_index": 4, "coverage": 1.0},
]
CLIMATE_VALUE_SEASONS: list[tuple[str, str]] = [
    ("winter", "DJF"), ("spring", "MAM"), ("summer", "JJA"), ("autumn", "SON")
]


@dataclass(frozen=True)
class StationProfile:
    station_id: str
    name: str
    state: str | None
    height: int | None
    latitude: float | None
    longitude: float | None
    start_year: int
    end_year: int
    history_years: int
    reference_years: int
    file: str
    longest_runs: dict[str, dict[str, Any] | None]


def atomic_write_json_compact(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise


def station_id_from_filename(filename: str) -> str:
    match = STATION_ID_PATTERN.search(filename)
    if not match:
        raise ValueError(f"Stations-ID kann aus Dateiname nicht gelesen werden: {filename}")
    return match.group(1)


def is_leap(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def non_leap_index(day: date) -> int | None:
    if day.month == 2 and day.day == 29:
        return None
    index = day.timetuple().tm_yday - 1
    if day.month > 2 and is_leap(day.year):
        index -= 1
    return index


def labels_non_leap() -> list[str]:
    labels: list[str] = []
    cursor = date(2001, 1, 1)
    while cursor.year == 2001:
        labels.append(cursor.strftime("%m-%d"))
        cursor += timedelta(days=1)
    return labels


def period_and_year(day: date) -> list[tuple[str, int]]:
    result = [("year", day.year)]
    if day.month in (12, 1, 2):
        result.append(("winter", day.year + 1 if day.month == 12 else day.year))
    elif day.month in (3, 4, 5):
        result.append(("spring", day.year))
    elif day.month in (6, 7, 8):
        result.append(("summer", day.year))
    else:
        result.append(("autumn", day.year))
    return result


def metric_occurs(specification: dict[str, Any], tx: float | None, tn: float | None) -> bool | None:
    value = tx if specification["field"] == "tx" else tn
    if value is None:
        return None
    threshold = float(specification["threshold"])
    if specification["operator"] == "lt":
        return value < threshold
    return value >= threshold


def _run_sort_key(run: dict[str, Any]) -> tuple[Any, ...]:
    return (-int(run["duration"]), str(run["start"]), str(run["end"]))


def _push_top_run(
    result: dict[str, list[dict[str, Any]]],
    metric: str,
    start: date,
    end: date,
    *,
    preliminary: bool,
    ongoing: bool = False,
    limit: int = 5,
) -> None:
    duration = (end - start).days + 1
    if duration <= 0:
        return
    run = {
        "duration": duration,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "preliminary": bool(preliminary),
        "ongoing": bool(ongoing),
    }
    rows = result.setdefault(metric, [])
    key = (run["start"], run["end"], run["duration"])
    existing = {(row["start"], row["end"], row["duration"]): row for row in rows}
    if key in existing:
        # Bei identischem Zeitraum hat die qualitätsgeprüfte historische Serie Vorrang.
        if existing[key].get("preliminary") and not preliminary:
            rows.remove(existing[key])
            rows.append(run)
    else:
        rows.append(run)
    rows.sort(key=_run_sort_key)
    del rows[limit:]


def longest_runs_from_observations(observations, limit: int = 5) -> dict[str, list[dict[str, Any]]]:
    """Ermittelt echte kalendertägliche Serien aus historischen Beobachtungen.

    Monats- und Jahresgrenzen werden nicht getrennt. Ein fehlender für die jeweilige
    Metrik benötigter Tageswert unterbricht die Serie. Der 29. Februar zählt als
    normaler Kalendertag und wird hier bewusst *nicht* entfernt.
    """
    daily: dict[date, tuple[float | None, float | None]] = {}
    for observation in observations:
        daily[observation.day] = observation_temperatures(observation)

    result: dict[str, list[dict[str, Any]]] = {item["id"]: [] for item in CLIMATE_DAYS}
    active: dict[str, tuple[date, date] | None] = {item["id"]: None for item in CLIMATE_DAYS}

    def finish(metric: str) -> None:
        run = active.get(metric)
        if run is None:
            return
        _push_top_run(result, metric, run[0], run[1], preliminary=False, limit=limit)
        active[metric] = None

    previous_day: date | None = None
    for day in sorted(daily):
        if previous_day is not None and day != previous_day + timedelta(days=1):
            for specification in CLIMATE_DAYS:
                finish(specification["id"])

        tx, tn = daily[day]
        for specification in CLIMATE_DAYS:
            metric = specification["id"]
            occurs = metric_occurs(specification, tx, tn)
            if occurs is True:
                run = active.get(metric)
                active[metric] = (day, day) if run is None else (run[0], day)
            else:
                # False ebenso wie None (fehlender relevanter Wert) beendet eine Serie.
                finish(metric)
        previous_day = day

    for specification in CLIMATE_DAYS:
        finish(specification["id"])
    return result


def longest_runs_from_current_values(
    values: dict[date, tuple[int, int, int | None, int | None, int | None, int | None, int | None]],
    data_through: date,
    current_year: int,
    limit: int = 5,
) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {item["id"]: [] for item in CLIMATE_DAYS}
    active: dict[str, tuple[date, date] | None] = {item["id"]: None for item in CLIMATE_DAYS}

    def finish(metric: str) -> None:
        run = active.get(metric)
        if run is None:
            return
        # Reine Vorjahres-Serien sind bereits im historischen Profil enthalten. Relevant
        # ist hier nur eine Serie, die in das aktuelle Jahr hineinreicht.
        if run[1].year >= current_year:
            _push_top_run(
                result,
                metric,
                run[0],
                run[1],
                preliminary=True,
                ongoing=(run[1] == data_through),
                limit=limit,
            )
        active[metric] = None

    previous_day: date | None = None
    for day in sorted(day for day in values if day <= data_through):
        if previous_day is not None and day != previous_day + timedelta(days=1):
            for specification in CLIMATE_DAYS:
                finish(specification["id"])

        pair = values[day]
        event_mask = int(pair[0])
        valid_mask = int(pair[1])
        for specification in CLIMATE_DAYS:
            metric = specification["id"]
            bit = 1 << int(specification["bit"])
            occurs = bool(valid_mask & bit) and bool(event_mask & bit)
            if occurs:
                run = active.get(metric)
                active[metric] = (day, day) if run is None else (run[0], day)
            else:
                finish(metric)
        previous_day = day

    for specification in CLIMATE_DAYS:
        finish(specification["id"])
    return result


def merge_run_lists(
    historical: list[dict[str, Any]],
    current: list[dict[str, Any]],
    limit: int = 5,
) -> list[dict[str, Any]]:
    merged: dict[tuple[str, str, int], dict[str, Any]] = {}
    for run in [*historical, *current]:
        key = (str(run["start"]), str(run["end"]), int(run["duration"]))
        previous = merged.get(key)
        if previous is None or (previous.get("preliminary") and not run.get("preliminary")):
            merged[key] = dict(run)
    rows = list(merged.values())
    rows.sort(key=_run_sort_key)
    return rows[:limit]


def observation_temperatures(observation) -> tuple[float | None, float | None]:
    tx = observation.values.get("txk_high")
    tn = observation.values.get("tnk_low")
    return (
        None if tx is None else float(tx),
        None if tn is None else float(tn),
    )


def gts_month_factor(month: int) -> float:
    if month == 1:
        return 0.5
    if month == 2:
        return 0.75
    return 1.0


def build_gts_payload(
    tmean_by_day: dict[date, float | None],
    current_year: int,
) -> dict[str, Any]:
    """Berechnet die historische Grünlandtemperatursumme aus DWD-TMK.

    Nur positive Tagesmittel gehen ein. Januar wird mit 0,5 und Februar mit
    0,75 gewichtet; ab März gilt Faktor 1,0.

    Für die Jahreswerte bleibt die strenge Gesamtjahresabdeckung erhalten.
    Zusätzlich werden für das Stationsdiagramm die exakten kumulativen
    Frühjahrsverläufe aller Jahre gespeichert. Sobald vor Erreichen von
    200 K ein TMK-Tag fehlt, wird die betreffende historische Kurve ab dort
    nicht weitergeführt, weil die exakte Summe danach unbekannt wäre.
    """

    chart_extra_days = 10
    storage_extra_days = 31

    by_year: dict[int, dict[date, float]] = defaultdict(dict)
    for day, raw_value in tmean_by_day.items():
        if day.year >= current_year or raw_value is None:
            continue
        value = float(raw_value)
        if not (-60.0 <= value <= 60.0):
            continue
        by_year[day.year][day] = value

    rows: list[list[Any]] = []
    reference_curves: list[list[float | None]] = []
    historical_curves_full: list[tuple[int, list[float | None]]] = []
    threshold_dates: list[list[Any]] = []
    threshold_indices: list[int] = []

    for year in sorted(by_year):
        values = by_year[year]
        expected_days = date(year, 12, 31).timetuple().tm_yday
        minimum_valid = int(expected_days * MIN_PERIOD_COVERAGE + 0.999999)
        valid_days = len(values)

        annual_total = 0.0
        exact_total = 0.0
        exact = True
        threshold_date: str | None = None
        curve: list[float | None] = [None] * 365
        day = date(year, 1, 1)
        end = date(year, 12, 31)

        while day <= end:
            tmean = values.get(day)
            if tmean is None:
                exact = False
            else:
                increment = tmean * gts_month_factor(day.month) if tmean > 0.0 else 0.0
                annual_total += increment
                if exact:
                    exact_total += increment

            if threshold_date is None and exact and exact_total >= 200.0:
                threshold_date = day.isoformat()
                threshold_day_index = non_leap_index(day)
                if threshold_day_index is None:
                    threshold_day_index = non_leap_index(day + timedelta(days=1))
                if threshold_day_index is not None:
                    threshold_indices.append(threshold_day_index)
                    threshold_dates.append([year, threshold_date])

            index = non_leap_index(day)
            if index is not None and exact:
                curve[index] = round(exact_total, 1)
            day += timedelta(days=1)

        historical_curves_full.append((year, curve))

        if valid_days >= minimum_valid:
            rows.append([year, round(annual_total, 1), valid_days, threshold_date])
            if REFERENCE_START <= year <= REFERENCE_END:
                # Die Referenzkurve bleibt über das Gesamtjahr verfügbar, damit
                # der bestehende Vergleich bis zum aktuellen Datenstand funktioniert.
                reference_curve: list[float | None] = [None] * 365
                running = 0.0
                reference_exact = True
                day = date(year, 1, 1)
                while day <= end:
                    tmean = values.get(day)
                    if tmean is None:
                        reference_exact = False
                    elif reference_exact and tmean > 0.0:
                        running += tmean * gts_month_factor(day.month)
                    index = non_leap_index(day)
                    if index is not None and reference_exact:
                        reference_curve[index] = round(running, 1)
                    day += timedelta(days=1)
                reference_curves.append(reference_curve)

    reference_mean_cumulative: list[float | None] = []
    for index in range(365):
        values = [
            curve[index]
            for curve in reference_curves
            if curve[index] is not None
        ]
        reference_mean_cumulative.append(
            round(sum(values) / len(values), 1) if values else None
        )

    if threshold_indices:
        latest_threshold_index = max(threshold_indices)
        chart_end_index = min(364, latest_threshold_index + chart_extra_days)
        storage_end_index = min(364, latest_threshold_index + storage_extra_days)
    else:
        chart_end_index = min(364, 120)
        storage_end_index = min(364, 150)

    historical_curves: list[list[Any]] = []
    historical_daily_min: list[float | None] = []
    historical_daily_max: list[float | None] = []

    for year, curve in historical_curves_full:
        sliced = curve[: storage_end_index + 1]
        if any(value is not None for value in sliced):
            historical_curves.append([year, sliced])

    for index in range(storage_end_index + 1):
        values = [
            curve[index]
            for _year, curve in historical_curves_full
            if curve[index] is not None
        ]
        historical_daily_min.append(round(min(values), 1) if values else None)
        historical_daily_max.append(round(max(values), 1) if values else None)

    specification = TEMPERATURE_SUMS[0]
    return {
        "id": specification["id"],
        "label": specification["label"],
        "short_label": specification["short_label"],
        "unit": specification["unit"],
        "threshold": specification["threshold"],
        "definition": specification["definition"],
        "month_factors": specification["month_factors"],
        "minimum_year_coverage": MIN_PERIOD_COVERAGE,
        "years": rows,
        "reference_period": f"{REFERENCE_START}-{REFERENCE_END}",
        "reference_years": len(reference_curves),
        "reference_mean_cumulative": reference_mean_cumulative,
        "threshold_dates": threshold_dates,
        "historical_curves": historical_curves,
        "historical_daily_min": historical_daily_min,
        "historical_daily_max": historical_daily_max,
        "chart_extra_days": chart_extra_days,
        "chart_end_index": chart_end_index,
        "storage_end_index": storage_end_index,
        "historical_curve_rule": (
            "Exakte kumulative GTS ab 1. Januar. Nach dem ersten fehlenden TMK-Tag "
            "wird eine historische Kurve nicht weitergeführt."
        ),
    }

def temperature_sum_specification(sum_id: str) -> dict[str, Any]:
    for item in TEMPERATURE_SUMS:
        if item["id"] == sum_id:
            return item
    raise KeyError(sum_id)


def build_warmth_sum_payload(
    tmean_by_day: dict[date, float | None],
    current_year: int,
) -> dict[str, Any]:
    """Wärmesumme nach der DWD-Definition: Summe der TMK > 10 °C."""

    by_year: dict[int, dict[date, float]] = defaultdict(dict)
    for day, raw_value in tmean_by_day.items():
        if day.year >= current_year or raw_value is None:
            continue
        value = float(raw_value)
        if -60.0 <= value <= 60.0:
            by_year[day.year][day] = value

    rows: list[list[Any]] = []
    reference_curves: list[list[float | None]] = []
    exact_curves: list[tuple[int, list[float | None]]] = []

    for year in sorted(by_year):
        values = by_year[year]
        expected_days = date(year, 12, 31).timetuple().tm_yday
        minimum_valid = int(expected_days * MIN_PERIOD_COVERAGE + 0.999999)
        valid_days = len(values)

        total = 0.0
        exact_total = 0.0
        exact = True
        curve: list[float | None] = [None] * 365
        day = date(year, 1, 1)
        end = date(year, 12, 31)

        while day <= end:
            tmean = values.get(day)
            if tmean is None:
                exact = False
            else:
                contribution = tmean if tmean > 10.0 else 0.0
                total += contribution
                if exact:
                    exact_total += contribution

            index = non_leap_index(day)
            if index is not None and exact:
                curve[index] = round(exact_total, 1)
            day += timedelta(days=1)

        if any(value is not None for value in curve):
            exact_curves.append((year, curve))

        if valid_days >= minimum_valid:
            rows.append([year, round(total, 1), valid_days])
            if REFERENCE_START <= year <= REFERENCE_END:
                reference_curves.append(curve)

    def aggregate_curves(curves: list[list[float | None]], mode: str) -> list[float | None]:
        result: list[float | None] = []
        for index in range(365):
            values = [curve[index] for curve in curves if curve[index] is not None]
            if not values:
                result.append(None)
            elif mode == "mean":
                result.append(round(sum(values) / len(values), 1))
            elif mode == "min":
                result.append(round(min(values), 1))
            else:
                result.append(round(max(values), 1))
        return result

    specification = temperature_sum_specification("warmth")
    return {
        **specification,
        "minimum_year_coverage": MIN_PERIOD_COVERAGE,
        "years": rows,
        "reference_period": f"{REFERENCE_START}-{REFERENCE_END}",
        "reference_years": len(reference_curves),
        "reference_mean_cumulative": aggregate_curves(reference_curves, "mean"),
        "historical_curves": [[year, curve] for year, curve in exact_curves],
        "historical_daily_min": aggregate_curves([curve for _year, curve in exact_curves], "min"),
        "historical_daily_max": aggregate_curves([curve for _year, curve in exact_curves], "max"),
        "historical_curve_rule": (
            "Die kumulative Tageskurve wird nach dem ersten fehlenden TMK-Tag "
            "nicht weitergeführt."
        ),
    }


def winter_non_leap_index(day: date, season_end_year: int) -> int | None:
    """Index 0..150 für 1. November bis 31. März; 29. Februar wird ausgelassen."""
    if day.month == 2 and day.day == 29:
        return None
    start = date(season_end_year - 1, 11, 1)
    index = (day - start).days
    if is_leap(season_end_year) and day > date(season_end_year, 2, 29):
        index -= 1
    return index


def build_cold_sum_payload(
    tmean_by_day: dict[date, float | None],
    current_year: int,
) -> dict[str, Any]:
    """Kältesumme: Absolutbeträge negativer TMK vom 1. November bis 31. März."""

    rows: list[list[Any]] = []
    reference_curves: list[list[float | None]] = []
    exact_curves: list[tuple[int, list[float | None]]] = []

    available_years = sorted({day.year for day in tmean_by_day if day.year < current_year})
    if available_years:
        first_end_year = min(available_years) + 1
        last_end_year = min(current_year - 1, max(available_years))
    else:
        first_end_year = current_year
        last_end_year = current_year - 1

    for season_end_year in range(first_end_year, last_end_year + 1):
        start = date(season_end_year - 1, 11, 1)
        end = date(season_end_year, 3, 31)
        expected_days = (end - start).days + 1
        minimum_valid = int(expected_days * MIN_PERIOD_COVERAGE + 0.999999)

        valid_days = 0
        total = 0.0
        exact_total = 0.0
        exact = True
        curve: list[float | None] = [None] * 151
        day = start

        while day <= end:
            raw_value = tmean_by_day.get(day)
            if raw_value is None:
                exact = False
            else:
                tmean = float(raw_value)
                if -60.0 <= tmean <= 60.0:
                    valid_days += 1
                    contribution = abs(tmean) if tmean < 0.0 else 0.0
                    total += contribution
                    if exact:
                        exact_total += contribution
                else:
                    exact = False

            index = winter_non_leap_index(day, season_end_year)
            if index is not None and 0 <= index < 151 and exact:
                curve[index] = round(exact_total, 1)
            day += timedelta(days=1)

        if any(value is not None for value in curve):
            exact_curves.append((season_end_year, curve))

        if valid_days >= minimum_valid:
            rows.append([season_end_year, round(total, 1), valid_days])
            if REFERENCE_START <= season_end_year <= REFERENCE_END:
                reference_curves.append(curve)

    def aggregate_curves(curves: list[list[float | None]], mode: str) -> list[float | None]:
        result: list[float | None] = []
        for index in range(151):
            values = [curve[index] for curve in curves if curve[index] is not None]
            if not values:
                result.append(None)
            elif mode == "mean":
                result.append(round(sum(values) / len(values), 1))
            elif mode == "min":
                result.append(round(min(values), 1))
            else:
                result.append(round(max(values), 1))
        return result

    specification = temperature_sum_specification("cold")
    return {
        **specification,
        "minimum_period_coverage": MIN_PERIOD_COVERAGE,
        "seasons": rows,
        "reference_period": f"{REFERENCE_START}-{REFERENCE_END}",
        "reference_years": len(reference_curves),
        "reference_mean_cumulative": aggregate_curves(reference_curves, "mean"),
        "historical_curves": [[season_end_year, curve] for season_end_year, curve in exact_curves],
        "historical_daily_min": aggregate_curves([curve for _season_end_year, curve in exact_curves], "min"),
        "historical_daily_max": aggregate_curves([curve for _season_end_year, curve in exact_curves], "max"),
        "curve_length": 151,
        "historical_curve_rule": (
            "Die kumulative Winterkurve wird nach dem ersten fehlenden TMK-Tag "
            "nicht weitergeführt; der 29. Februar wird für den Tagesvergleich ausgelassen."
        ),
    }



def _aggregate_station_climate_period(
    daily_values: dict[date, tuple[float | None, float | None, float | None, float | None, float | None]],
    start: date,
    end: date,
    value_index: int,
    aggregation: str,
    coverage: float,
) -> tuple[float | None, int, int]:
    values: list[float] = []
    cursor = start
    expected_days = 0
    while cursor <= end:
        expected_days += 1
        row = daily_values.get(cursor)
        if row is not None and value_index < len(row):
            raw = row[value_index]
            if raw is not None:
                values.append(float(raw))
        cursor += timedelta(days=1)

    valid_days = len(values)
    minimum_valid = int(expected_days * coverage + 0.999999)
    if valid_days < minimum_valid:
        return None, valid_days, expected_days
    if aggregation == "mean":
        return round(sum(values) / valid_days, 1), valid_days, expected_days
    return round(sum(values), 1), valid_days, expected_days


def build_station_climate_value_tables(
    daily_values: dict[date, tuple[float | None, float | None, float | None, float | None, float | None]],
    current_year: int,
) -> dict[str, Any]:
    """Monats-, Jahreszeiten- und Jahreswerte für die Stations-Klimatabelle.

    Temperaturparameter werden gemittelt. Niederschlag und Sonnenscheindauer
    werden summiert. Temperaturperioden benötigen mindestens 98 % Tagesabdeckung;
    bei Summen werden nur vollständig vorliegende Perioden ausgegeben, damit
    fehlende Tage nicht als zu kleine Summen erscheinen.
    """
    available_years = sorted({day.year for day in daily_values if day.year < current_year})
    result: dict[str, Any] = {}

    for specification in CLIMATE_VALUE_PARAMETERS:
        value_index = int(specification["value_index"])
        aggregation = str(specification["aggregation"])
        coverage = float(specification["coverage"])
        rows: list[list[Any]] = []

        for year in available_years:
            months: list[float | None] = []
            month_quality: list[list[int]] = []
            for month in range(1, 13):
                start = date(year, month, 1)
                if month == 12:
                    end = date(year, 12, 31)
                else:
                    end = date(year, month + 1, 1) - timedelta(days=1)
                value, valid_days, expected_days = _aggregate_station_climate_period(
                    daily_values, start, end, value_index, aggregation, coverage
                )
                months.append(value)
                month_quality.append([valid_days, expected_days])

            season_ranges = [
                (date(year - 1, 12, 1), date(year, 2, 29 if is_leap(year) else 28)),
                (date(year, 3, 1), date(year, 5, 31)),
                (date(year, 6, 1), date(year, 8, 31)),
                (date(year, 9, 1), date(year, 11, 30)),
            ]
            seasons: list[float | None] = []
            season_quality: list[list[int]] = []
            for start, end in season_ranges:
                value, valid_days, expected_days = _aggregate_station_climate_period(
                    daily_values, start, end, value_index, aggregation, coverage
                )
                seasons.append(value)
                season_quality.append([valid_days, expected_days])

            annual, annual_valid, annual_expected = _aggregate_station_climate_period(
                daily_values, date(year, 1, 1), date(year, 12, 31),
                value_index, aggregation, coverage,
            )
            if any(value is not None for value in [*months, *seasons, annual]):
                rows.append([
                    year,
                    months,
                    seasons,
                    annual,
                    month_quality,
                    season_quality,
                    [annual_valid, annual_expected],
                ])

        def reference_mean(values: list[float | None]) -> float | None:
            valid = [float(value) for value in values if value is not None]
            return round(sum(valid) / len(valid), 1) if valid else None

        reference_rows = [row for row in rows if REFERENCE_START <= int(row[0]) <= REFERENCE_END]
        reference_months = [
            reference_mean([row[1][index] for row in reference_rows])
            for index in range(12)
        ]
        reference_seasons = [
            reference_mean([row[2][index] for row in reference_rows])
            for index in range(4)
        ]
        reference_annual = reference_mean([row[3] for row in reference_rows])

        result[str(specification["id"])] = {
            "label": specification["label"],
            "unit": specification["unit"],
            "aggregation": aggregation,
            "coverage": coverage,
            "years": rows,
            "reference": {
                "period": f"{REFERENCE_START}-{REFERENCE_END}",
                "months": reference_months,
                "seasons": reference_seasons,
                "annual": reference_annual,
            },
        }

    return result


def build_profile_payload(
    station_id: str,
    observations,
    metadata: MetadataIndex,
    current_year: int,
    tmean_by_day: dict[date, float | None] | None = None,
    climate_values_by_day: dict[date, tuple[float | None, float | None, float | None, float | None, float | None]] | None = None,
) -> tuple[StationProfile, dict[str, Any]] | None:
    # metric -> period -> year -> [count, valid_days]
    accumulators: dict[str, dict[str, dict[int, list[int]]]] = {
        item["id"]: {period["id"]: defaultdict(lambda: [0, 0]) for period in PERIODS}
        for item in CLIMATE_DAYS
    }
    # metric -> reference year -> 365 values (0/1/None)
    reference_daily: dict[str, dict[int, list[int | None]]] = {
        item["id"]: defaultdict(lambda: [None] * 365) for item in CLIMATE_DAYS
    }
    # Kompakte Grundlage für die historischen Jahresverläufe im Browser:
    # metric -> year -> Indizes der Kalendertage, an denen der Kenntag auftrat.
    # Aus diesen Ereignistagen wird die kumulative Kurve im Dashboard rekonstruiert.
    historical_event_days: dict[str, dict[int, list[int]]] = {
        item["id"]: defaultdict(list) for item in CLIMATE_DAYS
    }
    historical_longest_runs = longest_runs_from_observations(observations, limit=5)
    monthly_counts = {item['id']: defaultdict(lambda: [0, 0]) for item in CLIMATE_DAYS}
    observed_years: set[int] = set()
    daily_tx_record_max: list[float | None] = [None] * 365
    daily_tn_record_min: list[float | None] = [None] * 365
    reference_tx_daily: dict[int, list[float | None]] = defaultdict(lambda: [None] * 365)
    reference_tn_daily: dict[int, list[float | None]] = defaultdict(lambda: [None] * 365)
    hottest_candidates: list[list[Any]] = []
    coldest_candidates: list[list[Any]] = []
    warmest_night_candidates: list[list[Any]] = []

    for observation in observations:
        if observation.day.year >= current_year:
            continue
        tx, tn = observation_temperatures(observation)
        if tx is not None:
            hottest_candidates.append([observation.day.isoformat(), round(float(tx), 1)])
        if tn is not None:
            coldest_candidates.append([observation.day.isoformat(), round(float(tn), 1)])
            warmest_night_candidates.append([observation.day.isoformat(), round(float(tn), 1)])
        # Calendar-month counts include February 29 and require complete measurements.
        for specification in CLIMATE_DAYS:
            occurs_month = metric_occurs(specification, tx, tn)
            if occurs_month is not None:
                month_bucket = monthly_counts[specification['id']][(observation.day.year, observation.day.month)]
                month_bucket[1] += 1
                month_bucket[0] += int(occurs_month)
        index = non_leap_index(observation.day)
        if index is not None:
            if tx is not None and (daily_tx_record_max[index] is None or tx > daily_tx_record_max[index]):
                daily_tx_record_max[index] = round(float(tx), 1)
            if tn is not None and (daily_tn_record_min[index] is None or tn < daily_tn_record_min[index]):
                daily_tn_record_min[index] = round(float(tn), 1)
            if REFERENCE_START <= observation.day.year <= REFERENCE_END:
                if tx is not None:
                    reference_tx_daily[observation.day.year][index] = round(float(tx), 1)
                if tn is not None:
                    reference_tn_daily[observation.day.year][index] = round(float(tn), 1)
        if index is None:
            continue
        observed_years.add(observation.day.year)
        for specification in CLIMATE_DAYS:
            metric = specification["id"]
            occurs = metric_occurs(specification, tx, tn)
            if occurs is None:
                continue
            for period, period_year in period_and_year(observation.day):
                if period_year >= current_year:
                    continue
                bucket = accumulators[metric][period][period_year]
                bucket[1] += 1
                if occurs:
                    bucket[0] += 1
            if occurs:
                historical_event_days[metric][observation.day.year].append(index)
            if REFERENCE_START <= observation.day.year <= REFERENCE_END:
                reference_daily[metric][observation.day.year][index] = 1 if occurs else 0

    if not observed_years:
        return None

    counts: dict[str, dict[str, list[list[int]]]] = {}
    valid_history_years: set[int] = set()
    for specification in CLIMATE_DAYS:
        metric = specification["id"]
        counts[metric] = {}
        for period in PERIODS:
            period_id = period["id"]
            expected = PERIOD_EXPECTED[period_id]
            minimum_valid = int(expected * MIN_PERIOD_COVERAGE + 0.999999)
            entries: list[list[int]] = []
            for year, (count, valid_days) in accumulators[metric][period_id].items():
                if valid_days >= minimum_valid:
                    entries.append([year, count, valid_days])
                    if period_id == "year":
                        valid_history_years.add(year)
            entries.sort(key=lambda item: item[0])
            counts[metric][period_id] = entries

    if not valid_history_years:
        return None

    climate_mean_cumulative: dict[str, list[float | None]] = {}
    reference_years_by_metric: dict[str, int] = {}
    for specification in CLIMATE_DAYS:
        metric = specification["id"]
        years = sorted(reference_daily[metric])
        reference_years_by_metric[metric] = len(years)
        cumulative_total = 0.0
        curve: list[float | None] = []
        for index in range(365):
            values = [reference_daily[metric][year][index] for year in years]
            valid = [value for value in values if value is not None]
            if not valid:
                curve.append(None if not curve else curve[-1])
                continue
            cumulative_total += sum(valid) / len(valid)
            curve.append(round(cumulative_total, 2))
        climate_mean_cumulative[metric] = curve

    def daily_reference_mean(source: dict[int, list[float | None]]) -> list[float | None]:
        result: list[float | None] = []
        for index in range(365):
            values = [series[index] for series in source.values() if series[index] is not None]
            result.append(round(sum(values) / len(values), 1) if values else None)
        return result

    temperature_reference_daily_mean = {
        "tx": daily_reference_mean(reference_tx_daily),
        "tn": daily_reference_mean(reference_tn_daily),
    }
    hottest_candidates.sort(key=lambda item: (-float(item[1]), item[0]))
    coldest_candidates.sort(key=lambda item: (float(item[1]), item[0]))
    warmest_night_candidates.sort(key=lambda item: (-float(item[1]), item[0]))
    temperature_extremes = {
        "hottest_days": hottest_candidates[:20],
        "coldest_nights": coldest_candidates[:20],
        "warmest_nights": warmest_night_candidates[:20],
    }
    climate_value_tables = build_station_climate_value_tables(climate_values_by_day or {}, current_year)
    gts_payload = build_gts_payload(tmean_by_day or {}, current_year)
    warmth_payload = build_warmth_sum_payload(tmean_by_day or {}, current_year)
    cold_payload = build_cold_sum_payload(tmean_by_day or {}, current_year)
    tx_by_day: dict[date, float] = {}
    for observation in observations:
        if observation.day.year >= current_year:
            continue
        tx, _tn = observation_temperatures(observation)
        if tx is not None:
            tx_by_day[observation.day] = float(tx)
    calendar_temperature_frequency = build_calendar_frequency_payload(tx_by_day, {})["temperature"]

    # Nur ausreichend vollständige Gesamtjahre ausgeben. Auch Jahre ohne
    # Ereignis werden mit leerer Liste gespeichert, damit eine Nullkurve
    # als vollwertiges historisches Vergleichsjahr dargestellt werden kann.
    historical_event_days_payload: dict[str, list[list[Any]]] = {}
    for specification in CLIMATE_DAYS:
        metric = specification["id"]
        valid_years = [int(item[0]) for item in counts[metric]["year"]]
        historical_event_days_payload[metric] = [
            [year, sorted(set(historical_event_days[metric].get(year, [])))]
            for year in valid_years
        ]

    segment = metadata.segment_for(station_id, date.today())
    years = sorted(valid_history_years)
    reference_years = [year for year in years if REFERENCE_START <= year <= REFERENCE_END]
    profile = StationProfile(
        station_id=station_id,
        name=segment.name,
        state=None if segment.state == "__Unbekannt__" else segment.state,
        height=segment.height,
        latitude=segment.latitude,
        longitude=segment.longitude,
        start_year=years[0],
        end_year=years[-1],
        history_years=len(years),
        reference_years=len(reference_years),
        file=f"station_climate_days_profiles/{station_id}.json",
        longest_runs={
            metric: (rows[0] if rows else None)
            for metric, rows in historical_longest_runs.items()
        },
    )
    payload = {
        "station_id": station_id,
        "name": profile.name,
        "state": profile.state,
        "height": profile.height,
        "latitude": profile.latitude,
        "longitude": profile.longitude,
        "history_start_year": years[0],
        "history_end_year": years[-1],
        "history_years": len(years),
        "reference_period": f"{REFERENCE_START}-{REFERENCE_END}",
        "reference_years": len(reference_years),
        "reference_years_by_metric": reference_years_by_metric,
        "minimum_period_coverage": MIN_PERIOD_COVERAGE,
        "counts": counts,
        "monthly_counts": {
            metric: [[year, month, count, valid] for (year, month), (count, valid) in sorted(buckets.items())
                     if valid == (date(year + (month == 12), month % 12 + 1, 1) - date(year, month, 1)).days]
            for metric, buckets in monthly_counts.items()
        },
        "climate_mean_cumulative": climate_mean_cumulative,
        "historical_event_days": historical_event_days_payload,
        "historical_curve_encoding": "non_leap_day_indices_v1",
        "longest_runs": historical_longest_runs,
        "streak_rule": (
            "Kalendertägliche Folgen ohne Schnitt an Monats- oder Jahresgrenzen; fehlende relevante "
            "Tageswerte unterbrechen die Serie; der 29. Februar zählt als normaler Kalendertag."
        ),
        "temperature_daily_records": {"tx_max": daily_tx_record_max, "tn_min": daily_tn_record_min},
        "temperature_reference_daily_mean": temperature_reference_daily_mean,
        "temperature_extremes": temperature_extremes,
        "climate_value_tables": climate_value_tables,
        "temperature_sums": {
            "gts": gts_payload,
            "warmth": warmth_payload,
            "cold": cold_payload,
        },
        "calendar_frequency": {"temperature": calendar_temperature_frequency},
    }
    return profile, payload


def process_historical_station(
    filename: str,
    metadata: MetadataIndex,
    current_year: int,
    threshold_dir: Path,
) -> tuple[str, tuple[StationProfile, dict[str, Any]] | None, str | None]:
    station_id = station_id_from_filename(filename)
    try:
        content = download_station_zip(HISTORICAL_URL, filename)
        start_date = date(1800, 1, 1)
        end_date = date(current_year - 1, 12, 31)
        observations = parse_station_zip(
            content,
            station_id,
            metadata,
            start_date,
            end_date,
            preliminary=False,
        )
        historical_climate_values = parse_recent_kl_temperatures(
            content,
            start_date,
            end_date,
        )
        tail = previous_year_tail(filename, current_year)
        if tail:
            recent, start, end = tail
            observations.extend(parse_station_zip(
                recent, station_id, metadata, start, end, preliminary=True
            ))
            historical_climate_values.update(parse_recent_kl_temperatures(recent, start, end))
        tmean_by_day = {
            day: tm
            for day, (_tx, _tn, tm, _rr, _sun) in historical_climate_values.items()
            if tm is not None
        }
        profile_result = build_profile_payload(
            station_id,
            observations,
            metadata,
            current_year,
            tmean_by_day=tmean_by_day,
            climate_values_by_day=historical_climate_values,
        )
        if profile_result is not None:
            # Store historical daily temperatures separately: ordinary station
            # profile requests must not download the full daily observation series.
            payload = build_temperature_history(station_id, historical_climate_values)
            atomic_write_json_compact(threshold_dir / f"{station_id}.json", payload)
        return station_id, profile_result, None
    except NoUsableProductFileError as exc:
        return station_id, None, f"{filename}: {exc}"
    except Exception as exc:  # noqa: BLE001
        return station_id, None, f"{filename}: {exc}"


def build_historical_profiles(
    root: Path,
    metadata: MetadataIndex,
    active_station_ids: set[str],
    current_year: int,
    max_workers: int,
) -> tuple[list[StationProfile], dict[str, Any]]:
    historical_files = list_station_files(HISTORICAL_URL, HISTORICAL_PATTERN, minimum=500)
    selected = [
        filename for filename in historical_files
        if station_id_from_filename(filename) in active_station_ids
    ]
    if len(selected) < 200:
        raise RuntimeError(f"Nur {len(selected)} historische KL-Dateien passen zu aktuellen Stationen.")

    target_dir = root / "station_climate_days_profiles"
    target_dir.mkdir(parents=True, exist_ok=True)
    threshold_dir = root / "station_threshold_daily"
    threshold_dir.mkdir(parents=True, exist_ok=True)
    profiles: list[StationProfile] = []
    errors: list[str] = []

    print(f"Stations-Kenntage: {len(selected)} historische Stationsarchive werden verarbeitet.")
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(process_historical_station, filename, metadata, current_year, threshold_dir): filename
            for filename in selected
        }
        for index, future in enumerate(as_completed(futures), start=1):
            station_id, result, error = future.result()
            if error:
                errors.append(error)
            elif result is not None:
                profile, payload = result
                profiles.append(profile)
                atomic_write_json_compact(target_dir / f"{station_id}.json", payload)
            if index % 50 == 0 or index == len(futures):
                print(f"  historische Kenntageprofile: {index}/{len(futures)}")

    profiles.sort(key=lambda item: ((item.state or ""), item.name.casefold(), item.station_id))
    if len(profiles) < MIN_PROFILE_COUNT:
        examples = " | ".join(errors[:5])
        raise RuntimeError(
            f"Nur {len(profiles)} Kenntageprofile konnten aufgebaut werden. {examples}"
        )

    valid_ids = {profile.station_id for profile in profiles}
    for old_file in target_dir.glob("*.json"):
        if old_file.stem not in valid_ids:
            old_file.unlink()
    for old_file in threshold_dir.glob("*.json"):
        if old_file.stem not in valid_ids:
            old_file.unlink()

    state = {
        "version": STATE_VERSION,
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "current_year": current_year,
        "active_files": len(active_station_ids),
        "historical_files_selected": len(selected),
        "profiles": len(profiles),
        "profile_ids": sorted(valid_ids),
        "errors": errors[:50],
    }
    atomic_write_json(root / "station_climate_days_state.json", state)
    return profiles, state


def state_is_stale(root: Path, current_year: int, force_full: bool) -> bool:
    if force_full:
        return True
    state_path = root / "station_climate_days_state.json"
    index_path = root / "station_climate_days_index.json"
    if not state_path.exists() or not index_path.exists():
        return True
    try:
        state = read_json(state_path)
        index = read_json(index_path)
    except (OSError, json.JSONDecodeError):
        return True
    if state.get("version") != STATE_VERSION or state.get("current_year") != current_year:
        return True
    if not index.get("ready") or len(index.get("stations", [])) < MIN_PROFILE_COUNT:
        return True
    threshold_dir = root / "station_threshold_daily"
    if not threshold_dir.is_dir() or len(list(threshold_dir.glob("*.json"))) < MIN_PROFILE_COUNT:
        return True
    try:
        built_at = datetime.fromisoformat(str(state["built_at"]).replace("Z", "+00:00"))
    except (KeyError, ValueError):
        return True
    return datetime.now(timezone.utc) - built_at > timedelta(days=HISTORICAL_REBUILD_DAYS)


def load_profiles_from_index(root: Path) -> list[StationProfile]:
    index = read_json(root / "station_climate_days_index.json")
    profiles: list[StationProfile] = []
    for item in index.get("stations", []):
        profiles.append(
            StationProfile(
                station_id=item["id"],
                name=item["name"],
                state=item.get("state"),
                height=item.get("height"),
                latitude=item.get("latitude"),
                longitude=item.get("longitude"),
                start_year=item["start_year"],
                end_year=item["end_year"],
                history_years=item["history_years"],
                reference_years=item.get("reference_years", 0),
                file=item["file"],
                longest_runs={
                    metric["id"]: (
                        dict(((item.get("historical_longest_runs") or item.get("longest_runs") or {}).get(metric["id"])))
                        if isinstance(
                            (item.get("historical_longest_runs") or item.get("longest_runs") or {}).get(metric["id"]),
                            dict,
                        )
                        else None
                    )
                    for metric in CLIMATE_DAYS
                },
            )
        )
    return profiles


def event_and_valid_masks(tx: float | None, tn: float | None) -> tuple[int, int]:
    event_mask = 0
    valid_mask = 0
    for specification in CLIMATE_DAYS:
        bit = 1 << int(specification["bit"])
        occurs = metric_occurs(specification, tx, tn)
        if occurs is None:
            continue
        valid_mask |= bit
        if occurs:
            event_mask |= bit
    return event_mask, valid_mask


def parse_recent_kl_temperatures(
    content: bytes,
    start_date: date,
    end_date: date,
) -> dict[date, tuple[float | None, float | None, float | None, float | None, float | None]]:
    """Liest TXK, TNK, TMK sowie optional RSK und SDK aus der DWD-KL-Tagesdatei."""
    result: dict[date, tuple[float | None, float | None, float | None, float | None, float | None]] = {}
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        product_files = [
            name for name in archive.namelist()
            if name.lower().endswith(".txt") and "produkt_klima_tag" in name.lower()
        ]
        if not product_files:
            for name in archive.namelist():
                if not name.lower().endswith(".txt"):
                    continue
                try:
                    with archive.open(name) as candidate:
                        first_line = candidate.readline().decode("latin-1", errors="replace")
                    columns = {part.strip() for part in first_line.split(";")}
                    if {"MESS_DATUM", "TXK", "TNK", "TMK"}.issubset(columns):
                        product_files.append(name)
                        break
                except (KeyError, OSError):
                    continue
        if not product_files:
            raise NoUsableProductFileError("keine KL-Produktdatei mit TXK/TNK/TMK")

        with archive.open(product_files[0]) as raw:
            text = io.TextIOWrapper(raw, encoding="latin-1", newline="")
            reader = csv.reader(text, delimiter=";")
            header = [column.strip() for column in next(reader)]
            required = ["MESS_DATUM", "TXK", "TNK", "TMK"]
            missing = [column for column in required if column not in header]
            if missing:
                raise ValueError(f"Spalten fehlen in KL-Datei: {', '.join(missing)}")
            indices = {column: header.index(column) for column in required}
            optional_indices = {
                column: header.index(column)
                for column in ("RSK", "SDK")
                if column in header
            }
            maximum_index = max([*indices.values(), *optional_indices.values()])

            def parse_temperature(row: list[str], column: str) -> float | None:
                raw_value = row[indices[column]].strip().replace(",", ".")
                try:
                    value = float(raw_value)
                except ValueError:
                    return None
                if value <= -900 or not (-60.0 <= value <= 60.0):
                    return None
                return round(value, 1)

            def parse_optional_value(
                row: list[str], column: str, minimum: float, maximum: float
            ) -> float | None:
                index = optional_indices.get(column)
                if index is None or len(row) <= index:
                    return None
                raw_value = row[index].strip().replace(",", ".")
                try:
                    value = float(raw_value)
                except ValueError:
                    return None
                if value <= -900 or not (minimum <= value <= maximum):
                    return None
                return round(value, 1)

            for row in reader:
                if len(row) <= maximum_index:
                    continue
                try:
                    day = datetime.strptime(row[indices["MESS_DATUM"]].strip(), "%Y%m%d").date()
                except ValueError:
                    continue
                if day < start_date or day > end_date:
                    continue
                tx = parse_temperature(row, "TXK")
                tn = parse_temperature(row, "TNK")
                tm = parse_temperature(row, "TMK")
                rr = parse_optional_value(row, "RSK", 0.0, 1000.0)
                sun = parse_optional_value(row, "SDK", 0.0, 24.0)
                if tx is None and tn is None and tm is None and rr is None and sun is None:
                    continue
                result[day] = (tx, tn, tm, rr, sun)
    return result


def process_recent_station(
    filename: str,
    metadata: MetadataIndex,
    start_date: date,
) -> tuple[str, dict[date, tuple[int, int, int | None, int | None, int | None, int | None, int | None]], str | None]:
    station_id = station_id_from_filename(filename)
    try:
        content = download_station_zip(RECENT_URL, filename)
        climate_values = parse_recent_kl_temperatures(content, start_date, date.today())
        values: dict[date, tuple[int, int, int | None, int | None, int | None, int | None, int | None]] = {}
        for day, (tx, tn, tm, rr, sun) in climate_values.items():
            event_mask, valid_mask = event_and_valid_masks(tx, tn)
            if valid_mask or tm is not None or rr is not None or sun is not None:
                values[day] = (
                    event_mask,
                    valid_mask,
                    None if tx is None else int(round(tx * 10)),
                    None if tn is None else int(round(tn * 10)),
                    None if tm is None else int(round(tm * 10)),
                    None if rr is None else int(round(rr * 10)),
                    None if sun is None else int(round(sun * 10)),
                )
        return station_id, values, None
    except NoUsableProductFileError as exc:
        return station_id, {}, f"{filename}: {exc}"
    except Exception as exc:  # noqa: BLE001
        return station_id, {}, f"{filename}: {exc}"


def accepted_data_through(
    values_by_station: dict[str, dict[date, tuple[int, int, int | None, int | None, int | None, int | None, int | None]]],
) -> tuple[date, dict[str, Any]]:
    counts: dict[date, int] = defaultdict(int)
    tx_bits = sum(1 << int(item["bit"]) for item in CLIMATE_DAYS if item["field"] == "tx")
    tn_bits = sum(1 << int(item["bit"]) for item in CLIMATE_DAYS if item["field"] == "tn")
    for values in values_by_station.values():
        for day, value_tuple in values.items():
            valid_mask = value_tuple[1]
            # Nur Stationen mit auswertbarem Tmax und Tmin zählen für die
            # Vollständigkeitsprüfung des jüngsten Tages.
            if (valid_mask & tx_bits) and (valid_mask & tn_bits):
                counts[day] += 1
    if not counts:
        raise RuntimeError("Keine aktuellen Temperaturwerte für Stations-Kenntage gelesen.")

    newest_raw = max(counts)
    reference_days = [
        day for day in counts
        if newest_raw - timedelta(days=60) <= day <= newest_raw - timedelta(days=2)
    ]
    reference_count = int(median([counts[day] for day in reference_days])) if reference_days else max(counts.values())
    minimum_count = max(MIN_CURRENT_STATIONS, int(reference_count * CURRENT_DAY_FRACTION))
    accepted = [day for day, count in counts.items() if count >= minimum_count]
    if not accepted:
        raise RuntimeError(
            f"Kein aktueller Tag erreicht die Mindestzahl von {minimum_count} Temperaturstationen."
        )
    data_through = max(accepted)
    return data_through, {
        "newest_raw_dwd_date": newest_raw.isoformat(),
        "data_through": data_through.isoformat(),
        "latest_station_count": counts[data_through],
        "reference_station_count": reference_count,
        "minimum_station_count": minimum_count,
    }


def month_sequence(start: date, end: date) -> list[tuple[int, int]]:
    months: list[tuple[int, int]] = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append((year, month))
        if month == 12:
            year += 1
            month = 1
        else:
            month += 1
    return months


def write_current_month_files(
    root: Path,
    data_through: date,
    profile_ids: set[str],
    values_by_station: dict[str, dict[date, tuple[int, int, int | None, int | None, int | None, int | None, int | None]]],
) -> list[str]:
    output_dir = root / "station_climate_days_current"
    output_dir.mkdir(parents=True, exist_ok=True)
    start_date = date(data_through.year - 1, 11, 1)
    written: list[str] = []

    for year, month in month_sequence(start_date, data_through):
        next_month = date(year + (month == 12), month % 12 + 1, 1)
        days_in_month = (next_month - date(year, month, 1)).days
        station_payload: dict[str, list[list[int | None] | None]] = {}
        for station_id in sorted(profile_ids):
            values = values_by_station.get(station_id, {})
            month_values: list[list[int | None] | None] = []
            has_value = False
            for day_number in range(1, days_in_month + 1):
                day = date(year, month, day_number)
                pair = values.get(day) if day <= data_through else None
                month_values.append(None if pair is None else list(pair))
                has_value = has_value or pair is not None
            if has_value:
                station_payload[station_id] = month_values

        filename = f"{year:04d}-{month:02d}.json"
        payload = {
            "year": year,
            "month": month,
            "data_through": data_through.isoformat(),
            "stations": station_payload,
        }
        atomic_write_json_compact(output_dir / filename, payload)
        written.append(filename)

    for old_file in output_dir.glob("*.json"):
        if old_file.name not in written:
            old_file.unlink()
    return written



def build_map_summaries(
    root: Path,
    profiles: list[StationProfile],
    data_through: date,
    current_files: list[str],
) -> dict[str, dict[str, Any]]:
    counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    valid: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for filename in current_files:
        payload = read_json(root / "station_climate_days_current" / filename)
        year = int(payload["year"]); month = int(payload["month"])
        for station_id, values in (payload.get("stations") or {}).items():
            for day_number, pair in enumerate(values, start=1):
                day = date(year, month, day_number)
                if day > data_through:
                    break
                if not pair or len(pair) < 2:
                    continue
                occurrence_mask = int(pair[0]); valid_mask = int(pair[1])
                for metric in CLIMATE_DAYS:
                    bit = 1 << int(metric["bit"])
                    if valid_mask & bit:
                        valid[station_id][metric["id"]] += 1
                        if occurrence_mask & bit:
                            counts[station_id][metric["id"]] += 1
    elapsed = sum(1 for label in labels_non_leap() if f"{data_through.year}-{label}" <= data_through.isoformat())
    result: dict[str, dict[str, Any]] = {}
    for profile in profiles:
        result[profile.station_id] = {
            "current_counts": dict(counts.get(profile.station_id, {})),
            "valid_days": dict(valid.get(profile.station_id, {})),
            "elapsed_days": elapsed,
        }
    return result


def build_annual_climate_day_records(
    root: Path,
    profiles: list[StationProfile],
    current_year: int,
    map_summaries: dict[str, dict[str, Any]],
) -> dict[str, dict[str, dict[str, Any]]]:
    """Kompakte Allzeit-Jahresrekorde der Kenntage je Station."""
    result: dict[str, dict[str, dict[str, Any]]] = {}

    for profile in profiles:
        profile_path = root / profile.file
        if not profile_path.exists():
            continue
        try:
            payload = read_json(profile_path)
        except (OSError, json.JSONDecodeError):
            continue

        current_map = map_summaries.get(profile.station_id, {})
        current_counts = current_map.get("current_counts") or {}
        current_valid = current_map.get("valid_days") or {}
        station_records: dict[str, dict[str, Any]] = {}

        for specification in CLIMATE_DAYS:
            metric_id = specification["id"]
            entries = (
                ((payload.get("counts") or {}).get(metric_id) or {}).get("year")
                or []
            )
            historical = []
            for item in entries:
                if not isinstance(item, list) or len(item) < 3:
                    continue
                year = int(item[0])
                if year >= current_year:
                    continue
                historical.append((year, int(item[1]), int(item[2])))

            if not historical:
                continue

            historical_max = max(count for _, count, _ in historical)
            historical_years = sorted(
                year for year, count, _ in historical if count == historical_max
            )
            current_count = int(current_counts.get(metric_id) or 0)
            valid_days = int(current_valid.get(metric_id) or 0)

            # Nullrekorde vermeiden; ein positiver aktueller Wert gegen
            # einen historischen Nullrekord bleibt dagegen relevant.
            if historical_max <= 0 and current_count <= 0:
                continue

            record_count = historical_max
            record_years = historical_years
            status = "historical"

            if current_count > historical_max:
                record_count = current_count
                record_years = [current_year]
                status = "new_current"
            elif current_count == historical_max and current_count > 0:
                record_years = sorted(set(historical_years + [current_year]))
                status = "tied_current"

            station_records[metric_id] = {
                "count": record_count,
                "years": record_years,
                "historical_count": historical_max,
                "historical_years": historical_years,
                "current_count": current_count,
                "current_valid_days": valid_days,
                "status": status,
            }

        if station_records:
            result[profile.station_id] = station_records

    return result


def build_index(
    root: Path,
    profiles: list[StationProfile],
    current_year: int,
    current_status: dict[str, Any],
    current_files: list[str],
    historical_state: dict[str, Any],
    values_by_station: dict[str, dict[date, tuple[int, int, int | None, int | None, int | None, int | None, int | None]]],
) -> dict[str, Any]:
    states = sorted({profile.state for profile in profiles if profile.state})
    data_through = date.fromisoformat(current_status["data_through"])
    map_summaries = build_map_summaries(root, profiles, data_through, current_files)
    annual_records_by_station = build_annual_climate_day_records(
        root, profiles, current_year, map_summaries
    )

    longest_by_station: dict[str, dict[str, dict[str, Any] | None]] = {}
    for profile in profiles:
        current_runs = longest_runs_from_current_values(
            values_by_station.get(profile.station_id, {}), data_through, current_year, limit=5
        )
        merged_metrics: dict[str, dict[str, Any] | None] = {}
        for specification in CLIMATE_DAYS:
            metric = specification["id"]
            historical_best = profile.longest_runs.get(metric)
            historical_rows = [historical_best] if historical_best else []
            merged = merge_run_lists(historical_rows, current_runs.get(metric, []), limit=5)
            merged_metrics[metric] = merged[0] if merged else None
        longest_by_station[profile.station_id] = merged_metrics

    index = {
        "ready": True,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "current_year": current_year,
        "data_through": current_status["data_through"],
        "labels": labels_non_leap(),
        "reference_period": f"{REFERENCE_START}-{REFERENCE_END}",
        "minimum_period_coverage": MIN_PERIOD_COVERAGE,
        "leap_day_rule": "Der 29. Februar wird für die Vergleichbarkeit ausgelassen.",
        "source": "DWD CDC, tägliche KL-Stationswerte (TXK, TNK, TMK, RSK und SDK)",
        "current_payload_version": 5,
        "annual_record_summary_version": 1,
        "source_note": (
            "Historische Auswertungen stammen aus dem qualitätsgeprüften DWD-Verzeichnis historical. "
            "Das laufende Jahr stammt aus recent und ist vorläufig. Hitzetag entspricht dem DWD-Begriff "
            "Heißer Tag; Wüstentag entspricht dem DWD-Begriff Sehr heißer Tag."
        ),
        "streak_rule": (
            "Kenntage-Serien laufen über Monats- und Jahresgrenzen weiter. Fehlende für die jeweilige "
            "Metrik relevante Tageswerte unterbrechen die Serie; der 29. Februar zählt als normaler Tag."
        ),
        "climate_days": [dict(item) for item in CLIMATE_DAYS],
        "temperature_sums": [dict(item) for item in TEMPERATURE_SUMS],
        "periods": PERIODS,
        "states": states,
        "current_files": [f"station_climate_days_current/{name}" for name in current_files],
        "stations": [
            {
                "id": profile.station_id,
                "name": profile.name,
                "state": profile.state,
                "height": profile.height,
                "latitude": profile.latitude,
                "longitude": profile.longitude,
                "start_year": profile.start_year,
                "end_year": profile.end_year,
                "history_years": profile.history_years,
                "reference_years": profile.reference_years,
                "file": profile.file,
                "map": map_summaries.get(profile.station_id, {}),
                "annual_records": annual_records_by_station.get(profile.station_id, {}),
                "historical_longest_runs": profile.longest_runs,
                "longest_runs": longest_by_station.get(profile.station_id, {}),
            }
            for profile in profiles
        ],
        "status": {
            **current_status,
            "profile_count": len(profiles),
            "historical_built_at": historical_state.get("built_at"),
        },
    }
    atomic_write_json(root / "station_climate_days_index.json", index)
    return index


def update_station_climate_days(
    root: Path,
    max_workers: int = 8,
    force_full: bool = False,
    observation_year: int | None = None,
) -> dict[str, Any]:
    current_year = observation_year or (date.today() - timedelta(days=1)).year
    metadata = parse_metadata(download(METADATA_URL, timeout=120))
    recent_files = list_station_files(RECENT_URL, RECENT_PATTERN, minimum=300)
    active_station_ids = {station_id_from_filename(filename) for filename in recent_files}

    rebuilt = state_is_stale(root, current_year, force_full)
    if rebuilt:
        profiles, historical_state = build_historical_profiles(
            root,
            metadata,
            active_station_ids,
            current_year,
            max_workers,
        )
    else:
        profiles = load_profiles_from_index(root)
        historical_state = read_json(root / "station_climate_days_state.json")
        print(
            "Stations-Kenntage: historische Profile werden aus dem Zwischenspeicher verwendet "
            f"({len(profiles)} Stationen)."
        )

    profile_ids = {profile.station_id for profile in profiles}
    selected_recent = [
        filename for filename in recent_files
        if station_id_from_filename(filename) in profile_ids
    ]
    start_date = date(current_year - 1, 1, 1)
    values_by_station: dict[str, dict[date, tuple[int, int, int | None, int | None, int | None, int | None, int | None]]] = {}
    errors: list[str] = []

    print(f"Stations-Kenntage: {len(selected_recent)} aktuelle Stationsarchive werden verarbeitet.")
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(process_recent_station, filename, metadata, start_date): filename
            for filename in selected_recent
        }
        for index, future in enumerate(as_completed(futures), start=1):
            station_id, values, error = future.result()
            if error:
                errors.append(error)
            if values:
                values_by_station[station_id] = values
            if index % 50 == 0 or index == len(futures):
                print(f"  aktuelle Kenntage-Stationen: {index}/{len(futures)}")

    data_through, current_status = accepted_data_through(values_by_station)
    current_files = write_current_month_files(
        root,
        data_through,
        profile_ids,
        values_by_station,
    )
    index = build_index(
        root,
        profiles,
        current_year,
        current_status,
        current_files,
        historical_state,
        values_by_station,
    )

    return {
        "rebuilt_historical": rebuilt,
        "station_count": len(profiles),
        "data_through": data_through.isoformat(),
        "current_files": len(current_files),
        "recent_files": len(selected_recent),
        "recent_errors": errors[:20],
        "latest_station_count": current_status["latest_station_count"],
        "minimum_station_count": current_status["minimum_station_count"],
        "reference_period": index["reference_period"],
        "climate_day_count": len(CLIMATE_DAYS),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Erzeugt Stations-Kenntage für das Climate Dashboard.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    result = update_station_climate_days(args.root, max_workers=args.workers, force_full=args.full)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
