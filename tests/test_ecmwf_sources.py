"""ECMWF Open Data: Cloud-Spiegel zuerst, gedrosseltes Portal zuletzt."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from ecmwf_sources import SOURCES, FallbackClient  # noqa: E402


class FakeSource:
    def __init__(self, name, failures):
        self.name = name
        self.failures = failures
        self.calls = []

    def retrieve(self, **kwargs):
        self.calls.append(kwargs)
        if self.failures.get(self.name):
            self.failures[self.name] -= 1
            raise RuntimeError("HTTP error [429 Too Many Requests]")
        return self.name

    def latest(self, **kwargs):
        if self.failures.get(self.name):
            raise ValueError("Cannot establish latest date")
        return f"latest-{self.name}"


def client(failures):
    made = {}

    def factory(name):
        made[name] = FakeSource(name, failures)
        return made[name]
    return FallbackClient(factory=factory), made


class FallbackTests(unittest.TestCase):
    def test_cloud_mirrors_come_before_the_portal(self):
        self.assertEqual(SOURCES, ("aws", "google", "ecmwf"))
        c, made = client({})
        self.assertEqual(c.retrieve(step=0), "aws")
        self.assertEqual(list(made), ["aws"])           # weitere Quellen werden nur bei Bedarf angelegt

    def test_failure_moves_on_and_keeps_the_working_source(self):
        c, made = client({"aws": 1})
        self.assertEqual(c.retrieve(step=0), "google")
        self.assertEqual(c.order[0], "google")
        self.assertEqual(c.retrieve(step=24), "google")
        self.assertEqual(len(made["aws"].calls), 1)      # aws nicht erneut gefragt, solange google liefert

    def test_all_sources_failing_raises_with_every_reason(self):
        c, _ = client({"aws": 9, "google": 9, "ecmwf": 9})
        with self.assertRaises(RuntimeError) as stop:
            c.retrieve(step=0)
        for name in SOURCES:
            self.assertIn(name, str(stop.exception))

    def test_latest_uses_the_same_chain(self):
        c, _ = client({"aws": 1})
        self.assertEqual(c.latest(step=360), "latest-google")
        self.assertEqual(c.last_source, "google")


if __name__ == "__main__":
    unittest.main()
