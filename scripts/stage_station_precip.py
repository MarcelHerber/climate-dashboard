#!/usr/bin/env python3
"""Stage and verify the RR month files referenced by the published station index."""
import argparse
import calendar
import json
import shutil
from datetime import date
from pathlib import Path


def stage_rr_months(source: Path, site: Path) -> int:
    index = json.loads((site / "station_precip_index.json").read_text(encoding="utf-8"))
    through = date.fromisoformat(index["data_through"])
    year = index["current_year"]
    if not index.get("ready") or type(year) is not int or through.year != year:
        raise ValueError("RR-Stationsindex: ungültiger Datenstand")
    expected = [f"station_precip_current/{month:02d}.json" for month in range(1, through.month + 1)]
    if index.get("current_files") != expected:
        raise ValueError("RR-Stationsindex: Monatsdateien fehlen oder sind ungültig")
    for month, rel in enumerate(expected, 1):
        path = source / rel
        if not path.is_file():
            raise FileNotFoundError(f"RR-Stationsdaten fehlen: {rel}")
        doc = json.loads(path.read_text(encoding="utf-8"))
        if (
            doc.get("year") != year
            or doc.get("month") != month
            or doc.get("data_through") != index["data_through"]
            or not isinstance(doc.get("stations"), dict)
            or not doc["stations"]
        ):
            raise ValueError(f"RR-Monatsdatei passt nicht zum Stationsindex: {rel}")
        day_count = calendar.monthrange(year, month)[1]
        if any(not isinstance(days, list) or len(days) != day_count for days in doc["stations"].values()):
            raise ValueError(f"RR-Monatsdatei: ungültige Tagesanzahl: {rel}")
    for rel in expected:
        target = site / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / rel, target)
    print(f"RR-Stationsdaten: {len(expected)} vollständig geprüfte Monatsdateien im Pages-Artefakt ({through}).")
    return len(expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("."))
    parser.add_argument("--site", type=Path, default=Path("_site"))
    args = parser.parse_args()
    stage_rr_months(args.source, args.site)
