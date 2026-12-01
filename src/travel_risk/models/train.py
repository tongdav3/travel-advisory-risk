"""Phase 8: prediction modeling. Predict each issuer's advisory level from the indicators.

Target: each issuer's harmonized ordinal level (0-3), one model per issuer, no binary
reframe (UK levels 2 and 3 merged: only 2 places sit at UK level 2).
Models: ordinal logistic regression (interpretable headline: proportional-odds cumulative
logit, class-weighted, mild ridge, in-fold median imputation with missing indicators) and
XGBoost (flexible check: native missing values, class-weighted, rounds by early stopping,
feeds SHAP).
Validation: repeated stratified k-fold; every model sees the same folds, so differences
are paired and tested with the corrected resampled t-test (evaluate.compare).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.base import BaseEstimator, ClassifierMixin, clone
from sklearn.impute import SimpleImputer
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight

from travel_risk.config import load_config, resolve
from travel_risk.features import build

CFG = load_config()
MCFG = CFG["model"]
SEED = CFG["seed"]
PROCESSED = resolve("processed", CFG)
REPORTS = resolve("reports", CFG)
FIGURES = resolve("figures", CFG)
OOF = PROCESSED / "model_oof.csv"


# --------------------------------------------------------------------------- data

def load() -> pd.DataFrame:
    """Rated places (all three issuers) with features and the Phase 5 indices."""
    kw = dict(index_col="iso3", keep_default_na=False, na_values=[""])
    f = pd.read_csv(build.FEATURES, **kw)
    i = pd.read_csv(build.INDICES, **kw)
    return f.join(i)[build._reference(f)]


def target(a: pd.DataFrame, issuer: str) -> pd.Series:
    y = a[MCFG["targets"][issuer]].astype(int)
    merge = {int(k): v for k, v in MCFG.get("merge_levels", {}).get(issuer, {}).items()}
    return y.replace(merge).rename(issuer)


def design(a: pd.DataFrame, spec: str = "risk") -> pd.DataFrame:
    """'risk': the measured-risk features. 'risk+context': plus income and region dummies.
    'indices': the two Phase 5 axes only (a baseline). 'polstab': political stability
    only. 'harm': every risk feature except political stability (counted harm and the
    perceived index). 'extended': the risk features plus voice and accountability and
    nearby (cross-border) conflict deaths."""
    if spec == "indices":
        return a[MCFG["baseline_features"]].copy()
    if spec == "polstab":
        return a[["ind_political_stability"]].copy()
    if spec == "harm":
        return a[[c for c in MCFG["features"] if c != "ind_political_stability"]].copy()
    if spec == "extended":
        return a[MCFG["features"] + MCFG["extended_features"]].copy()
    X = a[MCFG["features"]].copy()
    if spec == "risk+context":
        X["income_ord"] = a["income_ord"]
        X = X.join(a[[c for c in a.columns if c.startswith("region_")]].astype(float))
    elif spec != "risk":
        raise ValueError(spec)
    return X


# --------------------------------------------------------------------------- models

class OrdinalLogit(BaseEstimator, ClassifierMixin):
    """Proportional-odds cumulative logit: P(y <= k) = sigmoid(theta_k - x.beta).

    Sample-weighted negative log-likelihood + 0.5 * l2 * |beta|^2 (thresholds are not
    penalized), fit by L-BFGS. Weights are rescaled to mean 1. Predicts the most probable
    level. Positive beta = a higher level is more likely."""

    def __init__(self, l2: float = 1.0):
        self.l2 = l2

    def _theta(self, raw):
        return np.cumsum(np.r_[raw[0], np.exp(raw[1:])])      # strictly increasing

    def _proba(self, X, beta, theta):
        cum = expit(theta[None, :] - (X @ beta)[:, None])      # n x (K-1)
        cum = np.c_[np.zeros(len(X)), cum, np.ones(len(X))]
        return np.clip(np.diff(cum, axis=1), 1e-12, 1)

    def fit(self, X, y, sample_weight=None):
        X, y = np.asarray(X, float), np.asarray(y)
        self.classes_ = np.unique(y)
        K, p = len(self.classes_), X.shape[1]
        yi = np.searchsorted(self.classes_, y)
        w = np.ones(len(y)) if sample_weight is None else np.asarray(sample_weight, float)
        w = w / w.mean()
        # start the thresholds at the empirical cumulative logits
        cum = np.clip(np.cumsum(np.bincount(yi, minlength=K))[:-1] / len(y), 0.01, 0.99)
        th0 = np.log(cum / (1 - cum))
        x0 = np.r_[np.zeros(p), th0[0], np.log(np.maximum(np.diff(th0), 1e-3))]

        def loss(params):
            beta, theta = params[:p], self._theta(params[p:])
            pr = self._proba(X, beta, theta)
            return -(w * np.log(pr[np.arange(len(y)), yi])).sum() + 0.5 * self.l2 * beta @ beta

        res = minimize(loss, x0, method="L-BFGS-B")
        self.coef_, self.thresholds_ = res.x[:p], self._theta(res.x[p:])
        self.converged_ = bool(res.success)
        return self

    def predict_proba(self, X):
        return self._proba(np.asarray(X, float), self.coef_, self.thresholds_)

    def predict(self, X):
        return self.classes_[self.predict_proba(X).argmax(axis=1)]


def ordinal_logit(l2: float | None = None):
    """In-fold median imputation with missing indicators, standardization, ordinal logit."""
    l2 = MCFG["ordinal_logit"]["l2"] if l2 is None else l2
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                         StandardScaler(), OrdinalLogit(l2=l2))


class XGBLevel(BaseEstimator, ClassifierMixin):
    """XGBoost multiclass (softprob) with native missing values. The number of rounds is
    chosen by early stopping in a 3-fold xgb.cv on the training data, then the model is
    refit on all of it, so no training rows are lost to a hold-out."""

    def __init__(self, params: dict | None = None, max_rounds: int | None = None,
                 early_stopping: int | None = None, seed: int = SEED):
        self.params = params
        self.max_rounds = max_rounds
        self.early_stopping = early_stopping
        self.seed = seed

    def _params(self, K):
        p = dict(MCFG["xgboost"]["params"]) if self.params is None else dict(self.params)
        p.update(objective="multi:softprob", num_class=K, eval_metric="mlogloss",
                 seed=self.seed, nthread=4, verbosity=0)
        return p

    def fit(self, X, y, sample_weight=None):
        import xgboost as xgb
        self.classes_ = np.unique(y)
        yi = np.searchsorted(self.classes_, np.asarray(y))
        self.feature_names_ = list(X.columns) if hasattr(X, "columns") else None
        d = xgb.DMatrix(np.asarray(X, float), label=yi, weight=sample_weight,
                        feature_names=self.feature_names_)
        params = self._params(len(self.classes_))
        cv = xgb.cv(params, d, num_boost_round=self.max_rounds or MCFG["xgboost"]["max_rounds"],
                    nfold=3, stratified=True, seed=self.seed,
                    early_stopping_rounds=self.early_stopping or MCFG["xgboost"]["early_stopping"])
        self.n_rounds_ = len(cv)
        self.cv_logloss_ = float(cv["test-mlogloss-mean"].iloc[-1])
        self.booster_ = xgb.train(params, d, num_boost_round=self.n_rounds_)
        return self

    def predict_proba(self, X):
        import xgboost as xgb
        return self.booster_.predict(xgb.DMatrix(np.asarray(X, float),
                                                 feature_names=self.feature_names_))

    def predict(self, X):
        return self.classes_[self.predict_proba(X).argmax(axis=1)]


class Majority(BaseEstimator, ClassifierMixin):
    """Baseline: always the most common level."""

    def fit(self, X, y, sample_weight=None):
        self.classes_ = np.unique(y)
        self.mode_ = pd.Series(y).mode().iloc[0]
        return self

    def predict_proba(self, X):
        return (self.classes_[None, :] == self.mode_).astype(float).repeat(len(X), axis=0)

    def predict(self, X):
        return np.full(len(X), self.mode_)


def models() -> dict:
    """name -> (estimator, design spec). Tuned XGBoost is added by tune.nested_cv."""
    return {"majority": (Majority(), "risk"),
            "logit (indices only)": (ordinal_logit(), "indices"),
            "logit (political stability only)": (ordinal_logit(), "polstab"),
            "logit (harm only)": (ordinal_logit(), "harm"),
            "ordinal logit": (ordinal_logit(), "risk"),
            "xgboost": (XGBLevel(), "risk"),
            "ordinal logit + VA + nearby conflict": (ordinal_logit(), "extended"),
            "ordinal logit + context": (ordinal_logit(), "risk+context"),
            "xgboost + context": (XGBLevel(), "risk+context")}


def build_models():
    return models()


# --------------------------------------------------------------------------- CV

def folds(y: pd.Series, repeats: int | None = None):
    """The shared (repeat, fold, train_idx, test_idx) splits, seeded."""
    k = MCFG["cv_folds"]
    repeats = MCFG["cv_repeats"] if repeats is None else repeats
    rskf = RepeatedStratifiedKFold(n_splits=k, n_repeats=repeats, random_state=SEED)
    for i, (tr, te) in enumerate(rskf.split(np.zeros(len(y)), y)):
        yield i // k, i % k, tr, te


def weights(y) -> np.ndarray:
    return compute_sample_weight(MCFG["class_weight"], y)


def fit_weighted(model, X, y, weighted: bool = True):
    """Fit with class-balanced sample weights (routed to the last step of a pipeline).
    weighted=False fits unweighted (calibrated probabilities, for residuals)."""
    if not weighted:
        return model.fit(X, y)
    w = weights(y)
    if hasattr(model, "steps"):
        return model.fit(X, y, **{f"{model.steps[-1][0]}__sample_weight": w})
    return model.fit(X, y, sample_weight=w)


def cross_validate(model, X: pd.DataFrame, y: pd.Series, repeats: int | None = None,
                   weighted: bool = True):
    """Per-fold metrics and out-of-fold probabilities (averaged over repeats)."""
    from travel_risk.models.evaluate import evaluate_ordinal
    classes = np.sort(y.unique())
    proba = np.zeros((len(y), len(classes)))
    seen = np.zeros(len(y))
    rows = []
    for r, k, tr, te in folds(y, repeats):
        m = fit_weighted(clone(model), X.iloc[tr], y.iloc[tr], weighted)
        pr = m.predict_proba(X.iloc[te])
        pred = classes[pr.argmax(axis=1)]
        rows.append({"repeat": r, "fold": k, **evaluate_ordinal(y.iloc[te], pred)["scores"]})
        proba[te] += pr
        seen[te] += 1
    proba /= seen[:, None]
    oof = pd.DataFrame(proba, index=y.index, columns=[f"p{c}" for c in classes])
    return pd.DataFrame(rows), oof


def run(issuers=("canada", "us", "uk"), repeats: int | None = None, save: bool = True):
    """Cross-validate every model for every issuer on shared folds.

    Returns (scores per fold, out-of-fold table). The OOF table (one row per issuer, model,
    place) holds the class probabilities, the predicted level and the expected level, for
    Phase 9's residuals."""
    a = load()
    scores, oofs = [], []
    for issuer in issuers:
        y = target(a, issuer)
        for name, (est, spec) in models().items():
            X = design(a, spec)
            s, oof = cross_validate(est, X, y, repeats)
            scores.append(s.assign(issuer=issuer, model=name))
            oofs.append(_oof_frame(oof, y, issuer, name))
    scores = pd.concat(scores, ignore_index=True)
    oofs = pd.concat(oofs, ignore_index=True)
    if save:
        scores.to_csv(REPORTS / "08_cv_scores.csv", index=False)
        oofs.to_csv(OOF, index=False)
    return scores, oofs


