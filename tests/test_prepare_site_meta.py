"""Startseiten-Vorbefüllung, Vorschau-Tags und Sitemap (tools/prepare_site_meta.py)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import prepare_site_meta as psm  # noqa: E402

STATUS = {
    "updated_at": "2026-07-01T22:05:00+00:00",
    "monthly": {"latest_complete_month": "2026-06", "area_count": 17},
    "daily": {"latest_date": "2026-07-01"},
    "station_records": {"data_through": "2026-06-30"},
}
INDEX = """<!DOCTYPE html><html lang="de"><head><meta charset="UTF-8"><title>Climate Dashboard Deutschland</title>
<meta name="description" content="Klimadaten &amp; mehr">
</head><body>
<div id="dataStatus" class="data-status">Datenstand wird geladen …</div>
<div id="overviewTimestamp" class="overview-timestamp">Datenstand wird geladen …</div>
<span id="overviewDotMonthly" class="overview-source-dot"></span><span id="overviewStatusMonthly">wird geprüft</span>
<span id="overviewDotDaily" class="overview-source-dot"></span><span id="overviewStatusDaily">wird geprüft</span>
<span id="overviewDotStations" class="overview-source-dot"></span><span id="overviewStatusStations">wird geprüft</span>
</body></html>"""


class StatusFormatting(unittest.TestCase):
    def test_texts_match_dashboard_formatting(self):
        t = psm.status_texts(STATUS)
        self.assertEqual(t["overviewTimestamp"], "Datenstand: 02.07.26, 00:05")   # Sommerzeit, Datumswechsel
        self.assertEqual(t["overviewStatusMonthly"], "bis 06/2026")
        self.assertEqual(t["overviewStatusDaily"], "bis 1.7.2026")
        self.assertEqual(t["overviewStatusStations"], "bis 30.6.2026")
        self.assertEqual(t["dataStatus"], "Tagesdaten bis 1.7.2026 · Monatsdaten bis 06/2026 · 17 Gebiete · "
                                          "Stationsrekorde bis 30.6.2026 · zuletzt geprüft 02.07.26, 00:05")

    @unittest.skipUnless(shutil.which("node"), "node fehlt")
    def test_same_as_browser_locale_formatting(self):
        js = ('const s=JSON.parse(process.argv[1]);'
              'console.log(JSON.stringify([new Date(s.daily.latest_date+"T12:00:00").toLocaleDateString("de-DE"),'
              'new Date(s.updated_at).toLocaleString("de-DE",{timeZone:"Europe/Berlin",dateStyle:"short",timeStyle:"short"})]))')
        out = json.loads(subprocess.run(["node", "-e", js, json.dumps(STATUS)], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(out, [psm.de_date(STATUS["daily"]["latest_date"]), psm.de_short_datetime(STATUS["updated_at"])])


class SiteMeta(unittest.TestCase):
    def test_prefill_tags_and_sitemap(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "index.html").write_text(INDEX, encoding="utf-8")
            (root / "update_status.json").write_text(json.dumps(STATUS), encoding="utf-8")
            (root / "meereis.html").write_text("<html><head><title>Meereis &amp; mehr</title></head><body></body></html>")
            (root / psm.PREVIEW).write_bytes(b"\x89PNG")
            (root / "favicon.png").write_bytes(b"\x89PNG")
            (root / "mosmix.html").write_text('<html><head><title>M</title><link rel="icon" type="image/png" href="./favicon.png?v=1"></head></html>')
            r = psm.run(root, today="2026-12-15")
            idx = (root / "index.html").read_text(encoding="utf-8")
            self.assertIn('id="overviewTimestamp" class="overview-timestamp">Datenstand: 02.07.26, 00:05<', idx)
            self.assertIn('id="overviewDotDaily" class="overview-source-dot ok"', idx)
            self.assertNotIn("wird geprüft", idx)
            self.assertIn('<meta property="og:url" content="https://marcelherber.github.io/climate-dashboard/">', idx)
            self.assertIn('<meta property="og:description" content="Klimadaten &amp; mehr">', idx)
            other = (root / "meereis.html").read_text(encoding="utf-8")
            self.assertIn('<meta property="og:title" content="Meereis &amp; mehr">', other)
            self.assertIn('<meta name="description"', other)          # Fallback ergänzt
            self.assertEqual(r["tagged"], 3)
            # Favicon: ergänzt, wo es fehlt; vorhandene Verweise bleiben unverändert
            self.assertEqual(r["icons"], 2)
            self.assertIn(psm.ICON_TAG, other)
            self.assertEqual((root / "mosmix.html").read_text().count('rel="icon"'), 1)
            again = psm.run(root, today="2026-12-15")
            for page in root.glob("*.html"):
                self.assertEqual(page.read_text().count('src="export_source.js"'), 1)
            self.assertEqual((again["tagged"], again["icons"]), (0, 0))   # idempotent
            sitemap = (root / "sitemap.xml").read_text()
            self.assertIn("<loc>https://marcelherber.github.io/climate-dashboard/meereis.html</loc>", sitemap)
            self.assertEqual(sitemap.count("<url>"), 3)

    def test_every_source_page_has_a_description(self):
        missing = [p.name for p in sorted(ROOT.glob("*.html")) if '<meta name="description"' not in p.read_text(encoding="utf-8")]
        self.assertEqual(missing, [])

    def test_build_includes_preview_and_favicon(self):
        build = (ROOT / "scripts/build_pages_site.sh").read_text()
        for name in ("social-preview.png", "favicon.png", "tools/prepare_site_meta.py"):
            self.assertIn(name, build)
        self.assertTrue((ROOT / "social-preview.png").read_bytes().startswith(b"\x89PNG"))


if __name__ == "__main__":
    unittest.main()
