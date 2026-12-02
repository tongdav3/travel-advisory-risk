"""Phase 9: interpretation, divergence, error and bias analysis.

Residuals of each issuer's rating against what the data supports flag over-warned (rated
higher than the evidence supports) and under-warned (rated lower) places. Two lenses:
'harm' (counted harm + perceived danger: objective 4) and 'full' (+ WGI political
stability), so a place over-warned against harm but in line with the full model is
labelled as resting on risk outside the measured axes, not as over-warned. Residuals use
unweighted ordinal logits (calibrated), out of fold, averaged over the repeated CV.
Linear SHAP (coefficient x standardized value) explains each expected level; TreeSHAP
(XGBoost) is kept for the Phase 8 importance ranking. bias_report tests systematic
residuals by region and income group.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from travel_risk.models import train as t

DCFG = t.CFG["divergence"]
DIVERGENCE = t.PROCESSED / "divergence.csv"


def shap_values(model, X: pd.DataFrame) -> np.ndarray:
    """TreeSHAP values of a fitted train.XGBLevel (XGBoost's exact implementation, the same
    algorithm as shap.TreeExplainer): places x classes x features, in log-odds."""
    import xgboost as xgb
    d = xgb.DMatrix(np.asarray(X, float), feature_names=model.feature_names_)
    contrib = model.booster_.predict(d, pred_contribs=True)     # n x K x (p + 1 bias)
    return contrib[..., :-1]


def shap_importance(model, X: pd.DataFrame) -> pd.Series:
    """Mean |SHAP| per feature, averaged over places and levels (log-odds units)."""
    sv = shap_values(model, X)
    return pd.Series(np.abs(sv).mean(axis=(0, 1)), index=X.columns).sort_values(ascending=False)


def _estimator(model: str | None = None):
    """The configured expected-level model (`divergence.model`) or the named one."""
    model = model or DCFG["model"]
    return t.ordinal_logit() if model == "logit" else t.XGBLevel()


def residuals(model: str | None = None, a: pd.DataFrame | None = None) -> pd.DataFrame:
    """Out-of-fold expected level per issuer, lens and place (unweighted model), with the
    residual (actual - expected) and the two tail probabilities P(Y >= actual), P(Y <=
    actual). model='xgboost' runs the same with XGBoost as a model-dependence check."""
    a = t.load() if a is None else a
    rows = []
    for issuer in t.MCFG["targets"]:
        y = t.target(a, issuer)
        for lens, spec in DCFG["lenses"].items():
            est = _estimator(model)
            _, oof = t.cross_validate(est, t.design(a, spec), y, weighted=False)
            P = oof.to_numpy()
            cls = np.array([int(c[1:]) for c in oof.columns])
            act = y.to_numpy()
            ge = np.array([P[i, cls >= v].sum() for i, v in enumerate(act)])
            le = np.array([P[i, cls <= v].sum() for i, v in enumerate(act)])
            rows.append(pd.DataFrame({"issuer": issuer, "lens": lens, "iso3": y.index,
                                      "actual": act, "expected": P @ cls,
                                      "p_at_least": ge, "p_at_most": le}))
    r = pd.concat(rows, ignore_index=True)
    r["resid"] = r["actual"] - r["expected"]
    return r


def _label(row, tail: float) -> str:
    over_h = row["resid_harm"] > 0 and row["p_at_least_harm"] < tail
    under_h = row["resid_harm"] < 0 and row["p_at_most_harm"] < tail
    over_f = row["resid_full"] > 0 and row["p_at_least_full"] < tail
    under_f = row["resid_full"] < 0 and row["p_at_most_full"] < tail
    if over_h:
        return "above harm and stability" if over_f else "above harm, in line with stability"
    if under_h:
        return "below harm and stability" if under_f else "below harm, in line with stability"
    if over_f:
        return "above the full model only"
    if under_f:
        return "below the full model only"
    return "in line"


def divergence(r: pd.DataFrame | None = None, rc: pd.DataFrame | None = None,
               save: bool = True) -> pd.DataFrame:
    """One row per issuer and place: the harm and full lenses side by side, and a label.
    'above harm' / 'below harm' need a tail probability below `tail` under the harm lens;
    the full lens then says whether political stability accounts for it. With the
    check-model residuals `rc`, adds the check model's harm residual and `check_agrees` (same sign and
    at least half the logit residual): a linear logit extrapolates extreme values (the
    Dominican Republic's road deaths), trees do not, so a disagreement marks a divergence
    that depends on the model."""
    r = residuals() if r is None else r
    a = t.load()
    lenses = [x for x in ["harm", "full", "extended"] if x in set(r["lens"])]
    w = r[r["lens"].isin(lenses)].pivot_table(
        index=["issuer", "iso3"], columns="lens",
        values=["actual", "expected", "resid", "p_at_least", "p_at_most"])
    w.columns = [f"{v}_{lens}" for v, lens in w.columns]
    w = w.rename(columns={"actual_harm": "actual"}).drop(
        columns=[f"actual_{x}" for x in lenses if x != "harm"])
    w["label"] = w.apply(_label, axis=1, tail=DCFG["tail"])
    if "extended" in lenses:
        # does adding voice & accountability and nearby conflict bring a harm flag back
        # inside the tail? (NA for places that are not flagged)
        tail = DCFG["tail"]
        above = w["label"].str.startswith("above harm")
        below = w["label"].str.startswith("below harm")
        w["extended_explains"] = pd.Series(pd.NA, index=w.index, dtype="boolean")
        w.loc[above, "extended_explains"] = w.loc[above, "p_at_least_extended"] >= tail
        w.loc[below, "extended_explains"] = w.loc[below, "p_at_most_extended"] >= tail
    w = w.reset_index()
    # a place missing most of the evidence gets an imputed expectation, not a judgment
    w["n_missing"] = t.design(a, "risk").isna().sum(axis=1).reindex(w["iso3"]).to_numpy()
    w.loc[w["n_missing"] > DCFG["max_missing"], "label"] = "insufficient evidence"
    if rc is not None:
        x = rc[rc["lens"] == "harm"].set_index(["issuer", "iso3"])["resid"]
        w["resid_harm_check"] = x.reindex(pd.MultiIndex.from_frame(w[["issuer", "iso3"]])).to_numpy()
        w["check_agrees"] = ((np.sign(w["resid_harm_check"]) == np.sign(w["resid_harm"]))
                             & (w["resid_harm_check"].abs() >= 0.5 * w["resid_harm"].abs()))
    w = w.join(a[["name", "region", "income_group"]], on="iso3").round(3)
    if save:
        w.to_csv(DIVERGENCE, index=False)
    return w


def consensus(div: pd.DataFrame) -> pd.DataFrame:
    """Per place: how many issuers rate it above or below measured harm (tail flags), the
    mean harm residual (logit, and XGBoost when present), and each issuer's level. Places
    with insufficient evidence are left out."""
    d = div[div["label"] != "insufficient evidence"].copy()
    d["above"] = d["label"].str.startswith("above harm")
    d["below"] = d["label"].str.startswith("below harm")
    g = d.groupby(["iso3", "name"])
    out = pd.DataFrame({"n_above": g["above"].sum(), "n_below": g["below"].sum(),
                        "mean_resid_harm": g["resid_harm"].mean().round(2)})
    if "resid_harm_check" in d:
        out["mean_resid_harm_check"] = g["resid_harm_check"].mean().round(2)
    lv = d.pivot_table(index="iso3", columns="issuer", values="actual")
    out = out.join(lv.add_prefix("level_"), on="iso3")
    labels = d.pivot_table(index="iso3", columns="issuer", values="label", aggfunc="first")
    return out.join(labels.add_prefix("label_"), on="iso3").reset_index()


def contributions(issuer: str, lens: str = "harm") -> pd.DataFrame:
    """Linear SHAP of the unweighted ordinal logit fit on all rated places: coefficient x
    standardized value (the exact SHAP values of a linear model under independence), in
    log-odds of a higher level. Missing-indicator columns are folded into their feature."""
    a = t.load()
    y, X = t.target(a, issuer), t.design(a, DCFG["lenses"][lens])
    pipe = t.fit_weighted(t.ordinal_logit(), X, y, weighted=False)
    imp = pipe.named_steps["simpleimputer"]
    Z = pipe.named_steps["standardscaler"].transform(imp.transform(X))
    beta = pipe.named_steps["ordinallogit"].coef_
    names = list(X.columns) + [X.columns[j] for j in imp.indicator_.features_]
    c = pd.DataFrame(Z * beta, index=X.index, columns=names)
    return c.T.groupby(level=0).sum().T[list(X.columns)]


def model_agreement(r_main: pd.DataFrame, r_check: pd.DataFrame) -> pd.DataFrame:
    """Spearman between the primary and check model residuals per issuer and lens: is the
    divergence ranking a property of the data or of the model family?"""
    from scipy import stats
    m = r_main.merge(r_check, on=["issuer", "lens", "iso3"], suffixes=("_main", "_check"))
    return (m.groupby(["issuer", "lens"])
             .apply(lambda g: round(stats.spearmanr(g["resid_main"], g["resid_check"])[0], 3),
                    include_groups=False)
             .unstack("lens"))


def bias_report(div: pd.DataFrame, n_boot: int = 2000) -> pd.DataFrame:
    """Mean residual by region and by income group, per issuer and lens, with a bootstrap
    95% CI. + = rated higher than comparable places elsewhere; flagged when the CI
    excludes zero and the group has at least 5 places. Places with insufficient evidence
    are left out."""
    div = div[div["label"] != "insufficient evidence"]
    import zlib
    rows = []
    for by in ["region", "income_group"]:
        for (issuer, grp), g in div.dropna(subset=[by]).groupby(["issuer", by]):
            for lens in [x for x in ["harm", "full", "extended"] if f"resid_{x}" in g]:
                # one seeded stream per cell, so adding a lens cannot shift other CIs
                rng = np.random.default_rng(
                    [t.SEED, zlib.crc32(f"{by}|{grp}|{issuer}|{lens}".encode())])
                x = g[f"resid_{lens}"].to_numpy()
                b = [rng.choice(x, len(x)).mean() for _ in range(n_boot)]
                lo, hi = np.percentile(b, [2.5, 97.5])
                rows.append({"by": by, "group": grp, "issuer": issuer, "lens": lens,
                             "n": len(x), "mean_resid": round(x.mean(), 3),
                             "ci_low": round(lo, 3), "ci_high": round(hi, 3),
                             "flag": bool((lo > 0 or hi < 0) and len(x) >= 5)})
    return pd.DataFrame(rows)


def missed_harm(r: pd.DataFrame) -> pd.DataFrame:
    """What does a rating built on political stability alone leave out? Spearman between
    the stability-lens residual and each measured harm. Positive = places with more of
    that harm are rated higher than their stability predicts (the rating does use it);
    near zero or negative = the rating ignores it beyond stability."""
    from scipy import stats
    a = t.load()
    s = r[r["lens"] == "stability"]
    rows = []
    for issuer, g in s.groupby("issuer"):
        g = g.set_index("iso3")
        for col in [c for c in t.MCFG["features"] if c != "ind_political_stability"]:
            d = pd.concat([g["resid"], a[col]], axis=1).dropna()
            rho, p = stats.spearmanr(d.iloc[:, 0], d.iloc[:, 1])
            rows.append({"issuer": issuer, "harm": col, "n": len(d),
                         "rho": round(float(rho), 3), "p": round(float(p), 4)})
    return pd.DataFrame(rows)


def disagreement_check(div: pd.DataFrame) -> pd.DataFrame:
    """Phase 4 left open which issuer the evidence supports where they disagree. For places
    whose raw levels span at least 2 (0-3 scale), each issuer's harm residual and the
    issuer whose rating is closest to what measured harm supports (smallest |residual|)."""
    a = t.load()
    lv = a[list(t.MCFG["targets"].values())]
    span = lv.max(axis=1) - lv.min(axis=1)
    d = div[div["label"] != "insufficient evidence"]
    w = d.pivot_table(index="iso3", columns="issuer", values="resid_harm")
    w = w[w.index.isin(span[span >= 2].index)]
    out = w.round(2).add_prefix("resid_")
    out["closest"] = w.abs().idxmin(axis=1)
    out = out.join(lv.astype(int)).join(a["name"])
    return out.sort_values("closest")


def plot_consensus(c: pd.DataFrame, top: int = 12) -> None:
    """Places furthest above and below measured harm (mean residual over the three
    issuers), logit and XGBoost side by side."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    c = c.sort_values("mean_resid_harm")
    d = pd.concat([c.head(top), c.tail(top)])
    y = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(7, 0.3 * len(d) + 1))
    names = {"logit": "ordinal logit", "xgboost": "XGBoost"}
    ax.scatter(d["mean_resid_harm"], y, color="k", label=names[DCFG["model"]], zorder=3)
    if "mean_resid_harm_check" in d:
        ax.scatter(d["mean_resid_harm_check"], y, facecolors="none", edgecolors="tab:red",
                   label=names[DCFG["check_model"]], zorder=3)
        ax.hlines(y, d[["mean_resid_harm", "mean_resid_harm_check"]].min(axis=1),
                  d[["mean_resid_harm", "mean_resid_harm_check"]].max(axis=1), color="0.7")
    ax.axvline(0, color="0.6", lw=1)
    ax.axhline(top - 0.5, color="0.85", lw=1)
    ax.set_yticks(y, d["name"].str.slice(0, 26), fontsize=8)
    ax.set_xlabel("actual - expected level from measured harm (mean of the three issuers)")
    ax.set_title("Rated below (left) and above (right) what measured harm supports")
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    t.FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(t.FIGURES / "09_divergence.png", dpi=130, bbox_inches="tight")
    plt.close(fig)


