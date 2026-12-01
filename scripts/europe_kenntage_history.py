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
from array import array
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
SENT = 32767                      # empty cell of a daily minimum (the maximum uses MISSING)
VALUE_LIMIT = 1500                # +-150 degC in tenths, same safety net as the engine
COUNTRY_SERIES = ("tx_max", "tx_min", "tn_max", "tn_min", "thaw")
COUNTRY_VERSION = 1
GOOD_SHARE = (4, 5)               # a station "covers" a year with at least 4/5 of its days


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


def baseline_series(ctx, key, cutoff):
    """Yield (export station id, E.Series) for every adapter-baseline station with a captured daily series.
    The single reader for station and country summaries, so both always see exactly the same stations.
    """
    import europe_anomaly_sources as src
    import europe_climate_engine as E
    # Stage C adapters preserve full original daily series under stage_c/.
    # Station and country sidecars must use the identical native IDs.
    if key in ("anm_ro", "vedur_is", "meteolux_lu", "metoffice_uk"):
        import europe_anomaly_stage_c as sc
        hist = sc.load_history(ctx, key, cutoff)
        if hist is None:
            raise FileNotFoundError(f"{key}: no complete daily history through {cutoff}")
        for sid, ser in hist["series"].items():
            if isinstance(ser, E.Series):
                yield sid, ser
        return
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
    for raw, holder in holders.items():
        if not isinstance(holder, dict):
            continue
        ser = (src.series_from_chmi_packed(holder, MISSING) if key == "chmi_cz"
               else holder.get("_pk"))
        if isinstance(ser, E.Series):
            yield PREFIX.get(key, "") + str(raw), ser


def load_history(ctx, key, cutoff):
    """Read only a complete adapter baseline for exactly the requested cutoff.
    A sidecar is independent of the anomaly engine's internal structure.
    """
    path = cache_path(ctx, key, cutoff)
    if path.exists() and not ctx.forced(key):
        with gzip.open(path, "rb") as f:
            p = pickle.load(f)
        if p.get("cutoff") == cutoff and p.get("indicators") == INDICATORS:
            return p
    out = {}
    for sid, ser in baseline_series(ctx, key, cutoff):
        years = from_series(ser, cutoff)
        if years:
            out[sid] = years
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
    try:                                  # the country sidecar is optional and must never endanger the station history
        append_closed_countries(ctx, key, year, days)
    except Exception as exc:
        _log(ctx, f"Kenntage-Länder {key}: Jahresabschluss {year} nicht gespeichert ({type(exc).__name__}: {exc}).")


# ---------------------------------------------------------------------------- country aggregation
# A country day counts when at least one station of the country reaches the threshold. To allow any threshold the
# exports keep, per country and calendar day, the highest/lowest Tmax and Tmin over all stations (tenths of a degree)
# and a flag for "some station had Tmin < 0 < Tmax". Countries are never merged across sources.
def _log(ctx, message):
    getattr(ctx, "log", print)(message)


def good(valid, days):
    return valid * GOOD_SHARE[1] >= days * GOOD_SHARE[0]


class CountryYear:
    """Per-day extremes and station counts of one country in one year."""
    __slots__ = ("n", "xmax", "xmin", "nmax", "nmin", "thaw", "tvalid", "nx", "nn", "nb", "gx", "gn", "gb")

    def __init__(self, n):
        self.n = n
        self.xmax, self.xmin = [MISSING] * n, [SENT] * n
        self.nmax, self.nmin = [MISSING] * n, [SENT] * n
        self.thaw, self.tvalid = [0] * n, [0] * n
        self.nx = self.nn = self.nb = self.gx = self.gn = self.gb = 0


def fold_station_year(cy, tx, tn):
    """Fold one station-year (sequences of cy.n tenths, MISSING for no observation) into the country."""
    n = cy.n
    if len(tx) != n or len(tn) != n:
        raise ValueError("Series length does not match the year")
    vx, vn = n - tx.count(MISSING), n - tn.count(MISSING)
    if vx:
        cy.xmax = list(map(max, cy.xmax, tx))
        cy.xmin = list(map(min, cy.xmin, [SENT if v == MISSING else v for v in tx]))
        cy.nx += 1
        cy.gx += good(vx, n)
    if vn:
        cy.nmax = list(map(max, cy.nmax, tn))
        cy.nmin = list(map(min, cy.nmin, [SENT if v == MISSING else v for v in tn]))
        cy.nn += 1
        cy.gn += good(vn, n)
    if vx and vn:
        vb, tv, th = 0, cy.tvalid, cy.thaw
        for i in range(n):
            a, b = tx[i], tn[i]
            if a != MISSING and b != MISSING:
                vb += 1
                tv[i] = 1
                if b < 0 < a:
                    th[i] = 1
        if vb:
            cy.nb += 1
            cy.gb += good(vb, n)


