#!/usr/bin/env python3
"""Startseite und Auffindbarkeit im fertigen Pages-Artefakt verbessern.

1. Datenstand vorbefüllen: Die Platzhalter „Datenstand wird geladen …“ und
   „wird geprüft“ der Startseite werden aus update_status.json mit exakt der
   Formatierung von js/bootstrap.js und js/uebersicht.js gefüllt. Suchmaschinen,
   Link-Vorschauen und der erste Bildaufbau zeigen so echte Daten; das Skript
   überschreibt die Werte danach wie bisher.
2. Vorschau-Tags: Open-Graph- und Twitter-Card-Angaben für jede Seite
   (Titel, Beschreibung, Vorschaubild social-preview.png, kanonische URL).
3. sitemap.xml mit allen Seiten.
4. Favicon-Verweis auf jeder Seite (bisher nur Startseite und MOSMIX; ohne
   Verweis sucht der Browser favicon.ico außerhalb des Dashboards).

    python tools/prepare_site_meta.py --root _site
"""
from __future__ import annotations

import argparse
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

SITE_URL = "https://marcelherber.github.io/climate-dashboard/"
SITE_NAME = "Climate Dashboard Deutschland"
PREVIEW = "social-preview.png"
FALLBACK_DESCRIPTION = ("Klimadaten für Deutschland und Europa: Temperatur, Niederschlag, "
                        "Sonnenschein, DWD-Stationen, Rekorde und Prognosen.")
MARKER = '<meta property="og:site_name"'


# ---------------------------------------------------------------- 1. Datenstand
def de_date(iso_day: str) -> str:
    """new Date(x+'T12:00:00').toLocaleDateString('de-DE') -> '3.12.2026'"""
    d = datetime.strptime(iso_day[:10], "%Y-%m-%d")
    return f"{d.day}.{d.month}.{d.year}"


def de_short_datetime(iso: str) -> str:
    """toLocaleString('de-DE',{timeZone:'Europe/Berlin',dateStyle:'short',timeStyle:'short'})"""
    t = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ZoneInfo("Europe/Berlin"))
    return t.strftime("%d.%m.%y, %H:%M")


def status_texts(status: dict) -> dict:
    out = {}
    parts = []
    daily = (status.get("daily") or {}).get("latest_date")
    monthly = status.get("monthly") or {}
    if daily:
        parts.append(f"Tagesdaten bis {de_date(daily)}")
    if monthly.get("latest_complete_month"):
        y, m = monthly["latest_complete_month"].split("-")[:2]
        parts.append(f"Monatsdaten bis {m}/{y}")
    if monthly.get("area_count"):
        parts.append(f"{monthly['area_count']} Gebiete")
    for key, label in (("station_records", "Stationsrekorde"), ("station_precip", "Stationsniederschlag"),
                       ("station_climate_days", "Stations-Kenntage"), ("station_heatwaves", "Stations-Hitzewellen")):
        through = (status.get(key) or {}).get("data_through")
        if through:
            parts.append(f"{label} bis {de_date(through)}")
    if status.get("updated_at"):
        parts.append(f"zuletzt geprüft {de_short_datetime(status['updated_at'])}")
        out["overviewTimestamp"] = f"Datenstand: {de_short_datetime(status['updated_at'])}"
    if parts:
        out["dataStatus"] = " · ".join(parts)
    if monthly.get("latest_complete_month"):
        out["overviewStatusMonthly"] = "bis " + "/".join(reversed(monthly["latest_complete_month"].split("-")))
    if daily:
        out["overviewStatusDaily"] = f"bis {de_date(daily)}"
    station = next(((status.get(k) or {}).get("data_through") for k in
                    ("station_records", "station_climate_days", "station_precip")
                    if (status.get(k) or {}).get("data_through")), None)
    if station:
        out["overviewStatusStations"] = f"bis {de_date(station)}"
    return out


def prefill_index(root: Path) -> list[str]:
    index, status_file = root / "index.html", root / "update_status.json"
    if not index.is_file() or not status_file.is_file():
        return []
    try:
        texts = status_texts(json.loads(status_file.read_text(encoding="utf-8")))
    except (ValueError, KeyError, TypeError):
        return []
    s = index.read_text(encoding="utf-8")
    done = []
    for el_id, text in texts.items():
        pat = re.compile(r'(<(div|span)\b[^>]*\bid="' + re.escape(el_id) + r'"[^>]*>)([^<]*)(</\2>)')
        s, n = pat.subn(lambda m: m.group(1) + html.escape(text) + m.group(4), s, count=1)
        if n:
            done.append(el_id)
            dot = {"overviewStatusMonthly": "overviewDotMonthly", "overviewStatusDaily": "overviewDotDaily",
                   "overviewStatusStations": "overviewDotStations"}.get(el_id)
            if dot:
                s = s.replace(f'id="{dot}" class="overview-source-dot"', f'id="{dot}" class="overview-source-dot ok"', 1)
    index.write_text(s, encoding="utf-8")
    return done


