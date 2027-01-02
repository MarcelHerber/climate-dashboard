"""Calendar checks for DWD HYRAS yearly daily files."""
import calendar
import numpy as np
import xarray as xr


def daily_status(da, td):
    days = da[td].values.astype("datetime64[D]")
    if not len(days) or np.isnat(days).any():
        raise ValueError("Keine gültigen HYRAS-Tage")
    year, month, day = map(int, str(days[-1]).split("-"))
    expected = np.arange(np.datetime64(f"{year}-01-01"), days[-1] + np.timedelta64(1, "D"))
    if not np.array_equal(days, expected):
        raise ValueError("HYRAS-Jahresdatei hat Lücken oder doppelte Tage")
    # Zero completed months in January does not invalidate the daily series.
    return year, month if day == calendar.monthrange(year, month)[1] else month - 1, str(days[-1])


def closed_months(da, td, year, operation):
    """Build the previous year's archive even when DWD monthly files still lack December."""
    if daily_status(da, td)[:2] != (year, 12):
        raise ValueError(f"Unvollständiges HYRAS-Jahr {year}")
    fields = []
    for month in range(1, 13):
        part = da.isel({td: da[td].dt.month == month})
        field = getattr(part, operation)(td, skipna=False, keep_attrs=True).load()
        if not np.isfinite(field.values).any():
            raise ValueError(f"Leeres HYRAS-Raster {year}-{month:02d}")
        fields.append(field.expand_dims({td: [np.datetime64(f"{year}-{month:02d}-01", "ns")]}))
    return xr.concat(fields, dim=td)


def check_closed_dates(dates, year):
    expected = np.arange(np.datetime64(f"{year}-01-01"), np.datetime64(f"{year+1}-01-01"))
    if not np.array_equal(np.asarray(dates, dtype="datetime64[D]"), expected):
        raise ValueError(f"Unvollständige Tagesreihe {year}")
