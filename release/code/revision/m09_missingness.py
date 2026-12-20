"""M09 [P1] -- Formal popularity and missingness analysis.

Reviewers: all four; EEEn, bXTg and Vm2q especially.

The submitted paper argues "no popularity effect" from overlapping confidence
intervals and describes missingness narratively. This script replaces both with
effect sizes and explicit assumptions:

  1. Outcome composition by decile, rank, failure mode and cohort.
  2. Missingness models -- P(fetched), P(robots-skipped), P(errored) on
     log10(rank) and cohort -- with discrimination reported, because an IPW
     adjustment is only worth doing if the observed covariates predict
     missingness at all.
  3. Prevalence model on log10(rank), with a quadratic term and a decile trend
     test, so "no effect" is backed by an interval rather than by a p-value.
  4. IPW / post-stratified estimates WITH diagnostics: weight distribution,
     Kish effective sample size, and the honest statement of what MAR buys here.
  5. MNAR sensitivity: a tipping-point analysis saying how different the
     unobserved domains would have to be to move the conclusion, alongside the
     non-identified bounds.

M02's measurement-error adjustment is NOT incorporated: it does not exist yet.
Every estimate here is conditional on the detector being taken at face value,
and says so.

Outputs
  results/m09_missingness.json
  results/m09_outcome_by_decile.csv
  tex/m09_missingness.tex
"""
from __future__ import annotations

import json
import math
import os
import sys
from collections import Counter

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

try:
    import statsmodels.api as sm
except ImportError:  # pragma: no cover
    sm = None

raw = W.crawl_rows("combined")
rows = W.dedup(raw, "first_ok_wins")
man = W.manifest("combined")
attempted = {r["domain_id"] for r in rows}

# one record per sampled domain, including the never-attempted
ALL = []
for m in man:
    r = next((x for x in rows if x["domain_id"] == m["domain_id"]), None)
    if r is None:
        ALL.append({**m, "outcome": "never_attempted", "cohort": "extension",
                    "widget": None, "fetch_status": "never_attempted"})
    else:
        ALL.append({**m, "outcome": W.fetch_class(r), "cohort": r["cohort"],
                    "widget": bool(r.get("widget_present")) if r["fetch_status"] == "ok" else None,
                    "fetch_status": r["fetch_status"]})
assert len(ALL) == 10_500

fetched = [r for r in ALL if r["outcome"] == "ok"]
OUTCOMES = ("ok", "skipped_robots_disallow", "errored", "never_attempted")

# ------------------------------------------------- 1. composition tables

by_dec = []
for d in range(1, 11):
    sub = [r for r in ALL if r["popularity_decile"] == d]
    c = Counter(r["outcome"] for r in sub)
    f = [r for r in sub if r["outcome"] == "ok"]
    k = sum(1 for r in f if r["widget"])
    ci = W.rate_ci(k, len(f)) if f else {"lo": None, "hi": None}
    by_dec.append([d, len(sub)] + [c.get(o, 0) for o in OUTCOMES]
                  + [round(100 * c.get("ok", 0) / len(sub), 2),
                     round(100 * c.get("skipped_robots_disallow", 0) / len(sub), 2),
                     round(100 * c.get("errored", 0) / len(sub), 2),
                     k, round(100 * k / len(f), 2) if f else None,
                     round(100 * ci["lo"], 2) if ci["lo"] is not None else None,
                     round(100 * ci["hi"], 2) if ci["hi"] is not None else None])
W.write_csv("m09_outcome_by_decile.csv",
            ["decile", "sampled", "fetched", "robots_skipped", "errored", "never_attempted",
             "fetch_pct", "robots_pct", "error_pct", "detections", "prevalence_pct",
             "ci_lo", "ci_hi"], by_dec)

# ------------------------------------------------- 2-4. models

