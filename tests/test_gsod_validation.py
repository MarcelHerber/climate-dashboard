"""Tests für scripts/validate_gsod_baseline.py mit den echten Zeilenformaten von GSOD und GHCN-Daily (by_station)."""
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import validate_gsod_baseline as v  # noqa: E402

HEAD = ('"STATION","DATE","LATITUDE","LONGITUDE","ELEVATION","NAME","TEMP","TEMP_ATTRIBUTES","DEWP","DEWP_ATTRIBUTES",'
        '"SLP","SLP_ATTRIBUTES","STP","STP_ATTRIBUTES","VISIB","VISIB_ATTRIBUTES","WDSP","WDSP_ATTRIBUTES","MXSPD","GUST",'
        '"MAX","MAX_ATTRIBUTES","MIN","MIN_ATTRIBUTES","PRCP","PRCP_ATTRIBUTES","SNDP","FRSHTT"')


def gsod_line(date, tmax_f, tmin_f, max_attr=" ", min_attr=" "):
    return (f'"40080099999","{date}","33.411522","36.515558","615.69","DAMASCUS INTERNATIONAL, SY","  43.8","22","  38.1","22",'
            f'"1016.9"," 7","945.4"," 7","  5.0","22","  6.4","21"," 19.4","999.9","{tmax_f:6.1f}","{max_attr}","{tmin_f:6.1f}","{min_attr}",'
            f'" 0.00","I","999.9","100000"')


def test_parse_gsod_real_format():
    text = "\n".join([HEAD, gsod_line("2020-01-01", 58.3, 30.2, " ", "*"), gsod_line("2020-01-02", 9999.9, 32.0),
                      gsod_line("1980-01-01", 50.0, 30.0)])
    out = v.parse_gsod(text)
    assert out["TMAX"] == {"20200101": (14.61, False)}                       # 58,3 °F; 9999.9 fehlt; 1980 außerhalb
    assert out["TMIN"] == {"20200101": (-1.0, True), "20200102": (0.0, False)}


def test_parse_ghcn_excludes_gsod_source_qc_and_duplicates():
    lines = ["SYM00040080,20000115,TMAX,150,,,S,", "SYM00040080,20000116,TMAX,160,,,E,", "SYM00040080,20000117,TMAX,170,,G,E,",
             "SYM00040080,20000118,TMIN,20,,,N,", "SYM00040080,20000118,TMIN,25,,,N,", "SYM00040080,20000119,TMIN,-9999,,,N,",
             "SYM00040080,19800101,TMAX,100,,,E,", "SYM00040080,20000120,PRCP,5,,,E,"]
    out, s_share = v.parse_ghcn(gzip.compress("\n".join(lines).encode()))
    assert out == {"TMAX": {"20000116": 16.0}, "TMIN": {}}
    assert s_share["TMAX"] == 0.5                                            # 1 von 2 gültigen TMAX-Zeilen aus GSOD


def series(years, month, value, derived=False, days=20):
    return {f"{y}{month:02d}{d:02d}": (value, derived) for y in years for d in range(1, days + 1)}


def test_rule_a_switches_to_reported_only_above_half_derived():
    mixed = {**series(range(1991, 2006), 1, 10.0, False), **series(range(2006, 2021), 1, 9.0, True)}
    used, mode, share = v.rule_a(mixed)
    assert (mode, share, len(used)) == ("alle", 0.5, 600)
    more = {**series(range(1991, 2001), 1, 10.0, False), **series(range(2001, 2021), 1, 9.0, True)}
    used, mode, share = v.rule_a(more)
    assert mode == "gemeldete" and round(share, 3) == 0.667 and set(used.values()) == {10.0}


def test_compare_station_bias_paired_and_month_threshold():
    ghcn = {"TMAX": {k: 10.0 for k in series(range(1991, 2021), 7, 0)}, "TMIN": {k: 0.0 for k in series(range(1991, 2001), 7, 0)}}
    gsod = {"TMAX": series(range(1991, 2021), 7, 9.6, False), "TMIN": series(range(1991, 2000), 7, 0.4, False)}
    rows = v.compare_station("40080", "SYM00040080", ghcn, gsod)
    assert len(rows) == 1                                                    # Tmin: GSOD nur 9 Jahre -> kein Normal
    r = rows[0]
    assert (r["element"], r["month"], r["bias"], r["paired_bias"], r["paired_days"], r["mode"]) == ("TMAX", 7, -0.4, -0.4, 600, "alle")