# ---------------------------------------------------------------- 2. Vorschau-Tags
def page_meta(s: str) -> tuple[str, str]:
    t = re.search(r"<title>(.*?)</title>", s, re.S)
    title = html.unescape(re.sub(r"\s+", " ", t.group(1)).strip()) if t else SITE_NAME
    d = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', s)
    desc = html.unescape(d.group(1)).strip() if d else ""
    return title, desc


def inject_meta(page: Path) -> bool:
    s = page.read_text(encoding="utf-8")
    if MARKER in s:
        return False
    title, desc = page_meta(s)
    url = SITE_URL if page.name == "index.html" else SITE_URL + page.name
    tags = []
    if not desc:
        desc = FALLBACK_DESCRIPTION
        tags.append(f'<meta name="description" content="{html.escape(desc)}">')
    e = lambda v: html.escape(v, quote=True)  # noqa: E731
    tags += [
        f'<meta property="og:site_name" content="{SITE_NAME}">',
        '<meta property="og:type" content="website">',
        '<meta property="og:locale" content="de_DE">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(desc)}">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:image" content="{SITE_URL}{PREVIEW}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:image:alt" content="Warming Stripes der Jahresmitteltemperatur Deutschlands seit 1881">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{e(title)}">',
        f'<meta name="twitter:description" content="{e(desc)}">',
        f'<meta name="twitter:image" content="{SITE_URL}{PREVIEW}">',
    ]
    m = re.search(r"</title>", s) or re.search(r"<head\b[^>]*>", s)
    if not m:
        return False
    s = s[:m.end()] + "\n" + "\n".join(tags) + s[m.end():]
    page.write_text(s, encoding="utf-8")
    return True


# ---------------------------------------------------------------- 4. Favicon
ICON_RE = re.compile(r'<link\b[^>]*\brel=["\']?(?:shortcut )?icon\b', re.IGNORECASE)
ICON_TAG = '<link rel="icon" type="image/png" href="favicon.png">'


def add_export_source(page: Path) -> None:
    html = page.read_text(encoding="utf-8")
    if re.search(r'<script\b[^>]*src=["\'](?:\./)?export_source\.js[?"\']', html, re.I):
        return
    head = re.search(r'<head\b[^>]*>', html, re.I)
    if not head:
        raise ValueError(f"Fehlender Kopf für Bildexport in {page}")
    tag = '<script defer src="export_source.js"></script>'
    page.write_text(html[:head.end()] + "\n" + tag + html[head.end():], encoding="utf-8")


def add_icon(page: Path) -> bool:
    s = page.read_text(encoding="utf-8")
    if ICON_RE.search(s):
        return False
    m = re.search(r"</title>", s) or re.search(r"<head\b[^>]*>", s)
    if not m:
        return False
    page.write_text(s[:m.end()] + "\n" + ICON_TAG + s[m.end():], encoding="utf-8")
    return True


# ---------------------------------------------------------------- 3. Sitemap
def write_sitemap(root: Path, pages: list[Path], today: str) -> int:
    urls = []
    for p in pages:
        loc = SITE_URL if p.name == "index.html" else SITE_URL + p.name
        prio = "1.0" if p.name == "index.html" else "0.7"
        urls.append(f"  <url><loc>{loc}</loc><lastmod>{today}</lastmod><priority>{prio}</priority></url>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n")
    (root / "sitemap.xml").write_text(xml, encoding="utf-8")
    return len(urls)


def run(root: Path, today: str | None = None) -> dict:
    today = today or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    pages = sorted(p for p in root.glob("*.html") if p.name != "404.html")
    for page in pages:
        add_export_source(page)
    prefilled = prefill_index(root)
    tagged = sum(inject_meta(p) for p in pages)
    icons = sum(add_icon(p) for p in pages) if (root / "favicon.png").is_file() else 0
    n = write_sitemap(root, pages, today)
    return {"prefilled": prefilled, "tagged": tagged, "icons": icons, "sitemap": n,
            "preview": (root / PREVIEW).is_file()}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path("_site"))
    args = ap.parse_args()
    r = run(args.root)
    print(f"Startseite vorbefüllt: {', '.join(r['prefilled']) or '–'}; Vorschau-Tags: {r['tagged']} Seiten; "
          f"Favicon ergänzt: {r['icons']} Seiten; sitemap.xml: {r['sitemap']} URLs; Vorschaubild {'vorhanden' if r['preview'] else 'FEHLT'}")
    if not r["preview"]:
        print(f"::warning title=Vorschaubild fehlt::{PREVIEW} ist nicht im Pages-Artefakt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