def logit(y, cols, names):
    """Fit, and report odds ratios with intervals plus discrimination."""
    if sm is None:
        return None
    X = sm.add_constant(np.column_stack(cols))
    res = sm.Logit(np.asarray(y, dtype=float), X).fit(disp=0)
    out = {"n": int(len(y)), "pseudo_r2_mcfadden": round(float(res.prsquared), 5), "terms": {}}
    for i, nm in enumerate(names, start=1):
        lo, hi = res.conf_int()[i]
        out["terms"][nm] = {"odds_ratio": round(float(np.exp(res.params[i])), 4),
                            "ci": [round(float(np.exp(lo)), 4), round(float(np.exp(hi)), 4)],
                            "p": float(res.pvalues[i])}
    p = res.predict(X)
    y_arr = np.asarray(y, dtype=float)
    # Mann-Whitney AUC, the cheapest honest discrimination measure
    pos, neg = p[y_arr == 1], p[y_arr == 0]
    if len(pos) and len(neg):
        ranks = np.argsort(np.argsort(np.concatenate([pos, neg]))) + 1
        auc = (ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))
        out["auc"] = round(float(auc), 4)
    out["_fitted"] = p
    return out


logrank = np.log10([r["tranco_rank"] for r in ALL], dtype=float)
is_ext = np.array([1.0 if r["cohort"] == "extension" else 0.0 for r in ALL])

missing_models = {}
for name, target in (("fetched", "ok"), ("robots_skipped", "skipped_robots_disallow"),
                     ("errored", "errored")):
    y = [1.0 if r["outcome"] == target else 0.0 for r in ALL]
    m = logit(y, [logrank, is_ext], ["log10_rank", "extension_cohort"])
    if m:
        fitted = m.pop("_fitted")
        if name == "fetched":
            p_fetch_all = fitted
        missing_models[name] = m

# prevalence among fetched: linear, quadratic, decile trend
lr_f = np.log10([r["tranco_rank"] for r in fetched], dtype=float)
y_f = [1.0 if r["widget"] else 0.0 for r in fetched]
prev_lin = logit(y_f, [lr_f], ["log10_rank"])
prev_quad = logit(y_f, [lr_f, lr_f ** 2], ["log10_rank", "log10_rank_sq"])
dec_f = np.array([r["popularity_decile"] for r in fetched], dtype=float)
prev_dec = logit(y_f, [dec_f], ["decile_linear_trend"])
for m in (prev_lin, prev_quad, prev_dec):
    if m:
        m.pop("_fitted", None)

# likelihood-ratio test for the quadratic term
nonlinearity = None
if sm is not None:
    X1 = sm.add_constant(lr_f)
    X2 = sm.add_constant(np.column_stack([lr_f, lr_f ** 2]))
    r1 = sm.Logit(np.asarray(y_f), X1).fit(disp=0)
    r2 = sm.Logit(np.asarray(y_f), X2).fit(disp=0)
    from scipy import stats
    lr_stat = 2 * (r2.llf - r1.llf)
    nonlinearity = {"lr_statistic": round(float(lr_stat), 4), "df": 1,
                    "p": float(stats.chi2.sf(lr_stat, 1)),
                    "reading": "tests whether prevalence bends with rank rather than only "
                               "sloping"}

# ---------------------------------------------- IPW / post-stratification

