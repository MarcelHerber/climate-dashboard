"""Offline smoke tests for the actual files downloaded by Chromium."""
import os
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


class ImageCredit(unittest.TestCase):
    def test_downloads(self):
        try:
            from playwright.sync_api import sync_playwright
            from PIL import Image
        except ImportError as exc:
            self.skipTest(str(exc))
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            if not os.getenv("CHROMIUM_PATH") and not Path(pw.chromium.executable_path).exists():
                self.skipTest("Chromium is not installed")
            browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            page = browser.new_page()
            page.set_default_timeout(5000)
            page.route("https://dashboard.test/", lambda r: r.fulfill(
                content_type="text/html", body='<a id="link" download="map.png" href="/map.png">Bild</a>'))
            page.goto("https://dashboard.test/")
            page.add_script_tag(path=str(ROOT / "export_source.js"))
            page.add_script_tag(path=str(ROOT / "satellite_film_export.js"))
            page.evaluate("""() => {
              const c = document.createElement('canvas');
              c.width=1200; c.height=700;
              const g=c.getContext('2d');
              g.fillStyle='red'; g.fillRect(0,0,600,700);
              window.testCanvas=c;
            }""")

            def download(name, action):
                with page.expect_download() as info:
                    page.evaluate(action)
                self.assertEqual(info.value.suggested_filename, name)
                path = Path(tmp)/name
                info.value.save_as(path)
                return path

            page.route("https://dashboard.test/map.png", lambda r: r.fulfill(
                path=str(ROOT / "social-preview.png"), content_type="image/png"))
            with page.expect_download() as info:
                page.click("#link")
            with Image.open(info.value.path()) as im:
                self.assertEqual(im.width,1200)
                self.assertGreater(im.height,630)
            for ext, mime in [('png','png'),('jpg','jpeg'),('webp','webp')]:
                path = download('test.'+ext, """() => {
                  const a=document.createElement('a');
                  a.href=testCanvas.toDataURL('image/%s');a.download='test.%s';a.click();
                }""" % (mime,ext))
                with Image.open(path) as im:
                    self.assertEqual(im.width,1200)
                    self.assertGreater(im.height,700)
                    self.assertGreater(im.getpixel((1,690))[0],240)
                    if ext=='png':
                        self.assertEqual(im.getpixel((800,600))[3],0)
                    self.assertLess(im.crop((0,700,1200,im.height)).convert('L').getextrema()[0],140)
            path = download("4k.png", """async () => {
              testCanvas.width=3840; testCanvas.height=2160;
              const blob=await new Promise(r=>testCanvas.toBlob(r));
              const a=document.querySelector('a');
              a.href=URL.createObjectURL(blob);a.download='4k.png';a.click();
              URL.revokeObjectURL(a.href);
            }""")
            with Image.open(path) as im:
                self.assertEqual(im.size,(3840,2160))
                self.assertLess(im.crop((0,2060,3840,2160)).convert('L').getextrema()[0],140)
            path = download('chart.svg', """() => {
              const a=document.createElement('a');
              a.href=URL.createObjectURL(new Blob(['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200"><text>DWD</text></svg>'],{type:'image/svg+xml'}));
              a.download='chart.svg';a.click();URL.revokeObjectURL(a.href);
            }""")
            svg=ET.parse(path).getroot()
            self.assertIn("DWD", "".join(svg.itertext()))
            self.assertIn("Quelle: marcelherber.github.io/climate-dashboard/", "".join(svg.itertext()))
            self.assertTrue(svg.find("{*}a").get("href").startswith("https://"))
            path=download("film.gif", """async () => {
              const frames=[0,1].map(i=>({img:testCanvas,time:new Date(i*3600000).toISOString()}));
              const result=await SatelliteFilmExport.exportGIF({frames,width:320});
              const a=document.createElement("a");
              a.download="film.gif";a.href=URL.createObjectURL(result.blob);a.click();
            }""")
            with Image.open(path) as im:
                self.assertEqual(im.n_frames,2)
                for i in range(2):
                    im.seek(i)
                    self.assertGreater(im.height,256)
                    self.assertLess(im.crop((0,256,320,im.height)).convert("L").getextrema()[0],160)
            for ext in ["pdf","csv","mp4"]:
                path=download("test."+ext, """() => {
                  const a=document.createElement("a");
                  a.download="test.%s";a.href=URL.createObjectURL(new Blob(["unchanged"]));a.click();
                }""" % ext)
                self.assertEqual(path.read_bytes(),b"unchanged")
            browser.close()


if __name__ == "__main__":
    unittest.main()
