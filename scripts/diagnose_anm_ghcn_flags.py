"""Read-only provenance diagnostic; no cache or production export changes."""
import collections
import csv
import datetime as dt
import gzip
import io
import json
from pathlib import Path
import urllib.request
import europe_anomaly_stage_c as sc
import europe_anomaly_sources as src
import update_anm_romania_daily as ro
import update_europe_station_records as core

YEAR=dt.datetime.now(dt.timezone.utc).year
raw=ro.fetch_stations()
national=sc.ro_stations(ro, raw, "ANM")
portal,_=ro.parse_year_csv(ro.download_year(YEAR),year=YEAR)
curr={}
for st in raw:
    sid="ANM:"+st["wmo"]
    curr.update(sc.current_from_days(sid,sc._tenth_days(portal.get(st["wsi"],[])),YEAR))
meta=core.read_url_text(core.STATIONS_URL)
gs=core.parse_ghcn_stations(meta,core.parse_countries(core.read_url_text(core.COUNTRIES_URL)))
gs={k:v for k,v in gs.items() if v.country_code=="RO"}
official_wmo={line[:11]:line[80:85].strip() for line in meta.splitlines() if line.startswith("RO")}
gcur={}
flags={}
url=core.BY_YEAR_URL.format(year=YEAR)
req=urllib.request.Request(url,headers={"User-Agent":"climate-dashboard-diagnostic/1.0"})
with urllib.request.urlopen(req,timeout=180) as response:
    with gzip.GzipFile(fileobj=response) as gz:
        for line in gz:
            if not line.startswith(b"RO"):
                continue
            r=next(csv.reader([line.decode("ascii")]))
            gid,date,el,val,m,q,s,*rest=r
            if gid not in gs or el not in ("TMAX","TMIN") or q or val=="-9999":
                continue
            day=dt.datetime.strptime(date,"%Y%m%d").date()
            md=day.strftime("%m-%d")
            gcur.setdefault(gid,{}).setdefault(el,{})[md]=(int(val),int(date))
            flags[gid,el,md]=(s,m,rest[0] if rest else "")
res=src.SourceResult("anm_ro","ANM","C",("RO",),status="ok",stations=national,current=curr)
report=sc.compare_with_ghcn(res,gs,gcur)
pairs=[]
totals=collections.defaultdict(list)
for p in report["pairs"]:
    sid,gid=p["station"],p["ghcn"]
    a,b=curr[sid],gcur[gid]
    p["ghcn_name"]=gs[gid].name
    p["ghcn_wmo_metadata"]=official_wmo.get(gid)
    p["national_wmo"]=sid.split(":")[-1]
    p["national_elevation"]=national[sid].elev if hasattr(national[sid],"elev") else None
    p["ghcn_elevation"]=gs[gid].elev if hasattr(gs[gid],"elev") else None
    p["same_ghcn_used_by"]=[z["name"] for z in report["pairs"] if z["ghcn"]==gid]
    for el in ("TMAX","TMIN"):
        groups=collections.defaultdict(list)
        for md in set(a.get(el,{}))&set(b.get(el,{})):
            sf,mf,obs=flags[gid,el,md]
            diff=a[el][md][0]-b[el][md][0]
            groups[(sf,mf)].append((diff,obs))
            totals[sf,mf,el].append(diff)
        p[el.lower()]["flags"]=[{"source":sf,"measurement":mf,"n":len(v),"share":round(sum(abs(d)<=1 for d,o in v)/len(v),4),"bias":round(sum(d for d,o in v)/len(v)/10,3),"obs_times":dict(collections.Counter(o for d,o in v))} for (sf,mf),v in sorted(groups.items())]
    pairs.append(p)
    print(json.dumps(p,ensure_ascii=False),flush=True)
summary=[{"source":s,"measurement":m,"element":e,"n":len(v),"share":round(sum(abs(d)<=1 for d in v)/len(v),4),"bias":round(sum(v)/len(v)/10,3)} for (s,m,e),v in sorted(totals.items())]
print("FLAG_SUMMARY",json.dumps(summary,ensure_ascii=False),flush=True)
Path("anm-ghcn-diagnosis.json").write_text(json.dumps({"year":YEAR,"pairs":pairs,"flags":summary},indent=2,ensure_ascii=False),encoding="utf-8")
