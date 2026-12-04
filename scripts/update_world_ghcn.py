#!/usr/bin/env python3
"""Worldwide GHCN-Daily annual observations, independent date files, incremental normals."""
import argparse
import datetime as dt
import json
import logging
import re
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pandas as pd
import requests
from synop_anomalies import Config
from synop_anomalies.http import RequestsClient
from update_synop_preliminary import station_history, REFERENCES
from world_daily_archive import mean_curves, write_json, read_json
from synop_anomalies.baseline import day_of_year_366

ROOT="https://www.ncei.noaa.gov/pub/data/ghcn/daily/"
CACHE=Path(".cache/world-ghcn")
OUT=Path("world_ghcn")

def fetch(name,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".download")
    with requests.get(ROOT+name,stream=True,timeout=(20,120),headers={"User-Agent":"climate-dashboard-world-ghcn/1.0"}) as r:
        r.raise_for_status()
        with tmp.open("wb") as f:
            for chunk in r.iter_content(1024*1024):f.write(chunk)
    tmp.replace(path)

def metadata(path):
    result={}
    for line in path.read_text(encoding="utf-8",errors="replace").splitlines():
        try:
            gid=line[:11];lat=float(line[12:20]);lon=float(line[21:30])
            if not re.fullmatch(r"[A-Z0-9]{11}",gid) or not (-90<=lat<=90 and -180<=lon<=180):continue
            wmo=line[80:85].strip()
            result[gid]=[gid,line[41:71].strip(),lat,lon,wmo if re.fullmatch(r"\d{5}",wmo) else ""]
        except ValueError:continue
    return result

def annual(path,stations,year,today):
    parts=[]
    names=["id","date","element","value","mflag","qflag","sflag","time"]
    for chunk in pd.read_csv(path,header=None,names=names,usecols=["id","date","element","value","qflag"],dtype={"id":str,"date":str,"element":str,"qflag":str},chunksize=500000,compression="gzip"):
        m=chunk.element.isin(["TMAX","TMIN"])&chunk.qflag.fillna("").str.strip().eq("")&chunk.value.between(-900,600)&chunk.id.isin(stations)
        parts.append(chunk.loc[m,["id","date","element","value"]])
    df=pd.concat(parts,ignore_index=True)
    df=df[df.date.str.fullmatch(str(year)+r"\d{4}")&df.date.lt(today.strftime("%Y%m%d"))]
    dates=pd.to_datetime(df.date,format="%Y%m%d",errors="coerce")
    df=df[dates.notna()].copy()
    df=df.drop_duplicates(["id","date","element","value"])
    df=df.drop_duplicates(["id","date","element"],keep=False)
    pivot=df.pivot(index=["id","date"],columns="element",values="value")
    if "TMAX" in pivot and "TMIN" in pivot:
        bad=pivot.index[pivot.TMIN>pivot.TMAX]
        if len(bad):df=df[~pd.MultiIndex.from_frame(df[["id","date"]]).isin(bad)]
    return df

def get_curves(gid,allow):
    normal=CACHE/"normals-v1"/(gid+".npz")
    if normal.exists():
        with np.load(normal,allow_pickle=False) as f:return f["means"],f["years"]
    paths=[Path(".cache/synop-bootstrap/history-v1")/(gid+".csv.gz"),Path(".cache/synop-preliminary/history-v1")/(gid+".csv.gz")]
    existing=next((p for p in paths if p.exists()),None)
    if existing is not None:h=pd.read_csv(existing,parse_dates=["date"])
    elif allow:
        client=RequestsClient(timeout=25,retries=1,user_agent="climate-dashboard-world-ghcn/1.0")
        h,_=station_history(SimpleNamespace(config=Config(data_dir=CACHE),client=client),gid,True)
    else:return None
    if h is None:return None
    means=[];years=[]
    for element in ["TMAX","TMIN"]:
        sub=h[h.element==element]
        curves=mean_curves(sub.value.to_numpy(float),sub.date.dt.year.to_numpy(),day_of_year_366(sub.date))
        means.append([a for a,b in curves]);years.append([b for a,b in curves])
    normal.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(normal,means=np.array(means),years=np.array(years,dtype=np.uint8))
    # Compact normals are durable; do not retain duplicate raw downloads.
    (CACHE/"history-v1"/(gid+".csv.gz")).unlink(missing_ok=True)
    return np.array(means),np.array(years)

def eligible_inventory(path,ids):
    result=set()
    for line in path.read_text().splitlines():
        try:
            gid=line[:11];element=line[31:35];first=int(line[36:40]);last=int(line[41:45])
            if gid in ids and element in ("TMAX","TMIN") and any(min(last,b)-max(first,a)>=23 for a,b in REFERENCES):result.add(gid)
        except ValueError:continue
    return result

