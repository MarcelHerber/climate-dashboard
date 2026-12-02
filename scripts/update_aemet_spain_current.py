#!/usr/bin/env python3
"""
Load current-year Spain daily Tmax/Tmin from AEMET OpenData and compare
against the completed historical baseline through the previous year.

The output remains compact:
- current-year station records
- latest observation date per station
- new calendar-day Tmax/Tmin records versus the historical baseline

Required environment variable:
    AEMET_API_KEY
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import update_aemet_spain_station_cache as aemet


CURRENT_FORMAT_VERSION = 1
CACHE_DIR_DEFAULT = Path(".cache/europe-stations")


def log(message: str) -> None:
    print(message, flush=True)


def current_path(cache_dir: Path, year: int) -> Path:
    return cache_dir / f"aemet_spain_current_{year}_v{CURRENT_FORMAT_VERSION}.pkl.gz"


def current_status_path(cache_dir: Path, year: int) -> Path:
    return cache_dir / f"aemet_spain_current_{year}_status.json"


def detect_record_events(
    historical: dict[str, Any],
    current_records: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    hist_records = historical.get("records", {})
    events: list[dict[str, Any]] = []

    for station_id, current in current_records.items():
        hist = hist_records.get(station_id)
        if not isinstance(hist, dict):
            # A station with no pre-2026 history cannot establish a
            # historical station record against our baseline.
            continue

        for mmdd, value_date in current.get("calendar_tmax", {}).items():
            old = hist.get("calendar_tmax", {}).get(mmdd)
            if not (
                isinstance(value_date, (list, tuple))
                and len(value_date) >= 2
                and isinstance(old, (list, tuple))
                and len(old) >= 2
            ):
                continue
            value = float(value_date[0])
            old_value = float(old[0])
            if value > old_value:
                events.append(
                    {
                        "station_id": station_id,
                        "date": str(value_date[1]),
                        "kind": "TMAX",
                        "value": round(value, 1),
                        "previous_value": round(old_value, 1),
                        "previous_date": str(old[1]),
                        "delta": round(value - old_value, 1),
                        "source": aemet.SOURCE,
                    }
                )

        for mmdd, value_date in current.get("calendar_tmin", {}).items():
            old = hist.get("calendar_tmin", {}).get(mmdd)
            if not (
                isinstance(value_date, (list, tuple))
                and len(value_date) >= 2
                and isinstance(old, (list, tuple))
                and len(old) >= 2
            ):
                continue
            value = float(value_date[0])
            old_value = float(old[0])
            if value < old_value:
                events.append(
                    {
                        "station_id": station_id,
                        "date": str(value_date[1]),
                        "kind": "TMIN",
                        "value": round(value, 1),
                        "previous_value": round(old_value, 1),
                        "previous_date": str(old[1]),
                        "delta": round(value - old_value, 1),
                        "source": aemet.SOURCE,
                    }
                )

    events.sort(key=lambda x: (x["date"], x["station_id"], x["kind"]))
    return events


def merge_recent_records(previous, fresh):
    """Corrections replace older observations, not just more extreme values.
    Missing observations from a partial response are retained until the full refresh."""
    merged = {}
    for sid in previous.keys() | fresh.keys():
        row = aemet.empty_station_record()
        for field in ("calendar_tmax", "calendar_tmin"):
            row[field] = {**previous.get(sid, {}).get(field, {}), **fresh.get(sid, {}).get(field, {})}
        tx = list(row["calendar_tmax"].values())
        tn = list(row["calendar_tmin"].values())
        if not tx and not tn:
            continue
        dates = {x[1] for x in tx + tn}
        row["first_date"], row["last_date"], row["observation_days"] = min(dates), max(dates), len(dates)
        if tx:
            row["tmax_abs"] = min(tx, key=lambda x: (-x[0], x[1]))
            row["tmax_low_abs"] = min(tx, key=lambda x: (x[0], x[1]))
        if tn:
            row["tmin_abs"] = min(tn, key=lambda x: (x[0], x[1]))
            row["tmin_high_abs"] = min(tn, key=lambda x: (-x[0], x[1]))
        merged[sid] = row
    return merged


def recent_refresh_start(today, year, previous):
    """Refresh at least the last 14 days; repeat the full year weekly."""
    jan = date(year, 1, 1)
    if year != today.year:
        return jan
    try:
        if previous.get("format_version") != CURRENT_FORMAT_VERSION or previous.get("year") != year or not previous.get("records"):
            return jan
        last_full = date.fromisoformat(previous["full_refresh_date"])
        requested = date.fromisoformat(previous["request_date"])
        if not 0 <= (today-last_full).days < 7 or not 0 <= (today-requested).days <= 7:
            return jan
        return max(jan, min(today-timedelta(days=13), requested-timedelta(days=7)))
    except (TypeError, ValueError, KeyError):
        return jan


def build_current(
    *,
    api_key: str,
    year: int,
    cache_dir: Path,
    incremental: bool = False,
) -> Path:
    today = date.today()
    if year > today.year:
        raise RuntimeError(f"Jahr {year} liegt in der Zukunft (heute {today.isoformat()}).")

    cutoff_year = year - 1
    historical = aemet.load_baseline(cache_dir, cutoff_year)

    # Start from the official historical inventory; consume_daily_payload may
    # add a station if AEMET returns a new identifier not yet in that inventory.
    inventory = {
        sid: dict(meta)
        for sid, meta in historical.get("inventory", {}).items()
    }
    current_records: dict[str, dict[str, Any]] = {}

    jan = date(year, 1, 1)
    previous = {}
    if incremental and current_path(cache_dir, year).is_file():
        try:
            previous = aemet._load_pickle_gz(current_path(cache_dir, year))
        except Exception as exc:
            log(f"AEMET current cache not usable: {exc}")
    start = recent_refresh_start(today, year, previous)
    if start > jan:
        inventory.update(previous.get("inventory", {}))
    # Abgeschlossenes Vorjahr (Jahreswechsel im Anomalie-Monitor): bis 31.12. statt bis heute.
    end = today if year == today.year else date(year, 12, 31)
    total_windows = sum(1 for _ in aemet.windows(start, end))

    log("=== AEMET SPANIEN CURRENT ===")
    log(
        f"Zeitraum {start.isoformat()} bis {end.isoformat()} | "
        f"{total_windows} Fenster à maximal {aemet.WINDOW_DAYS} Tage."
    )

    rows_total = 0
    data_windows = 0
    empty_windows = 0

    for index, (window_start, window_end) in enumerate(
        aemet.windows(start, end),
        1,
    ):
        start_api = f"{window_start.isoformat()}T00:00:00UTC"
        end_api = f"{window_end.isoformat()}T23:59:59UTC"
        api_path = aemet.DAILY_ALL_PATH.format(
            start=start_api,
            end=end_api,
        )
        label = f"AEMET current {window_start}–{window_end}"

        payload = aemet.fetch_api_payload(
            api_path,
            api_key,
            label=label,
            no_data_is_empty=True,
        )

        rows, station_count = aemet.consume_daily_payload(
            payload,
            window_start=window_start,
            window_end=window_end,
            inventory=inventory,
            records=current_records,
        )
        rows_total += rows
        if rows:
            data_windows += 1
        else:
            empty_windows += 1

        log(
            f"AEMET current: {index}/{total_windows} Fenster | "
            f"{station_count} Stationen im Fenster | "
            f"{rows:,} Temperatur-Zeilen | "
            f"kumuliert {rows_total:,}."
        )

    if not current_records or rows_total <= 0:
        raise RuntimeError("AEMET current enthält keine Temperaturdaten.")

    if start > jan:
        current_records = merge_recent_records(previous["records"], current_records)
        log(f"AEMET incremental merge: {len(current_records)} station records; full reconciliation weekly.")
    events = detect_record_events(historical, current_records)

    latest_by_station = {
        sid: rec.get("last_date")
        for sid, rec in current_records.items()
        if rec.get("last_date")
    }

    first_date = min(
        (
            rec["first_date"]
            for rec in current_records.values()
            if rec.get("first_date")
        ),
        default=None,
    )
    last_date = max(
        (
            rec["last_date"]
            for rec in current_records.values()
            if rec.get("last_date")
        ),
        default=None,
    )

    payload = {
        "format_version": CURRENT_FORMAT_VERSION,
        "source": aemet.SOURCE,
        "year": year,
        "historical_cutoff_year": cutoff_year,
        "historical_baseline_file": str(aemet.baseline_path(cache_dir, cutoff_year)),
        "inventory": inventory,
        "records": current_records,
        "latest_observation_by_station": latest_by_station,
        "record_events": events,
        "rows_with_temperature": rows_total,
        "station_count": len(current_records),
        "inventory_count": len(inventory),
        "data_first": first_date,
        "data_last": last_date,
        "data_windows": data_windows,
        "empty_windows": empty_windows,
        "request_date": today.isoformat(),
        "full_refresh_date": today.isoformat() if start == jan else previous["full_refresh_date"],
        "refresh_start": start.isoformat(),
    }

    out = current_path(cache_dir, year)
    aemet._atomic_pickle_gz(out, payload)

    status = {
        "format_version": CURRENT_FORMAT_VERSION,
        "source": aemet.SOURCE,
        "year": year,
        "historical_cutoff_year": cutoff_year,
        "historical_baseline_file": str(aemet.baseline_path(cache_dir, cutoff_year)),
        "current_file": str(out),
        "inventory_count": len(inventory),
        "station_count": len(current_records),
        "rows_with_temperature": rows_total,
        "data_first": first_date,
        "data_last": last_date,
        "data_windows": data_windows,
        "empty_windows": empty_windows,
        "record_event_count": len(events),
        "request_date": today.isoformat(),
    }
    aemet._atomic_json(current_status_path(cache_dir, year), status)

    log("=== AEMET CURRENT SUMMARY ===")
    log(f"Stationsreihen mit 2026-Daten: {len(current_records):,}")
    log(f"Temperatur-Zeilen: {rows_total:,}")
    log(f"Datenzeitraum: {first_date} bis {last_date}")
    log(f"Neue historische Tagesrekorde: {len(events):,}")
    log(f"Output: {out}")
    log("AEMET Spain current OK.")
    return out


def self_test() -> None:
    historical = {
        "records": {
            "X": {
                "calendar_tmax": {"07-01": [40.0, "1994-07-01"]},
                "calendar_tmin": {"07-01": [10.0, "1980-07-01"]},
            }
        }
    }
    current = {
        "X": {
            "calendar_tmax": {"07-01": [41.2, "2026-07-01"]},
            "calendar_tmin": {"07-01": [8.9, "2026-07-01"]},
        },
        "NEW": {
            "calendar_tmax": {"07-01": [45.0, "2026-07-01"]},
            "calendar_tmin": {"07-01": [1.0, "2026-07-01"]},
        },
    }
    events = detect_record_events(historical, current)
    assert len(events) == 2
    assert {x["kind"] for x in events} == {"TMAX", "TMIN"}
    assert all(x["station_id"] == "X" for x in events)
    old = {"X":{"calendar_tmax":{"07-01":[40.0,"2026-07-01"],"07-02":[39.0,"2026-07-02"]},"calendar_tmin":{}}}
    fresh = {"X":{"calendar_tmax":{"07-01":[38.0,"2026-07-01"]},"calendar_tmin":{}}}
    combined = merge_recent_records(old, fresh)["X"]
    assert combined["calendar_tmax"]["07-01"][0] == 38.0
    assert combined["tmax_abs"] == [39.0,"2026-07-02"]
    assert combined["observation_days"] == 2
    prev = {"format_version":CURRENT_FORMAT_VERSION,"year":2026,"records":old,"full_refresh_date":"2026-11-29","request_date":"2026-12-01"}
    assert recent_refresh_start(date(2026,12,2),2026,prev) == date(2026,11,19)
    assert recent_refresh_start(date(2026,12,6),2026,prev) == date(2026,1,1)
    assert recent_refresh_start(date(2027,1,1),2026,prev) == date(2026,1,1)
    print("AEMET Spain current self-test OK")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--cache-dir", type=Path, default=CACHE_DIR_DEFAULT)
    parser.add_argument("--year", type=int, default=date.today().year)
    args = parser.parse_args()

    if args.self_test:
        self_test()
        return 0

    api_key = __import__("os").environ.get("AEMET_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("AEMET_API_KEY fehlt.")

    build_current(
        api_key=api_key,
        year=args.year,
        cache_dir=args.cache_dir,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
