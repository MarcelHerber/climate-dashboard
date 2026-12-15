#!/usr/bin/env python3
"""Dauerlauf für die DWD-10-Minuten-Livedaten.

Der DWD erneuert die CDC-10-Minuten-now-Dateien aller Stationen gemeinsam um :20 und :50 UTC; jede Lieferung
reicht bis 30 Minuten vor ihrer Veröffentlichung (beobachtet am 15.12.2026). GitHub startet Plantermine nur
unzuverlässig, deshalb bleibt ein Lauf bis zu ``--budget-minutes`` aktiv und holt jede Lieferung direkt ab:

- sofort ein erster Abruf (Nachholen),
- danach jeweils kurz nach :20 und :50 UTC; ist die Lieferung noch nicht da, alle 2 Minuten erneut,
- veröffentlicht wird nur, wenn ``update_current_10min.py`` neue Daten meldet,
- nach drei Fehlschlägen in Folge endet der Lauf mit Fehler (der Watchdog startet später neu).

Die Übergabe an den Nachfolgelauf übernimmt der Workflow nach erfolgreichem Ende.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
DELIVERY_MINUTES = (20, 50)
MAX_CONSECUTIVE_FAILURES = 3


def log(message: str) -> None:
    print(f"[{datetime.now(timezone.utc):%H:%M:%S} UTC] {message}", flush=True)


def next_delivery(now: datetime) -> datetime:
    """Nächster DWD-Liefertermin (:20 oder :50 UTC) strikt nach `now`."""
    base = now.replace(second=0, microsecond=0)
    for minute in DELIVERY_MINUTES:
        slot = base.replace(minute=minute)
        if slot > now:
            return slot
    return base.replace(minute=DELIVERY_MINUTES[0]) + timedelta(hours=1)


def run_update(output: Path, workers: int) -> dict[str, str]:
    """Ein Abruf mit update_current_10min.py; liefert dessen GITHUB_OUTPUT-Werte."""
    with tempfile.NamedTemporaryFile("r", suffix=".out", delete=False) as handle:
        outputs_path = Path(handle.name)
    try:
        env = dict(os.environ, GITHUB_OUTPUT=str(outputs_path))
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "update_current_10min.py"),
             "--output", str(output), "--workers", str(workers)],
            check=True, env=env,
        )
        values: dict[str, str] = {}
        for line in outputs_path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep:
                values[key] = value
        return values
    finally:
        outputs_path.unlink(missing_ok=True)


def publish(output: Path, remote: str, branch: str = "live-data") -> None:
    """Stand als einzelnen Commit aus einem frischen Mini-Repository veröffentlichen."""
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "publish"
        shutil.copytree(output, target, ignore=shutil.ignore_patterns(".git", "scripts", "__pycache__"))
        (target / ".nojekyll").touch()

        def git(*args: str) -> None:
            subprocess.run(["git", *args], cwd=target, check=True)

        git("init", "-q", "-b", branch)
        git("config", "user.name", "github-actions[bot]")
        git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
        git("add", "-A")
        git("commit", "-q", "-m", "DWD 10-Minuten-Livedaten aktualisiert")
        git("push", "-q", "--force", remote, branch)


def loop(
    budget_minutes: float,
    cycle: Callable[[], dict[str, str]],
    publish_snapshot: Callable[[], None],
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    sleep: Callable[[float], None] = time.sleep,
    grace: timedelta = timedelta(minutes=2),
    retry_every: timedelta = timedelta(minutes=2),
    retry_for: timedelta = timedelta(minutes=12),
) -> dict[str, int]:
    """Abrufe bis zum Zeitbudget; Rückgabe: Zähler für das Log."""
    deadline = clock() + timedelta(minutes=budget_minutes)
    stats = {"cycles": 0, "published": 0, "unchanged": 0, "failures": 0, "missed_deliveries": 0}
    failures_in_row = 0

    def attempt() -> bool:
        nonlocal failures_in_row
        stats["cycles"] += 1
        try:
            result = cycle()
            changed = result.get("changed") == "true"
            if changed:
                publish_snapshot()
                stats["published"] += 1
                log(f"Veröffentlicht: {result.get('station_count')} Stationen, "
                    f"letzte Messung {result.get('latest_measurement')}")
            else:
                stats["unchanged"] += 1
            failures_in_row = 0
            return changed
        except (subprocess.CalledProcessError, OSError, RuntimeError) as exc:
            stats["failures"] += 1
            failures_in_row += 1
            log(f"Abruf fehlgeschlagen ({failures_in_row}/{MAX_CONSECUTIVE_FAILURES}): {exc}")
            if failures_in_row >= MAX_CONSECUTIVE_FAILURES:
                raise RuntimeError("Drei Abrufe in Folge fehlgeschlagen") from exc
            return False

    attempt()
    while True:
        target = next_delivery(clock()) + grace
        if target + retry_for > deadline:
            break
        wait = (target - clock()).total_seconds()
        if wait > 0:
            log(f"Warte auf DWD-Lieferung {target - grace:%H:%M} UTC")
            sleep(wait)
        while not attempt():
            if clock() + retry_every > target + retry_for:
                stats["missed_deliveries"] += 1
                log(f"DWD-Lieferung {target - grace:%H:%M} UTC nicht erkannt; weiter mit der nächsten.")
                break
            sleep(retry_every.total_seconds())
    return stats


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--budget-minutes", type=float, default=330,
                        help="0 = nur ein Abruf (Einzellauf)")
    parser.add_argument("--branch", default="live-data")
    args = parser.parse_args()

    token = os.environ.get("GH_TOKEN")
    repository = os.environ.get("GITHUB_REPOSITORY")
    remote = os.environ.get("LIVE_DATA_REMOTE") or (
        f"https://x-access-token:{token}@github.com/{repository}.git" if token and repository else None
    )
    if not remote:
        raise SystemExit("GH_TOKEN/GITHUB_REPOSITORY oder LIVE_DATA_REMOTE fehlt.")

    stats = loop(
        args.budget_minutes,
        cycle=lambda: run_update(args.output, args.workers),
        publish_snapshot=lambda: publish(args.output, remote, args.branch),
    )
    log("Dauerlauf beendet: " + ", ".join(f"{k} {v}" for k, v in stats.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
