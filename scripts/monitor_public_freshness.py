#!/usr/bin/env python3
"""Unabhängige Aktualitätsüberwachung der öffentlich ausgelieferten Dashboard-Daten.

Geprüft wird, was Besucher tatsächlich bekommen: die Dateien dort, wo die Website sie lädt (GitHub Pages; ERA5-Land
über raw.githubusercontent.com wie js/core.js), nicht der Zustand eines Verarbeitungslaufs. Damit fällt auch auf,
wenn ein Lauf korrekt rechnet und warnt, die Veröffentlichung aber ausbleibt (Europa 8.–14.12.2026).

Ampel je Prüfung: green / yellow / red, dazu info (nur Hinweis, zählt nicht). Die Gesamtstufe ist die schwerste
Prüfung. Rot heißt: Besucher sehen veraltete oder in sich widersprüchliche Daten, jemand muss eingreifen. Gelb heißt:
auffällig, aber noch in der Frist oder bekannt. Der Fingerabdruck (Schlüssel aller roten Prüfungen) ändert sich nur,
wenn eine Störung neu auftritt oder verschwindet; der Workflow eskaliert nur dann erneut.

  python scripts/monitor_public_freshness.py --site https://<owner>.github.io/<repo>/ \\
      --raw https://raw.githubusercontent.com/<owner>/<repo>/main/ --repo . --json-out r.json --markdown-out r.md
  python scripts/monitor_public_freshness.py --self-test
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from typing import Any, Dict, Iterable, List, Optional, Tuple

# ---------------------------------------------------------------------------------------------------------------------
# Fristen. Erster Wert: bis hier grün, zweiter: bis hier gelb, darüber rot.
EUROPE_PUBLISH_H = (8, 24)        # Lauf alle 6 h (:17), Veröffentlichung ca. 2,5 h später: >8 h fehlt ein Lauf, >24 h ein Tag
EUROPE_LATEST_D = (1, 2)          # jüngster Messtag; der Workflow selbst veröffentlicht nichts, das älter als 2 Tage ist
EUROPE_DEFAULT_D = (3, 5)         # ausreichend vollständiger Messtag, üblich 2–3 Tage hinter heute
EUROPE_STATION_DROP = (0.02, 0.05)  # Stationsbestand gegenüber dem Höchststand der letzten 7 Tage
EUROPE_DEFAULT_SHARE = 0.75       # Standardtag unter 75 % des Medians der 7 Tage davor: gelb (Erzeuger verlangt 50 %)
STALE_SOURCE_D = 7                # Quelle nur mit letztem gültigem Stand: rot, wenn der letzte Erfolg länger zurückliegt
SOURCE_DATA_INFO_D = 7            # Länderquellen mit älterem Messtag werden als Hinweis aufgeführt (Monatsquellen)
CADENCE_MIN_SHARE = 0.5           # Veröffentlichungen der letzten 7 Tage: unter 50 % der geplanten gelb (nie rot)
EUROPE_PLANNED_PER_DAY = 4
SYNOP_PLANNED_PER_DAY = 24
SITE_LAG_H = 2                    # GitHub neuer als Website: so lange gilt es als laufende Bereitstellung (gelb)
PRECIP_PUBLISH_H = (20, 30)       # zwei Läufe täglich
PRECIP_LATEST_D = (2, 4)
SYNOP_PUBLISH_H = (6, 18)         # geplant stündlich; die Seite nennt >6 h "veraltet"; längste Lücke 7.–14.12.: 15 h
SYNOP_LATEST_D = (1, 2)
SYNOP_BASELINE_GAP = (0.10, 0.60)  # alte Exporte ohne "coverage": Anteil ohne Klimabasis oder eindeutige Zuordnung
SYNOP_UNMAPPED = (0.10, 0.60)     # gemeldete Stationen ohne (eindeutige) GHCN-Zuordnung; >60 % = Zuordnung ausgefallen
SYNOP_NO_HISTORY = (0.05, 0.20)   # zugeordnete Stationen ohne Klimareihe im Cache; >20 % = Klimacache verloren/defekt
ERA5_RUNNING_D = (7, 10)          # ERA5-Land-T liegt rund 5 Tage zurück
ERA5_RUNNING_PUBLISH_H = (30, 54)  # täglicher Lauf
ERA5_MONTH_DUE = (9, 15)          # Vormonat: ab dem 9. gelb, ab dem 15. rot
GBI_MONTH_DUE = (10, 17)          # GBI-Lauf am 7./14./21./28.: ab dem 10. gelb, ab dem 17. (zwei Läufe verpasst) rot

SEVERITY = {"info": -1, "green": 0, "yellow": 1, "red": 2}
ICON = {"info": "⚪", "green": "🟢", "yellow": "🟡", "red": "🔴"}
WORD = {"green": "in Ordnung", "yellow": "auffällig", "red": "kritisch"}
AREAS = ("Europa-Anomalien", "Europa-Kenntage", "Europa-Niederschlag/Schnee", "SYNOP-Weltkarte", "ERA5-Land", "GBI")
TIMEOUT = 45
UA = "climate-dashboard-freshness-monitor/1"


class FetchError(RuntimeError):
    pass


class Origin:
    """Basis einer Auslieferung: http(s)-URL oder lokales Verzeichnis (Selbsttest)."""

    def __init__(self, base: str):
        self.remote = base.startswith(("http://", "https://"))
        self.base = (base if base.endswith("/") else base + "/") if self.remote else base

    def where(self, rel: str) -> str:
        return self.base + rel if self.remote else str(Path(self.base) / rel)

    def read(self, rel: str) -> bytes:
        if not self.remote:
            try:
                return (Path(self.base) / rel).read_bytes()
            except OSError as exc:
                raise FetchError(f"{rel}: {exc.strerror or exc}") from None
        url = f"{self.base}{rel}?monitor={int(time.time())}"          # an Zwischenspeichern vorbei, wie die Website
        last = ""
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
                with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                    return resp.read()
            except urllib.error.HTTPError as exc:
                if exc.code == 404:
                    raise FetchError(f"{rel}: HTTP 404") from None
                last = f"HTTP {exc.code}"
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last = f"{type(exc).__name__}: {getattr(exc, 'reason', exc)}"
            time.sleep(3 * (attempt + 1))
        raise FetchError(f"{rel}: {last}")

    def json(self, rel: str) -> Any:
        raw = self.read(rel)
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise FetchError(f"{rel}: kein gültiges JSON ({exc})") from None

    def exists(self, rel: str) -> bool:
        if not self.remote:
            return (Path(self.base) / rel).is_file()
        try:
            req = urllib.request.Request(f"{self.base}{rel}?monitor={int(time.time())}", method="HEAD", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return resp.status == 200
        except (urllib.error.URLError, TimeoutError, OSError):
            return False


class Repo:
    """Geprüfter GitHub-Stand (Checkout von main) mit Verlauf der letzten Tage."""

    def __init__(self, path: Optional[str]):
        self.path = Path(path) if path else None

    def _git(self, *args: str) -> Optional[str]:
        if not self.path:
            return None
        try:
            out = subprocess.run(["git", "-C", str(self.path), *args], capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return out.stdout if out.returncode == 0 else None

    def json(self, rel: str) -> Optional[Any]:
        if not self.path or not (self.path / rel).is_file():
            return None
        try:
            return json.loads((self.path / rel).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def committed_at(self, rel: str) -> Optional[datetime]:
        out = self._git("log", "-1", "--format=%cI", "--", rel)
        return parse_ts(out.strip()) if out and out.strip() else None

    def commit_times(self, rel: str, since: datetime) -> Optional[List[datetime]]:
        out = self._git("log", f"--since={since.isoformat()}", "--format=%cI", "--", rel)
        return None if out is None else [parse_ts(x) for x in out.split()]

    def history(self, rel: str, since: datetime, limit: int = 60) -> Optional[List[Tuple[datetime, Any]]]:
        """[(Commit-Zeit, Inhalt)] aller Commits der Datei seit ``since``; None ohne Git-Verlauf."""
        out = self._git("log", f"--since={since.isoformat()}", f"-n{limit}", "--format=%H %cI", "--", rel)
        if out is None:
            return None
        rows = []
        for line in out.splitlines():
            sha, _, stamp = line.partition(" ")
            text = self._git("show", f"{sha}:{rel}")
            if text is None:
                continue
            try:
                rows.append((parse_ts(stamp), json.loads(text)))
            except ValueError:
                continue
        return rows


@dataclass
class Check:
    key: str
    area: str
    title: str
    level: str
    value: str
    detail: str = ""


class Report:
    def __init__(self, now: datetime):
        self.now = now
        self.today = now.date()
        self.checks: List[Check] = []

    def add(self, key: str, area: str, title: str, level: str, value: str, detail: str = "") -> None:
        self.checks.append(Check(key, area, title, level, value, detail))

    @property
    def level(self) -> str:
        worst = max((SEVERITY[c.level] for c in self.checks), default=0)
        return {0: "green", 1: "yellow", 2: "red"}[max(worst, 0)]

    @property
    def fingerprint(self) -> str:
        return ",".join(sorted(c.key for c in self.checks if c.level == "red"))

    def get(self, key: str) -> Optional[Check]:
        return next((c for c in self.checks if c.key == key), None)

    def as_json(self, meta: Dict[str, str]) -> dict:
        counts = {lvl: sum(1 for c in self.checks if c.level == lvl) for lvl in ("red", "yellow", "green", "info")}
        return {"checked_at": self.now.isoformat(timespec="seconds"), "level": self.level, "fingerprint": self.fingerprint,
                "counts": counts, **meta, "checks": [asdict(c) for c in self.checks]}

    def markdown(self, meta: Dict[str, str]) -> str:
        lines = [f"## {ICON[self.level]} Datenaktualität: {WORD[self.level]}", "",
                 f"Stand {fmt_ts(self.now)} · Website `{meta.get('site', '–')}` · ERA5-Land `{meta.get('raw', '–')}`", "",
                 "| | Bereich | Prüfung | Befund | Hinweis |", "|---|---|---|---|---|"]
        order = {a: i for i, a in enumerate(AREAS)}
        for c in sorted(self.checks, key=lambda c: (-SEVERITY[c.level], order.get(c.area, 99), c.key)):
            lines.append(f"| {ICON[c.level]} | {cell(c.area)} | {cell(c.title)} | {cell(c.value)} | {cell(c.detail)} |")
        lines += ["", "Fristen und Regeln: `scripts/monitor_public_freshness.py` (Kopf der Datei)."]
        return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------------------------------------
def parse_ts(value: Any) -> datetime:
    ts = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def fmt_ts(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).strftime("%d.%m.%Y %H:%M UTC")


def fmt_day(iso: Optional[str]) -> str:
    if not iso:
        return "–"
    d = date.fromisoformat(str(iso)[:10])
    return d.strftime("%d.%m.%Y")


def num(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def cell(text: str) -> str:
    return str(text).replace("|", "/").replace("\n", " ")


def grade(value: float, limits: Tuple[float, float]) -> str:
    return "green" if value <= limits[0] else "yellow" if value <= limits[1] else "red"


def hours_since(ts: datetime, now: datetime) -> float:
    return (now - ts).total_seconds() / 3600


def days_since(iso: str, today: date) -> int:
    return (today - date.fromisoformat(str(iso)[:10])).days


def month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def previous_month(key: str) -> str:
    y, m = (int(x) for x in key.split("-"))
    return f"{y - 1:04d}-12" if m == 1 else f"{y:04d}-{m - 1:02d}"


def month_level(latest: Optional[str], today: date, due: Tuple[int, int]) -> Tuple[str, str]:
    """Monatsprodukt: Vormonat fällig ab due[0] (gelb) bzw. due[1] (rot); zwei Monate Rückstand sind immer rot."""
    expected = previous_month(month_key(today))
    if not latest:
        return "red", "kein Monat"
    if latest >= expected:
        return "green", f"{latest} (fällig: {expected})"
    if latest == previous_month(expected):
        level = "green" if today.day < due[0] else "yellow" if today.day < due[1] else "red"
        return level, f"{latest}; {expected} fällig ab dem {due[0]}., spätestens bis zum {due[1] - 1}."
    return "red", f"{latest}; erwartet {expected}"


def age_check(rep: Report, key: str, area: str, title: str, stamp: Any, limits: Tuple[float, float], why: str) -> None:
    try:
        ts = parse_ts(stamp)
    except (TypeError, ValueError):
        rep.add(key, area, title, "red", "kein gültiger Zeitstempel", why)
        return
    h = hours_since(ts, rep.now)
    rep.add(key, area, title, grade(h, limits), f"{fmt_ts(ts)} · vor {num(h)} h", why)


def day_check(rep: Report, key: str, area: str, title: str, iso: Any, limits: Tuple[float, float], why: str) -> None:
    try:
        age = days_since(iso, rep.today)
    except (TypeError, ValueError):
        rep.add(key, area, title, "red", "kein gültiges Datum", why)
        return
    rep.add(key, area, title, grade(age, limits), f"{fmt_day(iso)} · {age} Tag{'e' if age != 1 else ''}", why)


def compare_repo(rep: Report, repo: Repo, area: str, key: str, rel: str, site_idx: dict) -> None:
    """Abweichung zwischen GitHub-Stand (main) und Website: neuer auf GitHub, aber nicht ausgeliefert."""
    repo_idx = repo.json(rel)
    if repo_idx is None:
        rep.add(key, area, "GitHub und Website", "info", "nicht geprüft", "kein Repository-Checkout angegeben")
        return
    try:
        site_gen, repo_gen = parse_ts(site_idx.get("generated_at")), parse_ts(repo_idx.get("generated_at"))
    except (TypeError, ValueError):
        rep.add(key, area, "GitHub und Website", "yellow", "Zeitstempel nicht vergleichbar")
        return
    if repo_gen <= site_gen:
        rep.add(key, area, "GitHub und Website", "green", "Website zeigt den GitHub-Stand",
                "" if repo_gen == site_gen else "Website neuer als der geprüfte Checkout")
        return
    since = repo.committed_at(rel) or repo_gen
    h = hours_since(since, rep.now)
    rep.add(key, area, "GitHub und Website", "yellow" if h <= SITE_LAG_H else "red",
            f"GitHub {fmt_ts(repo_gen)}, Website {fmt_ts(site_gen)}",
            f"neuer Stand seit {num(h)} h auf GitHub, aber nicht ausgeliefert (Pages-Bereitstellung prüfen)")


def cadence_check(rep: Report, repo: Repo, key: str, area: str, rel: str, per_day: int) -> None:
    """Veröffentlichungstakt der letzten 7 Tage aus dem Git-Verlauf: macht ausfallende Läufe sichtbar, nie rot."""
    times = repo.commit_times(rel, rep.now - timedelta(days=7)) if repo.path else None
    if not times:
        rep.add(key, area, "Veröffentlichungstakt 7 Tage", "info", "nicht prüfbar", "kein Git-Verlauf")
        return
    marks = sorted([rep.now - timedelta(days=7), *times, rep.now])
    gap = max(hours_since(a, b) for a, b in zip(marks, marks[1:]))
    planned = 7 * per_day
    rep.add(key, area, "Veröffentlichungstakt 7 Tage", "green" if len(times) >= CADENCE_MIN_SHARE * planned else "yellow",
            f"{len(times)} von {planned} geplanten · längste Lücke {num(gap)} h",
            "jeder geplante Lauf soll veröffentlichen; Lücken bedeuten ausgefallene oder gestoppte Läufe")


# ---------------------------------------------------------------------------------------------------------------------
def check_europe(rep: Report, site: Origin, repo: Repo) -> None:
    A, K = "Europa-Anomalien", "Europa-Kenntage"
    rel = "europe_anomaly/index.json"
    try:
        idx = site.json(rel)
    except FetchError as exc:
        rep.add("eu.index", A, "Datenindex", "red", "nicht abrufbar", str(exc))
        return
    if not idx.get("ready") or idx.get("synthetic"):
        rep.add("eu.index", A, "Datenindex", "red", "Export nicht bereit oder synthetisch")
    age_check(rep, "eu.published", A, "Letzte Veröffentlichung", idx.get("generated_at"), EUROPE_PUBLISH_H,
              "Lauf alle 6 h; gelb: ein Lauf fehlt, rot: ein ganzer Tag ohne Veröffentlichung")
    cadence_check(rep, repo, "eu.cadence", A, rel, EUROPE_PLANNED_PER_DAY)
    day_check(rep, "eu.latest", A, "Jüngster Messtag", idx.get("latest_date_any"), EUROPE_LATEST_D, "irgendeine Station")
    day_check(rep, "eu.default", A, "Ausreichend vollständiger Messtag", idx.get("default_date"), EUROPE_DEFAULT_D,
              "Standardansicht der Karte")

    counts = idx.get("day_station_counts") or {}
    default = str(idx.get("default_date") or "")
    if default[5:] in counts:
        before = [counts[k] for k in sorted(counts) if k < default[5:]][-7:]
        if before:
            share = counts[default[5:]] / max(1, median(before))
            rep.add("eu.default_coverage", A, "Stationen am Standardtag", "green" if share >= EUROPE_DEFAULT_SHARE else "yellow",
                    f"{counts[default[5:]]:,} · {share * 100:.0f} % des Medians der 7 Tage davor".replace(",", "."))

    # Quellen: fehlend, nur letzter gültiger Stand, Messtag weit zurück
    missing = idx.get("missing") or []
    if missing:
        rep.add("eu.sources.missing", A, "Fehlende Länderquellen", "yellow",
                ", ".join(f"{m.get('label')} ({m.get('status')})" for m in missing), "ohne Stationen im Export")
    for row in idx.get("stale") or []:
        try:
            since = parse_ts(row.get("last_success_at"))
            d = (rep.now - since).total_seconds() / 86400
            value = f"Stand {fmt_day(row.get('latest_date'))} · letzter erfolgreicher Abruf vor {num(d)} Tagen"
        except (TypeError, ValueError):
            d, value = STALE_SOURCE_D + 1, f"Stand {fmt_day(row.get('latest_date'))} · letzter Erfolg unbekannt"
        rep.add(f"eu.stale.{row.get('source')}", A, f"{row.get('label')}: Abruf ausgefallen",
                "red" if d > STALE_SOURCE_D else "yellow", value, str(row.get("reason") or "")[:140])
    old = []
    for s in idx.get("sources") or []:
        if s.get("status") == "ok" and s.get("latest_date"):
            age = days_since(s["latest_date"], rep.today)
            if age > SOURCE_DATA_INFO_D and not s.get("stale"):
                old.append(f"{s.get('label')} {fmt_day(s['latest_date'])}")
    if old:
        rep.add("eu.sources.old", A, "Länder mit älterem Messtag", "info", "; ".join(old),
                f"über {SOURCE_DATA_INFO_D} Tage, meist monatsweise Quellen")

    # Stationsbestand und Quellen gegenüber den letzten 7 Tagen (Git-Verlauf der veröffentlichten Datei)
    hist = repo.history(rel, rep.now - timedelta(days=7))
    if not hist:
        rep.add("eu.stations", A, "Stationsbestand 7 Tage", "yellow" if repo.path else "info", "nicht prüfbar",
                "kein Git-Verlauf der letzten 7 Tage verfügbar")
    else:
        top = max(h[1].get("station_count") or 0 for h in hist)
        now_count = int(idx.get("station_count") or 0)
        drop = (top - now_count) / top if top else 0.0
        rep.add("eu.stations", A, "Stationsbestand 7 Tage", grade(max(drop, 0.0), EUROPE_STATION_DROP),
                f"{now_count:,} · Höchststand 7 Tage {top:,}".replace(",", "."), f"{len(hist)} Veröffentlichungen verglichen")
        current = {s["key"] for s in idx.get("sources") or [] if s.get("status") == "ok" and (s.get("stations") or 0) > 0}
        seen: Dict[str, str] = {}
        year_change = False
        for _, old_idx in hist:
            year_change |= old_idx.get("year") != idx.get("year")
            for s in old_idx.get("sources") or []:
                if s.get("status") == "ok" and (s.get("stations") or 0) > 0:
                    seen[s["key"]] = s.get("label") or s["key"]
        lost = sorted(k for k in seen if k not in current)
        if lost:
            rep.add("eu.sources.lost", A, "Verschwundene Länderquellen", "yellow" if year_change else "red",
                    ", ".join(seen[k] for k in lost), "in den letzten 7 Tagen mit Stationen veröffentlicht, jetzt ohne"
                    + (" (Jahreswechsel)" if year_change else ""))

    # Ausgelieferte Tages-, Referenz- und Stationsdateien passen zum Index
    sid = idx.get("stations_id")
    problems: List[str] = []
    anomalies = None
    try:
        if site.json("europe_anomaly/stations.json.gz").get("stations_id") != sid:
            problems.append("stations.json.gz gehört zu einem anderen Stand")
    except FetchError as exc:
        problems.append(str(exc))
    days = {("Standardtag", idx.get("default_date")), ("jüngster Tag", idx.get("latest_date_any"))}
    for label, iso in sorted(d for d in days if d[1]):
        mmdd = str(iso)[5:]
        try:
            day = site.json(f"europe_anomaly/calendar/{mmdd}.json.gz")
        except FetchError as exc:
            problems.append(f"{label}: {exc}")
            continue
        rows = day.get("rows") or []
        if day.get("date") != iso or day.get("stations_id") != sid:
            problems.append(f"{label}: Tagesdatei gehört zu einem anderen Stand")
        elif mmdd in counts and len(rows) != counts[mmdd]:
            problems.append(f"{label}: {len(rows)} Zeilen statt {counts[mmdd]}")
        if iso == idx.get("default_date"):
            cols = [i for i, f in enumerate(day.get("fields") or []) if str(f).endswith("_anom")]
            anomalies = sum(1 for r in rows if any(r[i] is not None for i in cols if i < len(r)))
    for ref in idx.get("references") or []:
        if ref.get("default") or not idx.get("default_date"):
            continue
        rel_ref = f"europe_anomaly/calendar_ref/{ref.get('key')}/{str(idx['default_date'])[5:]}.json.gz"
        try:
            r = site.json(rel_ref)
            if r.get("stations_id") != sid or r.get("date") != idx.get("default_date"):
                problems.append(f"Referenz {ref.get('label')}: anderer Stand")
        except FetchError as exc:
            problems.append(str(exc))
    if anomalies == 0:
        problems.append("keine einzige Anomalie am Standardtag")
    rep.add("eu.files", A, "Tages-, Referenz- und Stationsdateien", "red" if problems else "green",
            "; ".join(problems) if problems else "alle passend zum Index",
            f"{anomalies:,} Stationen mit Anomalie am Standardtag".replace(",", ".") if anomalies else "")

    # Kenntage: gleicher Stationsstand und gleiches Datenende wie die Anomaliekarte
    kt = idx.get("kenntage") or {}
    kproblems: List[str] = []
    if not kt.get("current") or not kt.get("history"):
        kproblems.append("Kenntage fehlen im Index")
    else:
        try:
            cur = site.json("europe_anomaly/" + kt["current"])
            if cur.get("stations_id") != sid:
                kproblems.append("anderer Stationsstand als die Anomaliekarte")
            if cur.get("through") != idx.get("data_through"):
                kproblems.append(f"Datenende {fmt_day(cur.get('through'))} statt {fmt_day(idx.get('data_through'))}")
        except FetchError as exc:
            kproblems.append(str(exc))
        extra = [kt["history"]] + [v for k, v in (kt.get("countries") or {}).items() if k in ("meta", "current")]
        kproblems += [f"{p}: nicht abrufbar" for p in extra if not site.exists("europe_anomaly/" + p)]
    rep.add("eu.kenntage", K, "Gleicher Stand wie die Anomaliekarte", "red" if kproblems else "green",
            "; ".join(kproblems) if kproblems else f"Datenende {fmt_day(idx.get('data_through'))}",
            f"{kt.get('current_stations', 0):,} aktuelle Stationen".replace(",", ".") if kt else "")

    compare_repo(rep, repo, A, "eu.site", rel, idx)


def check_precip(rep: Report, site: Origin, repo: Repo) -> None:
    A, rel = "Europa-Niederschlag/Schnee", "europe_precip_snow/index.json"
    try:
        idx = site.json(rel)
    except FetchError as exc:
        rep.add("pr.index", A, "Datenindex", "red", "nicht abrufbar", str(exc))
        return
    age_check(rep, "pr.published", A, "Letzte Veröffentlichung", idx.get("generated_at"), PRECIP_PUBLISH_H, "zwei Läufe täglich")
    latest = idx.get("latest_date") or {}
    for param, label in (("rr", "Niederschlag"), ("sd", "Schneehöhe")):
        day_check(rep, f"pr.latest.{param}", A, f"Jüngster Messtag {label}", latest.get(param), PRECIP_LATEST_D, "")
    bad = [f"{s.get('label') or s.get('key')} ({s.get('status')})" for s in idx.get("sources") or [] if s.get("status") not in ("ok", None)]
    if bad:
        rep.add("pr.sources", A, "Länderquellen", "yellow", ", ".join(bad), "Abruf fehlgeschlagen oder letzter Stand")
    compare_repo(rep, repo, A, "pr.site", rel, idx)


def check_synop(rep: Report, site: Origin, repo: Repo) -> None:
    A, rel = "SYNOP-Weltkarte", "synop_preliminary/index.json"
    try:
        idx = site.json(rel)
    except FetchError as exc:
        rep.add("sy.index", A, "Datenindex", "red", "nicht abrufbar", str(exc))
        return
    age_check(rep, "sy.published", A, "Letzter Export", idx.get("generated_at"), SYNOP_PUBLISH_H,
              "geplant stündlich; die Seite selbst nennt über 6 h veraltet")
    cadence_check(rep, repo, "sy.cadence", A, rel, SYNOP_PLANNED_PER_DAY)
    day_check(rep, "sy.latest", A, "Jüngster Messtag", idx.get("latest_date"), SYNOP_LATEST_D, "")
    cov = idx.get("coverage")
    if isinstance(cov, dict) and cov.get("observed"):
        # Zuordnung und Klimacache getrennt, bezogen auf alle gemeldeten bzw. alle zugeordneten Stationen
        observed, mapped = int(cov["observed"]), int(cov.get("mapped") or 0)
        share = (observed - mapped) / observed
        rep.add("sy.mapping", A, "Zuordnung zu GHCN", grade(share, SYNOP_UNMAPPED),
                f"{mapped:,} von {observed:,} gemeldeten Stationen zugeordnet ({(1 - share) * 100:.0f} %)".replace(",", "."),
                f"{cov.get('unmapped', 0)} ohne GHCN-Station, {cov.get('ambiguous', 0)} mehrdeutig")
        # Nur Stationen, deren Reihe noch im Cache fehlt; GHCN-Reihen ohne Werte 1951-2020 sind keine Cache-Lücke
        no_hist = int(cov.get("no_history") or 0)
        pending = int(cov.get("history_pending", no_hist) or 0)
        gap = pending / mapped if mapped else 1.0
        rep.add("sy.baseline", A, "Klimacache", grade(gap, SYNOP_NO_HISTORY),
                f"{cov.get('with_history', 0):,} von {mapped:,} zugeordneten Stationen mit Klimareihe".replace(",", "."),
                (f"{pending} warten auf den Cache, {no_hist - pending} ohne GHCN-Werte 1951–2020 · " if "history_pending" in cov else "")
                + f"{cov.get('with_1991_2020', 0):,} mit Basis 1991–2020".replace(",", "."))
    elif int(idx.get("stations") or 0):
        stations, gap = int(idx["stations"]), int(idx.get("missing_baseline_or_mapping") or 0)
        share = gap / stations
        rep.add("sy.baseline", A, "Klimareferenz und Zuordnung", grade(share, SYNOP_BASELINE_GAP),
                f"{gap:,} von {stations:,} Stationen ohne Basis oder Zuordnung ({share * 100:.0f} %)".replace(",", "."),
                "älterer Export ohne getrennte Zählung")
    else:
        rep.add("sy.baseline", A, "Klimareferenz und Zuordnung", "red", "keine Stationen im Export")
    compare_repo(rep, repo, A, "sy.site", rel, idx)


def check_era5(rep: Report, raw: Origin) -> None:
    A = "ERA5-Land"
    try:
        m = raw.json("era5_land_europe/index.json")
        level, text = month_level(m.get("latest_month_key"), rep.today, ERA5_MONTH_DUE)
        rep.add("era5.month", A, "Monatsarchiv", level, text, "Monatsmittel, eigene Frist")
    except FetchError as exc:
        rep.add("era5.month", A, "Monatsarchiv", "red", "nicht abrufbar", str(exc))
    try:
        r = raw.json("era5_land_europe/running/index.json")
        day_check(rep, "era5.running", A, "Laufende Zeiträume: Datenende", r.get("data_through"), ERA5_RUNNING_D,
                  "ERA5-Land-T, rund 5 Tage Verzug")
        age_check(rep, "era5.running_published", A, "Laufende Zeiträume: Veröffentlichung", r.get("generated_at"),
                  ERA5_RUNNING_PUBLISH_H, "täglicher Lauf")
    except FetchError as exc:
        rep.add("era5.running", A, "Laufende Zeiträume", "red", "nicht abrufbar", str(exc))


def check_gbi(rep: Report, site: Origin) -> None:
    A = "GBI"
    try:
        g = site.json("climate_indices/gbi_era5.json")
    except FetchError as exc:
        rep.add("gbi.month", A, "Jüngster Monat", "red", "nicht abrufbar", str(exc))
        return
    if not g.get("ready"):
        rep.add("gbi.month", A, "Jüngster Monat", "red", "Export nicht bereit")
        return
    level, text = month_level(g.get("latest_month"), rep.today, GBI_MONTH_DUE)
    rep.add("gbi.month", A, "Jüngster Monat", level, text, "Lauf am 7., 14., 21. und 28.")


def run(site: Origin, raw: Origin, repo: Repo, now: datetime) -> Report:
    rep = Report(now)
    check_europe(rep, site, repo)
    check_precip(rep, site, repo)
    check_synop(rep, site, repo)
    check_era5(rep, raw)
    check_gbi(rep, site)
    return rep


# ---------------------------------------------------------------------------------------------------------------------
# Selbsttest: vollständige Website als lokales Verzeichnis, dann gezielte Störungen.
def _put(root: Path, rel: str, payload: Any) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload).encode()
    p.write_bytes(gzip.compress(data) if rel.endswith(".gz") else data)


def _fixture(root: Path, now: datetime) -> None:
    today = now.date()
    iso = lambda d: (today - timedelta(days=d)).isoformat()
    default, latest, sid = iso(2), iso(0), "sid1"
    counts = {iso(d)[5:]: (900 if d >= 2 else 400) for d in range(0, 30)}
    sources = [{"key": "a", "label": "Quelle A", "status": "ok", "stations": 600, "latest_date": latest},
               {"key": "b", "label": "Quelle B", "status": "ok", "stations": 300, "latest_date": iso(1)}]
    _put(root, "europe_anomaly/index.json", {
        "ready": True, "year": today.year, "generated_at": (now - timedelta(hours=2)).isoformat(), "stations_id": sid,
        "station_count": 900, "default_date": default, "data_through": default, "latest_date_any": latest,
        "day_station_counts": counts, "references": [{"key": "1991_2020", "default": True}, {"key": "1961_1990", "label": "1961–1990"}],
        "sources": sources, "missing": [], "stale": [],
        "kenntage": {"history": "kenntage/history.json.gz", "current": "kenntage/current.json.gz", "current_stations": 900,
                     "countries": {"meta": "kenntage/countries.json.gz", "current": "kenntage/countries_current.json.gz"}}})
    _put(root, "europe_anomaly/stations.json.gz", {"stations_id": sid})
    for d in (default, latest):
        rows = [[i, 1.0, 0.5 if i % 2 else None, 0.0, None] for i in range(counts[d[5:]])]
        _put(root, f"europe_anomaly/calendar/{d[5:]}.json.gz",
             {"date": d, "stations_id": sid, "fields": ["idx", "tx", "tx_anom", "tn", "tn_anom"], "rows": rows})
    _put(root, f"europe_anomaly/calendar_ref/1961_1990/{default[5:]}.json.gz", {"date": default, "stations_id": sid, "rows": []})
    _put(root, "europe_anomaly/kenntage/current.json.gz", {"stations_id": sid, "through": default})
    for f in ("history", "countries", "countries_current"):
        _put(root, f"europe_anomaly/kenntage/{f}.json.gz", {})
    _put(root, "europe_precip_snow/index.json", {"generated_at": (now - timedelta(hours=5)).isoformat(),
         "latest_date": {"rr": iso(1), "sd": iso(1)}, "sources": [{"key": "dwd", "label": "DWD", "status": "ok"}]})
    _put(root, "synop_preliminary/index.json", {"generated_at": (now - timedelta(minutes=40)).isoformat(),
         "latest_date": iso(1), "stations": 3000, "missing_baseline_or_mapping": 150})
    prev = previous_month(month_key(today))
    _put(root, "era5_land_europe/index.json", {"latest_month_key": prev})
    _put(root, "era5_land_europe/running/index.json", {"data_through": iso(5), "generated_at": (now - timedelta(hours=10)).isoformat()})
    _put(root, "climate_indices/gbi_era5.json", {"ready": True, "latest_month": prev})


def _edit(root: Path, rel: str, **changes: Any) -> None:
    p = root / rel
    raw = p.read_bytes()
    data = json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
    data.update(changes)
    _put(root, rel, data)


def _git(path: Path, *args: str, when: Optional[datetime] = None) -> None:
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    if when:
        env["GIT_COMMITTER_DATE"] = env["GIT_AUTHOR_DATE"] = when.isoformat()
    subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True, env=env)


def self_test() -> None:
    now = datetime(2026, 12, 14, 4, 47, tzinfo=timezone.utc)

    def fresh(tmp: str) -> Path:
        root = Path(tmp) / f"site{len(list(Path(tmp).iterdir()))}"
        _fixture(root, now)
        return root

    def level_of(root: Path, key: str, repo: Optional[str] = None, at: datetime = now) -> str:
        rep = run(Origin(str(root)), Origin(str(root)), Repo(repo), at)
        check = rep.get(key)
        assert check is not None, f"Prüfung {key} fehlt: {[c.key for c in rep.checks]}"
        return check.level

    with tempfile.TemporaryDirectory() as tmp:
        root = fresh(tmp)
        rep = run(Origin(str(root)), Origin(str(root)), Repo(None), now)
        bad = [(c.key, c.level, c.value) for c in rep.checks if c.level not in ("green", "info")]
        assert rep.level == "green" and not bad, bad
        assert rep.fingerprint == ""

        # Europa: ausbleibende Veröffentlichung (der Fall 8.–14.12.2026)
        root = fresh(tmp)
        _edit(root, "europe_anomaly/index.json", generated_at=(now - timedelta(hours=10)).isoformat())
        assert level_of(root, "eu.published") == "yellow"
        _edit(root, "europe_anomaly/index.json", generated_at=(now - timedelta(days=5)).isoformat())
        rep = run(Origin(str(root)), Origin(str(root)), Repo(None), now)
        assert rep.get("eu.published").level == "red" and rep.level == "red" and rep.fingerprint == "eu.published"

        # Tagesdatei fehlt / gehört zu anderem Stand; Kenntage auf altem Datenende
        root = fresh(tmp)
        (root / f"europe_anomaly/calendar/{(now.date() - timedelta(days=2)).isoformat()[5:]}.json.gz").unlink()
        assert level_of(root, "eu.files") == "red"
        root = fresh(tmp)
        _edit(root, "europe_anomaly/stations.json.gz", stations_id="alt")
        assert level_of(root, "eu.files") == "red"
        root = fresh(tmp)
        _edit(root, "europe_anomaly/kenntage/current.json.gz", through=(now.date() - timedelta(days=8)).isoformat())
        assert level_of(root, "eu.kenntage") == "red"
        (root / "europe_anomaly/kenntage/history.json.gz").unlink()
        assert level_of(root, "eu.kenntage") == "red"

        # Quelle nur mit letztem gültigem Stand: gelb, nach 7 Tagen rot; fehlende Quelle gelb
        root = fresh(tmp)
        stale = {"source": "arso_si", "label": "ARSO Slowenien", "latest_date": "2026-11-30", "reason": "HTTP Error 503"}
        _edit(root, "europe_anomaly/index.json", stale=[dict(stale, last_success_at="2026-12-09T11:54:06+00:00")])
        assert level_of(root, "eu.stale.arso_si") == "yellow"
        _edit(root, "europe_anomaly/index.json", stale=[dict(stale, last_success_at="2026-12-05T11:54:06+00:00")])
        assert level_of(root, "eu.stale.arso_si") == "red"
        _edit(root, "europe_anomaly/index.json", stale=[], missing=[{"source": "x", "label": "X", "status": "failed"}])
        assert level_of(root, "eu.sources.missing") == "yellow"

        # Weitere Produkte
        root = fresh(tmp)
        _edit(root, "synop_preliminary/index.json", generated_at="2026-12-13T16:59:14+00:00")   # beobachtet am 14.12.
        assert level_of(root, "sy.published") == "yellow"
        _edit(root, "synop_preliminary/index.json", generated_at=(now - timedelta(hours=20)).isoformat())
        assert level_of(root, "sy.published") == "red"
        _edit(root, "synop_preliminary/index.json", stations=3016, missing_baseline_or_mapping=1626)
        assert level_of(root, "sy.baseline") == "yellow"
        cov = {"observed": 4539, "mapped": 3104, "unmapped": 1200, "ambiguous": 235, "no_history": 95,
               "with_history": 3009, "with_1991_2020": 1990}
        _edit(root, "synop_preliminary/index.json", coverage=cov)
        rep = run(Origin(str(root)), Origin(str(root)), Repo(None), now)
        assert rep.get("sy.mapping").level == "yellow" and rep.get("sy.baseline").level == "green", rep.get("sy.baseline")
        assert "3.104 von 4.539" in rep.get("sy.mapping").value and "Klimacache" == rep.get("sy.baseline").title
        assert sum(1 for c in rep.checks if c.key == "sy.baseline") == 1
        _edit(root, "synop_preliminary/index.json", coverage=dict(cov, no_history=900, with_history=2204))
        assert level_of(root, "sy.baseline") == "red"                                  # Klimacache verloren
        _edit(root, "synop_preliminary/index.json", coverage=dict(cov, no_history=900, history_pending=10, with_history=2204))
        assert level_of(root, "sy.baseline") == "green"                                # strukturell, kein Cache-Verlust
        _edit(root, "synop_preliminary/index.json", coverage=dict(cov, no_history=900, history_pending=700, with_history=2204))
        assert level_of(root, "sy.baseline") == "red"
        _edit(root, "synop_preliminary/index.json", coverage=dict(cov, mapped=300, no_history=0))
        assert level_of(root, "sy.mapping") == "red"                                   # Zuordnung ausgefallen
        _edit(root, "era5_land_europe/running/index.json", data_through="2026-12-01")
        assert level_of(root, "era5.running") == "red"
        _edit(root, "europe_precip_snow/index.json", generated_at=(now - timedelta(hours=40)).isoformat())
        assert level_of(root, "pr.published") == "red"
        (root / "climate_indices/gbi_era5.json").unlink()
        assert level_of(root, "gbi.month") == "red"

        # Monatsfristen
        assert month_level("2026-11", date(2026, 12, 5), GBI_MONTH_DUE)[0] == "green"
        assert month_level("2026-10", date(2026, 12, 5), GBI_MONTH_DUE)[0] == "green"
        assert month_level("2026-10", date(2026, 12, 12), GBI_MONTH_DUE)[0] == "yellow"
        assert month_level("2026-10", date(2026, 12, 17), GBI_MONTH_DUE)[0] == "red"
        assert month_level("2026-09", date(2026, 12, 3), GBI_MONTH_DUE)[0] == "red"
        assert month_level("2026-11", date(2027, 1, 3), ERA5_MONTH_DUE)[0] == "green"     # Jahreswechsel
        assert month_level("2026-12", date(2027, 1, 20), ERA5_MONTH_DUE)[0] == "green"

        # Nicht abrufbarer Index: rot, die übrigen Bereiche laufen weiter
        root = fresh(tmp)
        (root / "europe_anomaly/index.json").unlink()
        rep = run(Origin(str(root)), Origin(str(root)), Repo(None), now)
        assert rep.get("eu.index").level == "red" and rep.get("sy.published").level == "green"

        # Git-Verlauf: Stationseinbruch, verschwundene Quelle, GitHub neuer als Website
        repo = Path(tmp) / "repo"
        repo.mkdir()
        _git(repo, "init", "-q")
        _fixture(repo, now)
        _edit(repo, "europe_anomaly/index.json", generated_at=(now - timedelta(days=3)).isoformat())
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "alt", when=now - timedelta(days=3))
        site = fresh(tmp)
        assert level_of(site, "eu.cadence", str(repo)) == "yellow" and level_of(site, "sy.cadence", str(repo)) == "yellow"
        assert "längste Lücke 96,0 h" in run(Origin(str(site)), Origin(str(site)), Repo(str(repo)), now).get("eu.cadence").value
        assert level_of(site, "eu.stations", str(repo)) == "green"
        assert level_of(site, "eu.site", str(repo)) == "green"                         # Website neuer als Checkout
        idx = json.loads((site / "europe_anomaly/index.json").read_text())
        idx["station_count"] = 600
        idx["sources"] = [s for s in idx["sources"] if s["key"] != "b"]
        _put(site, "europe_anomaly/index.json", idx)
        rep = run(Origin(str(site)), Origin(str(site)), Repo(str(repo)), now)
        assert rep.get("eu.stations").level == "red" and rep.get("eu.sources.lost").level == "red"
        assert "Quelle B" in rep.get("eu.sources.lost").value
        # GitHub hat seit 3 h einen neueren Stand als die Website
        site = fresh(tmp)
        _edit(site, "europe_anomaly/index.json", generated_at=(now - timedelta(hours=9)).isoformat())
        _edit(repo, "europe_anomaly/index.json", generated_at=(now - timedelta(hours=3, minutes=10)).isoformat())
        _git(repo, "commit", "-qam", "neu", when=now - timedelta(hours=3))
        assert level_of(site, "eu.site", str(repo)) == "red"
        assert level_of(site, "eu.site", str(repo), at=now - timedelta(hours=1, minutes=30)) == "yellow"

        # Ausgabe
        rep = run(Origin(str(site)), Origin(str(site)), Repo(str(repo)), now)
        md, js = rep.markdown({"site": "x", "raw": "y"}), rep.as_json({"site": "x", "raw": "y"})
        assert md.startswith("## 🔴") and "| 🔴 | Europa-Anomalien | GitHub und Website |" in md
        assert js["level"] == "red" and "eu.site" in js["fingerprint"].split(",")
    print("Selbsttest Datenaktualität: alle Prüfungen bestanden.")


def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--site", help="Basis der Website (GitHub Pages) oder lokales Verzeichnis")
    ap.add_argument("--raw", help="Basis für ERA5-Land (raw.githubusercontent.com/<repo>/main/)")
    ap.add_argument("--repo", help="Checkout von main mit Verlauf (Vergleich GitHub/Website, 7-Tage-Verlauf)")
    ap.add_argument("--json-out")
    ap.add_argument("--markdown-out")
    ap.add_argument("--now", help="Prüfzeitpunkt (ISO), nur für Nachprüfungen")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(list(argv) if argv is not None else None)
    if args.self_test:
        self_test()
        return 0
    if not args.site or not args.raw:
        ap.error("--site und --raw sind erforderlich")
    now = parse_ts(args.now) if args.now else datetime.now(timezone.utc)
    rep = run(Origin(args.site), Origin(args.raw), Repo(args.repo), now)
    meta = {"site": args.site, "raw": args.raw}
    md = rep.markdown(meta)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(rep.as_json(meta), ensure_ascii=False, indent=1), encoding="utf-8")
    if args.markdown_out:
        Path(args.markdown_out).write_text(md, encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