def extension_check(focus=("BLR", "PRK", "CUB", "RUS", "MAC", "IRN", "LBY", "KWT", "OMN",
                           "BHR", "ARE", "QAT", "JOR", "SAU")) -> pd.DataFrame:
    """Do the omitted-factor proxies explain the over-rating? Unweighted ordinal logit, out
    of fold: QWK, the mean MENA residual, and the residuals of the places rated above
    harm and stability, for the full model plus voice & accountability, plus nearby
    conflict at each radius, and plus both."""
    a = t.load()
    base = t.MCFG["features"]
    ext = t.MCFG["extended_features"]
    specs = {"full": base, "+ voice & accountability": base + [ext[0]]}
    for c in ["ind_conflict_nearby_500km_log", "ind_conflict_nearby_log",
              "ind_conflict_nearby_1500km_log"]:
        km = c.split("_")[3] if "km" in c else f"{t.CFG['sources']['indicators']['ucdp_ged']['nearby_km']}km"
        specs[f"+ nearby conflict {km}"] = base + [c]
    specs["+ both (extended)"] = base + ext
    mena = a["region"].str.startswith("Middle East", na=False)
    rows = []
    for issuer in t.MCFG["targets"]:
        y = t.target(a, issuer)
        for name, cols in specs.items():
            s, oof = t.cross_validate(_estimator(), a[cols], y, weighted=False)
            cls = np.array([int(c[1:]) for c in oof.columns])
            r = y - oof.to_numpy() @ cls
            rows.append({"issuer": issuer, "spec": name, "qwk": round(s["qwk"].mean(), 3),
                         "mena_mean_resid": round(r[mena].mean(), 2),
                         **{k: round(r[k], 2) for k in focus}})
    return pd.DataFrame(rows)