def test_coverage_requires_24_years_in_every_month():
    full = {}
    for m in range(1, 13):
        full.update(series(range(1995, 2020), m, 5.0, False, days=5))
    assert v.covered({"TMAX": full, "TMIN": full}) == {"TMAX": True, "TMIN": True}
    gap = {k: val for k, val in full.items() if not (k[4:6] == "02" and k[:4] < "2003")}
    assert v.covered({"TMAX": gap, "TMIN": full}) == {"TMAX": False, "TMIN": True}


def test_candidates_and_stratified_sampling():
    synop = {"records": [{"wmo": "10384", "ghcnd_id": "GME00111445", "references": {"1991-2020": {"mean": 3.0}}},
                         {"wmo": "10385", "ghcnd_id": "GME00122", "references": {"1991-2020": {"mean": None}}},
                         {"wmo": "60150", "ghcnd_id": "MO000060150", "references": {"1991-2020": {"mean": 18.0}}}],
             "mapping": {"unmapped": ["48455"], "no_history": [{"wmo": "83780"}]}}
    valid, target = v.candidates(synop)
    assert valid == [("10384", "GME00111445"), ("60150", "MO000060150")] and target == ["10385", "48455", "83780"]
    picks = v.stratified([("10001", "a"), ("10002", "b"), ("10003", "c"), ("60001", "d")], 3)
    assert {p[0][:2] for p in picks} == {"10", "60"} and len(picks) == 3


class FakeFetcher(v.Fetcher):
    def __init__(self, ghcn, gsod):
        super().__init__(Path("/nonexistent"), 2)
        self._ghcn, self._gsod = ghcn, gsod

    def ghcn(self, gid):
        return self._ghcn.get(gid)

    def gsod(self, wmo):
        data = self._gsod.get(wmo)
        return (data, 30) if data else ({e: {} for e in v.ELEMENTS}, 0)


def test_run_end_to_end_summary_and_markdown():
    def ghcn_raw(value, source="E"):
        rows = [f"X,{y}{m:02d}{d:02d},{el},{value * 10:.0f},,,{source}," for y in range(1991, 2021) for m in (1, 7)
                for d in range(1, 21) for el in ("TMAX", "TMIN")]
        return gzip.compress("\n".join(rows).encode())
    def gsod(value, derived_years=(), derived_value=None):
        out = {"TMAX": {}, "TMIN": {}}
        for m in (1, 7):
            for el in out:
                out[el].update(series([y for y in range(1991, 2021) if y not in derived_years], m, value, False))
                out[el].update(series(derived_years, m, derived_value, True))
        return out
    synop = {"records": [{"wmo": "06011", "ghcnd_id": "DA000006011", "references": {"1991-2020": {"mean": 1.0}}},
                         {"wmo": "83208", "ghcnd_id": "BR000083208", "references": {"1991-2020": {"mean": 2.0}}},
                         {"wmo": "40080", "ghcnd_id": "SYM00040080", "references": {"1991-2020": {"mean": 3.0}}}],
             "mapping": {"unmapped": ["48455", "63783"], "no_history": []}}
    fetch = FakeFetcher({"DA000006011": ghcn_raw(5.0), "BR000083208": ghcn_raw(20.0), "SYM00040080": ghcn_raw(10.0, "S")},
                        {"06011": gsod(5.1), "83208": gsod(20.0, range(1991, 2009), 19.0),   # 60 % abgeleitet, 1 °C zu niedrig
                         "40080": gsod(10.0), "48455": gsod(25.0)})
    result = v.run(synop, fetch, target_stations=10, max_candidates=10, target_sample=10, log=lambda m: None)
    s = result["summary"]
    assert s["stations"] == 2                                     # Damaskus: GHCN nur aus GSOD -> nicht unabhängig prüfbar
    assert {r["wmo"]: r["mode"] for r in result["rows"]} == {"06011": "alle", "83208": "gemeldete"}
    vilhena = [r for r in result["rows"] if r["wmo"] == "83208"]
    assert {r["bias"] for r in vilhena} == {0.0} and {r["gsod_years"] for r in vilhena} == {12}   # nur gemeldete, ohne Verzerrung
    assert s["elements"]["TMAX"]["n"] == 4 and s["elements"]["TMAX"]["within_0_5"] == 1.0   # 2 Stationen × 2 Monate
    assert s["coverage"]["sample"] == 2 and s["coverage"]["with_gsod"] == 1 and s["coverage"]["both_24_years"] == 0
    md = v.markdown(s)
    assert "| Tmax | 4 | +0.05 |" in md and "| abgeleitet > 50 %: nur gemeldete | 2 | +0.00 |" in md and "Europa Nord/West 1" in md
    json.dumps({"summary": s}, default=list)
