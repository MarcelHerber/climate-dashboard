"""Coarse German region names for the automatic outlook text.

Each grid point inside a polygon is assigned to the nearest region anchor
(within MAX_KM); the most frequent names describe the polygon.
"""
from __future__ import annotations

import re

import numpy as np

MAX_KM = 320.0

# (name, lat, lon, is_sea)
ANCHORS = [
    # Deutschland
    ("Nordwestdeutschland", 53.0, 8.3, 0), ("Norddeutschland", 53.6, 10.5, 0),
    ("Nordostdeutschland", 53.4, 13.2, 0), ("Westdeutschland", 51.2, 7.0, 0),
    ("die Mitte Deutschlands", 50.9, 9.8, 0), ("Ostdeutschland", 51.4, 12.8, 0),
    ("Südwestdeutschland", 48.6, 8.5, 0), ("Bayern", 48.8, 11.7, 0),
    # Benelux, Frankreich
    ("die Niederlande", 52.3, 5.6, 0), ("Belgien", 50.6, 4.6, 0), ("Luxemburg", 49.7, 6.1, 0),
    ("Nordfrankreich", 49.7, 2.6, 0), ("die Bretagne", 48.1, -3.0, 0),
    ("Westfrankreich", 46.6, -0.6, 0), ("Zentralfrankreich", 46.8, 2.5, 0),
    ("Ostfrankreich", 48.3, 6.2, 0), ("Burgund/Rhonetal", 46.0, 4.8, 0),
    ("Südwestfrankreich", 44.0, 0.2, 0), ("Südfrankreich", 43.6, 3.5, 0),
    ("Provence/Côte d'Azur", 43.8, 6.3, 0), ("Korsika", 42.1, 9.0, 0),
    # Britische Inseln
    ("Südengland", 51.2, -1.0, 0), ("Südwestengland", 50.6, -4.0, 0), ("Mittelengland", 52.6, -1.5, 0),
    ("Nordengland", 54.3, -2.0, 0), ("Wales", 52.3, -3.7, 0), ("Schottland", 56.8, -4.2, 0),
    ("Nordirland", 54.6, -6.7, 0), ("Irland", 53.2, -8.0, 0),
    # Iberische Halbinsel
    ("Nordwestspanien", 42.8, -7.8, 0), ("Nordspanien", 43.0, -4.0, 0), ("Nordostspanien", 41.8, 1.2, 0),
    ("Zentralspanien", 40.2, -3.7, 0), ("Ostspanien", 39.3, -0.6, 0), ("Südspanien", 37.4, -4.5, 0),
    ("Südostspanien", 37.9, -1.5, 0), ("Nordportugal", 41.3, -8.0, 0), ("Südportugal", 38.3, -8.1, 0),
    ("die Balearen", 39.6, 2.9, 0),
    # Alpenraum
    ("die Schweiz", 46.8, 8.2, 0), ("Westösterreich", 47.2, 11.2, 0), ("Ostösterreich", 47.9, 15.6, 0),
    ("die Westalpen", 45.4, 6.8, 0),
    # Italien
    ("Norditalien", 45.4, 10.0, 0), ("Nordostitalien", 45.9, 12.6, 0), ("Mittelitalien", 43.0, 12.4, 0),
    ("Süditalien", 40.8, 15.8, 0), ("Kalabrien", 38.9, 16.4, 0), ("Sizilien", 37.5, 14.2, 0),
    ("Sardinien", 40.1, 9.0, 0),
    # Mittelosteuropa
    ("Westpolen", 52.3, 16.5, 0), ("Nordpolen", 54.0, 18.5, 0), ("Ostpolen", 52.2, 22.5, 0),
    ("Südpolen", 50.2, 19.8, 0), ("Tschechien", 49.8, 15.3, 0), ("die Slowakei", 48.7, 19.5, 0),
    ("Ungarn", 47.2, 19.4, 0), ("Slowenien", 46.1, 14.8, 0),
    # Balkan
    ("Kroatien", 45.4, 16.2, 0), ("die dalmatinische Küste", 43.5, 16.4, 0),
    ("Bosnien und Herzegowina", 44.2, 17.8, 0), ("Serbien", 44.0, 20.9, 0),
    ("Montenegro", 42.7, 19.3, 0), ("Albanien", 41.2, 20.1, 0), ("Nordmazedonien", 41.6, 21.7, 0),
    ("Kosovo", 42.6, 20.9, 0), ("Westbulgarien", 42.7, 23.8, 0), ("Ostbulgarien", 42.8, 26.8, 0),
    ("Nordgriechenland", 40.7, 22.8, 0), ("Westgriechenland", 38.8, 21.2, 0),
    ("Südgriechenland", 37.6, 22.6, 0), ("Kreta", 35.2, 24.9, 0),
    ("Westrumänien", 46.3, 22.5, 0), ("Zentralrumänien", 46.0, 24.8, 0),
    ("Ostrumänien", 46.0, 27.3, 0), ("Südrumänien", 44.4, 25.6, 0), ("Moldau", 47.2, 28.5, 0),
    # Türkei/Zypern
    ("die Westtürkei", 39.0, 28.5, 0), ("die Nordtürkei", 41.0, 34.5, 0),
    ("die Zentraltürkei", 39.0, 33.5, 0), ("die Südtürkei", 37.0, 33.0, 0),
    ("die Osttürkei", 39.5, 41.0, 0), ("Zypern", 35.0, 33.2, 0),
    # Osteuropa
    ("die Westukraine", 49.5, 25.0, 0), ("die Zentralukraine", 49.2, 31.0, 0),
    ("die Ostukraine", 48.8, 36.8, 0), ("die Südukraine", 46.8, 33.0, 0), ("die Krim", 45.2, 34.3, 0),
    ("Belarus", 53.6, 27.8, 0), ("Litauen", 55.3, 23.9, 0), ("Lettland", 56.9, 24.6, 0),
    ("Estland", 58.7, 25.5, 0), ("das Baltikum", 56.5, 24.0, 0),
    ("Westrussland", 55.5, 34.0, 0), ("den Raum Moskau", 55.8, 37.6, 0),
    ("Südwestrussland", 51.5, 39.5, 0), ("Südrussland", 46.5, 41.0, 0), ("den Nordkaukasus", 43.8, 43.5, 0),
    ("Georgien", 42.2, 43.5, 0), ("Armenien/Aserbaidschan", 40.3, 45.5, 0),
    ("Nordwestrussland", 59.8, 31.0, 0), ("den Raum Wolga", 53.5, 45.0, 0),
    # Skandinavien
    ("Dänemark", 56.0, 9.5, 0), ("Südnorwegen", 60.5, 8.5, 0), ("Westnorwegen", 61.5, 6.0, 0),
    ("Mittelnorwegen", 64.0, 11.5, 0), ("Nordnorwegen", 68.5, 16.5, 0),
    ("Südschweden", 56.8, 14.2, 0), ("Mittelschweden", 60.0, 15.5, 0), ("Nordschweden", 65.5, 19.0, 0),
    ("Südfinnland", 61.0, 25.0, 0), ("Mittelfinnland", 64.0, 26.5, 0), ("Lappland", 68.0, 26.0, 0),
    ("Island", 64.9, -18.5, 0), ("die Färöer", 62.0, -6.9, 0),
    ("Ostgrönland", 69.5, -24.0, 0), ("die Dänemarkstraße", 66.8, -25.0, 1),
    # Nordafrika (Rand)
    ("Nordmarokko", 34.5, -5.0, 0), ("Nordalgerien", 36.0, 3.5, 0), ("Tunesien", 35.5, 9.5, 0),
    ("Nordlibyen", 32.5, 15.0, 0),
    # Meere
    ("die Nordsee", 55.5, 3.5, 1), ("die südliche Nordsee", 53.8, 4.0, 1), ("die Ostsee", 55.5, 17.0, 1),
    ("den Bottnischen Meerbusen", 62.5, 20.0, 1), ("die Biskaya", 45.5, -4.0, 1),
    ("den Ärmelkanal", 50.2, -2.0, 1), ("die Irische See", 53.8, -5.0, 1),
    ("den Atlantik westlich Irlands", 53.0, -14.0, 1), ("den Atlantik vor Portugal", 39.5, -12.0, 1),
    ("das Europäische Nordmeer", 66.0, 2.0, 1), ("die Norwegische See", 64.0, 4.0, 1),
    ("das westliche Mittelmeer", 39.5, 5.0, 1), ("das Ligurische Meer", 43.6, 8.8, 1),
    ("das Tyrrhenische Meer", 40.0, 12.0, 1), ("die Adria", 43.0, 15.0, 1),
    ("das Ionische Meer", 37.5, 18.5, 1), ("die Ägäis", 38.5, 25.0, 1),
    ("das östliche Mittelmeer", 34.5, 28.0, 1), ("das Schwarze Meer", 43.3, 34.0, 1),
    ("die Straße von Sizilien", 36.5, 12.5, 1), ("das Alboranmeer", 36.0, -3.5, 1),
]

