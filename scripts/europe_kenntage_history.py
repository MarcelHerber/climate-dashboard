"""Read-only annual threshold summaries from the anomaly adapters' original daily series.

Never infer annual counts from climatology or records. A missing historical baseline is
not replaced by another source. Historical files are deterministic; current counts end
on index.data_through, matching the Kenntage page.
"""
from __future__ import annotations

import bisect
import calendar
import datetime as dt
import gzip
import json
import os
import pickle
from pathlib import Path

# Order is the frontend's predefined indicator order; integer thresholds are tenths °C.
DEFS = (
    ("frost", "n", "lt", 0), ("moderate", "n", "le", -50),
    ("severe", "n", "le", -100), ("extremefrost", "n", "le", -200),
    ("ice", "x", "lt", 0), ("cold", "x", "lt", 100), ("warm", "x", "ge", 200),
    ("summer", "x", "ge", 250), ("hot", "x", "ge", 300),
    ("veryhot", "x", "ge", 350), ("extremehot", "x", "ge", 400),
    ("tropical", "n", "ge", 200), ("verywarmnight", "n", "ge", 250),
    ("thaw", "b", "thaw", 0),
)
INDICATORS = [d[0] for d in DEFS]
PREFIX = {
    "chmi_cz": "CHMI:", "aemet_es": "AEMET:", "knmi_nl": "KNMI:",
    "rmi_be": "RMI:", "meteoswiss_ch": "METEOSWISS:", "dmi_dk": "DMI:",
    "smhi_se": "SMHI:", "frost_no": "FROST:", "fmi_fi": "FMI:",
    "hungaromet_hu": "HUNGAROMET:", "meteireann_ie": "METEIREANN:",
    "ilmateenistus_ee": "ILMATEENISTUS:", "arso_si": "ARSO:",
}
MISSING = -32768


def summarize(pairs):
    """One pair per actual calendar day, None/MISSING means no observation."""
    xs, ns, both, thaw = [], [], 0, 0
    for tx, tn in pairs:
        x = tx is not None and tx != MISSING
        n = tn is not None and tn != MISSING
        if x:
            xs.append(tx)
        if n:
            ns.append(tn)
        if x and n:
            both += 1
            thaw += tn < 0 < tx
    xs.sort()
    ns.sort()
    counts = []
    for _, family, op, threshold in DEFS:
        if family == "b":
            counts.append(thaw)
            continue
        vals = xs if family == "x" else ns
        if op == "lt":
            count = bisect.bisect_left(vals, threshold)
        elif op == "le":
            count = bisect.bisect_right(vals, threshold)
        else:
            count = len(vals) - bisect.bisect_left(vals, threshold)
        counts.append(count)
    return {"vx": len(xs), "vn": len(ns), "vb": both, "c": counts}


def valid_annual(row, days):
    if not isinstance(row, dict):
        return False
    vals = [row.get(k) for k in ("vx", "vn", "vb")]
    c = row.get("c")
    ok = lambda v: type(v) is int and 0 <= v <= days
    return (all(map(ok, vals)) and vals[2] <= min(vals[:2])
            and isinstance(c, list) and len(c) == len(DEFS)
            and all(ok(v) and v <= row["v" + d[1]] for v, d in zip(c, DEFS)))


def from_series(series, cutoff):
    years = {}
    for year, row in sorted(series.y.items()):
        if year > cutoff:
            continue
        if len(row) != 732:
            raise ValueError("Unexpected adapter series width")
        # Engine positions always include Feb 29, even in non-leap years.
        values = summarize((row[p], row[366+p]) for p in range(366)
                           if p != 59 or calendar.isleap(year))
        if not valid_annual(values, 366 if calendar.isleap(year) else 365):
            raise ValueError("Invalid annual summary")
        if values["vx"] or values["vn"]:
            years[year] = values
    return years


def cache_path(ctx, key, cutoff):
    return ctx.cache_dir / "kenntage_v1" / f"{key}_{cutoff}.pkl.gz"


