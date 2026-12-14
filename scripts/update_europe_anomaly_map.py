#!/usr/bin/env python3
"""Europa-Anomalie- und Rekordmonitor: Baselines aufbauen, aktuelles Jahr laden, statische Dateien schreiben.

Beispiele
  python update_europe_anomaly_map.py --year 2026                       # Stufen A, B1, B2.1, B2.2, B2.3
  python update_europe_anomaly_map.py --sources A                       # nur DE, FR, CZ, GHCN-Rest
  python update_europe_anomaly_map.py --sources dwd_de,geosphere_at     # einzelne Quellen
  python update_europe_anomaly_map.py --baseline-only --sources B2.2    # nur historische Baselines aufbauen
  python update_europe_anomaly_map.py --sources C                       # Stufe C im Prüfmodus (LU, GB), Bericht, kein Export
  python update_europe_anomaly_map.py --self-test

Stufe C (nationale Quellen statt GHCN): Ein Land wird erst übergeben, wenn es in
scripts/europe_anomaly_ghcn_handover.json freigegeben ist (oder per --ghcn-handover). Bis dahin laufen die
Stufe-C-Quellen nur im Prüfmodus; der Prüfbericht liegt unter <cache-dir>/stage_c/pruefbericht.json.

Die bestehenden Dateien (europe_stations/*.json, dwd_daily_map/) werden weder gelesen noch verändert.
Ausgabe standardmäßig nach europe_anomaly, Cache nach .cache/europe-anomaly.
Quellen, die ausfallen oder noch im Aufbau sind, erscheinen im Index mit Status und Meldung. Ihre Stationen
werden nicht durch eine andere Quelle ersetzt. Fällt nur der laufende Abruf einer fertig aufgebauten Quelle aus,
zeigt der Export ihren letzten gültigen Stand (Jahresvorrat derselben Quelle) und kennzeichnet ihn im Index unter
``stale`` (``complete`` ist dann false); die übrigen Länder werden normal aktualisiert.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import europe_anomaly_map as emap
import europe_anomaly_sources as src
import europe_climate_engine as E

HANDOVER_FILE = Path(__file__).with_name("europe_anomaly_ghcn_handover.json")


def resolve_handover(arg) -> frozenset:
    """--ghcn-handover: nicht gesetzt -> Freigabedatei; 'none' -> keine; sonst kommagetrennte GHCN-Codes (z. B. LU,UK)."""
    import europe_anomaly_stage_c as stage_c
    if arg is None:
        return stage_c.load_handover(HANDOVER_FILE)
    codes = frozenset(t.strip().upper() for t in arg.split(",") if t.strip() and t.strip().lower() != "none")
    known = {c for s in src.SPECS for c in s.ghcn_codes}
    unknown = codes - known
    if unknown:
        raise SystemExit(f"--ghcn-handover: unbekannte GHCN-Codes {sorted(unknown)} (bekannt: {sorted(known)})")
    return codes


def print_stage_c(ctx) -> None:
    if not ctx.shadow:
        return
    print("\n=== STUFE C · PRÜFMODUS (nicht exportiert, GHCN liefert weiter) ===")
    for r in ctx.shadow:
        print(f"{r.status.upper():9} {r.stage:5} {r.label:34} {r.message}")
    report = ctx.stage_c_report or {}
    for entry in report.get("sources", []):
        print(f"- {entry['label']}: {'bereit zur Übergabe' if entry['ready_for_handover'] else 'noch nicht bereit'}")
        for point in entry.get("open_points", []):
            print(f"    offen: {point}")
        if entry.get("timeliness_warning"):
            print(f"    Hinweis: {entry['timeliness_warning']}")
        for pair in entry.get("ghcn_comparison", {}).get("pairs", [])[:5]:
            print(f"    {pair['name']} ↔ {pair['ghcn']} ({pair['distance_km']} km): Tmax {pair['tmax']} | Tmin {pair['tmin']}")
    path = ctx.cache_dir / "stage_c" / "pruefbericht.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"Prüfbericht: {path}")


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--year", type=int, default=dt.datetime.now(dt.timezone.utc).year)
    p.add_argument("--output", default="europe_anomaly")
    p.add_argument("--cache-dir", default=".cache/europe-anomaly")
    p.add_argument("--sources", default="", help="Stufen (A,B1,B2.1,…) oder Quellenschlüssel, kommagetrennt; Standard: A,B1,B2.1,B2.2,B2.3")
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--fast-current", action="store_true", help="Warm-cache refresh with isolated parallel sources and recent AEMET window")
    p.add_argument("--previous-output", default="", help="Reuse unchanged compressed daily exports from this directory")
    p.add_argument("--max-runtime-minutes", type=float, default=150.0, help="Laufzeitbudget je fortsetzbarer Baseline")
    p.add_argument("--force-baseline", default="", help="Quellenschlüssel (kommagetrennt) oder 'all'")
    p.add_argument("--chmi-cache-dir", default="", help="vorhandenen CHMI-Cache (nur lesend) wiederverwenden")
    p.add_argument("--baseline-only", action="store_true", help="nur Baselines/Engine-Caches aufbauen, nichts exportieren")
    p.add_argument("--strict", action="store_true", help="Exit-Code 1, wenn eine ausgewählte Quelle nicht ok ist")
    p.add_argument("--ghcn-handover", default=None,
                   help="freigegebene GHCN-Ländercodes für Stufe C (z. B. LU,UK) oder 'none'; Standard: europe_anomaly_ghcn_handover.json")
    p.add_argument("--list-sources", action="store_true")
    p.add_argument("--self-test", action="store_true")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.self_test:
        import test_europe_anomaly
        test_europe_anomaly.run_all()
        return 0
    handover = resolve_handover(args.ghcn_handover)
    if args.list_sources:
        for s in src.SPECS:
            mode = ""
            if s.stage == "C":
                mode = "  (freigegeben, ersetzt GHCN)" if src.stage_c_live(s, handover) else "  (Prüfmodus, GHCN liefert weiter)"
            print(f"{s.stage:5} {s.key:18} {','.join(s.countries):4} {s.label}{'' if s.run else '  (noch nicht angebunden)'}{mode}")
        return 0

    selection = [t for t in args.sources.split(",") if t.strip()] or None
    specs = src.select_specs(selection, handover)
    force = frozenset(t.strip() for t in args.force_baseline.split(",") if t.strip())
    ctx = src.Ctx(
        year=args.year, cache_dir=Path(args.cache_dir), workers=max(1, args.workers), force=force,
        max_runtime_minutes=args.max_runtime_minutes, chmi_cache_dir=Path(args.chmi_cache_dir) if args.chmi_cache_dir else None,
        baseline_only=args.baseline_only, ghcn_handover=handover, incremental_current=args.fast_current and not args.baseline_only and not force,
    )
    ctx.cache_dir.mkdir(parents=True, exist_ok=True)
    print("=== EUROPA-ANOMALIE- UND REKORDMONITOR ===")
    print("Auswahl: " + ", ".join(f"{s.key} ({s.stage})" for s in specs))

    results = src.run_sources_parallel(ctx, specs, jobs=2) if args.fast_current else src.run_sources(ctx, specs)
    chosen = {s.key for s in specs}
    chosen_results = [r for r in results if r.key in chosen]
    ok = [r for r in chosen_results if r.status == "ok"]
    print("\n=== QUELLENSTATUS ===")
    for r in results:
        state = "STALE" if r.status == "ok" and r.stale else r.status.upper()   # Abruf ausgefallen, letzter gültiger Stand
        print(f"{state:9} {r.stage:5} {r.label:28} {r.message}")
    print_stage_c(ctx)
    shadow_bad = any(r.status != "ok" for r in ctx.shadow)
    if args.baseline_only:
        return 1 if (args.strict and (len(ok) != len(chosen_results) or shadow_bad)) else 0
    if not chosen_results and ctx.shadow:
        print("Reiner Stufe-C-Prüflauf: es wird nichts exportiert.")
        return 1 if (args.strict and shadow_bad) else 0
    if not ok:
        print("Keine ausgewählte Quelle lieferte Daten. Es wird nichts exportiert.", file=sys.stderr)
        return 1

    output_dir = Path(args.output)
    index = emap.write_map(output_dir, results, args.year, previous_dir=Path(args.previous_output) if args.previous_output else None)
    emap.validate_output(output_dir)
    import europe_kenntage_history as kenntage
    kenntage.try_export(output_dir, ctx)
    if args.strict and len(ok) != len(chosen_results):
        print("STRICT: mindestens eine ausgewählte Quelle ist nicht ok.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