def _oof_frame(oof: pd.DataFrame, y: pd.Series, issuer: str, name: str) -> pd.DataFrame:
    classes = np.array([int(c[1:]) for c in oof.columns])
    out = oof.copy()
    out["pred"] = classes[oof.to_numpy().argmax(axis=1)]
    out["expected"] = oof.to_numpy() @ classes
    out["actual"] = y
    return out.reset_index().assign(issuer=issuer, model=name)


# --------------------------------------------------------------------------- drivers

def logit_coefficients(issuer: str, spec: str = "risk", n_boot: int | None = None):
    """Ordinal-logit coefficients (per SD, full data) with a stratified-bootstrap 95% CI.
    Missing-indicator columns are reported as 'missing: <feature>'."""
    n_boot = MCFG["ordinal_logit"]["n_boot"] if n_boot is None else n_boot
    a = load()
    y, X = target(a, issuer), design(a, spec)

    def fit(Xb, yb):
        pipe = fit_weighted(ordinal_logit(), Xb, yb)
        imp = pipe.named_steps["simpleimputer"]
        names = list(X.columns) + [f"missing: {X.columns[j]}" for j in imp.indicator_.features_]
        return pd.Series(pipe.named_steps["ordinallogit"].coef_, index=names)

    main = fit(X, y)
    rng = np.random.default_rng(SEED)
    boots = []
    for _ in range(n_boot):
        idx = np.concatenate([rng.choice(np.flatnonzero(y.to_numpy() == c), (y == c).sum())
                              for c in np.unique(y)])
        boots.append(fit(X.iloc[idx], y.iloc[idx]).reindex(main.index))
    b = pd.DataFrame(boots)
    return pd.DataFrame({"issuer": issuer, "coef": main.round(3),
                         "ci_low": b.quantile(0.025).round(3),
                         "ci_high": b.quantile(0.975).round(3)}).rename_axis("feature")


