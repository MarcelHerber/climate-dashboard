"""Dauerlauf der DWD-10-Minuten-Livedaten: Liefertermine, Wiederholungen, Fehlertoleranz, Veröffentlichung."""
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import run_current_10min_loop as app  # noqa: E402


def at(hh, mm, day=15):
    return datetime(2026, 12, day, hh, mm, tzinfo=timezone.utc)


class FakeTime:
    """Simulierte Uhr; jeder Abruf dauert `duration`."""

    def __init__(self, start, results, duration=timedelta(minutes=3)):
        self.now = start
        self.results = list(results)
        self.duration = duration
        self.calls = []
        self.published = []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.now += timedelta(seconds=seconds)

    def cycle(self):
        self.calls.append(self.now)
        self.now += self.duration
        result = self.results.pop(0) if self.results else "unchanged"
        if isinstance(result, Exception):
            raise result
        return {"changed": "true" if result == "new" else "false", "station_count": "461"}

    def publish(self):
        self.published.append(self.now)

    def run(self, budget):
        return app.loop(budget, self.cycle, self.publish, clock=self.clock, sleep=self.sleep)


class DeliveryTests(unittest.TestCase):
    def test_next_delivery_follows_dwd_cadence(self):
        self.assertEqual(app.next_delivery(at(6, 7)), at(6, 20))
        self.assertEqual(app.next_delivery(at(6, 20)), at(6, 50))
        self.assertEqual(app.next_delivery(at(6, 55)), at(7, 20))
        self.assertEqual(app.next_delivery(at(23, 52)), at(0, 20, day=16))


class LoopTests(unittest.TestCase):
    def test_fetches_right_after_each_delivery_until_budget(self):
        t = FakeTime(at(6, 7), ["new", "new", "new"])
        stats = t.run(budget=70)
        self.assertEqual(t.calls, [at(6, 7), at(6, 22), at(6, 52)])
        self.assertEqual(stats["published"], 3)

    def test_late_delivery_is_retried_every_two_minutes(self):
        t = FakeTime(at(6, 7), ["unchanged", "unchanged", "unchanged", "new"], duration=timedelta(seconds=30))
        t.run(budget=40)
        self.assertEqual(t.calls, [at(6, 7), at(6, 22), at(6, 24) + timedelta(seconds=30),
                                   at(6, 27)])
        self.assertEqual(len(t.published), 1)

    def test_missing_delivery_is_skipped_not_endless(self):
        t = FakeTime(at(6, 7), [], duration=timedelta(seconds=30))
        stats = t.run(budget=70)
        self.assertEqual(stats["missed_deliveries"], 2)
        self.assertEqual(stats["published"], 0)
        self.assertLessEqual(t.now, at(6, 7) + timedelta(minutes=70))

    def test_two_failures_are_tolerated_three_stop_the_run(self):
        error = subprocess.CalledProcessError(1, "update_current_10min.py")
        t = FakeTime(at(6, 7), [error, error, "new"], duration=timedelta(seconds=30))
        stats = t.run(budget=40)
        self.assertEqual((stats["failures"], stats["published"]), (2, 1))
        t = FakeTime(at(6, 7), [error, error, error])
        with self.assertRaises(RuntimeError):
            t.run(budget=40)

    def test_budget_zero_is_a_single_fetch(self):
        t = FakeTime(at(6, 7), ["new"])
        t.run(budget=0)
        self.assertEqual(t.calls, [at(6, 7)])

    def test_last_fetch_ends_well_before_the_job_limit(self):
        t = FakeTime(at(6, 7), ["new"] * 20, duration=timedelta(minutes=7))
        t.run(budget=330)
        self.assertLess(t.now, at(6, 7) + timedelta(minutes=345))


class PublishTests(unittest.TestCase):
    def test_publishes_a_single_clean_commit(self):
        tmp = Path(tempfile.mkdtemp())
        remote = tmp / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
        output = tmp / "live"
        (output / "stations").mkdir(parents=True)
        (output / "current_index.json").write_text("{}", encoding="utf-8")
        (output / "stations" / "00044.json").write_text("{}", encoding="utf-8")
        (output / "scripts" / "__pycache__").mkdir(parents=True)
        (output / ".git").mkdir()
        for _ in range(2):
            app.publish(output, str(remote))
        files = subprocess.run(["git", "--git-dir", str(remote), "ls-tree", "-r", "--name-only", "live-data"],
                               check=True, capture_output=True, text=True).stdout.split()
        self.assertEqual(sorted(files), [".nojekyll", "current_index.json", "stations/00044.json"])
        count = subprocess.run(["git", "--git-dir", str(remote), "rev-list", "--count", "live-data"],
                               check=True, capture_output=True, text=True).stdout.strip()
        self.assertEqual(count, "1")
        self.assertTrue((output / ".git").is_dir())   # Arbeitsverzeichnis bleibt unberührt


if __name__ == "__main__":
    unittest.main()
