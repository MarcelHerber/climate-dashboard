from __future__ import annotations
import gzip
from datetime import date, timedelta
import numpy as np
import pytest
from synop_anomalies.http import NotFound
SAMPLE_SYNOP = '\x01\r\r\n0000010600\r\r\n023\r\r\nSIRA21 RUNW 030900 RRD\r\r\nAAXX 03091\r\r\n29874 42598 82402 11118 21182 39880 40300 52010 8397/=\r\r\n0000013000\n026\nSIRA21 RUNW 030900 RRA\nAAXX 03091\n29580 41996 82506 11132 21174 39762 40227 52017 73872 82075 333 91010\n91111=\n0000176700\n027\nSIRA21 RUNW 030900\nAAXX 03091\n23909 42898 31801 11180 21199 30129 40400 57006 83070 333 93609=\n24918 NIL=\n28116 41496 80000 11160 21177 30152 40405 54000 77072 8752/ 333\n93609=\n0000020000\n028\nSMRO01 LRBS 030600\nAAXX 03061\n15420 32970 72004 11043 21066 39982 40213 57010 333 11043 21103=\n15421 32970 72004 1//// 29085 39982 40213 57010 333 01234 10052 20011 55307 20123=\n15422 32970 79902 00123 10055 21010 39982=\nBBXX\nSHIP1 03064 99512 70123 41598 81512 10071=\n'

def ghcnd_station_line(sid, lat, lon, elev, name, wmo=''):
    return f"{sid:<11} {lat:8.4f} {lon:9.4f} {elev:6.1f} {'':2} {name:<30} {'':3} {'':3} {wmo:5}"

def ghcnd_inventory_line(sid, lat, lon, element, first, last):
    return f'{sid:<11} {lat:8.4f} {lon:9.4f} {element:4} {first:4d} {last:4d}'

def synthetic_ghcnd_csv(sid: str, start=1985, end=2024, tmax_mean=10.0, amp=10.0, sd=2.0, seed=1) -> bytes:
    rng = np.random.default_rng(seed)
    lines = []
    d = date(start, 1, 1)
    while d <= date(end, 12, 31):
        doy = d.timetuple().tm_yday
        seasonal = -amp * np.cos(2 * np.pi * (doy - 15) / 365.25)
        tx = tmax_mean + seasonal + rng.normal(0, sd)
        tn = tx - 8 + rng.normal(0, 1)
        stamp = d.strftime('%Y%m%d')
        lines.append(f'{sid},{stamp},TMAX,{round(tx * 10)},,,E,')
        lines.append(f'{sid},{stamp},TMIN,{round(tn * 10)},,,E,')
        d += timedelta(days=1)
    lines.append(f'{sid},20000101,TMAX,999,,X,E,')
    return gzip.compress('\n'.join(lines).encode())

class FakeClient:

    def __init__(self, routes: dict[str, bytes]):
        self.routes = routes
        self.calls: list[str] = []

    def get(self, url: str) -> bytes:
        self.calls.append(url)
        if url not in self.routes:
            raise NotFound(url)
        return self.routes[url]

@pytest.fixture
def sample_synop():
    return SAMPLE_SYNOP