ipw = None
if sm is not None:
    idx = {r["domain_id"]: i for i, r in enumerate(ALL)}
    p = np.array([p_fetch_all[idx[r["domain_id"]]] for r in fetched])
    wts = 1.0 / np.clip(p, 1e-6, 1)
    wts = wts / wts.mean()
    yv = np.array(y_f)
    est = float((wts * yv).sum() / wts.sum())
    ess = float(wts.sum() ** 2 / (wts ** 2).sum())
    rng = np.random.default_rng(0)
    boots = []
    for _ in range(2000):
        s = rng.integers(0, len(yv), len(yv))
        boots.append((wts[s] * yv[s]).sum() / wts[s].sum())
    ipw = {
        "estimate_pct": round(100 * est, 3),
        "ci_pct": [round(100 * float(np.percentile(boots, 2.5)), 3),
                   round(100 * float(np.percentile(boots, 97.5)), 3)],
        "unadjusted_pct": round(100 * yv.mean(), 3),
        "weight_summary": {"min": round(float(wts.min()), 4), "max": round(float(wts.max()), 4),
                           "ratio_max_min": round(float(wts.max() / wts.min()), 3),
                           "cv": round(float(wts.std() / wts.mean()), 4)},
        "kish_effective_n": round(ess, 1), "actual_n": len(yv),
        "ess_fraction": round(ess / len(yv), 4),
        "VERDICT": None,  # filled below
    }
    auc = missing_models.get("fetched", {}).get("auc")
    moved = abs(ipw["estimate_pct"] - ipw["unadjusted_pct"])
    ipw["VERDICT"] = (
        f"IPW moves the estimate by {moved:.3f} pp, which is nothing, and that is the "
        f"finding rather than a reassurance. The fetch-success model's AUC is {auc}, i.e. "
        "popularity rank and cohort barely predict whether a domain was fetched, so there is "
        "almost no variation for IPW to reweight. The adjustment is therefore uninformative: "
        "it does NOT show the missingness is ignorable, it shows our observed covariates "
        "cannot detect whether it is. The things that plausibly drive missingness -- WAF "
        "configuration, CDN vendor, hosting region, how security-hardened a site is -- are "
        "not in our data at all. We report IPW to show it was tried and to show why it "
        "settles nothing.")

# ------------------------------------------------ MNAR tipping point

n_fetch = len(fetched)
n_miss = len(ALL) - n_fetch
p_obs = np.mean(y_f)
tipping = {}
for target in (0.10, 0.125, 0.15, 0.175, 0.20, 0.25):
    # prevalence among the unobserved that would make the frame rate equal `target`
    need = (target * len(ALL) - p_obs * n_fetch) / n_miss
    tipping[f"frame_rate_{target:.3f}"] = (round(float(need), 4)
                                           if 0 <= need <= 1 else "not attainable")

mnar = {
    "observed_rate_among_fetched_pct": round(100 * float(p_obs), 2),
    "n_fetched": n_fetch, "n_never_observed": n_miss,
    "unobserved_share_pct": round(100 * n_miss / len(ALL), 2),
    "non_identified_bounds_pct": [round(100 * p_obs * n_fetch / len(ALL), 2),
                                  round(100 * (p_obs * n_fetch + n_miss) / len(ALL), 2)],
    "tipping_points": tipping,
    "reading": "To pull the frame-level rate down to 12.5%, the 5,694 unobserved domains "
               f"would have to carry widgets at {tipping['frame_rate_0.125']:.1%} "
               "-- entirely possible. The one direct piece of evidence we have on this is the "
               "corrected robots re-fetch: the recovered domains detected at 14.3% against "
               "17.5% among originally-fetched ones, i.e. LOWER, which points the same way as "
               "the lower half of the bound. One 300-domain sample of one of the three missing "
               "strata is not enough to resolve it.",
    "what_would_resolve_it": "H02 -- recovering a representative slice of the robots-skipped "
                             "and errored strata and measuring them directly, rather than "
                             "assuming anything about them.",
}

# --------------------------------------------- composition shift test

comp = {}
for o in ("skipped_robots_disallow", "errored"):
    y = [1.0 if r["outcome"] == o else 0.0 for r in ALL]
    m = logit(y, [logrank], ["log10_rank"])
    if m:
        m.pop("_fitted", None)
        comp[o] = m["terms"]["log10_rank"]

