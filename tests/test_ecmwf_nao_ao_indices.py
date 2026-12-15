"""Pure arithmetic and missing-data safeguards for independent IFS ENS EOF indices."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from scripts.update_ecmwf_nao_ao_indices import (
    REFERENCE,baseline_for_date,build,latest_complete_run,percentile,precompute,project,summarize,
)


class Requested(Exception):
    """Raised by the fake client instead of downloading; carries the requested run date."""


class FakeClient:
    def __init__(self,latest):
        self._latest=latest
        self.latest_calls=[]

    def latest(self,**kwargs):
        self.latest_calls.append(kwargs)
        if isinstance(self._latest,Exception):raise self._latest
        return self._latest

    def retrieve(self,**kwargs):
        raise Requested(kwargs["date"])


class EOFIndexTest(unittest.TestCase):
    def test_percentiles(self):
        self.assertEqual(percentile([0.,10.],.1),1)
        self.assertEqual(percentile([0.,10.],.9),9)

    def test_reference_daily_calendar_interpolation(self):
        c=np.arange(12,dtype=float).reshape(12,1,1)
        self.assertAlmostEqual(baseline_for_date(c,date(2026,1,15))[0,0],0)
        self.assertAlmostEqual(baseline_for_date(c,date(2026,2,15))[0,0],1)
        self.assertAlmostEqual(baseline_for_date(c,date(2026,1,30))[0,0],15/31)
        self.assertAlmostEqual(baseline_for_date(c,date(2026,12,15))[0,0],11)
        self.assertLess(baseline_for_date(c,date(2026,12,31))[0,0],11)

    def test_projection_uses_physical_height_anomaly(self):
        reference={"name":"ao",
            "climate":np.zeros((12,2,2)),
            "basis":np.array([.5,.5,.5,.5]),"slope":.1,"intercept":0}
        raw=np.array([[20.,10.],[10.,20.]])
        self.assertAlmostEqual(project(raw,reference,date(2026,11,13)),3.)
        with self.assertRaises(RuntimeError):
            project(raw*100,reference,date(2026,11,13))

    def test_full_50_members_probabilities_and_dates(self):
        raw=[{member:(member-25)/20 for member in range(1,51)} for _ in range(16)]
        result=summarize(raw,date(2026,11,12))
        self.assertEqual(result["member_count"],[50]*16)
        self.assertEqual(result["valid_dates"][-1],"2026-11-27")
        self.assertEqual(len(result["members"]),50)
        self.assertEqual(result["probability"]["negative"][0],48.0)
        self.assertEqual(result["probability"]["positive"][0],52.0)
        self.assertEqual(result["probability"]["strong_negative"][0],10.0)
        self.assertEqual(result["probability"]["strong_positive"][0],12.0)

    def test_missing_ensemble_member_not_fabricated(self):
        raw=[{member:1. for member in range(1,51)} for _ in range(16)]
        del raw[0][13]
        with self.assertRaises(RuntimeError):
            summarize(raw,date(2026,11,12))


class RunSelectionTest(unittest.TestCase):
    """December 2026: the 09:17 UTC schedule started at 00:02-02:35 UTC and asked for the new day's run (404)."""

    def setUp(self):
        self.today=datetime.now(timezone.utc).date()
        self.output=Path(tempfile.mkdtemp())/"ecmwf_indices.json"

    def publish(self,day):
        self.output.write_text(json.dumps({"run_utc":day.isoformat()+"T00:00:00Z"}),encoding="utf-8")

    def test_asks_only_for_complete_00utc_runs(self):
        client=FakeClient(datetime(2026,12,14))
        self.assertEqual(latest_complete_run(client),date(2026,12,14))
        self.assertEqual(client.latest_calls[0]["time"],0)
        self.assertEqual(client.latest_calls[0]["step"],360)
        self.assertEqual((client.latest_calls[0]["stream"],client.latest_calls[0]["type"]),("enfo","pf"))
        with self.assertRaises(RuntimeError):
            latest_complete_run(FakeClient(ValueError("Cannot establish latest date")))

    @unittest.skipUnless(REFERENCE.is_file(),"EOF reference missing")
    def test_after_midnight_takes_yesterdays_complete_run(self):
        yesterday=self.today-timedelta(days=1)
        self.publish(self.today-timedelta(days=6))
        with self.assertRaises(Requested) as requested:
            build(output=self.output,client=FakeClient(datetime.combine(yesterday,datetime.min.time())))
        self.assertEqual(str(requested.exception),yesterday.strftime("%Y%m%d"))

    @unittest.skipUnless(REFERENCE.is_file(),"EOF reference missing")
    def test_same_or_older_run_is_neither_recomputed_nor_published(self):
        yesterday=self.today-timedelta(days=1)
        for published in (yesterday,self.today):
            self.publish(published)
            before=self.output.read_text(encoding="utf-8")
            self.assertIsNone(build(output=self.output,client=FakeClient(datetime.combine(yesterday,datetime.min.time()))))
            self.assertEqual(self.output.read_text(encoding="utf-8"),before)

    @unittest.skipUnless(REFERENCE.is_file(),"EOF reference missing")
    def test_explicit_run_date_still_wins(self):
        day=self.today-timedelta(days=2)
        with self.assertRaises(Requested) as requested:
            build(output=self.output,run=day,client=FakeClient(AssertionError("no probe for explicit runs")))
        self.assertEqual(str(requested.exception),day.strftime("%Y%m%d"))


if __name__=="__main__":
    unittest.main()
