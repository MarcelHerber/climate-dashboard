#!/usr/bin/env python3
"""Independent ECCC Canada source for the world map; never edits Europe/SYNOP data."""
from __future__ import annotations
import argparse
import datetime as dt
import gzip
import json
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from synop_anomalies.baseline import day_of_year_366
from update_synop_preliminary import REFERENCES, reference_stats
import probe_eccc_canada as P
from world_daily_archive import mean_curves, archive_refs

CACHE=Path(".cache/eccc-canada/history-v1")
OUT=Path("canada_anomaly")
FLAGS=("MAX_TEMPERATURE_FLAG","MIN_TEMPERATURE_FLAG")
PARAMS=(("tmax","MAX_TEMPERATURE"),("tmin","MIN_TEMPERATURE"))
METHOD="ECCC LOCAL_DATE; separate Tmax/Tmin QC, only unflagged observed values; 24/30 years in ±7-day window, same method as SYNOP. No station concatenation."

def install_rate_limit():
    original=P.get_json
    lock=threading.Lock()
    next_time=0.
    def limited(*args,**kwargs):
        nonlocal next_time
        with lock:
            wait=max(0.,next_time-time.monotonic())
            next_time=max(next_time,time.monotonic())+.25
        if wait: time.sleep(wait)
        return original(*args,**kwargs)
    P.get_json=limited

def station_list(base,today):
    feats,_=P.fetch_items(base,"climate-stations",page=P.STATION_PAGE)
    parsed=[s for f in feats if (s:=P.parse_station(f))]
    groups={}
    for s in P.candidates(parsed,today,60):
        if not re.fullmatch(r"[A-Za-z0-9]{1,16}",s["id"]): continue
        if s["lat"] is None or s["lon"] is None or not (40<=s["lat"]<=85 and -145<=s["lon"]<=-45): continue
        groups.setdefault(s["id"],[]).append(s)
    result=[]
    for cid,group in groups.items():
        # Reject ambiguous metadata; no automatic continuation stitching.
        if any(P.km(group[0],x)>1 for x in group): continue
        result.append(max(group,key=lambda s:s["dly_last"]))
    return sorted(result,key=lambda s:(s["dly_first"],s["id"]))

def read_days(base,cid,start,end):
    feats,_=P.fetch_station_items(base,"climate-daily",cid,{"datetime":f"{start.isoformat()}/{end.isoformat()}"})
    unique={}
    conflicts=set()
    for f in feats:
        p=P.props(f)
        required={"LOCAL_DATE","CLIMATE_IDENTIFIER",*(field for _,field in PARAMS),*FLAGS}
        if not required.issubset(p): raise ValueError(f"{cid}: required ECCC fields missing: {required-set(p)}")
        d=P.date_of(p["LOCAL_DATE"])
        if d is None or not start<=d<=end: raise ValueError(f"{cid}: date filter not effective")
        x,n=(P._num(p[field]) for _,field in PARAMS)
        if x is not None and n is not None and n>x: x=n=None
        pair=tuple(v if v is not None and -75<=v<=55 and not P.flag_set(p[flag]) else None for v,flag in zip((x,n),FLAGS))
        if d in unique and unique[d]!=pair: conflicts.add(d)
        unique[d]=pair
    return [[d.isoformat(),*pair] for d,pair in sorted(unique.items()) if d not in conflicts and any(v is not None for v in pair)]

def history_possible(s):
    return any(max(s["dly_first"].year,a)+23<=min(s["dly_last"].year,b) for a,b in REFERENCES)

