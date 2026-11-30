import pandas as pd

from travel_risk.data.crosswalk import to_iso3


def test_basic_iso3():
    out = to_iso3(pd.Series(["Canada", "France", "United Kingdom"]))
    assert list(out) == ["CAN", "FRA", "GBR"]


def test_overrides():
    out = to_iso3(pd.Series(["Kosovo", "Naoero", "Northern Ireland"]))
    assert list(out) == ["XKX", "NRU", "GBR"]


def test_rejects_false_matches():
    # 'Ibb' (a Yemeni city) used to be echoed back as if it were a code; Northern Cyprus
    # used to collapse onto Cyprus. Both must stay unmatched so they get logged.
    out = to_iso3(pd.Series(["Ibb", "Northern Cyprus", "Kabul", ""]))
    assert out.isna().all()
