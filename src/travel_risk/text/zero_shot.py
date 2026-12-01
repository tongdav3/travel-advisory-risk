"""Phase 7: text layer. Turn the unstructured advisory prose into a structured signal.

Uses a pretrained zero-shot (NLI) classifier to tag each passage of each advisory with the
risk factors it discusses, then measures each advisory's *emphasis*: the share of its
country-specific passages devoted to each risk. Emphasis is compared with the measured risk
profile (Phase 5 components, Phase 6 archetypes), since a mismatch (text stresses terrorism
while the data is dominated by road deaths) is a core finding.

This zero-shot classifier is the only neural component in the project.

Pipeline
  documents()   risk-related text per (issuer, iso3) as ordered blocks, each with the
                heading it sits under. Canada: 'advisories', 'security',
                'disasters-climate'. UK: 'warnings-and-insurance', 'safety-and-security',
                'regional-risks' (minus admin and laws/culture blocks). US: the whole
                advisory, first paragraph (the 'due to ...' risk clause) kept separate.
                Health sections are excluded for all three issuers.
  blocks_table()  a block whose text (with the country's name masked) recurs in at least
                `boilerplate_share` of an issuer's documents is template text, not
                country-specific emphasis, and is flagged.
  passages()    non-boilerplate blocks packed into chunks of up to `chunk_words`
                (consecutive blocks under one heading), the units that are tagged.
  heading_label()  Canada and the UK file text under topic headings ('Crime', 'Road
                safety', 'Swimming', ...). The heading gives a silver label used to tune
                and test the tagger. The US has no headings; its own risk tags (the 'due
                to ...' clause) are a second, independent test.
  tag_risk_factors()  chunk x label entailment probabilities, cached on disk.
  emphasis()    per (issuer, iso3, label): share of the advisory's chunks tagged, with
                per-label thresholds tuned on half the countries.
"""
from __future__ import annotations

import hashlib
import json
import re

import numpy as np
import pandas as pd
from bs4 import BeautifulSoup

from travel_risk.config import load_config, resolve
from travel_risk.data.ingest import RAW, read_tidy

CFG = load_config()
TCFG = CFG["text"]
INTERIM = resolve("interim", CFG)
PROCESSED = resolve("processed", CFG)
REPORTS = resolve("reports", CFG)
FIGURES = resolve("figures", CFG)
PASSAGES = INTERIM / "text_passages.csv"
CACHE = INTERIM / "zero_shot_cache.csv"
EMPHASIS = PROCESSED / "text_emphasis.csv"

SECTIONS = {
    "canada": ["advisories", "security", "disasters-climate"],
    "uk": ["warnings-and-insurance", "safety-and-security", "regional-risks"],
}
# UK blocks under these top-level headings are administration or law/etiquette, not risk
UK_SKIP_H2 = {"about fcdo travel advice", "before you travel", "travel insurance",
              "laws and cultural differences"}
_HEADINGS = ["h2", "h3", "h4", "h5"]
_BLOCKS = _HEADINGS + ["p", "li", "td"]


# --------------------------------------------------------------------------- documents

