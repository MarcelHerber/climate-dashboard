#!/usr/bin/env python3
"""Independent, resumable history warm-up for observed, unambiguously mapped SYNOP stations."""
import argparse
import logging
import shutil
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from synop_anomalies import Config, Monitor
from synop_anomalies.http import RequestsClient
from update_synop_preliminary import station_history

BOOT = Path(".cache/synop-bootstrap")
LIVE = Path(".cache/synop-preliminary")

def eligible_ids(index, wmos):
    ids=set()
    for wmo in wmos:
        info=index.get(wmo)
        if not info.ghcnd_id or info.lat is None or info.lon is None:
            continue
        if not (-90<=info.lat<=90 and -180<=info.lon<=180):
            continue
        if any(abs(s.lat-info.lat)>.25 or abs(s.lon-info.lon)>.25 for s in index.candidates.get(wmo,[])):
            continue
        ids.add(info.ghcnd_id)
    return sorted(ids)

def seed_history(source, target):
    target.mkdir(parents=True,exist_ok=True)
    for p in source.glob("*.csv.gz"):
        if not p.name.endswith(".tmp.gz") and not (target/p.name).exists():
            shutil.copyfile(p,target/p.name)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,default=4,choices=range(1,5))
    parser.add_argument("--seconds",type=int,default=2700)
    args=parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    db=LIVE/"synop.sqlite"
    if not db.is_file():
        raise SystemExit("No live SQLite cache restored; run ingest first")
    with sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True) as conn:
        wmos=[row[0] for row in conn.execute("SELECT DISTINCT station FROM reports WHERE temp IS NOT NULL OR tmax IS NOT NULL OR tmin IS NOT NULL")]
    # Use the same station mapping as the live exporter, but an independent cache.
    monitor=Monitor(Config(data_dir=BOOT,http_timeout_s=20,http_retries=1))
    try:
        gids=eligible_ids(monitor.stations,wmos)
    finally:
        monitor.close()
    if not gids:
        raise SystemExit("No eligible mapped stations")
    history=BOOT/"history-v1"
    seed_history(LIVE/"history-v1",history)
    pending=[gid for gid in gids if not (history/(gid+".csv.gz")).exists() and not ((history/(gid+".csv.missing")).exists() and time.time()-(history/(gid+".csv.missing")).stat().st_mtime<7*86400)]
    print(f"Observed WMO stations={len(wmos)} eligible GHCN IDs={len(gids)} remaining={len(pending)}",flush=True)
    deadline=time.monotonic()+max(1,args.seconds)
    lock=threading.Lock()
    local=threading.local()
    next_request=0.0
    # At most two new station requests per second globally, even with four workers.
    def download(gid):
        nonlocal next_request
        if time.monotonic()>=deadline:
            return "deferred"
        with lock:
            delay=max(0,next_request-time.monotonic())
            next_request=max(next_request,time.monotonic())+.5
        if delay:
            time.sleep(delay)
        if time.monotonic()>=deadline:
            return "deferred"
        if not hasattr(local,"client"):
            local.client=RequestsClient(timeout=20,retries=1,user_agent="climate-dashboard-synop-history/1.0")
        context=SimpleNamespace(config=Config(data_dir=BOOT),client=local.client)
        try:
            obs,_=station_history(context,gid,True)
            return "cached" if obs is not None and not obs.empty else "unavailable"
        except Exception as exc:
            logging.warning("%s: %s",gid,exc)
            return "failed"
    counts={}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for i,status in enumerate(pool.map(download,pending),1):
            counts[status]=counts.get(status,0)+1
            if i%100==0:
                print(f"{i}/{len(pending)} {counts}",flush=True)
    cached=sum((history/(gid+".csv.gz")).exists() for gid in gids)
    missing=sum((history/(gid+".csv.missing")).exists() for gid in gids)
    print(f"History cache: {cached}/{len(gids)} files, {missing} missing markers, outcomes={counts}",flush=True)
    if cached==0:
        raise SystemExit("No history files acquired")
if __name__=="__main__":
    main()