if __name__ == "__main__":
    s, _ = run()
    print(s.groupby(["issuer", "model"])[["qwk", "macro_f1", "mae"]].mean().round(3))


def drivers(spec: str = "risk") -> pd.DataFrame:
    """What drives each rating: ordinal-logit coefficient (per SD, bootstrap CI) next to
    the XGBoost mean |SHAP| rank, per issuer, both fit on all rated places."""
    from travel_risk.models.interpret import shap_importance
    a = load()
    out = []
    for issuer in MCFG["targets"]:
        y, X = target(a, issuer), design(a, spec)
        c = logit_coefficients(issuer, spec)
        m = fit_weighted(XGBLevel(), X, y)
        sh = shap_importance(m, X).rename("mean_abs_shap").round(3)
        c = c.join(sh)
        c["shap_rank"] = c["mean_abs_shap"].rank(ascending=False)
        out.append(c)
    return pd.concat(out)


def ablation(spec: str = "risk", repeats: int | None = None) -> pd.DataFrame:
    """Drop-one-feature: CV change in QWK / MAE of the ordinal logit when each feature
    (and its missing indicator) is left out, paired on the shared folds (corrected t-test).
    Negative QWK change = the feature carries out-of-sample information."""
    from travel_risk.models.evaluate import compare
    a = load()
    rows = []
    for issuer in MCFG["targets"]:
        y, X = target(a, issuer), design(a, spec)
        full, _ = cross_validate(ordinal_logit(), X, y, repeats)
        for col in X.columns:
            s, _ = cross_validate(ordinal_logit(), X.drop(columns=col), y, repeats)
            both = pd.concat([full.assign(model="full"), s.assign(model="drop")]).assign(issuer=issuer)
            c = compare(both, "full", "drop", n=len(y), k=MCFG["cv_folds"])
            c = c[c["metric"].isin(["qwk", "mae"])].assign(dropped=col)
            rows.append(c.drop(columns="comparison"))
    return pd.concat(rows, ignore_index=True)


def plot_drivers(dr: pd.DataFrame) -> None:
    """Ordinal-logit coefficients (per SD) with bootstrap 95% CIs, one panel per issuer."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    issuers = list(dict.fromkeys(dr["issuer"]))
    fig, axes = plt.subplots(1, len(issuers), figsize=(4 * len(issuers), 4), sharey=True)
    for ax, issuer in zip(np.atleast_1d(axes), issuers):
        d = dr[dr["issuer"] == issuer].iloc[::-1]
        yy = np.arange(len(d))
        ax.errorbar(d["coef"], yy, xerr=[d["coef"] - d["ci_low"], d["ci_high"] - d["coef"]],
                    fmt="o", color="k", ecolor="0.5", capsize=2)
        ax.axvline(0, color="0.7", lw=1)
        ax.set_yticks(yy, [s.replace("ind_", "") for s in d.index])
        ax.set_title(issuer)
        ax.set_xlabel("coefficient per SD (+ = higher level)")
    fig.suptitle("What drives each rating: ordinal logit, bootstrap 95% CI")
    fig.tight_layout()
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "08_drivers.png", dpi=130, bbox_inches="tight")
    plt.close(fig)