def _clean(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\xa0", " ")).strip()


def _blocks(html: str) -> list[tuple[dict, str]]:
    """Ordered (heading path, text) for each leaf block. Headings update the path."""
    soup = BeautifulSoup(html or "", "html.parser")
    path: dict[str, str] = {}
    out = []
    for el in soup.find_all(_BLOCKS):
        if el.name in _HEADINGS:
            lvl = int(el.name[1])
            path = {k: v for k, v in path.items() if int(k[1]) < lvl}
            path[el.name] = _clean(el.get_text(" "))
            continue
        if el.find(_BLOCKS):              # container (e.g. li holding p): visit children
            continue
        t = _clean(el.get_text(" "))
        if t:
            out.append((dict(path), t))
    if not out and soup.get_text(strip=True):  # plain text without block markup
        out.append(({}, _clean(soup.get_text(" "))))
    return out


def _rows(issuer, iso3, name, section, html):
    for path, t in _blocks(html):
        heading = next((path[h] for h in reversed(_HEADINGS) if h in path), "")
        yield {"issuer": issuer, "iso3": iso3, "name": name, "section": section,
               "h2": path.get("h2", ""), "heading": heading, "text": t}


def documents() -> pd.DataFrame:
    """One row per text block: issuer, iso3, section, heading path, text."""
    rows = []
    ca = read_tidy("advisory_canada").dropna(subset=["iso3"])
    for r in ca.itertuples():
        p = RAW / "advisories_canada" / f"{r.source_code}.json"
        if not p.exists():
            continue
        eng = json.loads(p.read_text(encoding="utf-8"))["data"]["eng"]
        for sec in SECTIONS["canada"]:
            rows += _rows("canada", r.iso3, r.name, sec, eng.get(sec))
    # Canada's combined 'Israel and Palestine' advisory also applies to PSE (Phase 2 rule)
    for src, targets in CFG["features"]["advisory_copy"]["canada"].items():
        rows += [{**x, "iso3": t} for x in rows if x["issuer"] == "canada" and x["iso3"] == src
                 for t in targets]

    us = read_tidy("advisory_us").dropna(subset=["iso3"])
    for r in us.itertuples():
        html = r.description_html or ""
        first, sep, rest = html.partition("</p>")
        rows.append({"issuer": "us", "iso3": r.iso3, "name": r.name, "section": "risk_clause",
                     "h2": "", "heading": "",
                     "text": _clean(BeautifulSoup(first, "html.parser").get_text(" "))})
        rows += _rows("us", r.iso3, r.name, "body", rest if sep else "")

    uk = read_tidy("advisory_uk").dropna(subset=["iso3"])
    for r in uk.itertuples():
        p = RAW / "advisories_uk" / f"{r.slug}.json"
        parts = {x["slug"]: x["body"] for x in
                 json.loads(p.read_text(encoding="utf-8"))["details"].get("parts", [])}
        for sec in SECTIONS["uk"]:
            rows += [x for x in _rows("uk", r.iso3, r.name, sec, parts.get(sec))
                     if x["h2"].lower() not in UK_SKIP_H2]
    d = pd.DataFrame(rows)
    return d[d["text"].str.len() > 0].reset_index(drop=True)


# --------------------------------------------------------------------------- passages

def _split_long(text: str, max_words: int) -> list[str]:
    if len(text.split()) <= max_words:
        return [text]
    out, cur = [], []
    for s in re.split(r"(?<=[.!?;])\s+", text):
        if cur and len(" ".join(cur + [s]).split()) > max_words:
            out.append(" ".join(cur))
            cur = []
        cur.append(s)
    if cur:
        out.append(" ".join(cur))
    return out


def _mask_names(text: str, names: list[str]) -> str:
    """Lower-case text with the country's names replaced, so templates compare equal."""
    t = text.lower()
    for n in sorted({n.lower() for n in names if n}, key=len, reverse=True):
        t = t.replace(n, "<c>")
    return t


def heading_label(heading: str) -> str | None:
    """Silver label from a Canada/UK topic heading (None = no clean mapping)."""
    h = heading.lower()
    for label, pattern in TCFG["heading_labels"].items():
        if re.search(pattern, h):
            return label
    return None


def clause_names_no_risk(clause: str) -> bool:
    """US risk clause that names no risk: 'Exercise normal precautions in X.' with no
    'due to ...'. ('Exercise increased caution Crime' does name one.)"""
    return bool(re.match(r"\s*exercise normal precaution", clause, re.I)
                and not re.search(r"\bdue to\b", clause, re.I))


def blocks_table(docs: pd.DataFrame | None = None) -> pd.DataFrame:
    """Text blocks (over-long ones split at sentences) with a boilerplate flag.

    A block whose text, with the country's name masked, recurs in at least
    `boilerplate_share` of an issuer's documents is template text and is flagged. The US
    risk clause is judged by content instead: it is the advisory's own headline when it
    names risks ('... due to crime and terrorism'), and boilerplate when it names none
    ('Exercise normal precautions in X.'), which the model would otherwise tag with
    whichever low-threshold label it leans to (road safety, for 72 of 82 such clauses)."""
    docs = documents() if docs is None else docs
    pcfg = TCFG["passages"]
    rows = [r._replace(text=t) for r in docs.itertuples(index=False)
            for t in _split_long(r.text, pcfg["max_words"])]
    b = pd.DataFrame(rows, columns=docs.columns)
    alias = TCFG.get("name_aliases", {})
    b["template"] = [_mask_names(t, [n, *alias.get(iso, [])])
                     for t, n, iso in zip(b["text"], b["name"], b["iso3"])]
    n_docs = b.groupby("issuer")["iso3"].nunique()
    share = (b.groupby(["issuer", "template"])["iso3"].nunique()
             .div(n_docs, level="issuer").rename("template_share"))
    b = b.join(share, on=["issuer", "template"]).drop(columns="template")
    clause = b["section"] == "risk_clause"
    b["boilerplate"] = np.where(clause, b["text"].map(clause_names_no_risk),
                                b["template_share"] >= pcfg["boilerplate_share"])
    return b


def _chunks(b: pd.DataFrame, chunk_words: int) -> list[tuple]:
    """Pack consecutive blocks under one heading into chunks of up to `chunk_words`, so a
    list item keeps its lead-in ('If you travel to X:' + the items)."""
    out = []
    keys = ["issuer", "iso3", "name", "section", "h2", "heading"]
    run = (b[keys] != b[keys].shift()).any(axis=1).cumsum()
    for _, g in b.groupby(run, sort=False):
        head = tuple(g.iloc[0][keys])
        cur, n = [], 0
        for t in g["text"]:
            w = len(t.split())
            if cur and n + w > chunk_words:
                out.append(head + (" ".join(cur), len(cur)))
                cur, n = [], 0
            cur.append(t)
            n += w
        if cur:
            out.append(head + (" ".join(cur), len(cur)))
    return out


def passages(docs: pd.DataFrame | None = None) -> pd.DataFrame:
    """The units that are tagged: country-specific chunks of advisory text.

    Boilerplate blocks are dropped first; the rest are packed into chunks (consecutive
    blocks under the same heading, up to `chunk_words`); chunks shorter than `min_words`
    are dropped, except the US risk clause. Each chunk carries its heading's silver label
    (Canada/UK only) and a text key for the score cache."""
    pcfg = TCFG["passages"]
    b = blocks_table(docs)
    b = b[~b["boilerplate"]]
    cols = ["issuer", "iso3", "name", "section", "h2", "heading", "text", "n_blocks"]
    p = pd.DataFrame(_chunks(b, pcfg["chunk_words"]), columns=cols)
    p["n_words"] = p["text"].str.split().str.len()
    p = p[(p["n_words"] >= pcfg["min_words"]) | (p["section"] == "risk_clause")]
    p["silver"] = [heading_label(h) if i != "us" else None
                   for h, i in zip(p["heading"], p["issuer"])]
    p["key"] = p["text"].map(_key)
    return p.reset_index(drop=True)


# --------------------------------------------------------------------------- tagging

_MODELS: dict = {}
_CACHE_COLS = ["model", "template", "phrase", "key", "score"]


def _model(name: str):
    """(tokenizer, model, entailment index, non-entailment index, torch), loaded once."""
    if name not in _MODELS:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        tok = AutoTokenizer.from_pretrained(name)
        m = AutoModelForSequenceClassification.from_pretrained(name).eval()
        ids = {v.lower(): k for k, v in m.config.id2label.items()}
        ent = ids["entailment"]
        # 3-class MNLI heads: entailment vs contradiction (as in the multi-label zero-shot
        # pipeline); 2-class zero-shot heads: entailment vs not_entailment
        non = ids.get("contradiction", ids.get("not_entailment"))
        _MODELS[name] = (tok, m, ent, non, torch)
    return _MODELS[name]


def _key(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def _read_cache(model: str, template: str) -> pd.DataFrame:
    if not CACHE.exists():
        return pd.DataFrame(columns=_CACHE_COLS)
    c = pd.read_csv(CACHE, dtype={"key": str})
    return c[(c["model"] == model) & (c["template"] == template)]


def tag_risk_factors(texts, labels=None, template: str | None = None,
                     model: str | None = None, batch_size: int = 32,
                     progress: bool = False) -> pd.DataFrame:
    """Zero-shot multi-label risk-factor tags. `template` is the tunable prompt.

    `texts`: passages (a Series keeps its index). `labels`: {label: phrase}; the phrase is
    put into the template ("This text is about {}."). Returns texts x labels entailment
    probabilities, each label scored independently (softmax over entailment vs not, as in
    the multi-label zero-shot pipeline). Scores are cached on disk by (model, template,
    phrase, text hash), so repeated passages and re-runs cost nothing.
    """
    labels = labels or TCFG["risk_labels"]
    model = model or TCFG["model"]
    template = template or TCFG["zero_shot"]["template"]
    texts = pd.Series(texts)
    keys = texts.map(_key)
    uniq = dict(zip(keys, texts))
    have = _read_cache(model, template)
    done = set(zip(have["phrase"], have["key"]))
    todo = sorted({(k, ph) for k in uniq for ph in labels.values() if (ph, k) not in done},
                  key=lambda kp: (len(uniq[kp[0]]), kp))
    if todo:
        tok, m, ent, non, torch = _model(model)
        INTERIM.mkdir(parents=True, exist_ok=True)
        buf = []
        with torch.inference_mode():
            for i in range(0, len(todo), batch_size):
                b = todo[i:i + batch_size]
                enc = tok([uniq[k] for k, _ in b], [template.format(ph) for _, ph in b],
                          return_tensors="pt", padding=True, truncation="only_first",
                          max_length=256)
                p = torch.softmax(m(**enc).logits[:, [non, ent]], dim=-1)[:, 1].tolist()
                buf += [(model, template, ph, k, round(s, 5)) for (k, ph), s in zip(b, p)]
                if len(buf) >= 1000 or i + batch_size >= len(todo):   # checkpoint (~3 min)
                    pd.DataFrame(buf, columns=_CACHE_COLS).to_csv(
                        CACHE, mode="a", header=not CACHE.exists(), index=False)
                    buf = []
                    if progress:
                        print(f"{min(i + batch_size, len(todo))}/{len(todo)}", flush=True)
        have = _read_cache(model, template)
    wide = have.pivot_table(index="key", columns="phrase", values="score", aggfunc="first")
    out = wide.reindex(keys.values)[list(labels.values())]
    out.columns = list(labels)
    return out.set_axis(texts.index)


# --------------------------------------------------------------------------- tuning

def country_split(p: pd.DataFrame) -> pd.Series:
    """iso3 -> 'tune' or 'test' (50/50, seeded). The same country is in the same half for
    every issuer, so the prompt is never tested on countries it was tuned on."""
    iso = np.array(sorted(p["iso3"].unique()))
    rng = np.random.default_rng(CFG["seed"])
    test = set(rng.choice(iso, size=len(iso) // 2, replace=False))
    return pd.Series(["test" if i in test else "tune" for i in iso], index=iso)


def silver_sample(p: pd.DataFrame, split: str, per_label: int = 40) -> pd.DataFrame:
    """Canada/UK passages with a heading label from one half of the countries: up to
    `per_label` unique passages per label, split evenly between the two issuers."""
    half = country_split(p)
    s = p[p["silver"].notna() & p["iso3"].map(half).eq(split)]
    s = s.drop_duplicates("text")
    out = []
    for (lab, iss), g in s.groupby(["silver", "issuer"]):
        out.append(g.sample(min(len(g), per_label // 2), random_state=CFG["seed"]))
    out = pd.concat(out)
    # top up labels that one issuer barely uses (arbitrary detention is almost all UK)
    for lab, g in s.groupby("silver"):
        need = per_label - (out["silver"] == lab).sum()
        rest = g.drop(out.index, errors="ignore")
        if need > 0 and len(rest):
            out = pd.concat([out, rest.sample(min(need, len(rest)), random_state=CFG["seed"])])
    return out


def silver_samples(p: pd.DataFrame, per_label: int = 40) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(tune, test) heading-labelled samples; texts in both halves are dropped from test."""
    tune, test = silver_sample(p, "tune", per_label), silver_sample(p, "test", per_label)
    return tune, test[~test["text"].isin(tune["text"])]


def score_silver(scores: pd.DataFrame, silver: pd.Series,
                 thresholds=np.round(np.arange(0.3, 0.96, 0.05), 2)) -> pd.DataFrame:
    """One-vs-rest F1 per label against the heading labels, by threshold.

    Heading labels are incomplete (a passage under 'Crime' that mentions kidnapping counts
    as a kidnapping false positive), so these F1s are lower bounds."""
    from sklearn.metrics import f1_score, precision_score, recall_score
    rows = []
    for th in thresholds:
        for lab in scores.columns:
            if lab not in set(silver):
                continue
            y, yhat = silver.eq(lab), scores[lab] >= th
            rows.append({"threshold": th, "label": lab, "n_pos": int(y.sum()),
                         "precision": precision_score(y, yhat, zero_division=0),
                         "recall": recall_score(y, yhat, zero_division=0),
                         "f1": f1_score(y, yhat, zero_division=0)})
    return pd.DataFrame(rows)


def macro(res: pd.DataFrame) -> pd.DataFrame:
    """Macro-F1 per threshold (and any grouping columns) from score_silver output."""
    keys = [c for c in res.columns if c not in ("label", "n_pos", "precision", "recall", "f1")]
    return res.groupby(keys)[["precision", "recall", "f1"]].mean().round(3).reset_index()


def top1(scores: pd.DataFrame, silver: pd.Series) -> pd.DataFrame:
    """Threshold-free, overlap-tolerant check: is the heading's label the top-scoring one?

    Per label: recall = share of its chunks where it scores highest; precision = share of
    chunks where it scores highest that carry it. A chunk legitimately about two risks
    (criminal kidnapping) only needs its heading's label to come first."""
    pred = scores.idxmax(axis=1)
    rows = []
    for lab in scores.columns:
        if lab not in set(silver):
            continue
        y, yhat = silver.eq(lab), pred.eq(lab)
        prec = (y & yhat).sum() / max(yhat.sum(), 1)
        rec = (y & yhat).sum() / max(y.sum(), 1)
        rows.append({"label": lab, "n_pos": int(y.sum()), "precision": prec, "recall": rec,
                     "f1": 0 if prec + rec == 0 else 2 * prec * rec / (prec + rec)})
    return pd.DataFrame(rows)


US_TAG = {"crime": "crime", "terrorism": "terrorism", "armed conflict": "armed_conflict",
          "kidnapping": "kidnapping", "arbitrary detention": "wrongful_detention",
          "civil unrest": "unrest", "natural hazard": "natural_disaster"}


def us_body(p: pd.DataFrame, split: str | None = None) -> pd.DataFrame:
    """US advisory body chunks (risk clause removed), optionally one half of the countries."""
    body = p[(p["issuer"] == "us") & (p["section"] == "body")]
    if split:
        body = body[body["iso3"].map(country_split(p)).eq(split)]
    return body


def us_test(p: pd.DataFrame, scores: pd.DataFrame, threshold: float,
            split: str | None = None) -> pd.DataFrame:
    """Second, independent test: recover the State Department's own risk tags from the
    advisory body with the 'due to ...' clause removed. A document is tagged with a label
    if any body passage scores >= threshold. Only advisories with a body are used."""
    from sklearn.metrics import f1_score, precision_score, recall_score
    feat = pd.read_csv(PROCESSED / "features.csv", index_col="iso3", keep_default_na=False,
                       na_values=[""])
    body = us_body(p, split)
    doc = (scores.loc[body.index] >= threshold).groupby(body["iso3"]).any()
    doc = doc[doc.index.isin(feat.index)]
    rows = []
    for lab, tag in US_TAG.items():
        y = feat.loc[doc.index, f"us_tag_{tag}"].fillna(False).astype(bool)
        rows.append({"label": lab, "n_docs": len(doc), "n_tagged_by_us": int(y.sum()),
                     "precision": round(precision_score(y, doc[lab], zero_division=0), 3),
                     "recall": round(recall_score(y, doc[lab], zero_division=0), 3),
                     "f1": round(f1_score(y, doc[lab], zero_division=0), 3)})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- emphasis

ISSUER_LEVEL = {"canada": "ca_level", "us": "us_level", "uk": "uk_level"}


def thresholds() -> pd.Series:
    """Per-label tagging thresholds (tuned in Phase 7, config text.zero_shot.thresholds)."""
    return pd.Series(TCFG["zero_shot"]["thresholds"], dtype=float)


def tagged(scores: pd.DataFrame, shift: float = 0.0) -> pd.DataFrame:
    """0/1 tags: score >= the label's threshold (+ shift, kept inside 0.05..0.99)."""
    th = (thresholds()[scores.columns] + shift).clip(0.05, 0.99)
    return scores.ge(th, axis=1).astype(float)


def emphasis(p: pd.DataFrame | None = None, progress: bool = False,
             save: bool = True) -> pd.DataFrame:
    """Per (issuer, iso3): share of the advisory's country-specific (non-boilerplate)
    chunks tagged with each label, plus the passage and word counts.

    'Share of the advisory devoted to X.' It is relative to the advisory's own length, so
    it is compared across countries within an issuer, not across issuers in absolute terms.
    """
    q = passages() if p is None else p
    if save:
        q.to_csv(PASSAGES, index=False)
    s = tag_risk_factors(q["text"], progress=progress)
    g = tagged(s).groupby([q["issuer"], q["iso3"]])
    out = g.mean().add_prefix("emph_")
    out.columns = [c.replace(" ", "_") for c in out.columns]
    out["n_passages"] = g.size()
    out["n_words"] = q.groupby(["issuer", "iso3"])["n_words"].sum()
    if save:
        PROCESSED.mkdir(parents=True, exist_ok=True)
        out.to_csv(EMPHASIS)
    return out


def load_emphasis() -> pd.DataFrame:
    return pd.read_csv(EMPHASIS, index_col=["issuer", "iso3"], keep_default_na=False,
                       na_values=[""])


def numeric() -> pd.DataFrame:
    """Rated places with their measured profile (Phase 2/5) and archetype (Phase 6)."""
    from travel_risk.features import build
    kw = dict(index_col="iso3", keep_default_na=False, na_values=[""])
    f = pd.read_csv(build.FEATURES, **kw)
    i = pd.read_csv(build.INDICES, **kw)
    a = pd.read_csv(PROCESSED / "archetypes.csv", **kw)
    return f.join(i).join(a[["archetype"]])[build._reference(f)]


# text label -> measured evidence it should track (sign: + = more danger)
EVIDENCE = {
    "emph_crime": [("ind_homicide_log", 1), ("perceived_index", 1)],
    "emph_road_safety": [("ind_road_deaths", 1)],
    "emph_armed_conflict": [("ind_conflict_total_log", 1)],
    # UCDP one-sided violence against civilians: the closest counted proxy for terrorism
    "emph_terrorism": [("ind_conflict_onesided_log", 1)],
    # expert rating, not a count (Phase 3): sign flipped so + = less stable
    "emph_civil_unrest": [("ind_political_stability", -1)],
    # INFORM natural-hazard exposure (rerun; EU JRC, 0-10)
    "emph_natural_hazard": [("ind_natural_hazard", 1)],
}


def text_vs_data(emph: pd.DataFrame | None = None) -> pd.DataFrame:
    """Spearman, per issuer, between how much the text stresses a risk and the measured
    evidence for that risk, and with the issuer's own level (does the text follow the
    rating?). Rated places only."""
    from scipy import stats
    emph = load_emphasis() if emph is None else emph
    num = numeric()
    rows = []
    for issuer, e in emph.groupby(level="issuer"):
        e = e.droplevel("issuer").reindex(num.index)
        for lab, evs in EVIDENCE.items():
            for ev, sign in evs + [(ISSUER_LEVEL[issuer], 1)]:
                d = pd.concat([e[lab], sign * num[ev]], axis=1).dropna()
                rho, pv = stats.spearmanr(d.iloc[:, 0], d.iloc[:, 1])
                rows.append({"issuer": issuer, "text_emphasis": lab,
                             "compared_with": ev if sign > 0 else f"-{ev}",
                             "n": len(d), "rho": round(float(rho), 3),
                             "p": round(float(pv), 4)})
    return pd.DataFrame(rows)


def issuer_text_agreement(emph: pd.DataFrame | None = None) -> pd.DataFrame:
    """Do the issuers stress the same risks for the same country? Spearman between each
    pair of issuers' emphasis on a label, across the countries both describe."""
    from itertools import combinations
    from scipy import stats
    emph = load_emphasis() if emph is None else emph
    cols = [c for c in emph.columns if c.startswith("emph_")]
    w = emph[cols].unstack(level="issuer")
    rows = []
    for c in cols:
        for a, b in combinations(["canada", "us", "uk"], 2):
            d = w[c][[a, b]].dropna()
            rows.append({"label": c, "pair": f"{a}-{b}", "n": len(d),
                         "rho": round(float(stats.spearmanr(d[a], d[b])[0]), 3)})
    return pd.DataFrame(rows).pivot(index="label", columns="pair", values="rho")


def by_archetype(emph: pd.DataFrame | None = None) -> pd.DataFrame:
    """Mean emphasis share per issuer and archetype (Phase 6)."""
    emph = load_emphasis() if emph is None else emph
    num = numeric()
    e = emph.reset_index().join(num["archetype"], on="iso3").dropna(subset=["archetype"])
    cols = [c for c in emph.columns if c.startswith("emph_")]
    return e.groupby(["issuer", "archetype"])[cols].mean().round(3)


def kind_contrast(emph: pd.DataFrame | None = None, n_boot: int = 2000) -> pd.DataFrame:
    """Phase 6 found the ratings barely separate road-danger from violent-crime places.
    Does the text? Road and crime emphasis, road-danger minus violent-crime archetype,
    with a bootstrap 95% CI and Mann-Whitney p, per issuer."""
    from scipy import stats
    emph = load_emphasis() if emph is None else emph
    arch = numeric()["archetype"]
    rng = np.random.default_rng(CFG["seed"])
    road = arch.index[arch.str.startswith("Road danger", na=False)]
    crime = arch.index[arch.str.startswith("Violent crime", na=False)]
    rows = []
    for issuer, e in emph.groupby(level="issuer"):
        e = e.droplevel("issuer")
        for lab in ["emph_road_safety", "emph_crime"]:
            x = e[lab].reindex(road).dropna().to_numpy()
            y = e[lab].reindex(crime).dropna().to_numpy()
            boots = [rng.choice(x, len(x)).mean() - rng.choice(y, len(y)).mean()
                     for _ in range(n_boot)]
            lo, hi = np.percentile(boots, [2.5, 97.5])
            rows.append({"issuer": issuer, "label": lab, "n_road": len(x), "n_crime": len(y),
                         "mean_road_danger": round(float(x.mean()), 3),
                         "mean_violent_crime": round(float(y.mean()), 3),
                         "diff": round(float(x.mean() - y.mean()), 3),
                         "ci_low": round(float(lo), 3), "ci_high": round(float(hi), 3),
                         "mannwhitney_p": round(float(stats.mannwhitneyu(x, y).pvalue), 4)})
    return pd.DataFrame(rows)


def mismatches(emph: pd.DataFrame | None = None, top: int = 8) -> pd.DataFrame:
    """Where text and data diverge most, per issuer and risk. gap = percentile of the
    evidence minus percentile of the text emphasis (+ = the data shows more danger than
    the text conveys; - = the text stresses a risk the data barely shows)."""
    emph = load_emphasis() if emph is None else emph
    num = numeric()
    rows = []
    for issuer, e in emph.groupby(level="issuer"):
        e = e.droplevel("issuer")
        for lab, ev in [("emph_road_safety", "ind_road_deaths"),
                        ("emph_crime", "ind_homicide_log"),
                        ("emph_armed_conflict", "ind_conflict_total_log")]:
            d = pd.concat([e[lab], num[ev], num["name"]], axis=1, join="inner").dropna()
            gap = d[ev].rank(pct=True) - d[lab].rank(pct=True)
            for direction, idx in [("data > text", gap.nlargest(top).index),
                                   ("text > data", gap.nsmallest(top).index)]:
                rows += [{"issuer": issuer, "risk": lab.replace("emph_", ""),
                          "direction": direction, "iso3": iso, "name": d.at[iso, "name"],
                          "text_share": round(d.at[iso, lab], 3),
                          "evidence": round(d.at[iso, ev], 2), "gap": round(gap[iso], 2)}
                         for iso in idx]
    return pd.DataFrame(rows)


def _emph_frame(t: pd.DataFrame) -> pd.DataFrame:
    t = t.copy()
    t.columns = ["emph_" + c.replace(" ", "_") for c in t.columns]
    return t


def emphasis_variants(p: pd.DataFrame | None = None) -> dict[str, pd.DataFrame]:
    """The main emphasis and alternative constructions of it, each indexed (issuer, iso3)
    with emph_* columns: every threshold 0.1 lower / 0.1 higher; a word-weighted share
    (long chunks count more); 'mentioned at all' (any chunk tagged); only advisories with
    at least 3 chunks (short ones can only score 0, 1/2 or 1). Cached scores only."""
    p = pd.read_csv(PASSAGES, keep_default_na=False, na_values=[""]) if p is None else p
    s = tag_risk_factors(p["text"])
    grp = [p["issuer"], p["iso3"]]
    t = tagged(s)
    words = p.groupby(["issuer", "iso3"])["n_words"].sum()
    out = {
        "main": t.groupby(grp).mean(),
        "thresholds -0.1": tagged(s, -0.1).groupby(grp).mean(),
        "thresholds +0.1": tagged(s, +0.1).groupby(grp).mean(),
        "word-weighted share": t.mul(p["n_words"], axis=0).groupby(grp).sum().div(words, axis=0),
        "mentioned at all": t.groupby(grp).max(),
    }
    n = p.groupby(["issuer", "iso3"]).size()
    out["advisories with >= 3 chunks"] = out["main"][n.reindex(out["main"].index) >= 3]
    return {k: _emph_frame(v) for k, v in out.items()}


def robustness(p: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """How much do the results depend on how emphasis is built?

    1. stability: Spearman, per issuer and label, between the main emphasis and each
       variant (does the country ranking survive?).
    2. findings: text_vs_data re-run on each variant (does the text-vs-evidence rho hold?)."""
    from scipy import stats
    v = emphasis_variants(p)
    main = v["main"]
    rows, finds = [], []
    for name, e in v.items():
        tv = text_vs_data(e)
        tv.insert(0, "variant", name)
        finds.append(tv)
        if name in ("main", "advisories with >= 3 chunks"):   # a subset, not a rebuild
            continue
        for issuer in main.index.get_level_values(0).unique():
            for lab in main.columns:
                b = e.loc[issuer, lab]
                a = main.loc[issuer, lab].reindex(b.index)
                rows.append({"variant": name, "issuer": issuer, "label": lab,
                             "rho_with_main": round(float(stats.spearmanr(a, b)[0]), 3)})
    stab = pd.DataFrame(rows).pivot_table(index=["variant", "issuer"], columns="label",
                                          values="rho_with_main")
    finds = pd.concat(finds).pivot_table(index=["issuer", "text_emphasis", "compared_with"],
                                         columns="variant", values="rho")
    return stab, finds[list(v)]


def plot_text_vs_data(tv: pd.DataFrame) -> None:
    """Heatmap of text_vs_data(): rho per (emphasis, evidence) row and issuer."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    own = tv["compared_with"].isin(ISSUER_LEVEL.values())
    m = tv.assign(row=tv["text_emphasis"].str.replace("emph_", "") + "  vs  "
                  + tv["compared_with"].str.replace("ind_", "").where(~own, "own level"))
    m = m.pivot_table(index="row", columns="issuer", values="rho", sort=False)
    fig, ax = plt.subplots(figsize=(7, 0.38 * len(m) + 1))
    im = ax.imshow(m.values, cmap="RdBu_r", vmin=-0.8, vmax=0.8, aspect="auto")
    ax.set_xticks(range(m.shape[1]), m.columns)
    ax.set_yticks(range(m.shape[0]), m.index, fontsize=8)
    for r in range(m.shape[0]):
        for c in range(m.shape[1]):
            ax.text(c, r, f"{m.values[r, c]:.2f}", ha="center", va="center", fontsize=8)
    fig.colorbar(im, ax=ax, label="Spearman rho")
    ax.set_title("Text emphasis vs measured evidence and the issuer's own level")
    fig.tight_layout()
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "07_text_vs_data.png", dpi=130, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    # ~10 CPU-hours from scratch (BART-large); resumable, as every score is cached
    print(emphasis(progress=True).groupby(level="issuer").size())