def omitted_factors(div: pd.DataFrame) -> pd.DataFrame:
    """Which kinds of risk do the ratings respond to beyond the data? Mean residual with
    minus without each US risk tag and each regional-advisory flag (Mann-Whitney p), per
    issuer, for the full and extended lenses. The US tags are the State Department's own
    judgment, so they diagnose what is missing; they are never used as predictors."""
    from scipy import stats
    a = t.load()
    d = div[div["label"] != "insufficient evidence"]
    factors = [c for c in a.columns if c.startswith("us_tag_")] + ["ca_regional", "uk_regional"]
    rows = []
    for issuer, g in d.groupby("issuer"):
        g = g.set_index("iso3")
        for fac in factors:
            x = a[fac].reindex(g.index).fillna(False).astype(bool)
            if x.sum() < 4:
                continue
            for lens in [l for l in ["full", "extended"] if f"resid_{l}" in g]:
                r1, r0 = g.loc[x, f"resid_{lens}"], g.loc[~x, f"resid_{lens}"]
                rows.append({"issuer": issuer, "factor": fac.replace("us_tag_", "US tag: "),
                             "lens": lens, "n_with": int(x.sum()),
                             "diff": round(r1.mean() - r0.mean(), 2),
                             "p": round(float(stats.mannwhitneyu(r1, r0).pvalue), 4)})
    return pd.DataFrame(rows)


