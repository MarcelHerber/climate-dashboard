"""Download the original MUR granule from the authenticated PO.DAAC archive."""
from datetime import date
from pathlib import Path
from urllib.parse import urlparse
import numpy as np
import requests
import xarray as xr
from .config import Region, MUR_COLLECTION_ID
from .sources import CMR_GRANULES, _write_response_atomic

HOST = "archive.podaac.earthdata.nasa.gov"
PREFIX = "/podaac-ops-cumulus-protected/MUR-JPL-L4-GLOB-v4.1/"
VARS = ["analysed_sst", "sea_ice_fraction"]


def _granule_url(day, session=requests):
    response = session.get(CMR_GRANULES, params={
        "collection_concept_id": MUR_COLLECTION_ID,
        "temporal": f"{day}T00:00:00Z,{day}T23:59:59Z",
        "page_size": 10,
    }, timeout=30)
    response.raise_for_status()
    expected = f"{day:%Y%m%d}090000-JPL-L4_GHRSST-SSTfnd-MUR-GLOB-v02.0-fv04.1.nc"
    for entry in response.json().get("feed", {}).get("entry", []):
        for link in entry.get("links", []):
            url = link.get("href", "")
            parsed = urlparse(url)
            if (parsed.scheme == "https" and parsed.netloc == HOST
                    and parsed.path == PREFIX + expected and not parsed.query
                    and not parsed.fragment):
                return url
    raise RuntimeError(f"No original MUR archive link for {day}.")


def _check_day(ds, day):
    if ds.sizes.get("time") != 1 or str(ds.time.values[0])[:10] != day.isoformat():
        raise RuntimeError("PO.DAAC granule date does not match request.")
    if not all(v in ds for v in VARS):
        raise RuntimeError("PO.DAAC granule missing SST or sea ice.")


def download_mur_global(day: date, destination: Path, token: str, session=requests):
    if not token:
        raise ValueError("EARTHDATA_TOKEN missing.")
    url = _granule_url(day, session)
    # This is the documented original-data HTTPS endpoint, not Harmony.
    # requests strips Authorization on cross-host redirects.
    response = session.get(url, headers={"Authorization": f"Bearer {token}"},
                           stream=True, timeout=(30, 180))
    try:
        _write_response_atomic(response, destination)
    finally:
        response.close()
    try:
        with xr.open_dataset(destination) as ds:
            _check_day(ds, day)
            if ds.sizes.get("lat", 0) < 17990 or ds.sizes.get("lon", 0) < 35990:
                raise RuntimeError("PO.DAAC global granule has unexpected dimensions.")
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    print(f"{day}: original PO.DAAC granule downloaded once for all regions.", flush=True)
    return destination


def subset_mur_global(day: date, region: Region, source: Path, destination: Path):
    west, south, east, north = region.download_bounds
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.with_suffix(".nc.part")
    try:
        with xr.open_dataset(source) as raw:
            _check_day(raw, day)
            # Slice before loading: never materialize the full global array in memory.
            subset = raw[VARS].sel(lat=slice(south - .00005, north + .00005),
                                   lon=slice(west - .00005, east + .00005))
            for axis, lo, hi in (("lat", south, north), ("lon", west, east)):
                expected = np.arange(round(lo * 100), round(hi * 100) + 1) / 100.
                actual = subset[axis].values
                if len(actual) != len(expected) or not np.allclose(actual, expected, rtol=0, atol=.00005):
                    raise RuntimeError(f"PO.DAAC native {axis} grid is incomplete.")
                subset = subset.assign_coords({axis: expected})
            subset = subset.load()
            for v in VARS:
                subset[v] = subset[v].astype("float32")
            subset.drop_encoding().to_netcdf(temp, engine="netcdf4",
                encoding={v: {"zlib": True, "complevel": 2} for v in VARS})
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)
    return destination
