import pandas as pd

from travel_risk.data.crosswalk import to_iso3


def test_basic_iso3():
    out = to_iso3(pd.Series(["Canada", "France", "United Kingdom"]))
    assert list(out) == ["CAN", "FRA", "GBR"]