def localization(div: pd.DataFrame, top: int = 15) -> pd.DataFrame:
    """Is under-rating partly sub-national? Share of each issuer's `top` most under-rated
    places (harm residual) that carry a regional advisory, vs the share among all places
    (Canada and the UK publish regional flags; the US does not in structured form)."""
    a = t.load()
    d = div[div["label"] != "insufficient evidence"]
    rows = []
    for issuer, flag in [("canada", "ca_regional"), ("uk", "uk_regional")]:
        g = d[d["issuer"] == issuer].set_index("iso3")["resid_harm"]
        f = a[flag].reindex(g.index).fillna(False).astype(bool)
        low = g.nsmallest(top).index
        rows.append({"issuer": issuer, "top_under_rated": top,
                     "with_regional_advisory": int(f[low].sum()),
                     "share_top": round(f[low].mean(), 2), "share_all": round(f.mean(), 2),
                     "places": ", ".join(a.loc[low[f[low]], "name"].str.slice(0, 20))})
    return pd.DataFrame(rows)


def all_places() -> pd.DataFrame:
    """Features and indices for every place any issuer rates (the 209 common places plus
    those rated by one or two issuers)."""
    from travel_risk.features import build
    kw = dict(index_col="iso3", keep_default_na=False, na_values=[""])
    return pd.read_csv(build.FEATURES, **kw).join(pd.read_csv(build.INDICES, **kw))


