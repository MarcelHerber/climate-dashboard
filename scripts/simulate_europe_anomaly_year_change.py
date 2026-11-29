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
        entry["engine_next_year"] = src.read_engine_cache(ctx, spec.key, year) is not None
        store = src.load_year_store(ctx, spec.key, year)
        entry["year_store"] = {"stations": len(store["stations"]), "fetches": store.get("fetches", 0)}
        bad = entry["close"]["status"] == PROBLEM or entry["history"]["status"] == PROBLEM or not entry["engine_next_year"]
        entry["verdict"] = PROBLEM if bad else OK
        entry["seconds"] = round(time.monotonic() - started)
        log(f"{spec.label}: {entry['verdict']} ({entry['seconds']} s)")
    report["problems"] = [e["key"] for e in report["sources"] if e["verdict"] == PROBLEM]
    return report


def markdown(report: Dict[str, Any]) -> str:
    y, n = report["closing_year"], report["new_year"]
    lines = [f"## Probe-Jahreswechsel {y} → {n} (simuliert am {report['sim_date']})", "",
             "Nichts wurde veröffentlicht oder in den Cache zurückgeschrieben.", "",
             f"| Quelle | Abschluss {y} | Datenstand | Jahresende geliefert | Adapter-Historie | Ergebnis |",
             "|---|---|---|---|---|---|"]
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
        lines.append(f"| {e['label']} | {state} | {latest} | {cover} | {hist} | {icon[e['verdict']]} |")
    problems = report.get("problems") or []
    lines += ["", "**Ergebnis:** " + ("alle Quellen überstehen den Jahreswechsel ohne Eingriff." if not problems
                                       else f"Handlungsbedarf bei {', '.join(problems)}.")]
    return "\n".join(lines) + "\n"


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cache-dir", default=".cache/europe-anomaly")
    p.add_argument("--sources", default="A,B1,B2.1,B2.2,B2.3")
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
        specs = src.select_specs([t for t in args.sources.split(",") if t.strip()])
        report = simulate(ctx, specs)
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