def plain_name(name: str) -> str:
    """Name ohne Artikel, mit passender Adjektivendung für Aufzählungen:
    'das Ionische Meer' -> 'Ionisches Meer', 'den Bottnischen Meerbusen' -> 'Bottnischer Meerbusen'."""
    words = name.split(" ")
    if len(words) >= 3 and words[0] == "das" and words[1].endswith("e"):
        return " ".join([words[1] + "s"] + words[2:])
    if len(words) >= 3 and words[0] == "den" and words[1].endswith("en"):
        return " ".join([words[1][:-1] + "r"] + words[2:])
    return re.sub(r"^(die|den|das|der) ", "", name)


_NAMES = [plain_name(a[0]) for a in ANCHORS]
_LAT = np.array([a[1] for a in ANCHORS])
_LON = np.array([a[2] for a in ANCHORS])
_SEA = np.array([a[3] for a in ANCHORS], dtype=bool)


def describe(lats: np.ndarray, lons: np.ndarray, land: np.ndarray | None = None,
             max_names: int = 4) -> list[str]:
    """lats/lons: 1-D arrays of points inside an area (+ optional land flags)."""
    if lats.size == 0:
        return []
    if lats.size > 4000:
        idx = np.random.default_rng(0).choice(lats.size, 4000, replace=False)
        lats, lons = lats[idx], lons[idx]
        land = land[idx] if land is not None else None
    la = np.deg2rad(lats)[:, None]
    lo = np.deg2rad(lons)[:, None]
    A, O = np.deg2rad(_LAT)[None], np.deg2rad(_LON)[None]
    d = 6371.0 * np.arccos(np.clip(np.sin(la) * np.sin(A) + np.cos(la) * np.cos(A) * np.cos(lo - O), -1, 1))
    if land is not None:
        # land points prefer land anchors, sea points prefer sea anchors
        pen = np.where(land[:, None] == _SEA[None], 150.0, 0.0)
        d = d + pen
    j = np.argmin(d, axis=1)
    ok = d[np.arange(len(j)), j] <= MAX_KM
    if not ok.any():
        return []
    counts = np.bincount(j[ok], minlength=len(_NAMES))
    order = np.argsort(-counts)
    total = counts.sum()
    names = [_NAMES[k] for k in order[:max_names] if counts[k] >= max(2, 0.08 * total)]
    return names or [_NAMES[order[0]]]


def join_names(names: list[str]) -> str:
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + " und " + names[-1]
