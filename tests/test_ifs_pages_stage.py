import tempfile
import unittest
import subprocess
import re
from pathlib import Path

from scripts import stage_ifs_weekly


class StageTests(unittest.TestCase):
    def test_arctic_html_is_copied_into_pages_artifact(self):
        # Exercise the real root-file staging loop with a minimal site.
        script = (Path(__file__).resolve().parents[1] / 'scripts/build_pages_site.sh').read_text()
        block = script.split('# Phase 2: add source-specific', 1)[0]
        root_files = re.search(r'required_root_files=\(\n(.*?)\n\)', block, re.S).group(1).split()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name in root_files:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text('stub')
            (root / 'ifs_weekly_arctic.html').write_text('Arctic map page')
            # The root staging loop also validates the public WZ payload.
            # Unlike ordinary JS stubs, its JSON and HTML must be genuine.
            repo = Path(__file__).resolve().parents[1]
            for name in ('wz_tipps_2026.json', 'wz_tippspiel.html'):
                (root / name).write_bytes((repo / name).read_bytes())
            (root / 'index.html').write_text('<a href="wz_tippspiel.html">WZ</a>')
            (root / 'weisse_weihnachten.json').write_text('{"stations":[]}')
            run = subprocess.run(['bash', '-c', block], cwd=root, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            for name in ('wz_tipps_2026.json', 'wz_tippspiel.html'):
                self.assertEqual((root / '_site' / name).read_bytes(), (repo / name).read_bytes())
            self.assertEqual((root / '_site/weisse_weihnachten.json').read_text(), '{"stations":[]}')
            self.assertTrue((root / '_site/ifs_weekly_arctic.html').is_file(),
                            'Arctic page must be included in the public artifact')
            for module in ('core', 'uebersicht', 'gebietsmittel', 'extreme', 'stationen-kenntage', 'stationen-auswertungen', 'schnee', 'export-karten-vergleich', 'stationsprofil', 'hyras', 'aktuell', 'hyras-tmin'):
                self.assertEqual((root / f'_site/js/{module}.js').read_text(), 'stub')
            self.assertEqual((root / '_site/era5_stratosphere.js').read_text(), 'stub')

    def test_nav_link_only_once_in_desktop_and_mobile(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'index.html').write_text('<a class="tab-button" data-sub="7-Tage-Abweichung" data-nav-group="forecast" href="gfs_weekly_europe.html">GFS</a>')
            (root / 'mobile_navigation.js').write_text('[ ["gfs_weekly_europe.html","GFS · 7-Tage-Temperaturanomalie"] ]')
            stage_ifs_weekly.add_navigation(root)
            stage_ifs_weekly.add_navigation(root)
            for file in ('index.html', 'mobile_navigation.js'):
                self.assertEqual((root / file).read_text().count('ifs_weekly_europe.html'), 1)
            # Desktop: Hauptzeile + graue Zusatzzeile; mobil: ganzes Label.
            self.assertIn('data-sub="7-Tage-Temperaturanomalie" data-nav-group="forecast" href="ifs_weekly_europe.html">ECMWF IFS</a>',
                          (root / 'index.html').read_text())
            self.assertIn('["ifs_weekly_europe.html","ECMWF IFS · 7-Tage-Temperaturanomalie"]',
                          (root / 'mobile_navigation.js').read_text())

    def test_missing_data_fails_before_publishing(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with self.assertRaises(FileNotFoundError):
                stage_ifs_weekly.validate(root)


if __name__ == '__main__':
    unittest.main()
