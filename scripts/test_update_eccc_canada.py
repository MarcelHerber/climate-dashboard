import datetime as dt
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
import update_eccc_canada as C
from test_probe_eccc_canada import Fake,serve,synthetic_world

def test_real_schema_against_fake():
    with serve(Fake(synthetic_world())) as url:
        rows=C.read_days(url,"1000005",dt.date(2005,7,1),dt.date(2005,7,10))
        assert rows[0][1] is None and rows[0][2] is not None
        assert rows[-1][1] is not None and rows[-1][2] is None

def test_date_filter_fails_closed():
    import pytest
    with serve(Fake(synthetic_world(),ignore_datetime=True)) as url:
        with pytest.raises(ValueError,match="date filter"):
            C.read_days(url,"1000001",dt.date(2005,1,1),dt.date(2005,1,2))

def test_reference_and_cache(tmp_path):
    rows=[[f"{y}-12-02",1.,-5.] for y in range(1991,2015)]
    path=tmp_path/"a.json.gz"
    C.put_gzip(path,rows)
    arr=C.baseline_arrays(C.get_gzip(path))
    doy=int(C.day_of_year_366([dt.date(2026,12,2)])[0])
    assert C.reference_stats(*arr["tmax"],doy,4.,1991,2020)["anomaly"]==3.
    arr=C.baseline_arrays(rows[:-1])
    assert C.reference_stats(*arr["tmax"],doy,4.,1991,2020)["anomaly"] is None
    assert C.wmo_id("1234")=="01234"
    assert C.wmo_id(None)==""
