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


# ---- Länderansicht: gegen die echten Länderdateien des Exports, unabhängig in Python nachgezählt
HOT=("tx_max","x",300)          # Heißer Tag: mindestens eine Station Tmax >= 30,0 °C (Zehntelgrad)
def dim(y): return 366 if y%4==0 and (y%100 or y%400==0) else 365
def country_rows(meta,cur,cc,through_day):
    e=meta["countries"][cc]; c=cdir+f"{cc}.{HOT[0]}.json.gz"
    years=gz(c)["years"]; rows=[]
    for i,vals in enumerate(years):
        v=[x for x in vals if x is not None]
        rows.append((e["y0"]+i,sum(1 for x in v if x>=HOT[2]),len(v),e["n"+HOT[1]][i],e["g"+HOT[1]][i]))
    if cc in cur["countries"]:
        k=cur["countries"][cc]; v=[x for x in k[HOT[0]] if x is not None]
        rows.append((index["year"],sum(1 for x in v if x>=HOT[2]),len(v),k["n"+HOT[1]],k["g"+HOT[1]]))
    return rows

def table_of(page):
    return page.evaluate("()=>[...document.querySelectorAll('#ktcChartTable tbody tr')].map(r=>[...r.children].map(c=>c.textContent))")

def check_countries(browser):
    """Country panel on the real export. Missing/failed country block is reported explicitly (never silently skipped)."""
    kt=index.get("kenntage") or {}
    context=browser.new_context(viewport={"width":1440,"height":1000},accept_downloads=True)
    page=context.new_page()
    page.on("pageerror",lambda e: errors.append(str(e)))
    page.route("https://**/*",lambda route:route.abort())
    page.goto(url,wait_until="domcontentloaded",timeout=60000)
    expect(page.locator("#ktStations button").first).to_be_visible(timeout=120000)
    page.wait_for_function("()=>!/wird geladen|Länderdaten werden/.test(document.getElementById('ktcChartNote').textContent)",timeout=120000)
    note=page.locator("#ktcChartNote").inner_text()
    if not kt.get("countries"):
        expect(page.locator("#ktcChartBox svg")).to_have_count(0)
        if kt.get("countries_error"):
            assert "Grund laut Export" in note and kt["countries_error"][:40] in note, note
            print("WARNING: Länderauswertung im Export nicht erzeugt:",kt["countries_error"])
        else:
            assert "noch nicht enthalten" in note, note
            print("WARNING: Export enthält noch keine Länderauswertung (Seite zeigt die Meldung)")
        context.close(); return
    meta=gz(kt["countries"]["meta"]); cur=gz(kt["countries"]["current"])
    global cdir
    cdir=kt["countries"]["dir"]
    assert not meta.get("synthetic") and meta["stations_id"]==index["stations_id"] and cur["year"]==index["year"]
    assert "DE" in meta["countries"], "Deutschland fehlt in der Länderhistorie"
    assert page.locator("#ktcCountry").input_value()=="DE" and page.locator("#ktcKind").input_value()=="hot"
    expect(page.locator("#ktcChartBox svg")).to_be_visible()
    exp=country_rows(meta,cur,"DE",None)
    got=[(int(r[0]),0 if r[1]=="–" else int(r[1]),int(r[2]),int(r[4]),int(r[5])) for r in table_of(page)]
    # Jahre ohne Messung zeigt die Tabelle als "–"
    got=[(y,c if c is not None else 0,v,a,g) for (y,c,v,a,g) in got]
    assert got==exp,(len(got),len(exp),next(((a,b) for a,b in zip(got,exp) if a!=b),None))
    src=next(x["label"] for x in index["sources"] if x["key"]==meta["countries"]["DE"]["source"])
    assert "Quelle: "+src in note and note.count("Quelle:")==1, note[:200]
    n_stations=[r[3] for r in exp]
    # Modus B blendet Jahre mit zu wenigen Stationen aus
    nmin=max(2,sorted(n_stations)[len(n_stations)//2])
    page.locator("#ktcMode").select_option("B"); page.locator("#ktcMin").fill(str(nmin)); page.locator("#ktcMin").dispatch_event("change")
    page.wait_for_timeout(400)
    got=[int(r[0]) for r in table_of(page)]
    assert got==[r[0] for r in exp if r[3]>=nmin],(nmin,len(got))
    page.locator("#ktcMode").select_option("A")
    # Rangliste des letzten abgeschlossenen Jahres
    ly=meta["last_year"]
    page.locator("#ktcView").select_option("rank"); page.locator("#ktcYear").select_option(str(ly))
    page.wait_for_function("()=>!/Länderdaten werden/.test(document.getElementById('ktcChartNote').textContent)",timeout=120000)
    rows=table_of(page); counts=[int(r[3]) for r in rows if r[0]!="–"]
    assert counts==sorted(counts,reverse=True) and counts, counts[:5]
    codes=set(meta["countries"])|set(meta.get("skipped",{}))|set(cur["countries"])
    assert len(rows)==len(codes),(len(rows),len(codes))      # jedes Land steht in der Tabelle, auch ohne Wert
    for r in rows:
        if r[0]=="–": assert r[3]=="–" and r[-1], r
    # Exporte der Länderansicht
    page.locator("#ktcView").select_option("bars")
    page.wait_for_timeout(400)
    for button,ext in [("ktcChartPng","png"),("ktcChartPdf","pdf"),("ktcChartSvg","svg"),("ktcChartCsv","csv")]:
        with page.expect_download(timeout=60000) as download:
            page.locator("#"+button).click()
        dest=OUT/f"laender.{ext}"; download.value.save_as(dest)
        assert dest.stat().st_size>100
        if ext=="pdf":
            pdf=PdfReader(dest); assert len(pdf.pages)==1 and not pdf.pages[0].images
        elif ext=="png": assert dest.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        elif ext=="svg": assert "<svg" in dest.read_text() and "Stationen im Land" in dest.read_text()
        else: assert len(dest.read_text(encoding="utf-8-sig").strip().split("\n"))==len(exp)+1
    page.locator("#ktcPanel").screenshot(path=str(OUT/"laender-1440.png"))
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"),"Horizontal overflow"
    context.close()
    print(f"PASS Länderansicht: DE heiße Tage {exp[0][0]}–{exp[-1][0]} = Python-Zählung, Modus B (N={nmin}), Rangliste {ly} mit {len(rows)} Ländern, 4 Exporte")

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
        check_countries(browser)
        browser.close()
    assert not errors,errors
finally:
    server.shutdown()
