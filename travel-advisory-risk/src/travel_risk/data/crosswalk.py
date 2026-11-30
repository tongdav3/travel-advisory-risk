"""ISO3 country crosswalk: the canonical join key for every source.

Each source names countries differently (Canada uses its own codes, the World Bank uses
ISO3, Gallup and Numbeo use English names). Everything is mapped to ISO3 here, and
unmatched names are logged rather than silently dropped.
"""
from __future__ import annotations

import pandas as pd
import country_converter as coco

_cc = coco.CountryConverter()


def to_iso3(names: pd.Series) -> pd.Series:
    """Map a series of country names or codes to ISO3; unmatched become NaN.

    TODO (Phase 2): persist unmatched names to reports/findings for manual mapping.
    """
    return _cc.pandas_convert(series=pd.Series(names), to="ISO3", not_found=None)
