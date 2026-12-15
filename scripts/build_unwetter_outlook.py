#!/usr/bin/env python3
"""Unwetter-Outlook: automatische, probabilistische Gefahrenzonen (ESTOFEX-Stil).

Europa:       ECMWF IFS ENS (51 Member, 0,25°), Tag 1–3
Mitteleuropa: DWD ICON-D2-EPS (20 Member, 2,2 km), Tag 1–2 (experimentell)

Für jeden Punkt wird der Anteil der Ensemble-Member bestimmt, die im Umkreis von 40 km
eine Unwetter-Schwelle überschreiten. Daraus folgen Level 1–3 je Gefahr (Schwellen in
scripts/unwetter_outlook/config.py), die als geglättete Flächen (GeoJSON) veröffentlicht werden.

Beispiele:
  python scripts/build_unwetter_outlook.py --region europe  --outdir /tmp/outlook/data/unwetter-outlook
  python scripts/build_unwetter_outlook.py --region central --outdir /tmp/outlook/data/unwetter-outlook
  python scripts/build_unwetter_outlook.py --region europe  --synthetic --outdir /tmp/preview
Keine amtlichen Warnungen.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "unwetter_outlook"))

from assemble import build_day, iso  # noqa: E402
from config import (DAY_START_HOUR_UTC, HAZARDS, NEIGHBORHOOD_KM, PROB_LEVELS,  # noqa: E402
                    REGIONS, THUNDER_LINES)
from fields import DayAccumulator, day_windows  # noqa: E402
from geometry import Contourer  # noqa: E402
from hazards import compute_day  # noqa: E402
from landmask import land_mask  # noqa: E402

LOG = logging.getLogger("outlook")
SCHEMA = 1
KEEP_RUNS = 40


def make_source(region_id: str, synthetic: bool):
    cfg = REGIONS[region_id]
    if synthetic:
        from sources.synthetic import SyntheticSource
        return SyntheticSource(cfg)
    if cfg["source"] == "ecmwf_ens":
        from sources.ecmwf_ens import EcmwfEnsSource
        return EcmwfEnsSource(cfg)
    if cfg["source"] == "icon_d2_eps":
        from sources.icon_d2_eps import IconD2EpsSource
        return IconD2EpsSource(cfg)
    raise ValueError(cfg["source"])


def run_region(region_id: str, now: datetime, synthetic: bool = False) -> dict:
    cfg = REGIONS[region_id]
    src = make_source(region_id, synthetic)
    if synthetic:
        run = now.replace(hour=0, minute=0, second=0, microsecond=0)
        windows = day_windows(run, cfg["days"], DAY_START_HOUR_UTC)
    elif src.name == "icon_d2_eps":
        run, windows = src.discover(now, cfg["days"])
    else:
        run = src.latest_run(needed_step=96)
        if now - run > timedelta(hours=36):
            raise RuntimeError(f"Neuester ECMWF-Lauf {iso(run)} ist zu alt")
        windows = day_windows(run, cfg["days"], DAY_START_HOUR_UTC)

    t0 = time.time()
    accs = None
    n_members = 0
    for step in src.stream(run, windows):
        if accs is None:
            first = next(a for a in (step.gust, step.precip, step.cape) if a is not None)
            n_members = first.shape[0]
            accs = [DayAccumulator(w, n_members, first.shape[1:]) for w in windows]
        for acc in accs:
            acc.add(step)
    if accs is None:
        raise RuntimeError("Keine Modelldaten erhalten")
    LOG.info("%s: Modelldaten in %.0f s verarbeitet", region_id, time.time() - t0)

    grid = src.grid()
    grid.land = land_mask(grid.lats, grid.lons)
    contourer = Contourer(grid.lons, grid.lats, cfg.get("upsample", 3))
    days = []
    for w, acc in zip(windows, accs):
        if acc.hours_covered < 11.5:
            LOG.warning("%s Tag %d: nur %.0f h Daten – ausgelassen", region_id, w.index, acc.hours_covered)
            continue
        w.hours_covered = min(w.hours_covered, acc.hours_covered)
        result = compute_day(acc, grid, cfg["smooth_sigma_km"])
        days.append(build_day(w, result, grid, contourer))
        LOG.info("%s Tag %d: Level %d, %d Flächen", region_id, w.index, days[-1]["max_level"],
                 len(days[-1]["overview"]["features"]))
    if not days:
        raise RuntimeError("Kein Vorhersagetag mit ausreichender Datenabdeckung")

    return {
        "schema": SCHEMA,
        "region": region_id,
        "label": cfg["label"],
        "model": cfg["model_label"] if not synthetic else "Synthetisches Test-Ensemble",
        "synthetic": bool(synthetic),
        "experimental": bool(cfg.get("experimental")),
        "run": iso(run),
        "generated": iso(now),
        "members": n_members,
        "bbox": cfg["bbox"],
        "neighborhood_km": NEIGHBORHOOD_KM,
        "prob_levels": PROB_LEVELS,
        "thunder_lines": THUNDER_LINES,
        "not_official_warning": True,
        "hazards": {hid: {k: h[k] for k in ("label", "short", "icon", "severe_text", "extreme_text", "severe_short", "extreme_short", "levels")}
                    for hid, h in HAZARDS.items()},
        "days": days,
    }


# ------------------------------------------------------------------ validation
def validate(doc: dict) -> list[str]:
    """Returns a list of problems (empty = publishable)."""
    errs = []
    if doc.get("schema") != SCHEMA:
        errs.append("schema")
    if doc.get("not_official_warning") is not True:
        errs.append("Hinweis 'keine amtliche Warnung' fehlt")
    lo0, la0, lo1, la1 = doc.get("bbox", [0, 0, 0, 0])
    if not doc.get("days"):
        errs.append("keine Tage")
    for day in doc.get("days", []):
        if not 0 <= day.get("max_level", -1) <= 3:
            errs.append(f"Tag {day.get('index')}: max_level")
        layers = [day["overview"]] + list(day["hazards"].values())
        for fc in layers:
            for f in fc["features"]:
                p = f["properties"]
                if p["kind"] == "level" and p["level"] not in (1, 2, 3):
                    errs.append("Level außerhalb 1–3")
                for ring in f["geometry"]["coordinates"]:
                    if len(ring) < 4 or ring[0] != ring[-1]:
                        errs.append("Ring nicht geschlossen")
                        break
                    for x, y in ring:
                        if not (lo0 - 0.01 <= x <= lo1 + 0.01 and la0 - 0.01 <= y <= la1 + 0.01):
                            errs.append("Koordinate außerhalb des Gebiets")
                            break
        if day["hazards"] and day["max_level"] > 0:
            if not any(t["level"] == day["max_level"] for t in day["text"]):
                errs.append(f"Tag {day['index']}: Text zur höchsten Stufe fehlt")
    return sorted(set(errs))


def publish(doc: dict, outdir: Path) -> None:
    region = doc["region"]
    rdir = outdir / region
    (rdir / "runs").mkdir(parents=True, exist_ok=True)
    current = rdir / "current.json"
    if current.is_file() and not doc.get("synthetic"):
        try:
            old = json.loads(current.read_text(encoding="utf-8"))
            if old.get("run", "") > doc["run"]:
                raise RuntimeError(f"Neuerer Lauf {old['run']} bereits veröffentlicht – nichts überschrieben")
        except ValueError:
            pass
    text = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    stamp = doc["run"].replace("-", "").replace(":", "").replace("T", "")[:10]
    (rdir / "runs" / f"{stamp}.json").write_text(text, encoding="utf-8")
    current.write_text(text, encoding="utf-8")
    runs = sorted((rdir / "runs").glob("*.json"), reverse=True)
    for old in runs[KEEP_RUNS:]:
        old.unlink()

    index_path = outdir / "index.json"
    index = {"schema": SCHEMA, "regions": {}}
    if index_path.is_file():
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
        except ValueError:
            pass
    index["updated"] = doc["generated"]
    index["regions"][region] = {
        "label": doc["label"], "model": doc["model"], "experimental": doc["experimental"],
        "run": doc["run"], "generated": doc["generated"],
        "max_levels": [d["max_level"] for d in doc["days"]],
        "runs": [p.stem for p in sorted((rdir / "runs").glob("*.json"), reverse=True)],
    }
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    LOG.info("Veröffentlicht: %s (%d kB)", current, len(text) // 1024)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--region", choices=sorted(REGIONS), action="append", required=True)
    ap.add_argument("--outdir", type=Path, required=True)
    ap.add_argument("--synthetic", action="store_true", help="synthetisches Ensemble (offline)")
    ap.add_argument("--now", help="Bezugszeit ISO-8601 UTC (Tests)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    now = datetime.fromisoformat(args.now.replace("Z", "+00:00")) if args.now else datetime.now(timezone.utc)
    failures = 0
    for region in args.region:
        try:
            doc = run_region(region, now, args.synthetic)
            problems = validate(doc)
            if problems:
                raise RuntimeError("Validierung fehlgeschlagen: " + "; ".join(problems))
            publish(doc, args.outdir)
        except Exception:
            failures += 1
            LOG.exception("Region %s fehlgeschlagen – bisheriger Stand bleibt stehen", region)
    return 1 if failures == len(args.region) else (2 if failures else 0)


if __name__ == "__main__":
    sys.exit(main())
