#!/usr/bin/env python3
"""IMO Iceland: daily AWS and SYNOP series, kept separate. Resumable yearly shards.
No monthly estimates, interpolation or cross-station merging. SYNOP day window
remains unverified and blocks automatic handover.
"""
from __future__ import annotations
import datetime as dt
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import europe_anomaly_sources as src
import europe_climate_engine as E
import update_europe_station_records as core
import probe_vedur_iceland as probe

KEY = "vedur_is"
SOURCE = "Veðurstofa Íslands (IMO)"
VERSION = 1
_lock = threading.Lock()
_next = 0.0
REQUEST_SPACING = 1.0

def utc_today():
    return probe.utc_today()

def fetch_json(path, params=None):
    global _next
    url = probe.BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    last = None
    for attempt in range(5):
        with _lock:
            wait = _next - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            _next = time.monotonic() + REQUEST_SPACING
        try:
            req = urllib.request.Request(url, headers={"User-Agent": probe.UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                obj = json.load(r)
            if isinstance(obj, dict):
                obj = next((obj[k] for k in ("data","results","observations","items")
                            if isinstance(obj.get(k), list)), None)
            if not isinstance(obj, list) or not all(isinstance(x, dict) for x in obj):
                raise ValueError(f"Unknown IMO response: {path}")
            return obj
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code not in (408,425,429,500,502,503,504):
                raise
            if exc.code == 429:
                try:
                    delay = float(exc.headers.get("Retry-After","0"))
                except (TypeError, ValueError):
                    delay = 0
                with _lock:
                    _next = max(_next, time.monotonic() + max(15,min(300,delay)))
        except (urllib.error.URLError, TimeoutError) as exc:
            last = exc
        if attempt < 4:
            time.sleep(min(60,5*2**attempt))
    raise RuntimeError(f"IMO request failed: {url}: {last}")

def fetch_stations():
    rows = fetch_json("/stations")
    if not rows:
        raise RuntimeError("IMO station directory empty")
    return rows

def fetch_days(kind, sid, first, last):
    # The probe confirmed complete single-year responses. Never rely on unknown
    # multi-year pagination limits.
    try:
        return fetch_json(f"/observations/{kind}/day", {"station_id":sid,
                            "day_from":first.isoformat(),"day_to":last.isoformat()})
    except urllib.error.HTTPError as exc:
        # The independent probe treats observation 404s as empty ranges.
        # Scope this to the daily observation endpoint, not the station directory.
        # Every gap is reported; never fabricate or interpolate values.
        if exc.code != 404:
            raise
        print(f"IMO Datenlücke HTTP 404: {kind}:{sid} {first}–{last}", flush=True)
        return []

def check_daily_endpoints():
    # A missing route must not be mistaken for thousands of empty station-years.
    examples = (("aws",1475,dt.date(1996,7,17),dt.date(1996,7,31)),
                ("synop",1,dt.date(1949,1,1),dt.date(1949,1,31)))
    for kind,sid,first,last in examples:
        rows = fetch_days(kind,sid,first,last)
        days,_ = parse_days(rows,kind,first,last)
        if not days:
            raise RuntimeError(f"IMO Kontrollreihe {kind}:{sid} {first}–{last} fehlt; keine leeren Jahre speichern.")

def _year(value, default):
    try:
        y = int(str(value)[:4])
        return y if 1700 <= y <= 2200 else default
    except (ValueError,TypeError):
        return default

def station_directory(rows, year):
    raw, metas = {}, {}
    for st in rows:
        typ = str(st.get("type") or "")
        if typ not in probe.TYPES:
            continue
        if st.get("ending") not in (None,"") and _year(st.get("ending"),-1) < year:
            continue
        start = _year(st.get("start"),1949)
        if start > year:
            continue
        try:
            n, lat, lon = int(st["station"]), float(st["lat"]), float(st["lon"])
            if not (62 <= lat <= 68 and -27 <= lon <= -11):
                continue
        except (KeyError,ValueError,TypeError):
            continue
        sid, kind = f"VEDUR:{typ}:{n}", probe.TYPES[typ]
        wm = re.fullmatch(r"0-20000-0-(\d{5})",str(st.get("wigos") or ""))
        rule = ("IMO AWS tx/tn, 00–24 UTC. " if kind == "aws" else
                "IMO SYNOP txx/tnn, Originaldatum; Messfenster noch ungeklärt. ")
        metas[sid] = core.StationMeta(sid,lat,lon,probe._num(st.get("ele")),
            str(st.get("name") or n),"IC","Island",SOURCE,
            rule+"Keine Interpolation oder Stationsmischung.",wm.group(1) if wm else None)
        raw[sid] = {"id":n,"kind":kind,"start":start,"type":typ}
    return raw, metas

def parse_days(rows, kind, first, last, today=None):
    today = today or utc_today()
    fx, fn = probe.FIELDS[kind]
    values, conflicts, stats = {}, set(), Counter()
    for row in rows:
        d = probe._date(row)
        if d is None or not first <= d <= last or d >= today:
            stats["bad_or_open_date"] += 1
            continue
        pair = []
        for field in (fx,fn):
            v = probe._num(row.get(field))
            if v is not None and not -90 < v < 70:
                stats["implausible"] += 1
                v = None
            pair.append(src._tenths(v))
        if pair[0] is not None and pair[1] is not None and pair[0] < pair[1]:
            stats["inverted"] += 1
            continue
        prev = values.setdefault(d,[None,None])
        for i,v in enumerate(pair):
            if v is None or (d,i) in conflicts:
                continue
            if prev[i] is not None and prev[i] != v:
                conflicts.add((d,i))
                prev[i] = None
                stats["conflicts"] += 1
            else:
                prev[i] = v
    out = []
    for d,(tx,tn) in sorted(values.items()):
        if tx is not None and tn is not None and tx < tn:
            stats["inverted"] += 1
            continue
        if tx is not None or tn is not None:
            out.append((d,tx,tn))
    return out,stats

def shard_path(ctx,sid,year):
    return ctx.cache_dir/"stage_c"/"vedur_is_daily_v1"/sid.replace(":","_")/f"{year}.pkl.gz"

def historical_days(ctx,sid,m,year,force=False):
    path = shard_path(ctx,sid,year)
    if path.exists() and not force:
        try:
            p = src._load_pickle(path)
            if p["version"] == VERSION and p["year"] == year and p["sid"] == sid:
                return p["days"],Counter(p["qc"])
        except Exception:
            pass
    first,last = dt.date(year,1,1),dt.date(year,12,31)
    days,qc = parse_days(fetch_days(m["kind"],m["id"],first,last),m["kind"],first,last)
    if not days:
        qc["empty_station_years"] += 1
    # A successful empty year is a gap; HTTP failures are never cached as gaps.
    src._atomic_pickle(path,{"version":VERSION,"sid":sid,"year":year,"days":days,"qc":dict(qc)})
    return days,qc

def history_build(ctx,raw,stations,target,first_year=None):
    import europe_anomaly_stage_c as sc
    deadline = time.monotonic()+60*max(0,ctx.max_runtime_minutes)
    def one(sid):
        m = raw[sid]
        ser,qc,done = E.Series(),Counter(),0
        try:
            for year in range(max(m["start"],first_year or m["start"]),target+1):
                if time.monotonic() >= deadline:
                    return sid,ser,qc,done,"Laufzeitgrenze"
                days,st = historical_days(ctx,sid,m,year,ctx.forced(KEY))
                qc.update(st)
                for d,tx,tn in days:
                    ser.add(d.year,d.month,d.day,tx,tn)
                done += 1
            return sid,ser,qc,done,None
        except Exception as exc:
            return sid,ser,qc,done,f"{type(exc).__name__}: {exc}"
    series,qc,failures,blocks = {},Counter(),{},0
    with ThreadPoolExecutor(max_workers=min(4,max(1,ctx.workers))) as pool:
        for i,(sid,ser,st,n,error) in enumerate(pool.map(one,sorted(raw)),1):
            qc.update(st); blocks+=n
            if error: failures[sid]=error
            if ser.y: series[sid]=ser
            if i%10==0 or i==len(raw):
                ctx.log(f"IMO Historie: {i}/{len(raw)} Stationen, {blocks} Stationsjahre, {len(failures)} offen.")
    if failures:
        for sid,why in list(failures.items())[:10]:
            ctx.log(f"IMO {sid}: {why}")
        raise src.BaselineIncomplete(f"IMO Historie bis {target}: {len(failures)} Stationen offen; "
                                     f"{blocks} Stationsjahre gesichert. Nächster Lauf setzt fort.")
    if not series:
        raise RuntimeError("IMO Historie ohne Tageswerte")
    return sc.new_history(target,series,stations,{"qc":dict(qc),"blocks":blocks,"notes":[
        f"IMO-Historie bis {target}: {len(series)} getrennte Reihen, {blocks} Stationsjahre.",
        f"Stationsjahre ohne verwertbare Tageswerte: {qc['empty_station_years']}.",
        "Klimamittel und Rekorde aus tatsächlichen Tageswerten, nicht aus Monatsdaten."]})

def load_current(ctx,raw):
    import europe_anomaly_stage_c as sc
    first,last=dt.date(ctx.year,1,1),min(dt.date(ctx.year,12,31),utc_today()-dt.timedelta(days=1))
    if first>last:
        return {},{},{},Counter()
    def one(sid):
        m=raw[sid]
        try:
            days,qc=parse_days(fetch_days(m["kind"],m["id"],first,last),m["kind"],first,last)
            return sid,days,qc,None
        except Exception as exc:
            return sid,[],Counter(),f"{type(exc).__name__}: {exc}"
    current,daily,errors,qc={},{},{},Counter()
    with ThreadPoolExecutor(max_workers=min(4,max(1,ctx.workers))) as pool:
        for i,(sid,days,st,error) in enumerate(pool.map(one,sorted(raw)),1):
            if error: errors[sid]=error
            if days:
                daily[sid]=days
                current.update(sc.current_from_days(sid,days,ctx.year))
            qc.update(st)
            if i%25==0 or i==len(raw):
                ctx.log(f"IMO Tageswerte {ctx.year}: {i}/{len(raw)}, {len(current)} mit Daten, {len(errors)} Fehler.")
    return current,daily,errors,qc

def pair_report(raw,stations,daily,hist,year):
    import europe_anomaly_stage_c as sc
    aws=[s for s,m in raw.items() if m["kind"]=="aws" and s in daily]
    out=[]
    for sid,m in sorted(raw.items()):
        if m["kind"]!="synop" or sid not in daily: continue
        near=sorted((sc._km(stations[sid],stations[a]),a) for a in aws)
        if not near or near[0][0]>2: continue
        dist,aid=near[0]
        def days(s):
            prev=(hist or {}).get("series",{}).get(s)
            prior=[(dt.date(y,mo,d),tx,tn) for y,mo,d,tx,tn in prev.items()
                   if y==year-1] if prev is not None else []
            return prior+daily[s]
        check=sc.join_check(days(sid),days(aid),min_days=300,min_share=0.98)
        out.append({"synop":sid,"aws":aid,"name":stations[sid].name,"distance_km":round(dist,2),**check})
    return out

def run(ctx,res):
    import europe_anomaly_stage_c as sc
    raw,stations=station_directory(fetch_stations(),ctx.year)
    if not raw: raise RuntimeError("Keine IMO-Temperaturstationen")
    # Preflight real routes only for a live run; offline fixtures exercise fetch_days directly.
    check_daily_endpoints()
    def build(target):
        return history_build(ctx,raw,stations,target)
    def close(year,hist):
        out=history_build(ctx,raw,stations,year,first_year=year)
        return {"series":out["series"],"stations":stations,"info":{"note":"IMO-Tageswerte"}}
    engines,cached,notes=sc.engines_for(ctx,res,build_full=build,close_year=close)
    stations.update({s:m for s,m in cached.items() if s not in stations})
    if ctx.baseline_only:
        return src._finish(res,ctx,engines,stations,{},notes)
    current,daily,errors,qc=load_current(ctx,raw)
    if not current: raise RuntimeError("IMO lieferte keine aktuellen Tageswerte")
    if "IC" in ctx.ghcn_handover and errors:
        raise RuntimeError(f"IMO: {len(errors)} Stationsabrufe fehlgeschlagen; vorhandenen Kartenbestand schützen.")
    hist=sc.load_history(ctx,KEY,ctx.cutoff)
    pairs=pair_report(raw,stations,daily,hist,ctx.year)
    today=utc_today()
    fresh=sum(any(tx is not None and tn is not None and (today-d).days<=3
                  for d,tx,tn in days) for days in daily.values())
    report={"year":ctx.year,"directory_stations":len(raw),"current_stations":len(current),
            "fresh_complete_stations":fresh,"errors":errors,"qc":dict(qc),"same_site_pairs":pairs,
            "synop_day_window_verified":False,"history_stations":len(engines)}
    path=ctx.cache_dir/"stage_c"/f"vedur_is_pruefung_{ctx.year}.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding="utf-8")
    notes=notes+[f"IMO: {len(current)} Stationen mit Tageswerten, {fresh} aktuell vollständig, {len(errors)} Abruffehler.",
                 "AWS und SYNOP getrennt; keine automatische Zusammenführung. SYNOP-Messfenster noch nicht bestätigt."]
    if "IC" in ctx.ghcn_handover:
        notes.append("Vorläufige Betreiberfreigabe: Unterschiede zu GHCN in Reykjavík, Dalatangi und Keflavík bleiben offen; SYNOP-Tagesfenster ungeklärt. Keine bestätigte Gleichwertigkeit mit GHCN.")
    return src._finish(res,ctx,engines,stations,current,notes)

def self_test():
    today=dt.date(2026,3,1)
    first,last=dt.date(2026,1,1),today
    rows=[{"time":"2026-02-27","tx":2.4,"tn":-1.2},
          {"time":"2026-02-28","tx":3.0,"tn":None},
          {"time":"2026-02-28","tx":4.0,"tn":-1},
          {"time":"2026-03-01","tx":4,"tn":0},
          {"time":"2026-02-26","tx":-5,"tn":5}]
    days,qc=parse_days(rows,"aws",first,last,today)
    assert days==[(dt.date(2026,2,27),24,-12),(dt.date(2026,2,28),None,-10)]
    assert qc["conflicts"]==qc["inverted"]==qc["bad_or_open_date"]==1
    syn,_=parse_days([{"time":"2026-02-28","txx":1.0,"tnn":-2.0}],"synop",first,last,today)
    assert syn==[(dt.date(2026,2,28),10,-20)]
    raw,meta=station_directory([{"station":1,"type":"sk","name":"Reykjavík","lat":64.1,"lon":-21.9,
                                "start":1949,"wigos":"0-20000-0-04030"},
                               {"station":1,"type":"sj","lat":64.1,"lon":-21.9,"start":1996},
                               {"station":2,"type":"sk","lat":64.1,"lon":-21.9,"start":1949,"ending":2000}],2026)
    assert set(raw)=={"VEDUR:sk:1","VEDUR:sj:1"} and meta["VEDUR:sk:1"].wmo=="04030"
    from unittest.mock import patch
    def missing(*args,**kwargs):
        raise urllib.error.HTTPError("https://api.vedur.is/weather/observations/aws/day",404,"Not Found",None,None)
    with patch(__name__+".fetch_json",side_effect=missing):
        assert fetch_days("aws",1475,first,last)==[]
        try:
            fetch_stations()
        except urllib.error.HTTPError as exc:
            assert exc.code==404
        else:
            raise AssertionError("Stationsverzeichnis 404 darf nicht als Datenlücke gelten")
    with patch(__name__+".fetch_json",side_effect=urllib.error.HTTPError("url",503,"Unavailable",None,None)):
        try:
            fetch_days("aws",1475,first,last)
        except urllib.error.HTTPError as exc:
            assert exc.code==503
        else:
            raise AssertionError("503 darf nicht als Datenlücke gelten")
    print("IMO Iceland self-test OK",flush=True)

if __name__=="__main__":
    self_test()