def pack_country_year(cy):
    return {"xmax": array("h", cy.xmax), "xmin": array("h", cy.xmin), "nmax": array("h", cy.nmax),
            "nmin": array("h", cy.nmin), "thaw": bytes(cy.thaw), "tvalid": bytes(cy.tvalid),
            "nx": cy.nx, "nn": cy.nn, "nb": cy.nb, "gx": cy.gx, "gn": cy.gn, "gb": cy.gb}


def valid_country_year(row, days, members=None):
    """Structural and logical checks of one packed country-year. Returns True/False, never raises."""
    try:
        if not isinstance(row, dict):
            return False
        arrays = [row[k] for k in ("xmax", "xmin", "nmax", "nmin")]
        flags = [row["thaw"], row["tvalid"]]
        if any(len(a) != days for a in arrays) or any(len(a) != days for a in flags):
            return False
        counts = [row[k] for k in ("nx", "nn", "nb", "gx", "gn", "gb")]
        if any(type(c) is not int or c < 0 for c in counts):
            return False
        nx, nn, nb, gx, gn, gb = counts
        if members is not None and max(counts) > members:
            return False
        if gx > nx or gn > nn or gb > nb or nb > min(nx, nn):
            return False
        for hi, lo, no_hi, no_lo in ((row["xmax"], row["xmin"], nx, nx), (row["nmax"], row["nmin"], nn, nn)):
            for h, l in zip(hi, lo):
                if (h == MISSING) != (l == SENT):
                    return False
                if h != MISSING and not (-VALUE_LIMIT <= l <= h <= VALUE_LIMIT):
                    return False
            if (no_hi == 0) != all(h == MISSING for h in hi):
                return False
        for t, v, a, b in zip(row["thaw"], row["tvalid"], row["xmax"], row["nmax"]):
            if t not in (0, 1) or v not in (0, 1) or t > v or (v and (a == MISSING or b == MISSING)):
                return False
        return (nb == 0) == (sum(row["tvalid"]) == 0)
    except (KeyError, TypeError, ValueError):
        return False


def country_counts(row):
    """Event days and valid days of every indicator, in DEFS order, from the per-day extremes."""
    out = []
    days = len(row["xmax"])
    vx = days - row["xmax"].count(MISSING)
    vn = days - row["nmax"].count(MISSING)
    vb = sum(row["tvalid"])
    for _, family, op, threshold in DEFS:
        if family == "b":
            out.append((sum(row["thaw"]), vb))
            continue
        valid = vx if family == "x" else vn
        if op == "ge":
            arr = row["xmax"] if family == "x" else row["nmax"]
            count = sum(1 for v in arr if v != MISSING and v >= threshold)
        else:
            arr = row["xmin"] if family == "x" else row["nmin"]
            if op == "lt":
                count = sum(1 for v in arr if v != SENT and v < threshold)
            else:
                count = sum(1 for v in arr if v != SENT and v <= threshold)
        out.append((count, valid))
    return out


def countries_cache_path(ctx, key, cutoff):
    return ctx.cache_dir / "kenntage_countries_v1" / f"{key}_{cutoff}.pkl.gz"


def _year_slices(row, year):
    # Engine positions always include Feb 29; common years drop that slot.
    if calendar.isleap(year):
        return row[0:366], row[366:732]
    return row[0:59] + row[60:366], row[366:425] + row[426:732]


def build_countries(ctx, key, cutoff, country_of):
    """Country summaries of one source from its complete adapter baseline.
    country_of: station id -> country code for exactly the stations that are part of the export with a history.
    """
    accs, seen = {}, set()
    for sid, ser in baseline_series(ctx, key, cutoff):
        cc = country_of.get(sid)
        if cc is None:
            continue
        for year, row in sorted(ser.y.items()):
            if year > cutoff:
                continue
            if len(row) != 732:
                raise ValueError("Unexpected adapter series width")
            tx, tn = _year_slices(row, year)
            if tx.count(MISSING) == len(tx) and tn.count(MISSING) == len(tn):
                continue
            by_year = accs.setdefault(cc, {})
            cy = by_year.get(year)
            if cy is None:
                cy = by_year[year] = CountryYear(len(tx))
            fold_station_year(cy, tx, tn)
            seen.add(sid)
    if not accs:
        raise ValueError(f"{key}: baseline contains no daily series of the exported stations")
    countries = {cc: {y: pack_country_year(cy) for y, cy in sorted(by_year.items())} for cc, by_year in accs.items()}
    return {"version": COUNTRY_VERSION, "cutoff": cutoff, "indicators": INDICATORS, "key": key,
            "country_of": dict(country_of), "countries": countries}


