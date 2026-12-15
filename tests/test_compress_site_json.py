"""Vorkomprimierung großer JSON-Archive im Pages-Artefakt (tools/compress_site_json.py)."""
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import compress_site_json as csj  # noqa: E402


class CompressSiteJson(unittest.TestCase):
    def make_site(self, root: Path):
        (root / "data" / "mosmix").mkdir(parents=True)
        (root / "data" / "mosmix" / "a.json").write_text(json.dumps({"v": list(range(5000))}))
        (root / "data" / "mosmix" / "sub").mkdir()
        (root / "data" / "mosmix" / "sub" / "b.json").write_text('{"x":1}')
        (root / "data" / "mosmix" / "chart.png").write_bytes(b"\x89PNG")
        (root / "data" / "dwd_decade_records.json").write_text(json.dumps({"r": ["x" * 40] * 20000}))
        (root / "data" / "dwd_small.json").write_text('{"tiny":true}')
        (root / "data" / "satellite_wms_times.json").write_text('{"times":[]}')
        (root / "data.json").write_text(json.dumps({"root": list(range(100000))}))
        (root / "index.html").write_text('<!doctype html>\n<html><head>\n<meta charset="UTF-8">\n<script src="a.js"></script></head><body></body></html>')
        (root / "plain.html").write_text("<html><head><title>x</title></head></html>")

    def test_compresses_selected_files_and_injects_loader(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.make_site(root)
            stats = csj.run(root)
            # whole directory (any size), recursively; non-JSON untouched
            self.assertFalse((root / "data/mosmix/a.json").exists())
            self.assertEqual(json.loads(gzip.decompress((root / "data/mosmix/a.json.gz").read_bytes()))["v"][-1], 4999)
            self.assertTrue((root / "data/mosmix/sub/b.json.gz").is_file())
            self.assertTrue((root / "data/mosmix/chart.png").is_file())
            # big single archive yes, small one and monitored status file no, root files never
            self.assertTrue((root / "data/dwd_decade_records.json.gz").is_file())
            self.assertTrue((root / "data/dwd_small.json").is_file())
            self.assertTrue((root / "data/satellite_wms_times.json").is_file())
            self.assertTrue((root / "data.json").is_file())
            self.assertEqual(stats["single"], ["data/dwd_decade_records.json"])
            self.assertIn("data/mosmix", stats["dirs"])
            # loader with exact config, injected first in <head> of every page
            loader = (root / csj.LOADER_NAME).read_text()
            self.assertIn('"files":["data/dwd_decade_records.json"]', loader)
            html = (root / "index.html").read_text()
            self.assertLess(html.index(csj.LOADER_NAME), html.index("a.js"))
            self.assertIn(csj.LOADER_NAME, (root / "plain.html").read_text())
            # deterministic output and idempotent second run
            first = (root / "data/mosmix/a.json.gz").read_bytes()
            csj.run(root)
            self.assertEqual(first, (root / "data/mosmix/a.json.gz").read_bytes())
            self.assertEqual((root / "index.html").read_text().count(csj.LOADER_NAME), 1)

    def test_monitored_and_external_files_are_not_in_rules(self):
        # Files read directly from the live site by workflows / the alpenwetter worker
        for path in ("data.json", "synop_preliminary/index.json", "data/satellite_wms_times.json", "data/nao_ao_forecast/latest.json",
                     "data/nao_ao_forecast/ecmwf_indices.json"):
            self.assertFalse(any(path.startswith(d + "/") for d in csj.GZIP_DIRS), path)

    def test_build_script_runs_compression_before_versioning(self):
        build = (ROOT / "scripts/build_pages_site.sh").read_text()
        self.assertLess(build.index("tools/compress_site_json.py"), build.index("tools/version_assets.py --root _site"))


if __name__ == "__main__":
    unittest.main()
