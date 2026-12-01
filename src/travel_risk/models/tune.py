"""Phase 8: hyperparameter optimization and experiment tracking.

Optuna (TPE) search for XGBoost, nested: inside each outer training fold, every trial is
scored by a stratified inner xgb.cv (class-weighted multiclass log loss, early stopping),
so the outer fold never informs its own tuning. All trials are persisted to a CSV. The
outer folds are repeat 0 of the shared folds, so tuned vs untuned XGBoost is a paired
comparison. The search is modest given small n; gains may be noise.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from travel_risk.models import train as t
from travel_risk.models.evaluate import evaluate_ordinal

TCFG = t.MCFG["tuning"]
TRIALS = t.REPORTS / "08_optuna_trials.csv"


def _space(trial) -> dict:
    return {"max_depth": trial.suggest_int("max_depth", 2, 6),
            "eta": trial.suggest_float("eta", 0.01, 0.3, log=True),
            "min_child_weight": trial.suggest_float("min_child_weight", 1, 10, log=True),
            "subsample": trial.suggest_float("subsample", 0.5, 1.0),
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0),
            "lambda": trial.suggest_float("lambda", 0.1, 20, log=True)}


def tune(X: pd.DataFrame, y: pd.Series, n_trials: int | None = None, seed: int = t.SEED):
    """Optuna study on (X, y); returns (best params, trials DataFrame)."""
    import optuna
    import xgboost as xgb
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    classes = np.unique(y)
    d = xgb.DMatrix(np.asarray(X, float), label=np.searchsorted(classes, y),
                    weight=t.weights(y))
    base = t.XGBLevel()._params(len(classes))

    def objective(trial):
        p = {**base, **_space(trial)}
        cv = xgb.cv(p, d, num_boost_round=t.MCFG["xgboost"]["max_rounds"],
                    nfold=TCFG["inner_folds"], stratified=True, seed=seed,
                    early_stopping_rounds=t.MCFG["xgboost"]["early_stopping"])
        trial.set_user_attr("rounds", len(cv))
        return float(cv["test-mlogloss-mean"].iloc[-1])

    study = optuna.create_study(direction="minimize",
                                sampler=optuna.samplers.TPESampler(seed=seed))
    study.optimize(objective, n_trials=n_trials or TCFG["n_trials"])
    trials = study.trials_dataframe(attrs=("number", "value", "params", "user_attrs"))
    return study.best_params, trials


def nested_cv(issuers=("canada", "us", "uk"), spec: str = "risk", n_trials: int | None = None,
              save: bool = True):
    """Tuned XGBoost scored on the outer folds of repeat 0 (same folds as train.run).
    Returns (per-fold scores, trials of every study)."""
    a = t.load()
    rows, trials = [], []
    for issuer in issuers:
        y, X = t.target(a, issuer), t.design(a, spec)
        classes = np.sort(y.unique())
        for r, k, tr, te in t.folds(y, repeats=1):
            best, tri = tune(X.iloc[tr], y.iloc[tr], n_trials)
            trials.append(tri.assign(issuer=issuer, outer_fold=k))
            m = t.fit_weighted(t.XGBLevel(params={**t.MCFG["xgboost"]["params"], **best}),
                               X.iloc[tr], y.iloc[tr])
            pred = classes[m.predict_proba(X.iloc[te]).argmax(axis=1)]
            rows.append({"repeat": r, "fold": k, "issuer": issuer, "model": "xgboost (tuned)",
                         **evaluate_ordinal(y.iloc[te], pred)["scores"],
                         "n_rounds": m.n_rounds_, **{f"param_{p}": v for p, v in best.items()}})
    scores, trials = pd.DataFrame(rows), pd.concat(trials, ignore_index=True)
    if save:
        trials.to_csv(TRIALS, index=False)
        scores.to_csv(t.REPORTS / "08_tuned_scores.csv", index=False)
    return scores, trials
