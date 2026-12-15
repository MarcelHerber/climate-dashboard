"""Append operational ATCF observations strictly after the IBTrACS cutoff.

NCAR/RAL republishes NHC b-decks and constructs other basin b-decks from
JTWC tcvitals. These are provisional, not post-season best tracks.
Never interpret a successful download or the current clock as data coverage.
"""
import csv
import io
import math
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import urljoin

NHC = "https://ftp.nhc.noaa.gov/atcf/btk/"
NCAR = "https://hurricanes.ral.ucar.edu/repository/data/bdecks_open/"
VALID_STATUS = {"TS", "HU", "TY", "ST", "TC", "SS"}
FILE = re.compile(r'^b(al|ep|cp|wp|io|sh)(0[1-9]|[1-4][0-9])(\d{4})\.dat$', re.I)

def fetch_text(url):
    with urlopen(Request(url, headers={"User-Agent":"ClimateDashboard/1.0", "Cache-Control":"no-cache"}), timeout=35) as response:
        return response.read(12_000_000).decode("utf-8-sig", errors="strict")

def coord(value, hemispheres):
    m = re.fullmatch(r"(\d{1,4})([NSEW])", value.strip().upper())
    if not m or m[2] not in hemispheres:
        raise ValueError("invalid ATCF coordinate")
    v = int(m[1]) / 10
    return -v if m[2] in "SW" else v

def basin(code, lon):
    if code == "AL": return "NA"
    if code in ("EP","CP"): return "EP"
    if code == "WP": return "WP"
    if code == "IO": return "NI"
    if code == "SH": return "SI" if 0 <= lon < 135 else "SP"
    raise ValueError("unknown ATCF basin")

def parse_deck(text, filename, cutoff, now):
    m = FILE.fullmatch(filename)
    if not m: return []
    expected, number = m[1].upper(), m[2]
    result = {}
    for fields in csv.reader(io.StringIO(text)):
        f = [v.strip() for v in fields]
        if len(f) < 11 or f[0].upper() != expected or f[1].zfill(2) != number:
            continue
        if f[4].upper() != "BEST" or f[5] not in ("0","00","000") or f[10].upper() not in VALID_STATUS:
            continue
        try:
            dt = datetime.strptime(f[2], "%Y%m%d%H")
            if dt.hour not in (0,6,12,18) or dt <= cutoff or dt > now: continue
            lat, lon, wind = coord(f[6],"NS"), coord(f[7],"EW"), float(f[8])
            if not (abs(lat) <= 90 and abs(lon) <= 180 and math.isfinite(wind) and 34 <= wind <= 250): continue
            # Treat 180E and 180W as one longitude.
            lon = (lon+180)%360-180
            stamp = dt.strftime("%Y-%m-%d %H:%M:%S")
            row = {"SID":filename[1:-4].upper(), "ISO_TIME":stamp, "BASIN":basin(expected,lon),
                   "NATURE":"SS" if f[10].upper()=="SS" else "TS", "USA_WIND":str(wind), "LAT":str(lat), "LON":str(lon)}
        except (ValueError,TypeError): continue
        # Multiple wind radii lines describe the same storm/time.
        result.setdefault(stamp,row)
    return list(result.values())

def dedup(rows):
    # Same storm/time from two providers or a renamed cross-basin storm:
    # merge close centers only at an identical synoptic timestamp.
    seen = defaultdict(list)
    for row in rows:
        t=row["ISO_TIME"]; lat=float(row["LAT"]); lon=float(row["LON"])
        if any(row["SID"]==r["SID"] or
               (abs(lat-float(r["LAT"]))<=0.5 and abs((lon-float(r["LON"])+180)%360-180)<=0.5)
               for r in seen[t]):
            continue
        seen[t].append(row)
        yield row

def supplemental_rows(cutoff, now=None, fetch=fetch_text):
    if cutoff is None: return [], []
    now=now or datetime.now(timezone.utc).replace(tzinfo=None)
    if cutoff.tzinfo: cutoff=cutoff.astimezone(timezone.utc).replace(tzinfo=None)
    if cutoff.year != now.year: return [], []
    rows=[]; sources=[]
    # NHC first, then NCAR; Southern Hemisphere IDs use season-end year.
    roots=[NHC,NCAR+str(now.year)+"/",NCAR+str(now.year+1)+"/"]
    for root in roots:
        try:
            listing=fetch(root)
            names=sorted(set(re.findall(r'href=["\'](b(?:al|ep|cp|wp|io|sh)\d{6}\.dat)["\']',listing,re.I)))
            names=[n for n in names if FILE.fullmatch(n) and int(FILE.fullmatch(n)[3]) in (now.year,now.year+1)]
            if not names: continue
            count=0
            def load(name):
                try:
                    return parse_deck(fetch(urljoin(root,name)),name,cutoff,now)
                except Exception as exc:
                    print("ATCF deck unavailable:",name,exc,flush=True)
                    return []
            with ThreadPoolExecutor(max_workers=8) as pool:
                for parsed in pool.map(load,names):
                    rows.extend(parsed);count+=len(parsed)
            if count: sources.append(root)
            print("ATCF",root,"eligible observations",count,flush=True)
        except Exception as exc:
            print("ATCF listing unavailable:",root,exc,flush=True)
    return list(dedup(rows)),sources