def build(year,budget,smoke=False):
    today=dt.datetime.now(dt.timezone.utc).date()
    CACHE.mkdir(parents=True,exist_ok=True)
    for name in ("ghcnd-stations.txt","ghcnd-inventory.txt",f"by_year/{year}.csv.gz"):
        fetch(name,CACHE/Path(name).name)
    stations=metadata(CACHE/"ghcnd-stations.txt")
    df=annual(CACHE/f"{year}.csv.gz",stations,year,today)
    if df.empty or df.id.nunique()<100:raise RuntimeError("GHCN annual file incomplete")
    ids=sorted(df.id.unique())
    print(f"GHCN {year}: {len(ids)} stations / {len(df)} QC-passed temperature values",flush=True)
    if smoke:return
    eligible=eligible_inventory(CACHE/"ghcnd-inventory.txt",set(ids))
    cached=lambda gid:(CACHE/"normals-v1"/(gid+".npz")).exists()
    seeded=lambda gid:any((Path(x)/(gid+".csv.gz")).exists() for x in (".cache/synop-bootstrap/history-v1",".cache/synop-preliminary/history-v1"))
    pending=[gid for gid in ids if gid in eligible and not cached(gid) and not seeded(gid)]
    # Spread new downloads between country prefixes rather than exhausting the first country.
    groups={}
    for gid in pending:groups.setdefault(gid[:2],[]).append(gid)
    pending=[]
    while groups:
        for country in list(groups):
            pending.append(groups[country].pop())
            if not groups[country]:del groups[country]
    selected=set(pending[:budget])
    lock=threading.Lock();next_request=0.
    def worker(gid):
        nonlocal next_request
        try:
            if gid in selected:
                with lock:
                    wait=max(0,next_request-time.monotonic());next_request=max(next_request,time.monotonic())+.5
                if wait:time.sleep(wait)
            return gid,get_curves(gid,gid in selected)
        except Exception as exc:
            logging.warning("GHCN normals %s: %s",gid,exc);return gid,None
    normals={}
    jobs=[gid for gid in ids if cached(gid) or seeded(gid) or gid in selected]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i,(gid,r) in enumerate(pool.map(worker,jobs),1):
            if r is not None:normals[gid]=r[0]
            if i%250==0:print(f"Normals {i}/{len(jobs)}",flush=True)
    print(f"Norms available in cache: {len(normals)} / {len(eligible)} eligible",flush=True)
    # Compact per-day rows: station index, element (0=TX/1=TN), tenths °C, five anomaly tenths.
    station_ids={gid:i for i,gid in enumerate(ids)}
    out=OUT/str(year);day_counts={};generation=dt.datetime.now(dt.timezone.utc).isoformat()
    for raw,group in df.groupby("date",sort=True):
        day=dt.datetime.strptime(raw,"%Y%m%d").date()
        doy=int(day_of_year_366([day])[0])-1
        rows=[]
        for r in group.itertuples(index=False):
            e=0 if r.element=="TMAX" else 1
            means=normals.get(r.id)
            anomalies=[None]*5 if means is None else [int(round(r.value-10*m)) if np.isfinite(m) else None for m in means[e,:,doy]]
            rows.append([station_ids[r.id],e,int(r.value),*anomalies])
        iso=day.isoformat()
        day_counts[iso]={"stations":int(group.id.nunique()),"tmax":sum(r[1]==0 for r in rows),"tmin":sum(r[1]==1 for r in rows),"tmax_anomaly_1991_2020":sum(r[1]==0 and r[-1] is not None for r in rows)}
        write_json(out/(iso+".json.gz"),{"date":iso,"source":"ghcn_daily","generated_at":generation,"rows":rows},True)
    idx={"ready":True,"source":"ghcn_daily","year":year,"stations":[stations[g] for g in ids],"references":[f"{a}-{b}" for a,b in REFERENCES],"dates":sorted(day_counts),"day_counts":day_counts,"generated_at":generation,"normals_cached":len(normals),"normals_eligible":len(eligible)}
    # Reject large source regressions before publication.
    prev=out/"index.json.gz"
    if prev.exists():
        old=read_json(prev)
        if set(old["dates"])-set(idx["dates"]):raise RuntimeError("GHCN annual dates regressed")
        if any(day_counts[d]["stations"]<old["day_counts"][d]["stations"]*.7 for d in old["dates"]):raise RuntimeError("GHCN coverage regressed >30%")
    write_json(prev,idx,True)
    root=OUT/"index.json";old=read_json(root) if root.exists() else {"years":{}}
    old["years"][str(year)]={"dates":idx["dates"],"day_counts":day_counts,"generated_at":idx["generated_at"]}
    old.update(ready=True,source="ghcn_daily")
    write_json(root,old)
    print(f"GHCN {year} archive: {len(day_counts)} days; Jan 12: {day_counts.get(str(year)+'-01-12')}",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--year",type=int,default=dt.datetime.now(dt.timezone.utc).year)
    p.add_argument("--budget",type=int,default=400)
    p.add_argument("--smoke",action="store_true")
    a=p.parse_args()
    build(a.year,a.budget,a.smoke)