def atomic_pickle(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wb", compresslevel=5) as f:
        pickle.dump(payload, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, path)


def load_history(ctx, key, cutoff):
    """Read only a complete adapter baseline for exactly the requested cutoff.
    A sidecar is independent of the anomaly engine's internal structure.
    """
    import europe_anomaly_sources as src
    import europe_climate_engine as E
    path = cache_path(ctx, key, cutoff)
    if path.exists() and not ctx.forced(key):
        with gzip.open(path, "rb") as f:
            p = pickle.load(f)
        if p.get("cutoff") == cutoff and p.get("indicators") == INDICATORS:
            return p
    if key == "vedur_is":
        import europe_anomaly_stage_c as sc
        hist = sc.load_history(ctx, key, cutoff)
        if hist is None:
            raise FileNotFoundError(f"{key}: no complete daily history through {cutoff}")
        out = {sid: years for sid, ser in hist["series"].items() if (years := from_series(ser, cutoff))}
        if not out:
            raise ValueError(f"{key}: no valid annual summaries")
        payload = {"cutoff": cutoff, "indicators": INDICATORS, "stations": out, "provisional": []}
        atomic_pickle(path, payload)
        return payload
    if key in src.CORE_BUILD_PREFIXES:
        prefix = src.CORE_BUILD_PREFIXES[key]
        files = sorted(ctx.adapters_dir.glob(f"{prefix}_through_{cutoff}_core*_h{src.HOOK_VERSION}.pkl.gz"))
        if len(files) != 1:
            raise FileNotFoundError(f"{key}: no unique adapter baseline through {cutoff}")
        base = src._load_pickle(files[0])
    elif key in src.BUILD_MODULES:
        mod = src._import(src.BUILD_MODULES[key])
        folder = Path(ctx.chmi_cache_dir) if key == "chmi_cz" and ctx.chmi_cache_dir else ctx.adapters_dir
        p = Path(mod.baseline_path(folder, cutoff))
        if not src._history_valid(mod, p, cutoff):
            raise FileNotFoundError(f"{key}: no complete adapter baseline through {cutoff}")
        base = src._load_pickle(p)
    else:
        raise FileNotFoundError(f"{key}: no historical adapter mapping")
    if key == "chmi_cz":
        holders = base["stations"]
    else:
        holders = base.get("states", base.get("records", {}))
    out = {}
    for raw, holder in holders.items():
        if not isinstance(holder, dict):
            continue
        ser = (src.series_from_chmi_packed(holder, MISSING) if key == "chmi_cz"
               else holder.get("_pk"))
        if not isinstance(ser, E.Series):
            continue
        years = from_series(ser, cutoff)
        if years:
            out[PREFIX.get(key, "") + str(raw)] = years
    if not out:
        raise ValueError(f"{key}: baseline contains no captured daily series")
    payload = {"cutoff": cutoff, "indicators": INDICATORS, "stations": out, "provisional": []}
    atomic_pickle(path, payload)
    return payload


def append_closed_year(ctx, key, year, days, provisional):
    """Called before the anomaly rollover drops its retained daily observations.
    Rebuild from the previous cutoff each time, so corrections never double-count.
    """
    previous = load_history(ctx, key, year - 1)
    stations = {sid: dict(values) for sid, values in previous["stations"].items()}
    for sid, rows in days.items():
        count = summarize((tx, tn) for _, _, tx, tn in rows)
        if not valid_annual(count, 366 if calendar.isleap(year) else 365):
            raise ValueError("Invalid closing annual count")
        if sid in stations:
            stations[sid][year] = count
    payload = {"cutoff": year, "indicators": INDICATORS, "stations": stations,
               "provisional": previous.get("provisional", []) + ([year] if provisional else [])}
    atomic_pickle(cache_path(ctx, key, year), payload)


def read_gz(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def history_entry(years, cutoff):
    good = sorted(y for y, row in years.items() if y <= cutoff and (row["vx"] or row["vn"]))
    if not good:
        return None
    y0 = good[0]
    rows = [years.get(y, {"vx": 0, "vn": 0, "vb": 0, "c": [0]*len(DEFS)})
            for y in range(y0, cutoff + 1)]
    for y, row in zip(range(y0, cutoff + 1), rows):
        if not valid_annual(row, 366 if calendar.isleap(y) else 365):
            raise ValueError(f"Invalid annual summary in {y}")
    return {"y0": y0, **{k: [r[k] for r in rows] for k in ("vx", "vn", "vb")},
            "c": [[r["c"][i] for r in rows] for i in range(len(DEFS))]}


def write_export(output, ctx):
    """Attach independent history/current files to an already validated map export.
    Current values are read from the exact published daily files, not a second feed.
    """
    import europe_anomaly_map as emap
    root = Path(output)
    index_path = root / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    if index.get("synthetic") or index["year"] != ctx.year:
        raise ValueError("Not a real matching-year export")
    p = read_gz(root / "stations.json.gz")
    if p["stations_id"] != index["stations_id"]:
        raise ValueError("Station index mismatch")
    f = {name: i for i, name in enumerate(p["fields"])}
    source_keys = [x["key"] if isinstance(x, dict) else x for x in p["sources"]]
    groups = {}
    for j, st in enumerate(p["stations"]):
        groups.setdefault(source_keys[st[f["source"]]], []).append((j, st[f["id"]]))
    historical, coverage, provisional = {}, {}, {}
    for key, entries in groups.items():
        try:
            data = load_history(ctx, key, ctx.cutoff)
            source_history = {}
            for j, sid in entries:
                years = data["stations"].get(sid)
                if years:
                    entry = history_entry(years, ctx.cutoff)
                    if entry:
                        source_history[str(j)] = entry
            historical.update(source_history)
            count = len(source_history)
            coverage[key] = {"available": count, "total": len(entries)}
            provisional[key] = data.get("provisional", [])
            ctx.log(f"Kenntage {key}: {count}/{len(entries)} historical stations")
        except Exception as exc:
            coverage[key] = {"available": 0, "total": len(entries), "error": str(exc)}
            ctx.log(f"Kenntage {key}: history unavailable ({exc})")
    if not historical:
        raise ValueError("No station has historical daily data")
    through = dt.date.fromisoformat(index["data_through"])
    elapsed = through.timetuple().tm_yday
    fields = {k: i for i, k in enumerate(index["fields"])}
    pairs = [[] for _ in p["stations"]]
    for md in sorted(index["day_station_counts"]):
        iso = f"{ctx.year}-{md}"
        if iso > through.isoformat():
            continue
        day = read_gz(root / "calendar" / f"{md}.json.gz")
        if day["stations_id"] != index["stations_id"] or day["date"] != iso:
            raise ValueError("Daily file belongs to another export")
        seen = set()
        for row in day["rows"]:
            j = row[fields["idx"]]
            if j in seen or not 0 <= j < len(pairs):
                raise ValueError("Invalid/duplicate daily station row")
            seen.add(j)
            pairs[j].append((row[fields["tx"]], row[fields["tn"]]))
    current = {}
    for j, rows in enumerate(pairs):
        if rows:
            a = summarize(rows)
            if not valid_annual(a, elapsed):
                raise ValueError(f"Invalid current summary for station {j}")
            current[str(j)] = a
    common = {"format": 1, "stations_id": index["stations_id"], "indicators": INDICATORS}
    hp, cp = "kenntage/history.json.gz", "kenntage/current.json.gz"
    emap._gz_json(root / hp, {**common, "last_year": ctx.cutoff, "stations": historical,
                              "provisional_by_source": provisional})
    emap._gz_json(root / cp, {**common, "year": ctx.year, "through": through.isoformat(), "stations": current})
    index["kenntage"] = {"history": hp, "current": cp, "coverage": coverage,
                         "historical_stations": len(historical), "current_stations": len(current),
                         "first_year": min(e["y0"] for e in historical.values()), "last_year": ctx.cutoff}
    tmp = index_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, index_path)
    return index["kenntage"]


def try_export(output, ctx):
    try:
        return write_export(output, ctx)
    except Exception as exc:
        ctx.log(f"WARNING: Kenntage export unavailable; existing anomaly export retained ({type(exc).__name__}: {exc})")
        return None
