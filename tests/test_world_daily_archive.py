from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from world_daily_archive import archive_synop,mean_curves,archive_refs,read_json,write_json
from update_synop_preliminary import reference_stats
from update_world_ghcn import annual
import gzip

def test_archive_keeps_old_days_and_reported_values(tmp_path):
    a=tmp_path/"a.json";b=tmp_path/"b.json";out=tmp_path/"archive"
    r=dict(wmo="12345",date="2026-01-12",element="tmax",source="reported",value=10.)
    write_json(a,{"provisional":True,"records":[r]})
    write_json(b,{"provisional":True,"records":[{**r,"source":"derived","value":9.},{**r,"date":"2026-12-01"}]})
    archive_synop(out,a,b)
    assert read_json(out/"2026-01-12.json.gz")["records"]==[r]
    archive_synop(out,b)
    assert read_json(out/"index.json")["dates"]==["2026-01-12","2026-12-01"]

def test_curves_equal_live_method():
    rng=np.random.default_rng(42)
    years=np.repeat(np.arange(1951,2021),7)
    doys=np.tile([1,2,7,60,61,360,366],70)
    values=rng.normal(size=len(years))
    curves=mean_curves(values,years,doys)
    for day in (1,60,366,180):
        r=archive_refs(curves,day,3.)
        for ref in r:
            a,b=map(int,ref.split("-"))
            live=reference_stats(values,years,doys,day,3.,a,b)
            for k in ("mean","anomaly","years"):assert r[ref][k]==live[k]

def test_annual_flags_and_conflicts(tmp_path):
    p=tmp_path/"data.csv.gz"
    p.write_bytes(gzip.compress(b"USW00000001,20260112,TMAX,100,,,,\nUSW00000001,20260112,TMIN,0,,,,\nUSW00000001,20260113,TMAX,99,,X,,\nUSW00000001,20260114,TMAX,100,,,,\nUSW00000001,20260114,TMAX,110,,,,\n"))
    import datetime as dt
    d=annual(p,{"USW00000001":None},2026,dt.date(2026,12,1))
    assert len(d)==2 and set(d.date)=={"20260112"}
