DWD_SOURCE_UNMODIFIED = 'Quelle: Deutscher Wetterdienst'
DWD_SOURCE_MODIFIED = 'Datenbasis: Deutscher Wetterdienst (SYNOP-Meldungen), Tagesextreme und Anomalien eigene Berechnung'
NOAA_GHCND_CITATION = 'Menne, M. J. et al. (2012): Global Historical Climatology Network - Daily (GHCN-Daily), Version 3. NOAA National Climatic Data Center. doi:10.7289/V5D21VHZ'
NOAA_GHCND_NOTE = 'Klimatologische Basislinie aus NOAA GHCN-Daily berechnet (abgeleitete Daten, keine unveränderten NOAA-Originaldaten).'

def attribution_block() -> dict[str, str]:
    return {'observations': DWD_SOURCE_MODIFIED, 'baseline': NOAA_GHCND_NOTE, 'baseline_citation': NOAA_GHCND_CITATION}