def latest_ace_time(rows):
    latest=None
    for r in rows:
        try:
            if r.get("BASIN") not in {"NA","EP","WP","NI","SI","SP"} or r.get("NATURE") not in {"TS","SS"}: continue
            t=datetime.strptime(r["ISO_TIME"],"%Y-%m-%d %H:%M:%S")
            w=float(r["USA_WIND"])
            if t.hour not in (0,6,12,18) or t.minute or t.second or not math.isfinite(w) or not 34<=w<=250: continue
            if latest is None or t>latest:latest=t
        except (KeyError,ValueError,TypeError): continue
    return latest

def untyped_summary(rows, now=None):
    """Synoptic IBTrACS fixes >= 34 kt with NATURE "NR" (storm type not yet reported) in the provisional seasons.

    They are not counted (ACE counts only TS/SS, as in the 1991-2020 reference). The summary only tells the
    page how much of the current season is still untyped: on 15 Dec 2026 IBTrACS listed 624 six-hourly WP fixes
    >= 34 kt worth 404.9 ACE as NR, against 2.8 ACE typed as TS.
    """
    now = now or datetime.now(timezone.utc)
    first_year = now.year - 1
    out = {}
    for r in rows:
        if r.get("NATURE") != "NR" or r.get("BASIN") not in {"NA","EP","WP","NI","SI","SP"}:
            continue
        try:
            t = datetime.strptime(r["ISO_TIME"], "%Y-%m-%d %H:%M:%S")
            w = float(r["USA_WIND"])
        except (KeyError, ValueError, TypeError):
            continue
        if t.year < first_year or t.hour not in (0,6,12,18) or t.minute or t.second or not (math.isfinite(w) and 34 <= w <= 250):
            continue
        for key in (r["BASIN"], "GLOBAL"):
            entry = out.setdefault(str(t.year), {}).setdefault(key, {"observations": 0, "ace": 0.0, "last_time": None})
            entry["observations"] += 1
            entry["ace"] += w * w / 10000
            entry["last_time"] = max(entry["last_time"] or "", t.isoformat())
    for year in out.values():
        for entry in year.values():
            entry["ace"] = round(entry["ace"], 1)
    return out

def load_observations(base_url, recent_url):
    """Single method for charts and spatial fields. Retain the latest IBTrACS
    row for each valid identity/time; only append nonoverlapping operational data."""
    records={}
    keys=("SID","ISO_TIME","BASIN","NATURE","USA_WIND","LAT","LON")
    for url in (base_url,recent_url):
        try:
            with urlopen(Request(url,headers={"User-Agent":"ClimateDashboard/1.0","Cache-Control":"no-cache"}),timeout=180) as response:
                reader=csv.DictReader(io.TextIOWrapper(response,encoding="utf-8-sig",newline=""))
                next(reader,None)
                for row in reader:
                    sid=(row.get("SID") or "").strip()
                    stamp=(row.get("ISO_TIME") or "").strip()
                    if not sid or len(stamp)!=19 or stamp[11:16] not in ("00:00","06:00","12:00","18:00"):continue
                    record={k:(row.get(k) or "").strip() for k in keys}
                    records[(sid,stamp)]=record
        except Exception as exc:
            if url==base_url:raise
            print("Rolling IBTrACS source unavailable:",exc,flush=True)
    rows=list(records.values())
    untyped=untyped_summary(rows)
    cutoff=latest_ace_time(rows)
    extension,sources=supplemental_rows(cutoff)
    rows.extend(extension)
    print("IBTrACS ACE cutoff:",cutoff,"ATCF additions:",len(extension),"latest:",latest_ace_time(rows),flush=True)
    return rows,{"ibtracs_last_observation":cutoff.isoformat() if cutoff else None,
                 "untyped_observations":untyped,
                 "operational_observations":len(extension),"operational_sources":sources}
