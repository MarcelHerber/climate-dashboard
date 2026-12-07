"""Offline tests: probe outputs are validated one file at a time and never block each other."""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import validate_synoptic_probe_outputs as probes  # noqa: E402
import watch_world_synoptic_sources as world_watch  # noqa: E402


def world_doc() -> dict:
    sources = [{"id": id, "sync_ready": False,
                "status": "manual_review_required" if id in world_watch.REVIEW_ONLY else "source_html_available"}
               for id in world_watch.SOURCES]
    return {"schema_version": 1, "source_count": len(sources), "sources": sources,
            "no_image_copied": True, "no_automatic_chart_publication": True}


def valid_docs() -> dict[str, dict]:
    return {
        "imo_probe.json": {"schema_version": 1, "ready_for_automated_chart_ingestion": False,
                           "provider_terms": "https://en.vedur.is/about-imo/terms"},
        "rhmz_probe.json": {"schema_version": 1, "only_external_links": True, "no_images_persisted": True,
                            "records": [{"image_reuse_permitted": False}] * 6},
        "cyprus_wrf_probe.json": {"schema_version": 1, "no_images_persisted": True,
                                  "ready_for_automatic_image_reuse": False,
                                  "reports": [{"run_hour_utc": h, "ready_for_image_reuse": False} for h in ("00", "12")]},
        "worldwide_source_watch.json": world_doc(),
        "russia_kazakhstan_probe.json": {
            "schema_version": 1, "no_images_persisted": True, "ready_for_automatic_image_reuse": False,
            "russia": {"records": [{"slot_utc": s, "image_reuse_permitted": False} for s in ("00", "06", "12", "18")]},
            "kazakhstan": {"chart_image_utc_verified": False}},
        "europe_viewer_probe.json": {"schema_version": 1, "no_auto_ingestion": True,
                                     "sources": [{"ready_for_automatic_charts": False}] * 19},
        "europe_source_audit.json": {"schema_version": 1, "no_live_check": True,
                                     "providers": [{"reproduction_ready": False}]},
        "chmi_probe.json": {"schema_version": 1, "provider": "ČHMÚ", "state": "unavailable", "verified_utc_charts": 0},
    }


class ProbeOutputValidationTests(unittest.TestCase):
    def run_main(self, docs: dict[str, object], raw: dict[str, str] | None = None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "data" / "synoptic_charts"
            root.mkdir(parents=True)
            for name, doc in docs.items():
                (root / name).write_text(json.dumps(doc), encoding="utf-8")
            for name, text in (raw or {}).items():
                (root / name).write_text(text, encoding="utf-8")
            listing = Path(tmp) / "valid.txt"
            with redirect_stdout(io.StringIO()) as log:
                code = probes.main(["--root", str(root), "--valid-list", str(listing)])
            names = [Path(line).name for line in listing.read_text(encoding="utf-8").splitlines()]
            return code, names, log.getvalue()

    def test_all_valid_outputs_are_listed(self):
        code, names, log = self.run_main(valid_docs())
        self.assertEqual(code, 0)
        self.assertEqual(sorted(names), sorted(probes.CHECKS))
        self.assertNotIn("::warning", log)

    def test_one_broken_probe_does_not_affect_the_others(self):
        docs = valid_docs()
        docs["rhmz_probe.json"]["records"] = docs["rhmz_probe.json"]["records"][:5]
        code, names, log = self.run_main(docs)
        self.assertEqual(code, 1)
        self.assertNotIn("rhmz_probe.json", names)
        self.assertEqual(len(names), len(probes.CHECKS) - 1)
        self.assertIn("::warning title=Synoptic probe output::rhmz_probe.json not published", log)
        self.assertIn("5 records instead of 6", log)

    def test_world_watch_must_match_configured_sources(self):
        docs = valid_docs()
        docs["worldwide_source_watch.json"]["sources"] = docs["worldwide_source_watch.json"]["sources"][:9]
        docs["worldwide_source_watch.json"]["source_count"] = 9
        code, names, log = self.run_main(docs)
        self.assertEqual(code, 1)
        self.assertNotIn("worldwide_source_watch.json", names)
        self.assertIn(f"source_count 9, 9 entries, {len(world_watch.SOURCES)} configured", log)

    def test_requested_review_only_provider_is_rejected(self):
        docs = valid_docs()
        entry = next(x for x in docs["worldwide_source_watch.json"]["sources"] if x["id"] in world_watch.REVIEW_ONLY)
        entry["status"] = "source_html_available"
        _, names, log = self.run_main(docs)
        self.assertNotIn("worldwide_source_watch.json", names)
        self.assertIn("review-only provider was requested", log)

    def test_missing_and_malformed_files_are_reported(self):
        docs = valid_docs()
        del docs["imo_probe.json"]
        del docs["chmi_probe.json"]
        code, names, log = self.run_main(docs, raw={"chmi_probe.json": "{not json"})
        self.assertEqual(code, 1)
        self.assertNotIn("imo_probe.json", names)
        self.assertNotIn("chmi_probe.json", names)
        self.assertIn("imo_probe.json not published (previous version stays on main): file missing", log)
        self.assertIn("chmi_probe.json not published", log)
        self.assertIn("JSONDecodeError", log)

    def test_default_root_lists_repository_relative_paths_for_publication(self):
        cwd = Path.cwd()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "data" / "synoptic_charts"
            root.mkdir(parents=True)
            for name, doc in valid_docs().items():
                (root / name).write_text(json.dumps(doc), encoding="utf-8")
            try:
                import os
                os.chdir(tmp)
                with redirect_stdout(io.StringIO()):
                    code = probes.main(["--valid-list", "valid.txt"])
                lines = Path("valid.txt").read_text(encoding="utf-8").splitlines()
            finally:
                os.chdir(cwd)
        self.assertEqual(code, 0)
        self.assertTrue(lines)
        self.assertTrue(all(line.startswith("data/synoptic_charts/") and line.endswith(".json") for line in lines))


if __name__ == "__main__":
    unittest.main()
