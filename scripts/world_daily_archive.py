"""Shared durable date archive and compact climate means. No synthetic production data."""
import datetime as dt
import gzip
import json
from pathlib import Path
import numpy as np
from synop_anomalies.baseline import day_of_year_366
from update_synop_preliminary import REFERENCES

def write_json(path,obj,zipped=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    data=json.dumps(obj,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
    if zipped:data=gzip.compress(data,mtime=0)
    tmp=path.with_name(path.name+".tmp")
    tmp.write_bytes(data);tmp.replace(path)

def read_json(path):
    raw=path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix==".gz" else raw)

def counts(rows):
    return {"stations":len({r.get("station_id") or r["wmo"] for r in rows}),
            **{e:sum(r["element"]==e for r in rows) for e in ("tmax","tmin")}}

def archive_synop(folder,*snapshots):
    index=folder/"index.json"
    old=read_json(index) if index.exists() else {}
    days=dict(old.get("day_counts",{}))
    incoming={}
    for snap in snapshots:
        if not snap.exists():continue
        d=read_json(snap)
        if d.get("provisional") is not True or d.get("synthetic"):raise ValueError("invalid SYNOP snapshot")
        for r in d["records"]:incoming.setdefault(r["date"],[]).append(r)
    for day,rows in incoming.items():
        dt.date.fromisoformat(day)
        p=folder/(day+".json.gz")
        prior=read_json(p)["records"] if p.exists() else []
        by_key={(r["wmo"],r["element"]):r for r in prior}
        for r in rows:
            key=r["wmo"],r["element"]
            before=by_key.get(key)
            if before and before["source"]=="reported" and r["source"]!="reported":continue
            by_key[key]=r
        records=list(by_key.values())
        write_json(p,{"date":day,"source":"synop_archive","records":records},True)
        days[day]=counts(records)
    write_json(index,{"ready":True,"source":"synop_archive","dates":sorted(days),"day_counts":days})

def mean_curves(values,years,doys):
    """Same pooled ±7 day mean and distinct-year 80% rule as reference_stats."""
    matrix=np.full((70,366),np.nan)
    values=np.asarray(values,dtype=float);years=np.asarray(years);doys=np.asarray(doys)
    ok=(years>=1951)&(years<=2020)&(doys>=1)&(doys<=366)&np.isfinite(values)
    matrix[years[ok].astype(int)-1951,doys[ok].astype(int)-1]=values[ok]
    finite=np.isfinite(matrix)
    sums=np.zeros_like(matrix);n=np.zeros_like(matrix,dtype=np.int16)
    for shift in range(-7,8):
        sums+=np.roll(np.nan_to_num(matrix),shift,axis=1)
        n+=np.roll(finite,shift,axis=1)
    result=[]
    for a,b in REFERENCES:
        sl=slice(a-1951,b-1951+1)
        years_count=(n[sl]>0).sum(axis=0)
        denom=n[sl].sum(axis=0)
        means=np.divide(sums[sl].sum(axis=0),denom,out=np.full(366,np.nan),where=denom>0)
        means[years_count<24]=np.nan
        result.append((means,years_count))
    return result

def archive_refs(curves,doy,value):
    out={}
    for (a,b),(means,n) in zip(REFERENCES,curves):
        m=float(means[doy-1])
        out[f"{a}-{b}"]={"mean":round(m,2) if np.isfinite(m) else None,"anomaly":round(value-m,2) if np.isfinite(m) else None,"years":int(n[doy-1])}
    return out

if __name__=="__main__":
    import sys
    archive_synop(Path(sys.argv[1]),*(Path(x) for x in sys.argv[2:]))