def _read_countries_cache(path, key, cutoff):
    if not path.exists():
        return None
    try:
        with gzip.open(path, "rb") as f:
            p = pickle.load(f)
    except Exception:
        return None
    ok = (isinstance(p, dict) and p.get("version") == COUNTRY_VERSION and p.get("cutoff") == cutoff
          and p.get("key") == key and p.get("indicators") == INDICATORS
          and isinstance(p.get("country_of"), dict) and isinstance(p.get("countries"), dict))
    return p if ok else None


def load_countries(ctx, key, cutoff, country_of):
    """Country sidecar for exactly this cutoff and exactly these stations.
    A changed station list is rebuilt from the baseline. Without a baseline (restored read-only cache, year rollover)
    the sidecar is kept only when every one of its stations is still an export station of the same country; stations
    added later then simply have no country history, just as they have no station history.
    """
    path = countries_cache_path(ctx, key, cutoff)
    cached = None if ctx.forced(key) else _read_countries_cache(path, key, cutoff)
    if cached is not None and cached["country_of"] == country_of:
        return cached
    try:
        fresh = build_countries(ctx, key, cutoff, country_of)
    except FileNotFoundError:
        if cached is not None and all(country_of.get(s) == c for s, c in cached["country_of"].items()):
            _log(ctx, f"Kenntage-Länder {key}: {len(country_of) - len(cached['country_of'])} neue Stationen ohne Länderhistorie "
                      f"(Baseline nicht verfügbar, Länder-Cache bleibt bestehen).")
            return cached
        raise
    atomic_pickle(path, fresh)
    return fresh


def day_index(year, month, day):
    return dt.date(year, month, day).timetuple().tm_yday - 1     # ValueError for an impossible date


def append_closed_countries(ctx, key, year, days):
    """Extend the country sidecar of year-1 by the closing year. Rebuilt from year-1 each time (no double counting).
    Only stations that were part of the previous country sidecar contribute, like in the station history.
    """
    prev = _read_countries_cache(countries_cache_path(ctx, key, year - 1), key, year - 1)
    if prev is None:
        raise FileNotFoundError(f"no country sidecar through {year - 1}")
    n = 366 if calendar.isleap(year) else 365
    accs = {}
    for sid, rows in days.items():
        cc = prev["country_of"].get(sid)
        if cc is None:
            continue
        tx, tn = [MISSING] * n, [MISSING] * n
        for month, day, a, b in rows:
            i = day_index(year, month, day)
            for target, v in ((tx, a), (tn, b)):
                if v is None:
                    continue
                if type(v) is not int or not -VALUE_LIMIT <= v <= VALUE_LIMIT:
                    raise ValueError(f"Invalid closing value {v!r}")
                target[i] = v
        if tx.count(MISSING) == n and tn.count(MISSING) == n:
            continue
        cy = accs.setdefault(cc, CountryYear(n))
        fold_station_year(cy, tx, tn)
    countries = {cc: dict(years) for cc, years in prev["countries"].items()}
    for cc, cy in accs.items():
        countries.setdefault(cc, {})[year] = pack_country_year(cy)
    payload = {"version": COUNTRY_VERSION, "cutoff": year, "indicators": INDICATORS, "key": key,
               "country_of": dict(prev["country_of"]), "countries": countries}
    atomic_pickle(countries_cache_path(ctx, key, year), payload)


