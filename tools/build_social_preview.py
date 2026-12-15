#!/usr/bin/env python3
"""Vorschaubild für Link-Vorschauen (Open Graph, 1200×630) aus den eigenen DWD-Daten.

Hintergrund sind „Warming Stripes“ der Jahresmitteltemperatur Deutschlands
(DWD-Gebietsmittel aus data.json, nur vollständige Jahre, Abweichung zu 1961–1990,
Farbskala ±2,6 σ der Jahre 1901–2000 wie bei Ed Hawkins). Einmal jährlich neu
erzeugen, z. B. im Januar:

    python tools/build_social_preview.py --data data.json --output social-preview.png
"""
from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 630
# ColorBrewer RdBu (8 blau, 8 rot), wie in den Original-Warming-Stripes
COLORS = ["#08306b", "#08519c", "#2171b5", "#4292c6", "#6baed6", "#9ecae1", "#c6dbef", "#deebf7",
          "#fee0d2", "#fcbba1", "#fc9272", "#fb6a4a", "#ef3b2c", "#cb181d", "#a50f15", "#67000d"]
FONT_DIRS = [Path("/usr/share/fonts/opentype/inter"), Path("/usr/share/fonts/truetype/dejavu")]


def font(names: list[str], size: int):
    for d in FONT_DIRS:
        for n in names:
            p = d / n
            if p.is_file():
                return ImageFont.truetype(str(p), size)
    return ImageFont.load_default(size)


def annual_means(data: list[dict], area: str = "Deutschland") -> dict[int, float]:
    by = defaultdict(list)
    for r in data:
        if r.get("area") == area and r.get("temp") is not None:
            by[int(r["date"][:4])].append(float(r["temp"]))
    return {y: sum(v) / 12 for y, v in sorted(by.items()) if len(v) == 12}


def stripe_colors(means: dict[int, float]) -> tuple[list[str], dict]:
    ref = statistics.fmean(means[y] for y in range(1961, 1991))
    sigma = statistics.pstdev([means[y] for y in range(1901, 2001)])
    lim = 2.6 * sigma
    cols = []
    for y, v in means.items():
        a = (v - ref) / lim                       # -1 … 1
        i = int((max(-1.0, min(0.999, a)) + 1) / 2 * len(COLORS))
        cols.append(COLORS[i])
    years = list(means)
    return cols, {"first": years[0], "last": years[-1], "ref": ref,
                  "warmest": max(means, key=means.get), "warmest_anom": max(means.values()) - ref}


def render(means: dict[int, float], out: Path) -> dict:
    cols, info = stripe_colors(means)
    img = Image.new("RGB", (W, H), "#162c41")
    d = ImageDraw.Draw(img)
    n = len(cols)
    for i, c in enumerate(cols):
        x0, x1 = round(i * W / n), round((i + 1) * W / n)
        d.rectangle([x0, 0, x1, H], fill=c)

    eyebrow = font(["Inter-SemiBold.otf", "DejaVuSans-Bold.ttf"], 21)
    title = font(["InterDisplay-Bold.otf", "Inter-Bold.otf", "DejaVuSans-Bold.ttf"], 70)
    sub = font(["Inter-Regular.otf", "DejaVuSans.ttf"], 25)
    small = font(["Inter-Medium.otf", "DejaVuSans.ttf"], 17)
    texts = [((92, 186), "KLIMADATEN · DEUTSCHLAND & EUROPA", eyebrow, "#9fc6ea"),
             ((90, 222), "Climate Dashboard", title, "#ffffff"),
             ((90, 300), "Deutschland", title, "#ffffff"),
             ((92, 398), "Temperatur · Niederschlag · Stationen · Rekorde · Prognosen", sub, "#d5e3f0")]
    caption = (f"Jahresmitteltemperatur Deutschland {info['first']}–{info['last']} · "
               f"Abweichung zu 1961–1990 · Daten: DWD")
    measure = ImageDraw.Draw(img)
    card_right = max(x + measure.textlength(t, font=f) for (x, _), t, f, _ in texts) + 40
    cap_w = measure.textlength(caption, font=small)

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    o = ImageDraw.Draw(overlay)
    o.rounded_rectangle([56, 150, card_right, 470], radius=26, fill=(16, 34, 52, 226))
    o.rounded_rectangle([W - 28 - cap_w - 44, H - 72, W - 28, H - 26], radius=18, fill=(16, 34, 52, 200))
    img = Image.alpha_composite(img.convert("RGBA"), overlay)
    d = ImageDraw.Draw(img)
    for (x, y), t, f, c in texts:
        d.text((x, y), t, font=f, fill=c)
    d.text((W - 28 - 22 - cap_w, H - 60), caption, font=small, fill="#ffffff")
    img.convert("RGB").save(out, "PNG", optimize=True)
    return info


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=Path("data.json"))
    ap.add_argument("--output", type=Path, default=Path("social-preview.png"))
    args = ap.parse_args()
    info = render(annual_means(json.loads(args.data.read_text(encoding="utf-8"))), args.output)
    print(f"{args.output}: {info['first']}–{info['last']}, wärmstes Jahr {info['warmest']} "
          f"(+{info['warmest_anom']:.2f} K gegenüber 1961–1990)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