def outside_places() -> pd.DataFrame:
    """Places rated by one or two issuers with enough measured data to judge (at most
    `max_missing` of the risk features missing): they get full profiles on the site."""
    allp = all_places()
    out = allp[~allp.index.isin(t.load().index)]
    out = out[out[list(t.MCFG["targets"].values())].notna().any(axis=1)]
    return out[t.design(out, "risk").isna().sum(axis=1) <= DCFG["max_missing"]]


def outside_gaps() -> pd.DataFrame:
    """Places outside the comparison (rated by one or two issuers, not all three): each
    rating issuer's harm and full residuals, predicted by that issuer's unweighted logit
    fitted on all places all three rate. Display only (globe and profiles); never part
    of the statistics, leaderboards or bias tests, which stay on the common set. Places
    missing more than `max_missing` risk features are left out, as in Phase 9."""
    rated = t.load()
    out = outside_places()
    rows = []
    for issuer, col in t.MCFG["targets"].items():
        o = out[out[col].notna()]
        if o.empty:
            continue
        y = t.target(rated, issuer)
        merge = {int(k): v for k, v in t.MCFG.get("merge_levels", {}).get(issuer, {}).items()}
        act = o[col].astype(int).replace(merge).to_numpy()
        rec = {"issuer": issuer, "iso3": o.index, "actual": act}
        for lens in ("harm", "full"):
            spec = DCFG["lenses"][lens]
            m = _estimator().fit(t.design(rated, spec), y)
            P = m.predict_proba(t.design(o, spec))
            cls = np.asarray(m.classes_)
            rec[f"expected_{lens}"] = P @ cls
            rec[f"resid_{lens}"] = act - P @ cls
            rec[f"p_at_least_{lens}"] = [P[i, cls >= v].sum() for i, v in enumerate(act)]
            rec[f"p_at_most_{lens}"] = [P[i, cls <= v].sum() for i, v in enumerate(act)]
        rows.append(pd.DataFrame(rec))
    r = pd.concat(rows, ignore_index=True)
    r["label"] = r.apply(_label, axis=1, tail=DCFG["tail"])
    r["check_agrees"] = ""               # the check model is run on the common set only
    return r.round(3)