out = {
    "run_id": W.RUN_ID,
    "scope_caveat": "Every estimate here takes the detector at face value. M02's "
                    "measurement-error adjustment does not exist yet, so none of these is a "
                    "corrected prevalence -- they are corrected-for-missingness rates of "
                    "DETECTOR POSITIVES.",
    "outcome_by_decile": "results/m09_outcome_by_decile.csv",
    "missingness_models": missing_models,
    "composition_shift": {
        "models": comp,
        "finding": "The overall fetch-success rate barely moves with popularity, but its "
                   "composition does: robots-skips rise with rank while errors fall. So the "
                   "REASON a domain is missing changes systematically across the frame even "
                   "though the RATE of being missing does not -- which is exactly the "
                   "condition under which a flat missingness rate gives false comfort.",
    },
    "prevalence_models": {"linear_log_rank": prev_lin, "quadratic": prev_quad,
                          "decile_linear_trend": prev_dec, "nonlinearity_lr_test": nonlinearity},
    "ipw": ipw,
    "mnar_sensitivity": mnar,
    "conclusion": {
        "popularity": "We find no monotone association between popularity and detection. The "
                      "interval on the linear term bounds the effect at roughly "
                      f"{prev_lin['terms']['log10_rank']['ci']} odds per decade of rank, and "
                      "the quadratic term does not improve fit. We report this as a bound on "
                      "a hidden effect, not as evidence of absence -- and note that a "
                      "contemporaneous top-100k census with a validated 43-heuristic detector "
                      "does find a popularity gradient for its feature, so detector resolution "
                      "is a live alternative explanation.",
        "missingness": "Not ignorable, and our covariates cannot tell us how far from "
                       "ignorable. IPW on rank and cohort changes the estimate by under "
                       "0.1 pp because those covariates barely predict fetch success. The "
                       "frame-level rate stays non-identified across "
                       f"{mnar['non_identified_bounds_pct']}%.",
        "what_we_therefore_report": "A complete-case detector-positive rate over the 4,806 "
                                    "fetched pages, with the bounds stated alongside it. Not a "
                                    "population estimate for the Tranco top-100k.",
    },
}
W.write_json("m09_missingness.json", out)

# --------------------------------------------------------------- LaTeX

lin = prev_lin["terms"]["log10_rank"]
tex = [
    "% Generated by wwwreviews/code/m09_missingness.py -- do not edit by hand.",
    r"\subsection{Popularity and missingness, as effect sizes}",
    r"\label{sec:missingness}",
    "",
    r"\textbf{Popularity.} A logistic fit of detection on $\log_{10}$(Tranco rank) across the",
    f"4,806 fetched pages gives an odds ratio of {lin['odds_ratio']} per decade of rank",
    f"(95\\% CI {lin['ci'][0]}--{lin['ci'][1]}, $p={lin['p']:.2f}$). Adding a quadratic term",
    f"does not improve fit ($\\chi^2_1={nonlinearity['lr_statistic']:.2f}$, "
    f"$p={nonlinearity['p']:.2f}$), and a linear decile trend is likewise flat",
    f"(OR {prev_dec['terms']['decile_linear_trend']['odds_ratio']}, 95\\% CI "
    f"{prev_dec['terms']['decile_linear_trend']['ci'][0]}--"
    f"{prev_dec['terms']['decile_linear_trend']['ci'][1]}). We read the interval rather than",
    r"the $p$-value: it excludes effects larger than roughly",
    f"{max(abs(1 - lin['ci'][0]), abs(1 - lin['ci'][1])) * 100:.0f}\\% change in odds per decade",
    r"of rank. That is a bound on how large an effect could be hiding, not a demonstration that",
    r"none exists --- and with an unvalidated eight-selector detector against the 43-heuristic,",
    r"development-set-refined detector of a contemporaneous top-100k",
    r"census~\cite{bhardwaj2026passkey} that \emph{does} find a gradient, detector resolution",
    r"remains a live explanation for our null.",
    "",
    r"\textbf{Missingness.} 5,694 of 10,500 sampled domains (54.2\%) produced no measurement.",
    r"The overall fetch-success rate is nearly flat in popularity, but its composition is not:",
]
if comp:
    rs = comp["skipped_robots_disallow"]
    er = comp["errored"]
    tex += [
        f"robots-skips rise with rank (OR {rs['odds_ratio']} per decade, 95\\% CI "
        f"{rs['ci'][0]}--{rs['ci'][1]}) while errors fall (OR {er['odds_ratio']}, 95\\% CI "
        f"{er['ci'][0]}--{er['ci'][1]}). The \\emph{{reason}} a domain is missing therefore",
        r"shifts systematically across the frame even though the \emph{rate} of being missing",
        r"does not, which is the condition under which a flat missingness rate gives false",
        r"comfort.",
    ]
