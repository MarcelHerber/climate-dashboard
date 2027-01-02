from __future__ import annotations

from datetime import date

import numpy as np

HISTORY_START = 1951
HISTORY_END = 2025
CURRENT_YEAR = 2026
PRODUCTS = ("day", "month_to_date", "season_to_date")
TEMPERATURE_SCALE = 100
MISSING_I16 = -32768

RANK_CLASS_LABELS = ["1", "2", "3", "4–9", "10–20", "21–40", "41–60", "61–75", "76"]
RANK_COLORS = [
    "#D7198C", "#E31A1C", "#F46D43", "#FDB863", "#FFF7D6",
    "#D7E9F7", "#82B5D8", "#2C6AA0", "#4B176D",
]
RANK_BOUNDARIES = [0.5, 1.5, 2.5, 3.5, 9.5, 20.5, 40.5, 60.5, 75.5, 76.5]


def quantize_temperature(arr: np.ndarray) -> np.ndarray:
    src = np.asarray(arr, dtype=np.float32)
    out = np.full(src.shape, MISSING_I16, dtype=np.int16)
    valid = np.isfinite(src)
    if np.any(valid):
        q = np.rint(src[valid] * float(TEMPERATURE_SCALE))
        out[valid] = np.clip(q, -32767, 32767).astype(np.int16)
    return out


def dequantize_temperature(arr: np.ndarray) -> np.ndarray:
    packed = np.asarray(arr, dtype=np.int16)
    out = packed.astype(np.float32) / float(TEMPERATURE_SCALE)
    out[packed == MISSING_I16] = np.nan
    return out


def date_codes(times: np.ndarray) -> np.ndarray:
    values = np.asarray(times).astype("datetime64[D]").astype(str)
    return np.asarray([int(text[5:7]) * 100 + int(text[8:10]) for text in values], dtype=np.uint16)


def historical_years(year: int = CURRENT_YEAR) -> np.ndarray:
    return np.arange(HISTORY_START, year, dtype=int)


def rank_field(current: np.ndarray, history: np.ndarray) -> np.ndarray:
    current = np.asarray(current, dtype=float)
    history = np.asarray(history, dtype=float)
    if history.ndim != current.ndim + 1:
        raise ValueError("history muss genau eine führende Jahresdimension besitzen")
    valid_history = np.isfinite(history)
    valid_count = valid_history.sum(axis=0)
    greater = ((history > current[None, ...]) & valid_history).sum(axis=0)
    rank = 1.0 + greater.astype(float)
    rank[(valid_count == 0) | ~np.isfinite(current)] = np.nan
    return rank


def _finite_mean(cube: np.ndarray) -> np.ndarray:
    cube = np.asarray(cube, dtype=float)
    if cube.ndim < 3 or cube.shape[0] == 0:
        raise ValueError("cube muss Zeit x Y x X enthalten")
    count = np.sum(np.isfinite(cube), axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.nansum(cube, axis=0) / count
    out[count == 0] = np.nan
    return out


def extract_products(times: np.ndarray, cube: np.ndarray, target: date) -> dict[str, np.ndarray]:
    times = np.asarray(times).astype("datetime64[D]")
    cube = np.asarray(cube, dtype=float)
    if cube.ndim != 3 or cube.shape[0] != times.size:
        raise ValueError("Tagesdaten müssen Zeit x Y x X sein und zur Zeitachse passen")
    start = season_start(target)
    expected = np.arange(np.datetime64(start), np.datetime64(target)+1)
    window = (times >= expected[0]) & (times <= expected[-1])
    if not np.array_equal(times[window], expected):
        raise ValueError(f"Unvollständige Zeitreihe bis Zieltag {target}")
    month = times >= np.datetime64(target.replace(day=1))
    return {
        "day": cube[times == expected[-1]][0],
        "month_to_date": _finite_mean(cube[window & month]),
        "season_to_date": _finite_mean(cube[window]),
    }


def season_start(target):
    return date(target.year - int(target.month < 3), (target.month // 3 * 3) or 12, 1)


def rank_scale(target, product):
    from calendar import isleap
    start = HISTORY_START + int(product == "season_to_date" and target.month < 3)
    count = target.year - start + 1
    if product == "day" and (target.month,target.day) == (2,29):
        count = sum(isleap(y) for y in range(start, target.year+1))
    edges = [n for n in (1,2,3,9,20,40,60) if n < count-1] + [count-1,count]
    labels = [str(b) if a+1==b else f"{a+1}–{b}" for a,b in zip([0]+edges,edges)]
    return [0.5]+[n+0.5 for n in edges], labels
