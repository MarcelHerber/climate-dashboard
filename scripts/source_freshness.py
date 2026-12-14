#!/usr/bin/env python3
"""Aktualitätsampel aller Europa-Stationsquellen: Temperatur, Niederschlag und Schneehöhe getrennt.

Bewertet wird der jüngste veröffentlichte Messtag je Quelle und Parameter, nicht der technische Erfolg
eines Abrufs. Gleiche Regeln wie ``dashboard_freshness.js`` (Seiten):

* Rückstand = Kalendertage (UTC) zwischen heute und dem Ende des jüngsten Messzeitraums
  (Temperatur und Schneehöhe: Messtag; Niederschlag: Folgetag, das 24-Stunden-Fenster endet dort um 06 UTC)
* grün 0–2 Tage, gelb 3–7 Tage, rot über 7 Tage, grau keine Daten (oder Datum in der Zukunft)

Aufruf::

    python scripts/source_freshness.py                       # Tabelle für das Log
    python scripts/source_freshness.py --markdown >> "$GITHUB_STEP_SUMMARY"
    python scripts/source_freshness.py --self-test

Der Exitcode ist immer 0 (außer bei --fail-on-red): Die Ampel informiert, sie stoppt keine Veröffentlichung.
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, List, Optional

LEVELS = {"green": ("aktuell", "🟢", 3), "yellow": ("verspätet", "🟡", 2), "red": ("stark verspätet", "🔴", 1), "grey": ("keine Daten", "⚪", 0)}
PARAMS = {"t": "Temperatur", "rr": "Niederschlag", "sd": "Schneehöhe"}


def lag_days(latest: Optional[str], param: str, today: date) -> Optional[int]:
    try:
        day = date.fromisoformat(str(latest)) if latest else None
    except ValueError:
        day = None
    if day is None:
        return None
    end = day + timedelta(days=1) if param == "rr" else day
    return (today - end).days


def level_for(lag: Optional[int]) -> str:
    if lag is None or lag < 0:
        return "grey"
    return "green" if lag <= 2 else "yellow" if lag <= 7 else "red"


def assess(latest: Optional[str], param: str, today: date, fetch: str = "ok") -> dict:
    if fetch == "planned":
        return {"param": param, "latest": None, "lag": None, "level": "grey", "label": "geplant", "fetch": fetch}
    lag = lag_days(latest, param, today)
    level = level_for(lag)
    label = "Datum in der Zukunft" if lag is not None and lag < 0 else LEVELS[level][0]
    return {"param": param, "latest": latest if lag is not None else None, "lag": lag, "level": level, "label": label, "fetch": fetch}


def temperature_entries(idx: Optional[dict], today: date) -> List[dict]:
    out = []
    for s in (idx or {}).get("sources") or []:
        fetch = s.get("status") or "ok"
        if fetch == "ok" and s.get("stale"):            # Abruf ausgefallen, letzter gültiger Stand derselben Quelle
            fetch = "stale"
        e = assess(s.get("latest_date"), "t", today, fetch)
        e.update(key=s.get("key"), source=s.get("label"), countries=s.get("countries") or [])
        out.append(e)
    return out


def precip_entries(idx: Optional[dict], today: date) -> List[dict]:
    out = []
    for s in (idx or {}).get("sources") or []:
        for p in ("rr", "sd"):
            n = s.get(f"stations_{p}") or 0
            e = assess(s.get(f"latest_{p}") if n else None, p, today, s.get("status") or "ok")
            e.update(key=s.get("key"), source=s.get("label"), countries=s.get("countries") or [], stations=n)
            out.append(e)
    for s in (idx or {}).get("planned") or []:
        for p in ("rr", "sd"):
            e = assess(None, p, today, "planned")
            e.update(key=s.get("key"), source=s.get("label"), countries=s.get("countries") or [], stations=0)
            out.append(e)
    return out


def source_freshness(src: dict, today: date) -> dict:
    """Für den Export von Niederschlag und Schnee: Ampel je Parameter zum Erzeugungszeitpunkt."""
    return {p: {k: v for k, v in assess(src.get(f"latest_{p}") if src.get(f"stations_{p}") else None, p, today, src.get("status") or "ok").items()
                if k in ("latest", "lag", "level", "label")} for p in ("rr", "sd")}


def summary(entries: Iterable[dict]) -> str:
    entries = list(entries)
    c = {k: sum(1 for e in entries if e["level"] == k) for k in LEVELS}
    parts = [f"{c['green']} von {len(entries)} aktuell"]
    parts += [f"{c[k]} {LEVELS[k][0] if k != 'grey' else 'ohne Daten'}" for k in ("yellow", "red", "grey") if c[k]]
    return " · ".join(parts)


def _fmt(e: dict) -> str:
    sym = LEVELS[e["level"]][1]
    if e["lag"] is None:
        return f"{sym} {e['label']}" + (f" ({e['fetch']})" if e.get("fetch") not in ("ok", "planned", None) else "")
    extra = " · Abruf: " + e["fetch"] if e.get("fetch") not in ("ok", None) else ""
    return f"{sym} {e['latest']} · {e['lag']} T{extra}"


def report(anomaly: Optional[dict], precip: Optional[dict], today: date, markdown: bool) -> str:
    t, p = temperature_entries(anomaly, today), precip_entries(precip, today)
    rows = {}
    for e in t + p:
        for c in e["countries"] or ["*"]:
            rows.setdefault(c, {})[e["param"]] = e
    lines = []
    head = f"Aktualitätsampel {today.isoformat()} (UTC) · grün 0–2, gelb 3–7, rot > 7 Tage, grau keine Daten"
    totals = [f"Temperatur: {summary(t) if anomaly else 'Export fehlt'}",
              f"Niederschlag: {summary(e for e in p if e['param'] == 'rr' and e['fetch'] != 'planned') if precip else 'Export fehlt'}",
              f"Schneehöhe: {summary(e for e in p if e['param'] == 'sd' and e['fetch'] != 'planned') if precip else 'Export fehlt'}"]
    if markdown:
        lines += [f"### {head}", "", " · ".join(totals), "", "| Land | Temperatur | Niederschlag | Schneehöhe |", "|---|---|---|---|"]
    else:
        lines += [head, *totals, f"{'Land':<6}{'Temperatur':<30}{'Niederschlag':<30}{'Schneehöhe':<30}"]
    order = sorted(rows, key=lambda c: (c == "*", c))
    for c in order:
        r = rows[c]
        cells = [_fmt(r[k]) if k in r else "⚪ nicht angebunden" for k in ("t", "rr", "sd")]
        if markdown:
            lines.append(f"| {c} | " + " | ".join(cells) + " |")
        else:
            lines.append(f"{c:<6}" + "".join(f"{x:<30}" for x in cells))
    return "\n".join(lines) + "\n"


def load(path: str) -> Optional[dict]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def self_test() -> None:
    d = date(2026, 12, 2)
    assert lag_days("2026-12-01", "t", d) == 1 and lag_days("2026-12-01", "rr", d) == 0 and lag_days("2026-12-02", "sd", d) == 0
    assert [level_for(x) for x in (None, -1, 0, 2, 3, 7, 8, 63)] == ["grey", "grey", "green", "green", "yellow", "yellow", "red", "red"]
    assert assess("2026-09-30", "t", d)["level"] == "red" and assess("2026-11-28", "t", d)["level"] == "yellow"
    assert assess("2026-11-29", "rr", d)["lag"] == 2 and assess("2026-11-28", "rr", d)["level"] == "yellow"
    assert assess(None, "rr", d, "planned")["label"] == "geplant"
    # Ein erfolgreicher Abruf mit altem Datenstand bleibt rot
    t = temperature_entries({"sources": [{"key": "imgw_pl", "label": "IMGW", "status": "ok", "latest_date": "2026-09-30", "countries": ["PL"]}]}, d)
    assert t[0]["level"] == "red" and t[0]["lag"] == 63
    held = temperature_entries({"sources": [{"key": "arso_si", "label": "ARSO", "status": "ok", "latest_date": "2026-11-30",
                                             "countries": ["SI"], "stale": {"reason": "HTTP Error 503"}}]}, d)
    assert held[0]["fetch"] == "stale" and t[0]["fetch"] == "ok"
    p = precip_entries({"sources": [{"key": "frost", "label": "Frost", "status": "failed", "countries": ["NO"], "stations_rr": 0, "stations_sd": 0},
                                    {"key": "mch", "label": "MCH", "status": "ok", "countries": ["CH"], "stations_rr": 5, "latest_rr": "2026-11-30",
                                     "stations_sd": 5, "latest_sd": "2026-12-01"}]}, d)
    assert [(e["param"], e["level"], e["lag"]) for e in p] == [("rr", "grey", None), ("sd", "grey", None), ("rr", "green", 1), ("sd", "green", 1)]
    assert source_freshness({"status": "ok", "stations_rr": 1, "latest_rr": "2026-11-20", "stations_sd": 0}, d) == {
        "rr": {"latest": "2026-11-20", "lag": 11, "level": "red", "label": "stark verspätet"},
        "sd": {"latest": None, "lag": None, "level": "grey", "label": "keine Daten"}}
    md = report({"sources": [{"key": "dmi", "label": "DMI", "status": "ok", "latest_date": "2026-12-02", "countries": ["DK"]}]},
                {"sources": [], "planned": []}, d, True)
    assert "| DK | 🟢 2026-12-02 · 0 T | ⚪ nicht angebunden | ⚪ nicht angebunden |" in md
    md = report(None, {"sources": [], "planned": [{"key": "dmi", "label": "DMI", "countries": ["DK"]}]}, d, True)
    assert "| DK | ⚪ nicht angebunden | ⚪ geplant | ⚪ geplant |" in md and "Temperatur: Export fehlt" in md
    print("Aktualitätsampel: Selbsttest OK")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--anomaly", default="europe_anomaly/index.json")
    ap.add_argument("--precip", default="europe_precip_snow/index.json")
    ap.add_argument("--today", help="Stichtag (Standard: heute, UTC)")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--fail-on-red", action="store_true", help="Exitcode 1, wenn eine Quelle rot oder grau ist")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return 0
    today = date.fromisoformat(a.today) if a.today else datetime.now(timezone.utc).date()
    anomaly, precip = load(a.anomaly), load(a.precip)
    print(report(anomaly, precip, today, a.markdown), end="")
    if a.fail_on_red:
        entries = temperature_entries(anomaly, today) + [e for e in precip_entries(precip, today) if e["fetch"] != "planned"]
        return 1 if any(e["level"] in ("red", "grey") for e in entries) else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
