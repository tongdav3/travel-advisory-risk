"""How do the three governments' advisories differ, where, and in what direction?
(extension, building on Phases 4, 7, 8 and 9)

- level gaps between each pair, overall and by region, with bootstrap CIs
- where they disagree most and least (places, regions, kinds of danger)
- which risks each government's rating responds to (Phase 8 extended model coefficients)
- what each government's text emphasizes (Phase 7)
- each government's lean against the measured data by region (Phase 9 residuals)
- whether a government warns more where its own passport faces tougher entry (rerun)
"""
from __future__ import annotations

import zlib

import numpy as np
import pandas as pd

from travel_risk.models import train as t

LEVEL = {"canada": "ca_level", "us": "us_level", "uk": "uk_level"}
NAMES = {"canada": "Canada", "us": "US", "uk": "UK"}
PAIRS = [("canada", "us"), ("canada", "uk"), ("us", "uk")]


def _boot(x: np.ndarray, key: str, n_boot: int = 2000) -> tuple[float, float]:
    rng = np.random.default_rng([t.SEED, zlib.crc32(key.encode())])
    b = [rng.choice(x, len(x)).mean() for _ in range(n_boot)]
    return tuple(np.percentile(b, [2.5, 97.5]))


def pair_gaps() -> pd.DataFrame:
    """Mean level difference A - B (0-3 scale) for each pair, overall and by region, with
    the share of places where each is stricter. Rated by both; raw levels."""
    a = t.load()
    rows = []
    for A, B in PAIRS:
        d = a[[LEVEL[A], LEVEL[B], "region"]].dropna(subset=[LEVEL[A], LEVEL[B]])
        d["diff"] = d[LEVEL[A]] - d[LEVEL[B]]
        groups = [("All places", d)] + [(r, g) for r, g in d.groupby("region")]
        for region, g in groups:
            if len(g) < 5:
                continue
            x = g["diff"].to_numpy()
            lo, hi = _boot(x, f"{A}{B}{region}")
            rows.append({"pair": f"{NAMES[A]} - {NAMES[B]}", "region": region, "n": len(x),
                         "mean_diff": round(float(x.mean()), 2), "ci_low": round(lo, 2), "ci_high": round(hi, 2),
                         "same_level": round(float((x == 0).mean()), 2),
                         f"{NAMES[A]} stricter": round(float((x > 0).mean()), 2),
                         f"{NAMES[B]} stricter": round(float((x < 0).mean()), 2)})
    return pd.DataFrame(rows)


def by_region_levels() -> pd.DataFrame:
    """Mean level per issuer and region (raw 0-3)."""
    a = t.load()
    m = a.groupby("region")[list(LEVEL.values())].mean().round(2)
    m["n"] = a.groupby("region").size()
    return m.rename(columns={v: NAMES[k] for k, v in LEVEL.items()})


def disagreement() -> dict:
    """Places with the largest spread between the three levels, and the share of full
    agreement by region and by kind of danger (Phase 6 archetype)."""
    a = t.load()
    arch = pd.read_csv(t.PROCESSED / "archetypes.csv", index_col="iso3", keep_default_na=False,
                       na_values=[""])["archetype"]
    lv = a[list(LEVEL.values())]
    d = pd.DataFrame({"name": a["name"], "region": a["region"], "spread": lv.max(axis=1) - lv.min(axis=1),
                      "all_agree": lv.nunique(axis=1) == 1}).join(lv).join(arch)
    by_region = d.groupby("region").agg(n=("spread", "size"), all_agree=("all_agree", "mean"),
                                        mean_spread=("spread", "mean")).round(2)
    by_arch = d.dropna(subset=["archetype"]).groupby("archetype").agg(
        n=("spread", "size"), all_agree=("all_agree", "mean"), mean_spread=("spread", "mean")).round(2)
    most = d[d["spread"] >= 2].sort_values(["spread", "name"], ascending=[False, True])
    return {"by_region": by_region, "by_archetype": by_arch, "most": most,
            "share_all_agree": round(float(d["all_agree"].mean()), 3),
            "share_spread2": round(float((d["spread"] >= 2).mean()), 3)}


def weights() -> pd.DataFrame:
    """What each government's rating responds to: Phase 8 extended ordinal-logit
    coefficients (per SD, bootstrap CI), measures only (missing indicators dropped)."""
    dr = pd.read_csv(t.REPORTS / "08_drivers_extended.csv")
    dr = dr[~dr["feature"].str.startswith("missing")]
    return dr.pivot_table(index="feature", columns="issuer", values=["coef", "ci_low", "ci_high"])


