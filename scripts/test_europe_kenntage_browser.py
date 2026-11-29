"""Browser integration test against the real, restored European station export."""
import gzip
import json
import re
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"kenntage-browser-report"
OUT.mkdir(exist_ok=True)

def gz(path):
    with gzip.open(ROOT/"europe_anomaly"/path,"rt",encoding="utf-8") as f:
        return json.load(f)

index=json.loads((ROOT/"europe_anomaly/index.json").read_text())
hist=gz(index["kenntage"]["history"])
current=gz(index["kenntage"]["current"])
stations=gz("stations.json.gz")
f={name:i for i,name in enumerate(stations["fields"])}
ki=hist["indicators"].index("frost")
year=2020 if index["year"]>2020 else index["year"]-1

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

server=ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/europa_kenntage.html"
errors=[]
try:
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for width,height,scheme in [(1440,1000,"light"),(390,844,"dark")]:
            context=browser.new_context(viewport={"width":width,"height":height},color_scheme=scheme,accept_downloads=True)
            page=context.new_page()
            page.on("pageerror",lambda e: errors.append(str(e)))
            page.route("https://**/*",lambda route:route.abort())
            page.goto(url,wait_until="domcontentloaded",timeout=60000)
            expect(page.locator("#ktStations button").first).to_be_visible(timeout=120000)
            expect(page.locator("#ktMapYear")).to_be_visible()
            page.locator("#ktMapYear").select_option(str(year))
            expect(page.locator("#ktTitle")).to_contain_text(f"{year}-01-01",timeout=120000)
            expect(page.locator("#ktStations button").first).to_be_visible(timeout=120000)
            # Select a real station with a long historical series and sufficient coverage.
            ids=page.locator("#ktStations button").evaluate_all("(a)=>a.map(x=>+x.dataset.st)")
            sid=next((i for i in ids if str(i) in hist["stations"] and hist["stations"][str(i)]["y0"]<=1991),ids[0])
            entry=hist["stations"][str(sid)]
            expected=entry["c"][ki][year-entry["y0"]]
            row=page.locator(f'#ktStations tr:has(button[data-st="{sid}"])')
            assert int(row.locator("td").nth(3).inner_text())==expected
            page.locator(f'#ktStations button[data-st="{sid}"]').click()
            expect(page.locator("#ktChartBox svg")).to_be_visible(timeout=120000)
            expect(page.locator("#ktChart")).to_have_value("years")
            expect(page.locator("#ktChart option[value=course]")).to_be_disabled()
            expect(page.locator("#ktChartDownloads")).to_be_visible()
            page.locator("#ktClimateRef").select_option("all")
            expect(page.locator("#ktChartBox svg")).to_be_visible()
            page.locator("#ktTrend").uncheck()
            page.locator("#ktTrend").check()
            expect(page.locator("#ktChartBox svg")).to_be_visible()
            page.locator("#ktChartTableBox summary").click()
            yrow=page.locator(f'#ktChartTable tr:has(th:text-is("{year}"))')
            assert int(yrow.locator("td").first.inner_text())==expected
            page.locator("#ktChartTableBox summary").click()
            page.locator("#ktStation").screenshot(path=str(OUT/f"jahresbalken-{width}.png"))
            for button,ext in [("ktChartPng","png"),("ktChartPdf","pdf"),("ktChartSvg","svg"),("ktChartCsv","csv")]:
                with page.expect_download(timeout=60000) as download:
                    page.locator("#"+button).click()
                d=download.value
                dest=OUT/f"kenntage-{width}.{ext}"
                d.save_as(dest)
                assert dest.stat().st_size>100
                if ext=="pdf":
                    pdf=PdfReader(dest)
                    assert len(pdf.pages)==1
                    pg=pdf.pages[0]
                    assert not pg.images, "PDF contains raster images instead of vector shapes"
                    assert b" l" in pg.get_contents().get_data() or b" re" in pg.get_contents().get_data()
                elif ext=="png": assert dest.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
                elif ext=="svg": assert "<svg" in dest.read_text() and "<rect" in dest.read_text()
                elif ext=="csv": assert str(year) in dest.read_text(encoding="utf-8-sig")
            page.locator("#ktMapYear").select_option(str(index["year"]))
            expect(page.locator("#ktTitle")).to_contain_text(str(index["year"])+"-",timeout=120000)
            expect(page.locator("#ktStations button").first).to_be_visible(timeout=120000)
            page.locator("#ktStations button").first.click()
            page.locator("#ktChart").select_option("course")
            expect(page.locator("#ktChartBox svg")).to_be_visible(timeout=120000)
            page.locator("#ktChart").select_option("cum")
            expect(page.locator("#ktChartBox svg")).to_be_visible(timeout=120000)
            page.locator("#ktStation").screenshot(path=str(OUT/f"jahresverlauf-{width}.png"))
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"),"Horizontal overflow"
            context.close()
            print(f"PASS {width}px {scheme}: real annual map/count, station chart, 4 exports, current daily and cumulative chart")
        browser.close()
    assert not errors,errors
finally:
    server.shutdown()
