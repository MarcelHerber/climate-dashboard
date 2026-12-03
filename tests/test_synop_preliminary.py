from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from update_synop_preliminary import reference_stats, REFERENCES

def test_80_percent_rule():
    for first,last in REFERENCES:
        years=np.arange(first,first+24)
        doys=np.ones(24,dtype=int)
        values=np.linspace(0,23,24)
        assert reference_stats(values[:-1],years[:-1],doys[:-1],1,20,first,last)['mean'] is None
        r=reference_stats(values,years,doys,1,20,first,last)
        assert r['years']==24 and r['anomaly']==8.5

def test_circular_window_and_leap_day():
    years=np.arange(1991,2021)
    values=np.arange(30,dtype=float)
    assert reference_stats(values,years,np.full(30,366),1,0,1991,2020)['years']==30
    assert reference_stats(values,years,np.full(30,8),60,0,1991,2020)['mean'] is None

def test_history_seed_does_not_overwrite(tmp_path):
    from build_synop_history import seed_history
    source=tmp_path/'bootstrap'
    target=tmp_path/'live'
    source.mkdir()
    target.mkdir()
    (source/'A.csv.gz').write_bytes(b'old')
    (target/'A.csv.gz').write_bytes(b'new')
    (source/'B.csv.gz').write_bytes(b'fresh')
    (source/'C.tmp.gz').write_bytes(b'incomplete')
    seed_history(source,target)
    assert (target/'A.csv.gz').read_bytes()==b'new'
    assert (target/'B.csv.gz').read_bytes()==b'fresh'
    assert not (target/'C.tmp.gz').exists()