def outside_sensitivity() -> pd.DataFrame:
    """Do the per-issuer results change if places rated by that issuer but not by all
    three (with enough data) join the analysis? Per issuer and sample: n, Spearman of the
    level with political stability and with the serious-harm index, the out-of-fold QWK of
    the full and stability-only models, the main logit coefficients (fit on all rows), and
    the Middle East mean harm residual. Agreement and three-issuer results cannot take
    these places (they lack a rating), so they are not tested."""
    from scipy.stats import spearmanr
    from travel_risk.models.evaluate import evaluate_ordinal
    rated, extra = t.load(), outside_places()
    rows = []
    for issuer, col in t.MCFG["targets"].items():
        for sample, a in [("common 209", rated),
                          ("plus partly rated", pd.concat([rated, extra[extra[col].notna()]]))]:
            y = t.target(a, issuer)
            rec = {"issuer": issuer, "sample": sample, "n": len(a)}
            for c, name in [("ind_political_stability", "rho_stability"), ("serious_index", "rho_serious")]:
                x = a[[c]].join(y).dropna()
                rec[name] = round(float(spearmanr(x[c], x[issuer])[0]), 3)
            for spec, name in [("risk", "qwk_full"), ("polstab", "qwk_stability")]:
                scores, _ = t.cross_validate(t.ordinal_logit(), t.design(a, spec), y)
                rec[name] = round(float(scores["qwk"].mean()), 3)
            m = t.ordinal_logit().fit(t.design(a, "risk"), y)
            coef = pd.Series(m[-1].coef_, index=m[:-1].get_feature_names_out())
            for c in ["ind_political_stability", "ind_homicide_log", "ind_road_deaths_log", "ind_conflict_total_log"]:
                rec[f"coef_{c.replace('ind_', '').replace('_log', '')}"] = round(float(coef[c]), 2)
            _, oof = t.cross_validate(_estimator(), t.design(a, "harm"), y, weighted=False)
            cls = np.array([int(c[1:]) for c in oof.columns])
            resid = y - oof.to_numpy() @ cls
            mena = a["region"].str.contains("Middle East", na=False)
            rec["mena_resid"] = round(float(resid[mena].mean()), 2)
            rows.append(rec)
    return pd.DataFrame(rows)


def recent_conflict(years: tuple[int, int] | None = None) -> pd.Series:
    """Conflict deaths per 100k a year for a recency check. With `years`, final GED data
    for those calendar years only. Without (the default), the most current window: final
    GED for 2025 plus provisional UCDP Candidate events for 2026 (January-October),
    annualized over the months covered."""
    from travel_risk.data.ingest import read_tidy
    pop = (read_tidy("indicator_population").dropna(subset=["iso3", "value"])
           .sort_values("year").groupby("iso3")["value"].last())
    ev = read_tidy("indicator_conflict").dropna(subset=["iso3"])
    if years is not None:
        y0, y1 = years
        d = ev[ev["year"].between(y0, y1)].groupby("iso3")["deaths"].sum() / (y1 - y0 + 1)
    else:
        cand = read_tidy("indicator_conflict_candidate").dropna(subset=["iso3"])
        months = 12 + cand[["year", "month"]].drop_duplicates().shape[0]
        d = (ev[ev["year"] == 2025].groupby("iso3")["deaths"].sum()
             .add(cand.groupby("iso3")["deaths"].sum(), fill_value=0)) / (months / 12)
    d = d.reindex(pop.index).fillna(0)
    return (d / pop * 1e5).rename("ind_conflict_total")


def recency_check(years: tuple[int, int] | None = None) -> pd.DataFrame:
    """Phase 9 labels with conflict deaths from a recent window only (default: 2025 plus
    provisional 2026, see recent_conflict), against the standard labels."""
    a = t.load().copy()
    rc = recent_conflict(years).reindex(a.index)
    a["ind_conflict_total"] = rc
    a["ind_conflict_total_log"] = np.log1p(rc)
    new = divergence(residuals(a=a), save=False)
    old = pd.read_csv(DIVERGENCE, keep_default_na=False, na_values=[""])
    m = old.merge(new, on=["issuer", "iso3"], suffixes=("", "_recent"))
    cols = ["issuer", "iso3", "name", "actual", "resid_harm", "resid_harm_recent", "label", "label_recent"]
    return m[cols]
