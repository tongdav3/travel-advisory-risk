import numpy as np
import pandas as pd

from travel_risk.analysis.anomaly import isolation_forest, standardized
from travel_risk.models.interpret import _label


def _row(rh, ge_h, le_h, rf, ge_f, le_f):
    return pd.Series({"resid_harm": rh, "p_at_least_harm": ge_h, "p_at_most_harm": le_h,
                      "resid_full": rf, "p_at_least_full": ge_f, "p_at_most_full": le_f})


def test_labels():
    assert _label(_row(2, .01, 1, 2, .02, 1), .1) == "above harm and stability"
    assert _label(_row(2, .01, 1, 0.1, .6, .9), .1) == "above harm, in line with stability"
    assert _label(_row(-1.5, 1, .03, -1, 1, .05), .1) == "below harm and stability"
    assert _label(_row(-1.5, 1, .03, -0.2, 1, .5), .1) == "below harm, in line with stability"
    assert _label(_row(0.5, .4, .9, 0.3, .5, .9), .1) == "in line"


def test_isolation_forest_flags_the_planted_outlier():
    rng = np.random.default_rng(0)
    X = pd.DataFrame(rng.normal(size=(100, 3)), columns=list("abc"))
    X.loc[0] = [8, -8, 8]
    X.loc[1, "a"] = np.nan
    out = isolation_forest(X)
    assert out.index[0] == 0 and out.loc[0, "anomaly_flag"]
    assert out["anomaly_flag"].sum() == 10 and out.loc[1, "n_missing"] == 1
    assert standardized(X).loc[1, "a"] == 0.0
