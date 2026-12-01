"""Do advisories track tourism volume rather than danger? (extension, after Phase 10)

Hypothesis (user): places with few tourists get higher warnings than their danger warrants,
and high-crime places with large tourism industries get lower ones.

Tourism is used only as an EXPLANATORY variable for the ratings, never as risk and never
as a per-visit denominator (CLAUDE.md). Measures (World Bank / UN Tourism, latest value in
2015-2019 because 2020 is distorted by COVID): international arrivals, arrivals per
resident, tourism receipts as a share of exports.

Direction caveat: a cross-section cannot separate "tourism lowers the warning" from "the
warning (and the danger behind it) keeps tourists away". Arrivals are pre-2020 and the
ratings are from 2026, which helps only a little, because warnings are persistent.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from travel_risk.analysis.harm_mix import _partial_spearman
from travel_risk.models import train as t

MEASURES = {"ind_tourism_per_capita_log": "Arrivals per resident (log10)",
            "ind_tourism_arrivals_log": "Arrivals (log10)",
            "ind_tourism_receipts_share": "Tourism receipts, % of exports"}
LEVEL = {"canada": "ca_level", "us": "us_level", "uk": "uk_level"}


def _divergence() -> pd.DataFrame:
    from travel_risk.models import interpret
    d = pd.read_csv(interpret.DIVERGENCE, keep_default_na=False, na_values=[""])
    return d[d["label"] != "insufficient evidence"]


def correlations() -> pd.DataFrame:
    """Per issuer and tourism measure: Spearman with the level (raw and with political
    stability held fixed) and with the Phase 9 residuals (harm lens, full lens)."""
    a, div = t.load(), _divergence()
    rows = []
    for col, label in MEASURES.items():
        for issuer, lv in LEVEL.items():
            x = a[[col, lv]].dropna()
            raw, p_raw = stats.spearmanr(x[col], x[lv])
            pr, pp, n = _partial_spearman(a[col], a[lv], a["ind_political_stability"])
            g = div[div["issuer"] == issuer].set_index("iso3")
            out = {"measure": label, "issuer": issuer, "n": len(x),
                   "rho_level": round(float(raw), 3), "p_level": round(float(p_raw), 4),
                   "rho_level_given_stability": round(pr, 3), "p_given_stability": round(pp, 4)}
            for lens in ["harm", "full"]:
                d = pd.concat([g[f"resid_{lens}"], a[col]], axis=1, join="inner").dropna()
                r, p = stats.spearmanr(d.iloc[:, 0], d.iloc[:, 1])
                out[f"rho_resid_{lens}"] = round(float(r), 3)
                out[f"p_resid_{lens}"] = round(float(p), 4)
            rows.append(out)
    return pd.DataFrame(rows)


def model_check(n_boot: int = 500) -> pd.DataFrame:
    """Add arrivals per resident to the Phase 8 ordinal logit (measured risk + political
    stability). Coefficient per SD with a stratified-bootstrap 95% CI, and the CV QWK with
    and without it (same folds)."""
    from travel_risk.models.evaluate import compare
    a = t.load()
    rows = []
    for issuer in LEVEL:
        y = t.target(a, issuer)
        X0 = t.design(a, "risk")
        X1 = X0.assign(ind_tourism_per_capita_log=a["ind_tourism_per_capita_log"])
        s0, _ = t.cross_validate(t.ordinal_logit(), X0, y)
        s1, _ = t.cross_validate(t.ordinal_logit(), X1, y)
        c = compare(pd.concat([s0.assign(model="base"), s1.assign(model="tourism")]).assign(issuer=issuer),
                    "base", "tourism", n=len(y))
        q = c[c["metric"] == "qwk"].iloc[0]

        def coef(Xb, yb):
            pipe = t.fit_weighted(t.ordinal_logit(), Xb, yb)
            return pipe.named_steps["ordinallogit"].coef_[list(X1.columns).index("ind_tourism_per_capita_log")]
        rng = np.random.default_rng(t.SEED)
        boots = []
        for _ in range(n_boot):
            idx = np.concatenate([rng.choice(np.flatnonzero(y.to_numpy() == k), (y == k).sum())
                                  for k in np.unique(y)])
            boots.append(coef(X1.iloc[idx], y.iloc[idx]))
        lo, hi = np.percentile(boots, [2.5, 97.5])
        rows.append({"issuer": issuer, "coef_tourism_per_sd": round(float(coef(X1, y)), 3),
                     "ci_low": round(float(lo), 3), "ci_high": round(float(hi), 3),
                     "qwk_without": round(float(s0["qwk"].mean()), 3),
                     "qwk_with": round(float(s1["qwk"].mean()), 3),
                     "qwk_gain": q["diff"], "gain_ci_low": q["ci_low"], "gain_ci_high": q["ci_high"]})
    return pd.DataFrame(rows)


def high_crime_check() -> pd.DataFrame:
    """The specific scenario: among the third of places with the highest murder rates, does
    more tourism go with lower levels, and does that survive holding political stability
    and population size fixed? (Many such places are small Caribbean islands.)"""
    a = t.load()
    hi = a[a["ind_homicide"] >= a["ind_homicide"].quantile(2 / 3)].copy()
    from travel_risk.viz.site_content import _population
    hi["log_pop"] = np.log10(_population().reindex(hi.index))
    rows = []
    for issuer, lv in LEVEL.items():
        x = hi[["ind_tourism_per_capita_log", lv]].dropna()
        r, p = stats.spearmanr(x.iloc[:, 0], x.iloc[:, 1])
        pr, pp, n = _partial_spearman(hi["ind_tourism_per_capita_log"], hi[lv], hi["ind_political_stability"])
        pp_r, pp_p, _ = _partial_spearman(hi["ind_tourism_per_capita_log"], hi[lv], hi["log_pop"])
        rows.append({"issuer": issuer, "n": len(x), "rho": round(float(r), 3), "p": round(float(p), 4),
                     "rho_given_stability": round(pr, 3), "p_given_stability": round(pp, 4),
                     "rho_given_population": round(pp_r, 3), "p_given_population": round(pp_p, 4)})
    return pd.DataFrame(rows)


def terciles(n_boot: int = 2000) -> pd.DataFrame:
    """Mean Phase 9 residual by tourism tercile (arrivals per resident), per issuer and
    lens, with bootstrap CIs: are low-tourism places warned more than their harm (and
    stability) predict?"""
    import zlib
    a, div = t.load(), _divergence()
    q = pd.qcut(a["ind_tourism_per_capita_log"], 3, labels=["fewest tourists", "middle", "most tourists"])
    rows = []
    for issuer, g in div.groupby("issuer"):
        g = g.set_index("iso3").join(q.rename("tercile")).dropna(subset=["tercile"])
        for lens in ["harm", "full"]:
            for ter, h in g.groupby("tercile", observed=True):
                x = h[f"resid_{lens}"].to_numpy()
                rng = np.random.default_rng([t.SEED, zlib.crc32(f"{issuer}|{lens}|{ter}".encode())])
                b = [rng.choice(x, len(x)).mean() for _ in range(n_boot)]
                lo, hi = np.percentile(b, [2.5, 97.5])
                rows.append({"issuer": issuer, "lens": lens, "tercile": ter, "n": len(x),
                             "mean_resid": round(float(x.mean()), 3),
                             "ci_low": round(float(lo), 3), "ci_high": round(float(hi), 3)})
    return pd.DataFrame(rows)


def examples(top: int = 8) -> dict:
    """High-crime, high-tourism places rated low; low-tourism places rated high relative to
    harm (mean harm residual over the three issuers)."""
    a, div = t.load(), _divergence()
    m = div.groupby("iso3")["resid_harm"].mean().rename("gap")
    d = a[["name", "ind_homicide", "ind_tourism_per_capita", "ind_political_stability",
           "ca_level", "us_level", "uk_level"]].join(m, how="inner")
    hi_crime = d[d["ind_homicide"] >= a["ind_homicide"].quantile(2 / 3)]
    busy = hi_crime.sort_values("ind_tourism_per_capita", ascending=False).head(top)
    quiet = d[d["ind_tourism_per_capita"] <= a["ind_tourism_per_capita"].quantile(1 / 3)]
    quiet = quiet.sort_values("gap", ascending=False).head(top)
    return {"high_crime_busy": busy.round(2), "quiet_over": quiet.round(2)}
