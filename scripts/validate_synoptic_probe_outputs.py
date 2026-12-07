#!/usr/bin/env python3
"""Validate the source-watch and probe outputs of the synoptic workflow, file by file.

These files describe external providers (availability, printed dates, reuse
terms); none of them is a published chart. A changed or broken probe output
must therefore never block the original charts. Each file is checked on its
own: valid files are listed for publication, invalid or missing ones are
reported as GitHub warnings and keep their last published version on main.

The checks are the ones the workflow previously ran inside the chart
validation step; the worldwide source count now follows the configured
SOURCES instead of a hard-coded number.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import watch_world_synoptic_sources as world_watch  # noqa: E402

ROOT = Path("data/synoptic_charts")


def check_imo(d: dict) -> None:
    assert d["schema_version"] == 1
    assert d["ready_for_automated_chart_ingestion"] is False
    assert d["provider_terms"].startswith("https://en.vedur.is/")


def check_rhmz(d: dict) -> None:
    assert d["schema_version"] == 1 and d["only_external_links"] is True
    assert d["no_images_persisted"] is True
    assert len(d["records"]) == 6, f"{len(d['records'])} records instead of 6"
    assert all(item["image_reuse_permitted"] is False for item in d["records"])


def check_cyprus(d: dict) -> None:
    assert d["schema_version"] == 1 and d["no_images_persisted"] is True
    assert d["ready_for_automatic_image_reuse"] is False
    runs = [x["run_hour_utc"] for x in d["reports"]]
    assert runs == ["00", "12"], f"run hours {runs} instead of ['00', '12']"
    assert all(x["ready_for_image_reuse"] is False for x in d["reports"])


def check_world(d: dict) -> None:
    configured = set(world_watch.SOURCES)
    assert d["schema_version"] == 1
    assert d["source_count"] == len(configured) == len(d["sources"]), \
        f"source_count {d['source_count']}, {len(d['sources'])} entries, {len(configured)} configured"
    assert {x["id"] for x in d["sources"]} == configured
    assert d["no_image_copied"] is True and d["no_automatic_chart_publication"] is True
    assert all(x["sync_ready"] is False for x in d["sources"])
    review = [x for x in d["sources"] if x["id"] in world_watch.REVIEW_ONLY]
    assert all(x["status"] == "manual_review_required" for x in review), "review-only provider was requested"


def check_russia_kazakhstan(d: dict) -> None:
    assert d["schema_version"] == 1 and d["no_images_persisted"] is True
    assert d["ready_for_automatic_image_reuse"] is False
    slots = [v["slot_utc"] for v in d["russia"]["records"]]
    assert slots == ["00", "06", "12", "18"], f"Russian slots {slots}"
    assert all(v["image_reuse_permitted"] is False for v in d["russia"]["records"])
    assert d["kazakhstan"]["chart_image_utc_verified"] is False


def check_viewers(d: dict) -> None:
    assert d["schema_version"] == 1 and d["no_auto_ingestion"] is True
    assert len(d["sources"]) == 19, f"{len(d['sources'])} viewer sources instead of 19"
    assert all(s["ready_for_automatic_charts"] is False for s in d["sources"])


def check_audit(d: dict) -> None:
    assert d["schema_version"] == 1 and d["no_live_check"]
    assert all(not p["reproduction_ready"] for p in d["providers"])


def check_chmi(d: dict) -> None:
    assert d["schema_version"] == 1 and d["provider"] and isinstance(d["state"], str)
    assert isinstance(d["verified_utc_charts"], int) and d["verified_utc_charts"] >= 0


CHECKS = {
    "imo_probe.json": check_imo,
    "rhmz_probe.json": check_rhmz,
    "cyprus_wrf_probe.json": check_cyprus,
    "worldwide_source_watch.json": check_world,
    "russia_kazakhstan_probe.json": check_russia_kazakhstan,
    "europe_viewer_probe.json": check_viewers,
    "europe_source_audit.json": check_audit,
    "chmi_probe.json": check_chmi,
}


def validate(root: Path) -> tuple[list[str], dict[str, str]]:
    valid: list[str] = []
    problems: dict[str, str] = {}
    for name, check in CHECKS.items():
        path = root / name
        try:
            check(json.loads(path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            problems[name] = "file missing"
        except (AssertionError, KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
            problems[name] = f"{type(exc).__name__}: {exc}"[:240]
        else:
            valid.append(name)
    return valid, problems


def annotate(message: str) -> None:
    text = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::warning title=Synoptic probe output::{text}", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--valid-list", type=Path, required=True,
                        help="file that receives one repository path per valid probe output")
    args = parser.parse_args(argv)
    valid, problems = validate(args.root)
    args.valid_list.write_text("".join(f"{args.root.as_posix()}/{name}\n" for name in valid), encoding="utf-8")
    for name in valid:
        print(f"valid: {name}")
    for name, reason in problems.items():
        annotate(f"{name} not published (previous version stays on main): {reason}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
