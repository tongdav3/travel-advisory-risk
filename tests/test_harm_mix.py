import numpy as np
import pandas as pd

from travel_risk.analysis.harm_mix import CATS, compare, dominance, pooled, text_mix


def _tags():
    # two advisories; chunks x categories (0/1), multi-label allowed
    rows = [("canada", "AAA", [1, 0, 0, 0, 0]), ("canada", "AAA", [0, 0, 1, 0, 0]),
            ("canada", "AAA", [0, 0, 1, 0, 0]), ("canada", "AAA", [0, 0, 0, 0, 0]),
            ("canada", "BBB", [0, 0, 0, 0, 0])]
    df = pd.DataFrame([r[2] for r in rows], columns=CATS, dtype=float)
    df["issuer"] = [r[0] for r in rows]
    df["iso3"] = [r[1] for r in rows]
    return df


def test_text_mix_renormalizes_over_tagged_chunks():
    tm = text_mix(_tags())
    a = tm.loc[("canada", "AAA")]
    assert a["n_chunks"] == 3 and np.isclose(a[CATS].sum(), 1)
    assert np.isclose(a["road"], 1 / 3) and np.isclose(a["terrorism_conflict"], 2 / 3)
    assert tm.loc[("canada", "BBB"), CATS].isna().all()      # nothing tagged: no mix


def test_compare_pooled_and_dominance():
    dm = pd.DataFrame([[0.8, 0.1, 0.1, 0.0, 0.0]], index=["AAA"], columns=CATS)
    cmp = compare(dm, text_mix(_tags()))
    assert set(cmp["iso3"]) == {"AAA"}                       # BBB has no text mix
    p = pooled(cmp, common=False).loc["canada"]
    assert np.isclose(p.loc["road", "ratio"], (1 / 3) / 0.8, atol=1e-3)   # rounded to 3 dp
    d = dominance(cmp, "road", "terrorism_conflict").loc["canada"]
    assert d["deaths: road > terrorism_conflict"] == 1
    assert d["of those, text: terrorism_conflict > road"] == 1