def read_gz(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def series_lists(row, days):
    """JSON lists of one packed country-year; a year without any station value becomes all-null."""
    if row is None:
        return {name: [None] * days for name in COUNTRY_SERIES}
    cut = lambda values, empty: [None if v == empty else v for v in values]
    return {"tx_max": cut(row["xmax"], MISSING), "tx_min": cut(row["xmin"], SENT),
            "tn_max": cut(row["nmax"], MISSING), "tn_min": cut(row["nmin"], SENT),
            "thaw": [t if v else None for t, v in zip(row["thaw"], row["tvalid"])]}


def cross_check_country(cc, year, row, station_rows):
    """The country figures must be explained by the independent station history of the same stations:
    an event day of the country is an event day of at least one station and of at most all of them,
    and the station counts equal the number of member stations with any / enough observations.
    """
    days = len(row["xmax"])
    for i, ((count, valid), (name, family, _op, _t)) in enumerate(zip(country_counts(row), DEFS)):
        events = [r["c"][i] for r in station_rows]
        observed = [r["v" + family] for r in station_rows]
        if count > valid or valid > days:
            raise ValueError(f"{cc} {year} {name}: events {count} exceed valid days {valid}/{days}")
        if events and (max(events) > count or count > sum(events)):
            raise ValueError(f"{cc} {year} {name}: country events {count} outside the station range "
                             f"{max(events)}..{sum(events)}")
        if observed and (max(observed) > valid or valid > sum(observed)):
            raise ValueError(f"{cc} {year} {name}: country valid days {valid} outside the station range "
                             f"{max(observed)}..{sum(observed)}")
        if not observed and (count or valid):
            raise ValueError(f"{cc} {year} {name}: values without any member station")
    for fam, any_key, good_key in (("x", "nx", "gx"), ("n", "nn", "gn"), ("b", "nb", "gb")):
        valids = [r["v" + fam] for r in station_rows]
        if row[any_key] != sum(1 for v in valids if v > 0) or row[good_key] != sum(1 for v in valids if good(v, days)):
            raise ValueError(f"{cc} {year}: station counts {any_key}/{good_key} do not match the station history")


def build_current_countries(root, ctx, index, stations, f):
    """Per-country daily extremes of the current year, read from the published daily files (no second feed).
    Every export station of the country counts, including stations that have no history yet.
    """
    through = dt.date.fromisoformat(index["data_through"])
    elapsed = through.timetuple().tm_yday
    fields = {k: i for i, k in enumerate(index["fields"])}
    per = {}
    for md in sorted(index["day_station_counts"]):
        iso = f"{ctx.year}-{md}"
        if iso > through.isoformat():
            continue
        pos = day_index(ctx.year, int(md[:2]), int(md[3:]))
        if not 0 <= pos < elapsed:
            raise ValueError(f"Daily file {md} outside the elapsed year")
        day = read_gz(root / "calendar" / f"{md}.json.gz")
        if day["stations_id"] != index["stations_id"] or day["date"] != iso:
            raise ValueError("Daily file belongs to another export")
        for row in day["rows"]:
            j = row[fields["idx"]]
            if not 0 <= j < len(stations):
                raise ValueError("Invalid daily station row")
            arrays = per.get(j)
            if arrays is None:
                arrays = per[j] = ([MISSING] * elapsed, [MISSING] * elapsed)
            for target, name in ((arrays[0], "tx"), (arrays[1], "tn")):
                v = row[fields[name]]
                if v is None:
                    continue
                if type(v) is not int or not -VALUE_LIMIT <= v <= VALUE_LIMIT:
                    raise ValueError(f"Invalid {name} value {v!r}")
                target[pos] = v
    totals, accs = {}, {}
    for j, st in enumerate(stations):
        totals[st[f["country"]]] = totals.get(st[f["country"]], 0) + 1
    for j, (tx, tn) in sorted(per.items()):
        cc = stations[j][f["country"]]
        cy = accs.get(cc)
        if cy is None:
            cy = accs[cc] = CountryYear(elapsed)
        fold_station_year(cy, tx, tn)
    out = {}
    for cc, cy in sorted(accs.items()):
        row = pack_country_year(cy)
        if not valid_country_year(row, elapsed, totals[cc]):
            raise ValueError(f"Invalid current country summary for {cc}")
        out[cc] = {"stations_total": totals[cc], **{k: row[k] for k in ("nx", "nn", "nb", "gx", "gn", "gb")},
                   **series_lists(row, elapsed)}
    return through, out


def write_countries(root, ctx, index, stations, f, members, datas):
    """Country history and current year. members: key -> {station id: country code} of exported stations with a
    history; datas: key -> station sidecar. Anything unverifiable is listed under "skipped", never replaced.
    """
    import re
    import europe_anomaly_map as emap
    owners = {}
    for key, m in members.items():
        for cc in set(m.values()):
            owners.setdefault(cc, set()).add(key)
    skipped = {cc: "Stationen stammen aus mehreren Quellen; Quellen werden nicht gemischt"
               for cc, keys in owners.items() if len(keys) > 1}
    meta, written = {}, 0
    cutoff = ctx.cutoff
    out_dir = root / "kenntage" / "countries"
    totals = {}
    for st in stations:
        totals[st[f["country"]]] = totals.get(st[f["country"]], 0) + 1
    for key in sorted(members):
        country_of = {s: c for s, c in members[key].items() if c not in skipped}
        if not country_of:
            continue
        try:
            data = load_countries(ctx, key, cutoff, country_of)
        except Exception as exc:
            for cc in set(country_of.values()):
                skipped[cc] = f"{key}: {type(exc).__name__}: {exc}"
            _log(ctx, f"Kenntage-Länder {key}: nicht verfügbar ({type(exc).__name__}: {exc})")
            continue
        station_years = datas[key]["stations"]
        for cc in sorted(set(country_of.values())):
            try:
                if not re.fullmatch(r"[A-Z]{2}", cc):
                    raise ValueError("unexpected country code")
                years = data["countries"].get(cc)
                if not years:
                    raise ValueError("keine Tageswerte in der Historie")
                mem = [s for s, c in data["country_of"].items() if c == cc and country_of.get(s) == cc]
                y0 = min(years)
                if max(years) > cutoff:
                    raise ValueError("Länderdaten reichen über den Stichtag hinaus")
                rows, counts = [], {k: [] for k in ("nx", "nn", "nb", "gx", "gn", "gb", "dx", "dn", "db")}
                for y in range(y0, cutoff + 1):
                    days = 366 if calendar.isleap(y) else 365
                    row = years.get(y)
                    if row is not None:
                        if not valid_country_year(row, days, len(mem)):
                            raise ValueError(f"inkonsistente Länderwerte {y}")
                        cross_check_country(cc, y, row, [station_years[s][y] for s in mem if y in station_years[s]])
                    rows.append(row)
                    for k in ("nx", "nn", "nb", "gx", "gn", "gb"):
                        counts[k].append(0 if row is None else row[k])
                    counts["dx"].append(0 if row is None else days - row["xmax"].count(MISSING))
                    counts["dn"].append(0 if row is None else days - row["nmax"].count(MISSING))
                    counts["db"].append(0 if row is None else sum(row["tvalid"]))
                for name in COUNTRY_SERIES:
                    lists = [series_lists(r, 366 if calendar.isleap(y0 + t) else 365)[name] for t, r in enumerate(rows)]
                    emap._gz_json(out_dir / f"{cc}.{name}.json.gz",
                                  {"format": 1, "stations_id": index["stations_id"], "country": cc, "series": name,
                                   "y0": y0, "last_year": cutoff, "years": lists})
                    written += 1
                meta[cc] = {"source": key, "y0": y0, "stations_total": totals[cc], "stations_history": len(mem),
                            "provisional": list(datas[key].get("provisional", [])), **counts}
            except Exception as exc:
                skipped[cc] = f"{type(exc).__name__}: {exc}"
                meta.pop(cc, None)
                _log(ctx, f"Kenntage-Länder {key}/{cc}: nicht exportiert ({exc})")
    if not meta:
        raise ValueError("Kein Land mit prüfbarer Historie: " + "; ".join(f"{c}: {r}" for c, r in sorted(skipped.items())))
    through, current = build_current_countries(root, ctx, index, stations, f)
    common = {"format": 1, "stations_id": index["stations_id"], "indicators": INDICATORS}
    mp, cp = "kenntage/countries.json.gz", "kenntage/countries_current.json.gz"
    emap._gz_json(root / mp, {**common, "series": list(COUNTRY_SERIES), "last_year": cutoff,
                              "good_share": GOOD_SHARE[0] / GOOD_SHARE[1], "countries": dict(sorted(meta.items())),
                              "skipped": dict(sorted(skipped.items()))})
    emap._gz_json(root / cp, {**common, "year": ctx.year, "through": through.isoformat(),
                              "countries": current})
    _log(ctx, f"Kenntage-Länder: {len(meta)} Länder, {len(skipped)} ausgelassen")
    return {"meta": mp, "current": cp, "dir": "kenntage/countries/", "series": list(COUNTRY_SERIES),
            "countries": len(meta), "skipped": dict(sorted(skipped.items())),
            "first_year": min(m["y0"] for m in meta.values()), "last_year": cutoff}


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
    members, datas = {}, {}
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
            datas[key] = data
            members[key] = {sid: p["stations"][j][f["country"]] for j, sid in entries if str(j) in source_history}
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
    try:                                  # optional country view; a failure is reported in the index, never hidden
        index["kenntage"]["countries"] = write_countries(root, ctx, index, p["stations"], f, members, datas)
    except Exception as exc:
        index["kenntage"]["countries_error"] = f"{type(exc).__name__}: {exc}"
        ctx.log(f"Kenntage-Länder: Export nicht verfügbar ({type(exc).__name__}: {exc})")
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