def put_gzip(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_bytes(gzip.compress(json.dumps(obj,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode(),mtime=0))
    tmp.replace(path)

def get_gzip(path):
    return json.loads(gzip.decompress(path.read_bytes()))

def historical(base,s,cache,deadline):
    path=cache/(s["id"]+".json.gz")
    # Keep historical observations separate by ECCC climate identifier.
    if path.exists(): return "cached"
    if time.monotonic()>deadline: return "deferred"
    rows=[]
    for year in range(max(1951,s["dly_first"].year),min(2020,s["dly_last"].year)+1,20):
        end=min(year+19,2020,s["dly_last"].year)
        rows+=read_days(base,s["id"],dt.date(year,1,1),dt.date(end,12,31))
    put_gzip(path,rows)
    return "downloaded" if rows else "empty"

def baseline_arrays(rows):
    if not rows:return {}
    days=np.array([dt.date.fromisoformat(r[0]) for r in rows],dtype=object)
    years=np.array([d.year for d in days])
    doys=day_of_year_366(days)
    return {element:(np.array([np.nan if r[i] is None else r[i] for r in rows],dtype=float),years,doys) for i,(element,_) in enumerate(PARAMS,1)}

def wmo_id(raw):
    s=str(raw or "").strip()
    if re.fullmatch(r"\d{1,5}",s) and int(s)>0:return s.zfill(5)
    return ""

def station_records(base,s,today,cache,backfill=False):
    path=cache/(s["id"]+".json.gz")
    arr=baseline_arrays(get_gzip(path)) if path.exists() else {}
    start=min(today-dt.timedelta(days=14),dt.date(today.year,1,1)) if backfill else today-dt.timedelta(days=14)
    rows=read_days(base,s["id"],start,today-dt.timedelta(days=1))
    curves={e:mean_curves(*a) for e,a in arr.items()} if backfill else {}
    result=[]
    for day,x,n in rows:
        doy=int(day_of_year_366([dt.date.fromisoformat(day)])[0])
        for (element,_),value in zip(PARAMS,(x,n)):
            if value is None:continue
            refs={}
            if element in arr:
                if backfill and dt.date.fromisoformat(day)<today-dt.timedelta(days=14):
                    refs=archive_refs(curves[element],doy,value)
                else:
                    refs={f"{a}-{b}":reference_stats(*arr[element],doy,value,a,b) for a,b in REFERENCES}
            result.append(dict(station_id="ECCC:"+s["id"],wmo=wmo_id(s["wmo"]),ghcnd_id="",name=s["name"] or s["id"],lat=s["lat"],lon=s["lon"],province=s["prov"],country="CA",date=day,element=element,value=value,source="official",source_label="Environment and Climate Change Canada (ECCC)",references=refs))
    return result

def parallel(stations,fn):
    outcomes=[]
    def safe(s):
        try:return fn(s)
        except Exception as exc:
            logging.warning("ECCC %s: %s",s["id"],exc)
            return None
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i,r in enumerate(pool.map(safe,stations),1):
            outcomes.append(r)
            if i%50==0:print(f"{i}/{len(stations)} processed, {sum(x is None for x in outcomes)} errors",flush=True)
    return outcomes

def export(base,stations,today,cache,out,backfill=False):
    results=parallel(stations,lambda s:station_records(base,s,today,cache,backfill))
    errors=sum(r is None for r in results)
    if errors>max(5,len(stations)*.05):raise RuntimeError(f"Too many ECCC errors: {errors}")
    rows=[row for r in results if r is not None for row in r]
    if len({r["station_id"] for r in rows})<500:raise RuntimeError("Too few actual Canadian stations; preserve previous export")
    days=sorted({r["date"] for r in rows})
    if not days or (today-dt.date.fromisoformat(days[-1])).days>3:raise RuntimeError("ECCC daily data stale")
    previous=out/"index.json"
    if previous.exists() and days[-1]<json.loads(previous.read_text())["latest_date"]:raise RuntimeError("Date regression")
    out.mkdir(parents=True,exist_ok=True)
    counts=dict(json.loads(previous.read_text()).get('day_counts',{})) if previous.exists() else {}
    for day in days:
        records=[r for r in rows if r["date"]==day]
        counts[day]={"stations":len({r["station_id"] for r in records}),"tmax":sum(r["element"]=="tmax" for r in records),"tmin":sum(r["element"]=="tmin" for r in records),"tmax_anomaly_1991_2020":sum(r["element"]=="tmax" and r["references"].get("1991-2020",{}).get("anomaly") is not None for r in records)}
        put_gzip(out/(day+".json.gz"),{"date":day,"source":"eccc_ca","records":records})
    days=sorted(counts) # Permanent date archive; only refreshed dates are replaced.
    index=dict(version=1,ready=True,source="eccc_ca",generated_at=dt.datetime.now(dt.timezone.utc).isoformat(),latest_date=days[-1],dates=days,day_counts=counts,stations=len({r["station_id"] for r in rows}),candidates=len(stations),errors=errors,references=[f"{a}-{b}" for a,b in REFERENCES],method=METHOD,attribution=P.LICENCE_NOTE,day_definition=P.DAY_NOTE)
    tmp=previous.with_suffix(".tmp")
    tmp.write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(previous)
    print(json.dumps(index,ensure_ascii=False),flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("history","daily","smoke","backfill"))
    args=parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    install_rate_limit()
    today=P.utc_today()
    stations=station_list(P.BASE,today)
    if len(stations)<500:raise RuntimeError("Incomplete ECCC station inventory")
    print(f"ECCC active candidates: {len(stations)}",flush=True)
    if args.mode=="smoke":
        rows=[r for s in stations[:4] for r in read_days(P.BASE,s["id"],today-dt.timedelta(days=14),today-dt.timedelta(days=1))]
        if not rows:raise RuntimeError("ECCC live smoke: no recent valid measurements")
        print(f"ECCC live smoke: {len(rows)} actual daily rows")
    elif args.mode=="history":
        eligible=[s for s in stations if history_possible(s)]
        deadline=time.monotonic()+3000
        result=parallel(eligible,lambda s:historical(P.BASE,s,CACHE,deadline))
        print(f"ECCC history: eligible={len(eligible)} outcomes={dict((str(x),result.count(x)) for x in set(result))}",flush=True)
        if not any(x in ("cached","downloaded") for x in result):raise RuntimeError("No usable history")
        if sum(x is None for x in result)>max(5,len(eligible)*.05):raise RuntimeError("Too many history errors")
    else:export(P.BASE,stations,today,CACHE,OUT,args.mode=="backfill")

if __name__=="__main__":main()
