#!/usr/bin/env python3
"""Gridded ACE anomalies, NOAA IBTrACS USA_WIND, historical archive.

Grid: 1° longitude x 1° latitude; Gaussian point kernel sigma=2.5°.
For a given year's last data date, its reference uses the same MM-DD cutoff
in all 30 years (1991–2020). The reference is not a full-year climatology
when the current year is incomplete. No spatial statistical significance
is claimed. Uses ACE approximation from six-hourly best track records.
"""
import csv
import io
import json
import math
import sys
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
try:
    from .ace_live_atcf import load_observations
except ImportError:
    from ace_live_atcf import load_observations

URL=("https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-"
     "stewardship-ibtracs/v04r01/access/csv/ibtracs.since1980.list.v04r01.csv")
LATEST=URL.replace("ibtracs.since1980.list","ibtracs.last3years.list")
YEARS=range(1980,datetime.now(timezone.utc).year+1)
RES=1.0
GRID_LONS=[-179.5+RES*i for i in range(360)]
GRID_LATS=[-59.5+RES*i for i in range(120)]
VALID={"NA","EP","WP","NI","SI","SP"}
SIGMA=2.5  # degrees, converted to grid-cell units for the Gaussian kernel
OUT=Path("ace/spatial")

def observations():
    rows, provenance=load_observations(URL,LATEST)
    result=[]
    for row in rows:
        if row.get("BASIN") not in VALID or row.get("NATURE") not in ("TS","SS"):continue
        stamp=row.get("ISO_TIME","")
        try:
            wind=float(row.get("USA_WIND") or ""); lat=float(row.get("LAT") or "")
            lon=float(row.get("LON") or ""); dt=datetime.strptime(stamp,"%Y-%m-%d %H:%M:%S")
        except (ValueError,TypeError):continue
        if dt.hour not in (0,6,12,18) or dt.minute or dt.second or not 34<=wind<=250 or dt.year not in YEARS or not math.isfinite(lat+lon+wind):continue
        result.append((dt.year,stamp[5:10],lat,((lon+180)%360)-180,wind*wind/10000))
    return result,provenance

def build():
    import numpy as np
    from scipy.ndimage import gaussian_filter
    OUT.mkdir(parents=True,exist_ok=True)
    obs,provenance=observations()
    last_current=max((date(x[0],int(x[1][:2]),int(x[1][3:])) for x in obs
                      if x[0]==datetime.now(timezone.utc).year),default=None)
    previous=OUT/"index.json"
    if previous.exists():
        old=json.loads(previous.read_text(encoding="utf-8")).get("last_current_date")
        if old and (not last_current or str(last_current)<old):
            raise RuntimeError("ACE map coverage regressed; retain previous publication")
    # Assign six-hourly observations to 1° cell centres (edge-aware, no rounding ties).
    daily=defaultdict(list)
    for year,mmdd,lat,lon,ace in obs:
        if not -60<=lat<60:continue
        yi=int((lat-(GRID_LATS[0]-RES/2))/RES)
        xi=int((lon-(GRID_LONS[0]-RES/2))/RES)%len(GRID_LONS)
        if 0<=yi<len(GRID_LATS):daily[year].append((mmdd,yi,xi,ace))
    cutoff=last_current.strftime("%m-%d") if last_current else None
    all_years=sorted(year for year in YEARS if year<=datetime.now(timezone.utc).year-1 or
                     (year==datetime.now(timezone.utc).year and cutoff))
    # Same spatial spreading everywhere; longitude wraps at dateline.
    def grid(year,end):
        counts=np.zeros((len(GRID_LATS),len(GRID_LONS)),dtype=np.float64)
        for mmdd,yi,xi,val in daily.get(year,[]):
            if mmdd<=end:counts[yi,xi]+=val
        # smooth across longitudes, but no wrap in latitude
        counts=gaussian_filter(counts,sigma=(SIGMA/RES,SIGMA/RES),mode=("constant","wrap"))
        return counts
    complete={year:grid(year,"12-31") for year in all_years if year!=datetime.now(timezone.utc).year}
    # 30-year baseline for full calendar years is shared and cached.
    full_base=np.stack([complete[y] for y in range(1991,2021)])
    full_mean=full_base.mean(0);full_sd=full_base.std(0,ddof=1)
    manifest={"ready":True,"years":[],"resolution_deg":RES,"kernel_sigma_deg":SIGMA,
              "available_metrics":["z","abs","pct"],
              "absolute_units":"10^4 kn^2 per smoothed 1-degree grid cell",
              "percent_definition":"100 * observed/reference_mean",
              "percent_min_reference_ace":0.003,
              "absolute_activity_threshold":0.0003,
              "latitudes":GRID_LATS,"longitudes":GRID_LONS,
              "reference_period":[1991,2020],"last_current_date":str(last_current) if last_current else None,
              "units":"ACE (10^4 kn^2) smoothed per grid cell",
              "source":"NOAA IBTrACS USA_WIND, six-hourly, NATURE TS/SS, >=34 kt",
              "method":"ACE contribution on 1-degree cells; Gaussian sigma 2.5 degrees; no significance overlay",
              "generated_utc":datetime.now(timezone.utc).isoformat()}
    manifest.update(provenance)
    if provenance["operational_observations"]:
        manifest["source"] += " + provisional NHC / JTWC via NCAR ATCF extension"
    for year in all_years:
        partial=year==datetime.now(timezone.utc).year
        end=cutoff if partial else "12-31"
        field=grid(year,end) if partial else complete[year]
        if partial:
            subset=np.stack([grid(y,end) for y in range(1991,2021)])
            mean=subset.mean(0); sd=subset.std(0,ddof=1)
        else:mean=full_mean;sd=full_sd
        # Threshold scales with grid-cell area (previous 4° thresholds / 16).
        # Avoid unstable z-scores in areas with virtually no climatological ACE.
        z=np.divide(field-mean,sd,out=np.full_like(field,np.nan),where=sd>0.0003)
        z=np.where(mean>=0.0003,np.clip(z,-4,4),np.nan)
        # ACE totals are distributed spatially by the documented Gaussian kernel.
        # Absolute values are cell contributions, not basin-wide ACE totals.
        absolute=np.where(np.maximum(field,mean)>=0.0003,field-mean,np.nan)
        # A % comparison is undefined or misleading in cells with virtually zero
        # climatological ACE. Mask those cells rather than divide by tiny values.
        percent=np.divide(100.0*field,mean,out=np.full_like(field,np.nan),where=mean>=0.003)
        def as_rows(arr,digits):
            return [[None if not math.isfinite(v) else round(float(v),digits) for v in row]
                    for row in arr]
        payload={"year":year,"ready":True,"provisional":partial,"through":str(last_current) if partial else str(year)+"-12-31",
                 "z":as_rows(z,2),"abs":as_rows(absolute,4),"pct":as_rows(percent,1)}
        (OUT/f"{year}.json").write_text(json.dumps(payload,separators=(",",":"))+"\n")
        manifest["years"].append(year)
        print("ACE map:",year,flush=True)
    (OUT/"index.json").write_text(json.dumps(manifest,separators=(",",":"))+"\n")

if __name__=="__main__":build()
