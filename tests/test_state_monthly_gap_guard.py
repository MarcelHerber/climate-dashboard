"""Monatsausblick: HYRAS-Rückstand gegenüber dem Ensemble-Archiv und Schutz des veröffentlichten Ausblicks.

Fall Dezember 2026: HYRAS-Temperatur endete am 8.12., Open-Meteo liefert Member nur für die letzten drei Tage
(ab 11.12.). Kein Modell ließ sich anschließen, und der Ausblick wurde ohne Modelle veröffentlicht.
"""
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

from scripts import build_state_monthly_ensemble_outlook as app

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def model(dates, value, run):
    return {"label": "gefs", "api_model": "gefs", "daily_variable": "temperature_2m_mean", "run": run,
            "member_count": 1,
            "regions": {r: {"dates": dates, "member_keys": ["m"], "members": {"m": [value] * len(dates)},
                            "support_points": 1} for r in app.REGION_ORDER}}


class GapTests(unittest.TestCase):
    def test_december_2026_case(self):
        today = date(2026, 12, 14)
        anchor = app.temperature_anchor("2026-12-08", today)
        self.assertEqual(app.first_ensemble_day(today), date(2026, 12, 11))
        self.assertEqual(app.observation_gap(anchor, today), ["2026-12-09", "2026-12-10"])
        self.assertIn("2 Tag(e) ohne Quelle", app.gap_message(anchor, app.observation_gap(anchor, today), today))

    def test_up_to_four_days_behind_still_anchors(self):
        today = date(2026, 12, 14)
        for through in ("2026-12-10", "2026-12-12", "2026-12-13"):
            self.assertEqual(app.observation_gap(app.temperature_anchor(through, today), today), [], through)

    def test_month_start_anchors_on_last_day_of_previous_month(self):
        today = date(2027, 1, 2)
        anchor = app.temperature_anchor("2026-12-29", today)
        self.assertEqual(anchor, date(2026, 12, 31))
        self.assertEqual(app.observation_gap(anchor, today), [])


class RegressionTests(unittest.TestCase):
    previous = {"year": 2026, "month": 12, "models_order": ["gefs", "ifs"], "observation_data_through": "2026-12-07"}

    def test_never_replace_models_with_none_for_same_month(self):
        self.assertIn("bleibt bestehen", app.forecast_regression(self.previous, {"year": 2026, "month": 12, "models_order": []}))

    def test_allowed_cases(self):
        new = {"year": 2026, "month": 12, "models_order": []}
        self.assertIsNone(app.forecast_regression(self.previous, {**new, "models_order": ["gefs"]}))
        self.assertIsNone(app.forecast_regression(self.previous, {**new, "observation_complete": True}))
        self.assertIsNone(app.forecast_regression({**self.previous, "month": 11}, new))
        self.assertIsNone(app.forecast_regression({**self.previous, "models_order": []}, new))
        self.assertIsNone(app.forecast_regression(None, new))


class MainTests(unittest.TestCase):
    """Ganzer Lauf von main(): kein API-Abruf bei unüberbrückbarer Lücke, nichts wird geschrieben."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        dates = app.dates_between(date(2026, 1, 1), date(2026, 12, 8))
        (self.tmp / "current.json").write_text(json.dumps(
            {"dates": dates, "data_through": dates[-1], "regions": {r: [5.0] * len(dates) for r in app.REGION_ORDER}}))
        (self.tmp / "climate.json").write_text(json.dumps(
            {"regions": {r: {d[5:]: 3.0 for d in app.dates_between(date(2024, 1, 1), date(2024, 12, 31))}
                         for r in app.REGION_ORDER}}))
        self.output = self.tmp / "out.json"

    def main(self, now, extra=(), api=AssertionError("API darf nicht abgefragt werden")):
        """main() zur Zeit `now`; Geometrie und Stützpunkte sind ersetzt, die Ensemble-API wirft `api`."""
        clock = type("Clock", (datetime,), {"now": classmethod(lambda cls, tz=None: now.astimezone(tz) if tz else now)})
        argv = ["x", "--current", str(self.tmp / "current.json"), "--climate", str(self.tmp / "climate.json"),
                "--output", str(self.output), "--cache", str(self.tmp / "cache.json"), *extra]
        with patch.object(app, "datetime", clock), patch.object(sys, "argv", argv), \
             patch.object(app, "load_geometries", return_value={}), \
             patch.object(app, "build_support_points", return_value={r: [] for r in app.REGION_ORDER}), \
             patch.object(app, "collect_model", side_effect=api):
            return app.main()

    def test_gap_without_cache_stops_before_any_api_call_and_writes_nothing(self):
        with self.assertRaises(SystemExit) as stop:
            self.main(datetime(2026, 12, 14, 15, tzinfo=timezone.utc))
        self.assertIn("2026-12-09, 2026-12-10", str(stop.exception))
        self.assertIn("bisherige Ausblick bleibt bestehen", str(stop.exception))
        self.assertFalse(self.output.exists())

    def test_cached_run_bridges_the_gap(self):
        cached = model(app.dates_between(date(2026, 12, 9), date(2027, 1, 10)), 4.0, "2026-12-13T18:00:00Z")
        (self.tmp / "cache.json").write_text(json.dumps({"schema_version": 1, "observation_data_through": "2026-12-08",
                                                         "models": {"gefs": cached}}))
        self.assertEqual(self.main(datetime(2026, 12, 14, 15, tzinfo=timezone.utc), ["--models", "gefs"],
                                   api=RuntimeError("API nicht erreichbar")), 0)
        doc = json.loads(self.output.read_text())
        self.assertEqual(doc["models_order"], ["gefs"])
        self.assertEqual(doc["retained_models"], ["gefs"])

    def test_no_model_never_replaces_published_outlook(self):
        dates = app.dates_between(date(2026, 1, 1), date(2026, 12, 12))
        (self.tmp / "current.json").write_text(json.dumps(
            {"dates": dates, "data_through": dates[-1], "regions": {r: [5.0] * len(dates) for r in app.REGION_ORDER}}))
        previous = {"year": 2026, "month": 12, "models_order": ["gefs"], "observation_data_through": "2026-12-11"}
        (self.tmp / "previous.json").write_text(json.dumps(previous))
        with self.assertRaises(SystemExit) as stop:
            self.main(datetime(2026, 12, 14, 15, tzinfo=timezone.utc),
                      ["--previous", str(self.tmp / "previous.json"), "--models", "gefs"], api=RuntimeError("Kontingent erschöpft"))
        self.assertIn("bleibt bestehen", str(stop.exception))
        self.assertFalse(self.output.exists())
        self.assertFalse((self.tmp / "cache.json").exists())


if __name__ == "__main__":
    unittest.main()
