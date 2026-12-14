#!/usr/bin/env python3
"""Probe-Jahreswechsel des Europa-Anomaliemonitors: im Dezember, mit echten Quellen, auf einer Kopie des Caches.

Simuliert den ersten Lauf des neuen Jahres (Standard: 5. Januar) mit dem echten Cache und den echten Adaptern:

1. Jahresabschluss: Jede Quelle ruft das laufende Jahr mit den unveränderten Adaptern ab und hängt es an ihren
   Engine-Stand bis zum Vorjahr an (Jahresvorrat, Abdeckungsprüfung, Frist wie am 1. Januar). Erwartet wird
   "vorläufig", weil das Jahresende im Dezember noch nicht geliefert sein kann.
2. Adapter-Historie: Die zehn Current-Adapter, die ihre eigene Baseline "bis year-1" lesen, müssen über den Fallback die
   vorhandene Baseline finden, und diese muss alle Engine-Stationen kennen.
3. Kein Neuaufbau: Danach liegt der Engine-Stand bis zum abgeschlossenen Jahr vor; der Lauf des neuen Jahres lädt ihn.
   Daten des neuen Jahres werden nicht abgefragt (die gibt es im Dezember noch nicht).
4. Referenzwerte und Rekorde: Gegenüber dem Stand bis zum Vorjahr bleiben die Klimamittel aller fünf Referenzperioden
   unverändert, je Kalendertag kommt höchstens ein Messjahr hinzu, Rekorde ändern sich nur durch Werte des
   abgeschlossenen Jahres und werden nie schwächer, keine Station geht verloren.
5. Kenntage: Die Kenntage-Historie bis zum abgeschlossenen Jahr liegt vor und enthält dieses Jahr. (Der Abschluss
   protokolliert Fehler hier nur; ohne diese Prüfung fehlte das Jahr den Kenntagen unbemerkt.)

Standardauswahl "published": alle Quellen, die die Karte veröffentlicht (Stufen A bis B2.3 und die per
europe_anomaly_ghcn_handover.json freigegebenen Stufe-C-Quellen). Abgleich mit europe_anomaly/index.json: Eine
veröffentlichte Quelle, die nicht simuliert wurde, ist ein Problem.

Quellen, deren historischer Aufbau noch läuft (etwa Spanien), werden nicht fortgesetzt; geprüft wird nur, dass der Aufbau
am Jahreswechsel als unterbrochen erkannt würde. Nichts wird veröffentlicht; der Workflow lädt den GitHub-Cache nur.
Exit-Code 1, wenn eine Quelle den Jahreswechsel nicht ohne Eingriff überstehen würde.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import europe_anomaly_sources as src  # noqa: E402
import europe_climate_engine as E  # noqa: E402

OK, INFO, PROBLEM = "ok", "info", "problem"


def default_sim_date(today: Optional[dt.date] = None) -> dt.date:
    today = today or dt.datetime.now(dt.timezone.utc).date()
    return dt.date(today.year + 1, 1, 5)


def probe_history(ctx: src.Ctx, key: str, engines: Dict[str, Any]) -> Dict[str, Any]:
    """Findet der Current-Adapter im neuen Jahr eine Baseline, und kennt sie alle Engine-Stationen?"""
    name = src.HISTORY_MODULES.get(key)
    if not name:
        return {"status": OK, "detail": "Adapter liest keine eigene Historie"}
    wanted = ctx.cutoff
    hist = src._import(name)
    try:
        with src.history_fallback(ctx, key, ctx.year) as found:
            if found is None:
                return {"status": PROBLEM, "detail": f"keine vollständige Adapter-Baseline bis {wanted} oder älter"}
            path = Path(hist.baseline_path(ctx.adapters_dir, wanted))          # im Fallback: Baseline bis ``found``
            obj = hist.load_baseline(ctx.adapters_dir, wanted) if hasattr(hist, "load_baseline") else src._load_pickle(path)
    except Exception as exc:
        return {"status": PROBLEM, "detail": f"Adapter-Baseline nicht lesbar: {type(exc).__name__}: {exc}"}
    known = set()
    for field in ("records", "inventory", "stations"):
        part = obj.get(field) if isinstance(obj, dict) else None
        if isinstance(part, dict):
            known.update(str(k) for k in part)
    raw = {sid.split(":", 1)[1] for sid in engines if ":" in sid}
    missing = sorted(raw - known)
    share = 1.0 if not raw else (len(raw) - len(missing)) / len(raw)
    out = {"status": OK if not missing else PROBLEM, "baseline_cutoff": found, "fallback": found != wanted,
           "file": path.name, "engine_stations": len(raw), "engine_stations_known": round(share, 4)}
    if missing:
        out["detail"] = f"{len(missing)} Engine-Stationen fehlen im Stationsverzeichnis (z. B. {', '.join(missing[:5])})"
    return out


PUBLISHED = "published"
ROOT = Path(__file__).resolve().parent.parent


def published_specs() -> List[src.Spec]:
    """Was die Karte veröffentlicht: Stufen A bis B2.3 und die freigegebenen Stufe-C-Quellen (Übergabedatei)."""
    import europe_anomaly_stage_c as stage_c
    approved = stage_c.load_handover(Path(__file__).resolve().parent / "europe_anomaly_ghcn_handover.json")
    return [s for s in src.SPECS if s.run is not None and (s.stage != "C" or set(s.ghcn_codes) & approved)]


def resolve_specs(tokens: List[str]) -> List[src.Spec]:
    if PUBLISHED in tokens:
        chosen = {s.key: s for s in published_specs()}
        rest = [t for t in tokens if t != PUBLISHED]
        if rest:
            chosen.update({s.key: s for s in src.select_specs(rest)})
        return [s for s in src.SPECS if s.key in chosen]
    return src.select_specs(tokens)


def unsimulated_published(specs: List[src.Spec], index_path: Path) -> List[str]:
    """Veröffentlichte Quellen (öffentlicher Index), die diese Simulation nicht abdeckt."""
    try:
        index = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    done = {s.key for s in specs}
    return sorted(s["key"] for s in index.get("sources", [])
                  if s.get("status") == "ok" and (s.get("stations") or 0) > 0 and s["key"] not in done)


def _rec_change_ok(before: tuple, after: tuple, year: int, higher: bool) -> bool:
    """Rekord (Wert, Datum, Anzahl) nach Anhängen eines Jahres: neu nur mit Datum im Jahr, gleich nur mit Zähler +1."""
    if before == after:
        return True
    (va, da, ka), (vb, db, kb) = before, after
    if kb == 1 and db // 10000 == year and (ka == 0 or (vb > va if higher else vb < va)):
        return True
    return ka > 0 and vb == va and db == da and kb == min(ka + 1, 255)


def check_engine_rollover(prev: Dict[str, Any], new: Dict[str, Any], year: int) -> Dict[str, Any]:
    """Referenzwerte unverändert, Messjahre +0/+1, Rekorde nur durch Werte aus ``year`` und nie schwächer."""
    issues: List[str] = []
    lost = sorted(set(prev) - set(new))
    if lost:
        issues.append(f"{len(lost)} Stationen verloren (z. B. {', '.join(lost[:3])})")
    changed_records = appended = 0
    for sid, before in prev.items():
        after = new.get(sid)
        if not before or not after:
            continue
        station_appended = False
        for el in E.ELEMENTS:
            a, b = before.get(el), after.get(el)
            if a is None:
                if b is not None and any(v != E.NA for arr in b["nrm"] for v in arr):
                    issues.append(f"{sid} {el}: Referenzwerte aus dem Nichts")
                continue
            if b is None:
                issues.append(f"{sid} {el}: Element verschwunden")
                continue
            if a["nrm"] != b["nrm"] or a["ok"] != b["ok"]:
                issues.append(f"{sid} {el}: Referenzwerte verändert")
            steps = {y - x for x, y in zip(a["n"], b["n"])}
            if not steps <= {0, 1}:
                issues.append(f"{sid} {el}: Messjahre um {sorted(steps - {0, 1})[:3]} verändert")
            station_appended |= 1 in steps
            for which, higher in (("hi", True), ("lo", False)):
                if which not in a:
                    continue
                ra, rb = a[which], b[which]
                for p in range(366):
                    old, cur = (ra[0][p], ra[1][p], ra[2][p]), (rb[0][p], rb[1][p], rb[2][p])
                    if old != cur:
                        changed_records += 1
                        if not _rec_change_ok(old, cur, year, higher):
                            issues.append(f"{sid} {el} {which} {E.CYCLE[p]}: Rekord {old} -> {cur}")
                            break
        appended += station_appended
        if len(issues) > 20:
            break
    out = {"status": PROBLEM if issues else OK, "stations": len(new), "stations_with_year": appended,
           "records_changed": changed_records}
    if issues:
        out["detail"] = "; ".join(issues[:5]) + (f" (+{len(issues) - 5} weitere)" if len(issues) > 5 else "")
    return out


def probe_kenntage(ctx: src.Ctx, key: str, year: int) -> Dict[str, Any]:
    """Kenntage-Historie bis zum abgeschlossenen Jahr vorhanden und mit diesem Jahr gefüllt."""
    import gzip
    import pickle
    import europe_kenntage_history as kt
    path = kt.cache_path(ctx, key, year)
    if not path.is_file():
        return {"status": PROBLEM, "detail": f"Kenntage-Historie bis {year} fehlt (Abschluss der Kenntage gescheitert)"}
    try:
        with gzip.open(path, "rb") as f:
            payload = pickle.load(f)
    except Exception as exc:
        return {"status": PROBLEM, "detail": f"Kenntage-Historie bis {year} nicht lesbar: {type(exc).__name__}"}
    stations = payload.get("stations") or {}
    with_year = sum(1 for years in stations.values() if year in years)
    out = {"status": OK, "stations": len(stations), "stations_with_year": with_year,
           "provisional": year in (payload.get("provisional") or [])}
    if payload.get("cutoff") != year or payload.get("indicators") != kt.INDICATORS:
        out.update(status=PROBLEM, detail="Kenntage-Historie mit falschem Stichjahr oder anderen Kennzahlen")
    elif not with_year:
        out.update(status=PROBLEM, detail=f"keine Station mit Kenntagen {year}")
    prev = kt.cache_path(ctx, key, year - 1)
    if out["status"] == OK and prev.is_file():
        with gzip.open(prev, "rb") as f:
            before = len((pickle.load(f).get("stations") or {}))
        if len(stations) < before:
            out.update(status=PROBLEM, detail=f"{before - len(stations)} Stationen weniger als bis {year - 1}")
    return out


def _closing_summary(closing: Optional[dict]) -> Dict[str, Any]:
    if not closing:
        return {}
    keys = ("provisional", "latest", "stations_appended", "days_appended", "values", "values_retained", "coverage", "fetch_error")
    return {k: closing.get(k) for k in keys}


def simulate(ctx: src.Ctx, specs: List[src.Spec], log: Callable[[str], None] = print) -> Dict[str, Any]:
    year = ctx.cutoff                                                        # abzuschließendes Jahr
    report: Dict[str, Any] = {"sim_date": None, "closing_year": year, "new_year": ctx.year, "sources": []}
    for spec in specs:
        started = time.monotonic()
        entry: Dict[str, Any] = {"key": spec.key, "label": spec.label, "stage": spec.stage}
        report["sources"].append(entry)
        log(f"=== {spec.label}: Probe-Jahreswechsel {year} -> {ctx.year} ===")
        prev = src.read_engine_cache(ctx, spec.key, year - 1)
        if prev is None:
            if src.adapter_build_started(ctx, spec.key, year - 1):
                entry["close"] = {"status": INFO, "detail": f"historischer Aufbau bis {year - 1} läuft; am Jahreswechsel wird er "
                                                            f"fortgesetzt und danach {year} angehängt (nicht simuliert)"}
                entry["verdict"] = INFO
            elif [c for c in src.engine_cutoffs(ctx, spec.key) if c < year - 1]:
                entry["close"] = {"status": PROBLEM, "detail": f"Engine-Stand älter als {year - 1}; Abschluss nur mit --force-baseline"}
                entry["verdict"] = PROBLEM
            else:
                entry["close"] = {"status": INFO, "detail": f"noch nicht aufgebaut; ein Aufbau im neuen Jahr reicht direkt bis {year}"}
                entry["verdict"] = INFO
            continue
        try:
            note = src.close_year(ctx, spec)
            cache = src.read_engine_cache(ctx, spec.key, year)
            entry["close"] = {"status": OK if cache is not None else PROBLEM, "note": note,
                              **_closing_summary((cache or {}).get("closing"))}
            if cache is None:
                entry["close"]["detail"] = f"kein Engine-Stand bis {year} entstanden"
        except Exception as exc:
            entry["close"] = {"status": PROBLEM, "detail": f"{type(exc).__name__}: {exc}", "class": src.classify_error(exc)}
        finally:
            src.uninstall_hooks()
        entry["history"] = probe_history(ctx, spec.key, prev["engines"])
        closed = src.read_engine_cache(ctx, spec.key, year)
        entry["engine_next_year"] = closed is not None
        if closed is not None and entry["close"]["status"] == OK:
            entry["engine"] = check_engine_rollover(prev["engines"], closed["engines"], year)
            entry["kenntage"] = probe_kenntage(ctx, spec.key, year)
        store = src.load_year_store(ctx, spec.key, year)
        entry["year_store"] = {"stations": len(store["stations"]), "fetches": store.get("fetches", 0)}
        bad = (entry["close"]["status"] == PROBLEM or entry["history"]["status"] == PROBLEM or not entry["engine_next_year"]
               or entry.get("engine", {}).get("status") == PROBLEM or entry.get("kenntage", {}).get("status") == PROBLEM)
        entry["verdict"] = PROBLEM if bad else OK
        entry["seconds"] = round(time.monotonic() - started)
        log(f"{spec.label}: {entry['verdict']} ({entry['seconds']} s)")
    report["problems"] = [e["key"] for e in report["sources"] if e["verdict"] == PROBLEM]
    return report


def markdown(report: Dict[str, Any]) -> str:
    y, n = report["closing_year"], report["new_year"]
    lines = [f"## Probe-Jahreswechsel {y} → {n} (simuliert am {report['sim_date']})", "",
             "Nichts wurde veröffentlicht oder in den Cache zurückgeschrieben.", "",
             f"| Quelle | Abschluss {y} | Datenstand | Jahresende geliefert | Adapter-Historie | Referenzwerte und Rekorde | Kenntage {y} | Ergebnis |",
             "|---|---|---|---|---|---|---|---|"]
    icon = {OK: "✅", INFO: "ℹ️", PROBLEM: "❌"}
    for e in report["sources"]:
        c, h = e.get("close", {}), e.get("history", {})
        if c.get("status") == OK:
            state = "vorläufig" if c.get("provisional") else "endgültig"
            cov = c.get("coverage") or {}
            cover = f"{cov.get('tail_min_share', 0):.0%} von {cov.get('active_stations', 0)}"
            latest = c.get("latest") or ""
        else:
            state, cover, latest = c.get("detail", ""), "", ""
        if not h:
            hist = ""
        elif h["status"] == OK and "baseline_cutoff" in h:
            hist = f"Baseline bis {h['baseline_cutoff']}" + (" (Fallback)" if h.get("fallback") else "") + \
                   f", {h['engine_stations_known']:.0%} der Engine-Stationen"
        else:
            hist = h.get("detail", "")
        eng, kt = e.get("engine", {}), e.get("kenntage", {})
        engine = (eng.get("detail") or f"unverändert, {eng['records_changed']:,} Rekorde aus {y}".replace(",", ".")) if eng else ""
        kenn = (kt.get("detail") or f"{kt['stations_with_year']} von {kt['stations']} Stationen") if kt else ""
        lines.append(f"| {e['label']} | {state} | {latest} | {cover} | {hist} | {engine} | {kenn} | {icon[e['verdict']]} |")
    problems = report.get("problems") or []
    if report.get("not_simulated"):
        lines += ["", f"❌ Veröffentlicht, aber nicht simuliert: {', '.join(report['not_simulated'])}"]
    lines += ["", "**Ergebnis:** " + ("alle Quellen überstehen den Jahreswechsel ohne Eingriff." if not problems
                                       else f"Handlungsbedarf bei {', '.join(problems)}.")]
    return "\n".join(lines) + "\n"


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cache-dir", default=".cache/europe-anomaly")
    p.add_argument("--sources", default=PUBLISHED, help='"published" (Standard) = alle veröffentlichten Quellen, '
                   'sonst Stufen oder Quellenschlüssel')
    p.add_argument("--index", default=str(ROOT / "europe_anomaly" / "index.json"),
                   help="veröffentlichter Index für den Abgleich der simulierten Quellen")
    p.add_argument("--sim-date", default="", help="simuliertes Datum des ersten Laufs im neuen Jahr (Standard: 5. Januar)")
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--max-runtime-minutes", type=float, default=45.0)
    p.add_argument("--report", default="year_change_simulation.json")
    p.add_argument("--summary", default=os.environ.get("GITHUB_STEP_SUMMARY", ""))
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    sim = dt.date.fromisoformat(args.sim_date) if args.sim_date else default_sim_date()
    if sim.month != 1:
        raise SystemExit("--sim-date muss im Januar liegen (erster Lauf des neuen Jahres).")
    real_today = src._today
    src._today = lambda: sim                                               # nur Frist/Vollständigkeit; Adapter nutzen die echte Uhr
    try:
        ctx = src.Ctx(year=sim.year, cache_dir=Path(args.cache_dir), workers=args.workers,
                      max_runtime_minutes=args.max_runtime_minutes)
        specs = resolve_specs([t.strip() for t in args.sources.split(",") if t.strip()])
        report = simulate(ctx, specs)
        if PUBLISHED in args.sources.split(","):
            report["not_simulated"] = unsimulated_published(specs, Path(args.index))
            report["problems"] += report["not_simulated"]
    finally:
        src._today = real_today
    report["sim_date"] = sim.isoformat()
    Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    text = markdown(report)
    print(text)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as f:
            f.write(text)
    return 1 if report["problems"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
