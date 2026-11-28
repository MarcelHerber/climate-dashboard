"""Tests for the generated Pages mobile navigation across all root HTML files."""
from __future__ import annotations
import importlib.util
import tempfile
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location("mobile_inject",ROOT/"scripts/inject_mobile_navigation.py")
MODULE=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class MobileNavigationBuildTests(unittest.TestCase):
    def test_inject_head_and_body_once(self):
        raw='<!doctype html><html><head><meta name="viewport" content="width=device-width"></head><body><main><h1>Klima</h1></main></body></html>'
        first=MODULE.inject(raw)
        second=MODULE.inject(first)
        self.assertEqual(first,second)
        for asset in ("mobile_navigation.css","mobile_navigation.js","mobile_content.css","mobile_content.js"):
            self.assertEqual(first.count(asset),1,asset)
            closing="</head>" if asset.endswith(".css") else "</body>"
            self.assertLess(first.index(asset),first.index(closing))
        self.assertIn("<main><h1>Klima</h1></main>",first)

    def test_case_insensitive_html_and_missing_tags_rejected(self):
        page='<HTML><HEAD><title>Test</title></HEAD><BODY><p>Test</p></BODY></HTML>'
        result=MODULE.inject(page)
        for asset in ("mobile_navigation.css","mobile_navigation.js","mobile_content.css","mobile_content.js"):
            self.assertEqual(result.count(asset),1,asset)
        for broken in ("<html><body>no head</body></html>","<html><head></head><body>no close"):
            with self.assertRaises(ValueError):MODULE.inject(broken)

    def test_deploy_every_root_html_including_subpages_and_not_other_folders(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder)
            (base/"mobile_navigation.js").write_text("/* asset */",encoding="utf-8")
            (base/"mobile_navigation.css").write_text("/* asset */",encoding="utf-8")
            (base/"mobile_content.js").write_text("/* asset */",encoding="utf-8")
            (base/"mobile_content.css").write_text("/* asset */",encoding="utf-8")
            original='<html><head></head><body><header>Navigation</header><main>Data</main></body></html>'
            for name in ("index.html","stratosphaere.html","weltweite_isobaren.html"):
                (base/name).write_text(original,encoding="utf-8")
            nested=base/"other";nested.mkdir()
            (nested/"internal.html").write_text(original,encoding="utf-8")
            result=MODULE.deploy(base)
            self.assertEqual(result,sorted(["index.html","stratosphaere.html","weltweite_isobaren.html"]))
            self.assertIn("mobile_navigation.js",(base/"stratosphaere.html").read_text(encoding="utf-8"))
            self.assertIn("mobile_content.js",(base/"stratosphaere.html").read_text(encoding="utf-8"))
            self.assertNotIn("mobile_navigation.js",(nested/"internal.html").read_text(encoding="utf-8"))
            home=(base/"index.html").read_text(encoding="utf-8")
            self.assertNotIn('cdSatelliteShortcut',home)
            self.assertNotIn('Satellitenbilder öffnen',home)
            self.assertIn('<header>Navigation</header><main>Data</main>',home)
            self.assertNotIn("cdSatelliteShortcut",(base/"stratosphaere.html").read_text(encoding="utf-8"))
            self.assertNotIn("cdSatelliteShortcut",(base/"weltweite_isobaren.html").read_text(encoding="utf-8"))
            self.assertEqual(MODULE.deploy(base),result)
            self.assertEqual((base/"index.html").read_text(encoding="utf-8"),home)

    def test_dashboard_links_are_in_forecast_menu_without_header_artifacts(self):
        source=(ROOT/"index.html").read_text(encoding="utf-8")
        page=MODULE.inject(source)
        menu=page.split('<div class="nav-dropdown" data-nav-group="forecast">',1)[1].split('</nav>',1)[0]
        for href in ('gfs_f003_europe.html','gfs_weekly_europe.html','satelliten.html'):
            link=f'data-nav-group="forecast" href="{href}"'
            self.assertEqual(page.count(link),1)
            self.assertIn(link,menu)
        self.assertNotIn('cdSatelliteShortcut',page)
        self.assertNotIn('gfs-f003-entry',page)
        self.assertNotIn('</header>\\n',page)

    def test_no_partial_publish_if_one_html_malformed(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder)
            (base/"mobile_navigation.js").write_text("x",encoding="utf-8")
            (base/"mobile_navigation.css").write_text("x",encoding="utf-8")
            (base/"mobile_content.js").write_text("x",encoding="utf-8")
            (base/"mobile_content.css").write_text("x",encoding="utf-8")
            good="<html><head></head><body>OK</body></html>"
            (base/"index.html").write_text(good,encoding="utf-8")
            (base/"broken.html").write_text("<body>broken",encoding="utf-8")
            with self.assertRaises(ValueError):MODULE.deploy(base)
            self.assertEqual((base/"index.html").read_text(encoding="utf-8"),good)


if __name__=="__main__":
    unittest.main()