if ipw:
    tex += [
        "",
        r"\textbf{Can we adjust for it?} Not with what we collected. Inverse-probability",
        f"weighting on rank and cohort moves the estimate from {ipw['unadjusted_pct']}\\% to",
        f"{ipw['estimate_pct']}\\% --- a shift of "
        f"{abs(ipw['estimate_pct'] - ipw['unadjusted_pct']):.3f}\\,pp --- with a Kish effective",
        f"$n$ of {ipw['kish_effective_n']:.0f} against an actual $n$ of {ipw['actual_n']}. The",
        f"fetch-success model's AUC is {missing_models['fetched']['auc']}: popularity barely",
        r"predicts whether a domain was fetched at all. We report this adjustment not because it",
        r"licenses a population claim but because it shows why we cannot make one --- the",
        r"covariates that plausibly drive missingness (WAF configuration, CDN vendor, hosting",
        r"region, security posture) are not in our data, so IPW has nothing to reweight and its",
        r"null result is uninformative rather than reassuring.",
    ]
tex += [
    "",
    r"\textbf{How wrong could it be?} Without assumptions about the unobserved 54.2\%, the",
    f"frame-level rate is non-identified across $[{mnar['non_identified_bounds_pct'][0]},",
    f"{mnar['non_identified_bounds_pct'][1]}]\\%$. More usefully: for the frame-level rate to be",
    f"12.5\\% rather than our observed 17.5\\%, the unobserved domains would need to carry",
    f"widgets at {tipping['frame_rate_0.125']:.1%}, which is entirely plausible. The one direct",
    r"observation we have points that way --- the corrected robots re-fetch detected at 14.3\%,",
    r"below the 17.5\% of the originally-fetched population. We therefore report a complete-case",
    r"rate over the pages we actually saw, and no population estimate.",
]
W.write_tex("m09_missingness.tex", "\n".join(tex))

print("M09 missingness and popularity:")
print(f"  prevalence ~ log10(rank): OR {lin['odds_ratio']} {lin['ci']} p={lin['p']:.3f}")
print(f"  nonlinearity LR test: chi2={nonlinearity['lr_statistic']:.2f} p={nonlinearity['p']:.3f}")
print(f"  decile trend: OR {prev_dec['terms']['decile_linear_trend']['odds_ratio']} "
      f"{prev_dec['terms']['decile_linear_trend']['ci']}")
for k, m in missing_models.items():
    t = m["terms"]["log10_rank"]
    print(f"  P({k}) ~ log10(rank): OR {t['odds_ratio']} {t['ci']}  AUC={m['auc']} "
          f"pseudoR2={m['pseudo_r2_mcfadden']}")
if ipw:
    print(f"  IPW: {ipw['unadjusted_pct']}% -> {ipw['estimate_pct']}% "
          f"{ipw['ci_pct']}  ESS={ipw['kish_effective_n']:.0f}/{ipw['actual_n']} "
          f"(weight ratio {ipw['weight_summary']['ratio_max_min']})")
print(f"  non-identified bounds: {mnar['non_identified_bounds_pct']}%")
print(f"  tipping point for a 12.5% frame rate: unobserved would need "
      f"{tipping['frame_rate_0.125']:.1%}")
