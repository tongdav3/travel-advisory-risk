import numpy as np
import pandas as pd

from travel_risk.models.evaluate import corrected_ttest, evaluate_ordinal
from travel_risk.models.train import OrdinalLogit, XGBLevel, fit_weighted, ordinal_logit


def _ordinal_data(n=400, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, 2))
    latent = 2.0 * X[:, 0] - 1.0 * X[:, 1] + rng.logistic(size=n)
    y = np.digitize(latent, [-1.5, 0.5, 2.5])          # levels 0-3
    return pd.DataFrame(X, columns=["a", "b"]), pd.Series(y)


def test_ordinal_logit_recovers_signs_and_ordered_thresholds():
    X, y = _ordinal_data()
    m = OrdinalLogit(l2=0.0).fit(X, y)
    assert m.converged_
    assert m.coef_[0] > 1.5 and m.coef_[1] < -0.5
    assert np.all(np.diff(m.thresholds_) > 0)
    np.testing.assert_allclose(m.predict_proba(X).sum(axis=1), 1, atol=1e-9)


def test_pipeline_handles_missing_values_and_weights():
    X, y = _ordinal_data()
    X.iloc[::7, 0] = np.nan
    m = fit_weighted(ordinal_logit(), X, y)
    assert set(m.predict(X)) <= set(y)


def test_xgb_level_handles_missing_values():
    X, y = _ordinal_data(200)
    X.iloc[::5, 1] = np.nan
    m = fit_weighted(XGBLevel(max_rounds=50), X, y)
    assert m.predict_proba(X).shape == (200, 4) and 1 <= m.n_rounds_ <= 50


def test_evaluate_ordinal():
    r = evaluate_ordinal([0, 1, 2, 3], [0, 1, 2, 3])["scores"]
    assert r == {"qwk": 1.0, "macro_f1": 1.0, "mae": 0.0}
    assert evaluate_ordinal([0, 0, 3], [1, 0, 1])["scores"]["mae"] == 1.0


def test_corrected_ttest_is_wider_than_naive():
    d = np.array([0.02, 0.03, 0.01, 0.04, 0.02] * 5)
    mean, half, p = corrected_ttest(d, n_train=167, n_test=42)
    naive_half = 2.064 * d.std(ddof=1) / np.sqrt(len(d))
    assert abs(mean - d.mean()) < 1e-12 and half > naive_half