def text_emphasis() -> pd.DataFrame:
    """Mean share of each government's advisory text per risk (Phase 7)."""
    from travel_risk.text import zero_shot as z
    e = z.load_emphasis()
    cols = [c for c in e.columns if c.startswith("emph_")]
    return e.groupby(level="issuer")[cols].mean().round(3).T


def lean_by_region() -> pd.DataFrame:
    """Each government's mean gap against measured harm by region (Phase 9 bias table)."""
    b = pd.read_csv(t.REPORTS / "09_bias.csv")
    b = b[(b["by"] == "region") & (b["lens"] == "harm") & (b["n"] >= 5)]
    return b.pivot_table(index="group", columns="issuer", values="mean_resid")


ENTRY = {"canada": "ca_entry", "us": "us_entry", "uk": "uk_entry"}


def entry_check() -> dict:
    """Does a government warn more where its own citizens face tougher entry? Entry
    difficulty for its passport (0 visa-free ... 3 no admission; Passport Index dataset)
    as a proxy for bilateral relations, never for danger.

    - `across`: Spearman of each issuer's level with its own entry difficulty, raw and
      with political stability or voice and accountability held fixed (partial
      Spearman), and with the Phase 9 harm residual.
    - `within`: places where the three passports are treated differently. For each issuer
      pair whose entry differs, is the issuer facing tougher entry also the stricter one?
      Local danger is identical for both, so concordance points to bilateral relations.
    """
    from scipy import stats
    from travel_risk.analysis.harm_mix import _partial_spearman
    a = t.load()
    div = pd.read_csv(t.PROCESSED / "divergence.csv", keep_default_na=False, na_values=[""])
    rows = []
    for k, lv in LEVEL.items():
        d = a[[lv, ENTRY[k], "ind_political_stability", "ind_voice_accountability"]].dropna()
        rho, p = stats.spearmanr(d[ENTRY[k]], d[lv])
        rec = {"issuer": k, "n": len(d), "rho": round(float(rho), 3), "p": round(float(p), 4)}
        for z, name in [("ind_political_stability", "stability"),
                        ("ind_voice_accountability", "voice_accountability")]:
            r, pp, _ = _partial_spearman(d[ENTRY[k]], d[lv], d[z])
            rec[f"rho_given_{name}"], rec[f"p_given_{name}"] = round(r, 3), round(pp, 4)
        res = div[div["issuer"] == k].set_index("iso3")["resid_harm"]
        e = pd.concat([a[ENTRY[k]], res], axis=1).dropna()
        r2, p2 = stats.spearmanr(e.iloc[:, 0], e.iloc[:, 1])
        rec["rho_with_harm_residual"], rec["p_with_harm_residual"] = round(float(r2), 3), round(float(p2), 4)
        rows.append(rec)
    across = pd.DataFrame(rows)
    pairs = []
    ent = a[list(ENTRY.values())]
    diff = a[ent.notna().all(axis=1) & (ent.nunique(axis=1) > 1)]
    for iso, r in diff.iterrows():
        for i, j in PAIRS:
            de = r[ENTRY[i]] - r[ENTRY[j]]
            if de == 0:
                continue
            dl = r[LEVEL[i]] - r[LEVEL[j]]
            hi, lo = (i, j) if de > 0 else (j, i)
            pairs.append({"iso3": iso, "name": r["name"], "tougher_entry": NAMES[hi], "easier_entry": NAMES[lo],
                          "level_tougher": int(r[LEVEL[hi]]), "level_easier": int(r[LEVEL[lo]]),
                          "result": "stricter" if np.sign(dl) == np.sign(de) and dl != 0 else
                                    ("same level" if dl == 0 else "more lenient")})
    within = pd.DataFrame(pairs)
    c = within["result"].value_counts()
    n_dir = int(c.get("stricter", 0) + c.get("more lenient", 0))
    p_sign = stats.binomtest(int(c.get("stricter", 0)), n_dir, 0.5).pvalue if n_dir else np.nan
    summary = {"places": int(diff.shape[0]), "pairs": len(within), **{k: int(v) for k, v in c.items()},
               "sign_test_p": round(float(p_sign), 4)}
    return {"across": across, "within": within, "summary": summary}
