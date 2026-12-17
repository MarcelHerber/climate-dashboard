#!/usr/bin/env python3
"""Build weisse_weihnachten.json from the existing DWD snow-depth caches.

Reads the per-station year files that build_dwd_snow_height_profiles.py
(KL, SHK_TAG) and build_dwd_snow_height_additional.py (RR, SH_TAG) already
write, and extracts the morning snow depth on 24, 25 and 26 December for
every year. No network access needed.

Output (compact, one row per station):
  stations: [id, name, state, height_m, lat, lon, first_year, d24, min3, current, d25, d26]
    d24   list of snow depth (cm) on 24 Dec for first_year..last_year, null = missing
    d25 and d26 follow the same convention as d24
    min3  list of the minimum depth over 24-26 Dec, null if any of the three is missing
    current  [cm, "YYYY-MM-DD"] latest value of the running season, or null
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "weisse_weihnachten.json"
SOURCES = [
    ("station_snow_height_index.json", "KL"),
    ("station_snow_height_additional_index.json", "RR"),
]
MIN_YEARS = 10  # stations with fewer Christmas values are left out


def valid(v):
    return v if isinstance(v,(int,float)) and 0 <= v <= 1000 else None


def christmas_days(year_file):
    data=json.loads(year_file.read_text(encoding="utf-8"))
    indices=[data["month_days"].index(f"12-{d}") for d in (24,25,26)]
    out={}
    for y in data["years"]:
        for d,i in zip((24,25,26),indices):
            vals=y.get("values") or []
            v=valid(vals[i]) if i < len(vals) else None
            if v is not None:
                out[f"{int(y['year'])-1}-12-{d}"]=v
    return out


def current_days(st,net):
    folder="station_snow_height_current" if net=="KL" else "station_snow_height_additional_current"
    f=ROOT/folder/f"{st['id']}.json"
    if not f.exists():
        return {}
    rows=json.loads(f.read_text(encoding="utf-8")).get("rows") or []
    return {r[0]:valid(r[1]) for r in rows if len(r)>=2 and valid(r[1]) is not None and r[0]<=date.today().isoformat()}


def christmas_values(days):
    years={int(d[:4]) for d in days}
    result={}
    for y in sorted(years):
        v=[days.get(f"{y}-12-{d}") for d in (24,25,26)]
        if any(x is not None for x in v):
            result[y]=(v[0], min(v) if all(x is not None for x in v) else None, v[1], v[2])
    return result


def to_int(v):
    return None if v is None else int(round(v))


def germany_outline():
    base = json.loads((ROOT / "wettergefahren_basemap_50m.json").read_text(encoding="utf-8"))
    ger = next(c for c in base["countries"] if c["n"] == "Germany")
    return [[[round(x, 2), round(y, 2)] for x, y in poly[0]] for poly in ger["p"]]


def main() -> int:
    rows,merged=[],{}
    last_year=overlaps=conflicts=0
    for index_name,net in SOURCES:
        index=json.loads((ROOT/index_name).read_text(encoding="utf-8"))
        for st in index["stations"]:
            sid=str(st["id"]).zfill(5)
            item=merged.setdefault(sid,{"st":st,"days":{},"current":{}})
            yf=ROOT/st["year_file"]
            days=christmas_days(yf) if yf.exists() else {}
            cur=current_days(st,net)
            days.update({k:v for k,v in cur.items() if k[4:] in ("-12-24","-12-25","-12-26")})
            for k,v in days.items():
                if k in item["days"]:
                    overlaps+=1
                    conflicts+=item["days"][k]!=v
                item["days"].setdefault(k,v)
            for k,v in cur.items():
                item["current"].setdefault(k,v)
    previous={}
    if OUT.exists():
        previous={r[0]:r for r in json.loads(OUT.read_text(encoding="utf-8")).get("stations",[])}
    for sid,item in merged.items():
        st=item["st"]
        days=item["days"]
        old=previous.get(sid)
        if old:
            for day,col in ((24,7),(25,10),(26,11)):
                if col < len(old):
                    for i,value in enumerate(old[col]):
                        if value is not None:
                            days.setdefault(f"{old[6]+i}-12-{day}",value)
        vals=christmas_values(days)
        if old:
            # Some legacy years only store the minimum. Never invent individual days.
            for i,m in enumerate(old[8]):
                y=old[6]+i
                if m is not None and vals.get(y)==(old[7][i],None,None,None):
                    vals[y]=(old[7][i],m,None,None)
        cur=item["current"]
        latest=max(cur) if cur else None
        if not vals or (max(sum(v[j] is not None for v in vals.values()) for j in (0,2,3))<MIN_YEARS and not latest):
            continue
        y0,y1=min(vals),max(vals)
        last_year=max(last_year,y1)
        d24,m3,d25,d26=(
            [to_int(vals[y][j]) if y in vals else None for y in range(y0,y1+1)]
            for j in range(4)
        )
        rows.append([sid,st["name"],st.get("state",""),None if st.get("height") is None else int(round(st["height"])),round(st["lat"],4),round(st["lon"],4),y0,d24,m3,[cur[latest],latest] if latest else None,d25,d26])
    if not rows:
        raise RuntimeError("No Christmas observations found")
    rows.sort(key=lambda r: r[1])
    cur_dates = sorted(r[9][1] for r in rows if r[9])
    payload = {
        "version": 3,
        "quality": {"overlapping_station_days":overlaps,"conflicting_station_days":conflicts,"precedence":"KL; RR fills gaps"},
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "last_year": last_year,
        "current_through": cur_dates[-1] if cur_dates else None,
        "threshold_cm": 1,
        "source_note": "DWD Climate Data Center: tägliche Schneehöhe (KL SHK_TAG, RR SH_TAG), Morgenmessung. Fehlwerte bleiben leer.",
        "columns": ["id", "name", "state", "height", "lat", "lon", "first_year", "d24", "min3", "current", "d25", "d26"],
        "germany": germany_outline(),
        "stations": rows,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{OUT.name}: {len(rows)} stations, years up to {last_year}, {OUT.stat().st_size/1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        assert valid(-999) is None and valid(0)==0
        assert christmas_values({"2025-12-24":0,"2025-12-25":3,"2025-12-26":2})=={2025:(0,0,3,2)}
        assert christmas_values({"2025-12-24":4,"2025-12-26":2})=={2025:(4,None,None,2)}
        print("Christmas self-test OK")
    else:
        sys.exit(main())
