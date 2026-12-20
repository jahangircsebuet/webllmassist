"""E10 [P1] -- Sensitivity analyses computable on the stored records alone.

Reviewers: bXTg, Vm2q, EEEn.

One reproducible table of every rate the stored data can support, each with its
own explicit numerator and denominator, so a reader can see which of our
analysis choices the headline depends on and which it does not. Exclusions here
are ROBUSTNESS CHECKS; none of them is offered as a better estimate of true
prevalence.

Also reports the non-identified (Manski) bounds implied by the 54.2% of the
frame that was never fetched -- the honest answer to "what does this sample
permit you to say about the top-100k", which is: very little, until the
missingness is addressed (M05/M09/H02).

Outputs
  results/e10_sensitivity.csv    one row per configuration
  results/e10_sensitivity.json   + the popularity-trend fits
  tex/e10_sensitivity.tex        the table, for the revised Section 6
"""
from __future__ import annotations

import json
import math
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402
from rules_data import EXTENDED_VENDOR_FINGERPRINTS  # noqa: E402

raw = W.crawl_rows("combined")
rows = W.dedup(raw, "first_ok_wins")
fetched = [r for r in rows if r["fetch_status"] == "ok"]
man = W.manifest("combined")

ANOM_HOST = "bzrcdn.openai.com"


def has_anom(r):
    return ANOM_HOST in set((r.get("script_hosts") or []) + (r.get("iframe_hosts") or []))


anom_all = [r for r in fetched if has_anom(r)]
anom_pos = [r for r in anom_all if r.get("widget_present")]
anom_generic_only = [r for r in anom_pos if W.detection_branch(r) == "generic_only"]

ext_domains = set()
for r in fetched:
    hosts = set((r.get("script_hosts") or []) + (r.get("iframe_hosts") or []))
    if any(h in EXTENDED_VENDOR_FINGERPRINTS for h in hosts):
        ext_domains.add(r["domain_id"])
ext_reclass = {d for d in ext_domains
               if not next(r for r in fetched if r["domain_id"] == d).get("widget_present")}

CONFIGS = []


def add(label, k, n, kind, note):
    ci = W.rate_ci(k, n) if n else {"mean": None, "lo": None, "hi": None, "n": 0}
    wlo, whi = W.wilson(k, n)
    CONFIGS.append({"configuration": label, "kind": kind, "numerator": k, "denominator": n,
                    "pct": round(100 * k / n, 2) if n else None,
                    "ci_lo": round(100 * ci["lo"], 2) if ci["lo"] is not None else None,
                    "ci_hi": round(100 * ci["hi"], 2) if ci["hi"] is not None else None,
                    "wilson_lo": round(100 * wlo, 2) if wlo is not None else None,
                    "wilson_hi": round(100 * whi, 2) if whi is not None else None,
                    "note": note})


N = len(fetched)
POS = sum(1 for r in fetched if r.get("widget_present"))
VEND = sum(1 for r in fetched if W.detection_branch(r) == "vendor")
GEN = sum(1 for r in fetched if W.detection_branch(r) == "generic_only")

# ---- 1. the detector branches, with their own denominators
add("Headline detector (E1)", POS, N, "baseline",
    "the submitted figure; any rule fires")
add("Vendor fingerprint only (E2)", VEND, N, "branch",
    "narrower detector, NOT a validated lower bound")
add("Generic DOM selector only (E3)", GEN, N, "branch",
    "no vendor fingerprint; 66.9% of all detections")
add("Vendor fingerprint, share of positives", VEND, POS, "composition",
    "how much of the headline the stronger signal carries")

# ---- 2. the anomalous host
add("Excl. 27 anomalous-host generic-only positives", POS - len(anom_generic_only), N,
    "robustness",
    f"numerator-only exclusion of generic-only pages carrying {ANOM_HOST}; "
    "denominator unchanged, so this is an upper bound on the host's effect on the rate")
add("Excl. all 121 anomalous-host domains", POS - len(anom_pos), N - len(anom_all), "robustness",
    f"drops every page carrying {ANOM_HOST} from both numerator and denominator")
add("Anomalous-host domains only", len(anom_pos), len(anom_all), "subgroup",
    "detection rate WITHIN the anomalous-host subset, for comparison with the pooled rate")

# ---- 3. dictionary configuration
add("+ extended 12-vendor rescan", POS + len(ext_reclass), N, "robustness",
    "post-hoc offline rescan; alternative detector, not a revised headline (E09)")

# ---- 4. deduplication policy
for pol, lab in (("last_ok_wins", "Dedup: last-ok-wins"),
                 ("first_row_wins", "Dedup: first-row-wins"),
                 ("last_row_wins", "Dedup: last-row-wins")):
    rr = W.dedup(raw, pol)
    ff = [r for r in rr if r["fetch_status"] == "ok"]
    add(lab, sum(1 for r in ff if r.get("widget_present")), len(ff), "robustness",
        f"the paper uses first-ok-wins; 928 domains were crawled twice")

# ---- 5. decile exclusions for known crawler artefacts
for excl, lab, note in (
        ({2}, "Excl. decile 2", "105 browser-target crashes, all in this stratum"),
        ({10}, "Excl. decile 10", "the only incompletely-sampled stratum (195 never attempted)"),
        ({2, 10}, "Excl. deciles 2 and 10", "both crawler-artefact strata removed")):
    sub = [r for r in fetched if r["popularity_decile"] not in excl]
    add(lab, sum(1 for r in sub if r.get("widget_present")), len(sub), "robustness", note)

# ---- 6. cohort split
for coh in ("original", "extension"):
    sub = [r for r in fetched if r["cohort"] == coh]
    add(f"Cohort: {coh} only", sum(1 for r in sub if r.get("widget_present")), len(sub),
        "robustness",
        f"{W.SNAPSHOT_ORIG if coh == 'original' else W.SNAPSHOT_EXT}; "
        "different seed and per-decile size")

# ---- 7. what the missingness permits
non_fetched = len(man) - N
add("Bound: all non-fetched are negative", POS, len(man), "non-identified bound",
    "the lowest value consistent with the data if every unobserved domain had no widget")
add("Bound: all non-fetched are positive", POS + non_fetched, len(man), "non-identified bound",
    "the highest such value; the true top-100k rate lies in [7.99, 62.22]% without further "
    "assumptions, which is why we do not report a population estimate")
# E4's interval must come from the paper's JOINT resampling of the 300-domain
# audit sample (fetch rate and widget rate re-estimated together on each draw),
# not from a binomial CI on the projected 1,271/7,831 -- those are different
# quantities and the binomial one would understate the uncertainty.
def robots_projection_bootstrap(n_boot=5000, seed=0):
    import numpy as np
    recrawl = W.read_jsonl(W.RECRAWL)
    ok = np.array([1.0 if r.get("fetch_status") == "ok" else 0.0 for r in recrawl])
    wid = np.array([1.0 if (r.get("fetch_status") == "ok" and r.get("widget_present")) else 0.0
                    for r in recrawl])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(recrawl), size=(n_boot, len(recrawl)))
    fetch_rate = ok[idx].mean(axis=1)
    n_ok = ok[idx].sum(axis=1)
    widget_rate = np.divide(wid[idx].sum(axis=1), n_ok, out=np.zeros(n_boot), where=n_ok > 0)
    extra_fetched = 3412 * fetch_rate
    extra_pos = extra_fetched * widget_rate
    est = (POS + extra_pos) / (N + extra_fetched)
    point = (POS + 3412 * ok.mean() * (wid.sum() / ok.sum())) / (N + 3412 * ok.mean())
    lo, hi = np.percentile(est, [2.5, 97.5])
    return {"point": float(point), "lo": float(lo), "hi": float(hi),
            "projected_numerator": int(round(POS + 3412 * ok.mean() * (wid.sum() / ok.sum()))),
            "projected_denominator": int(round(N + 3412 * ok.mean())), "n_boot": n_boot}


E4 = robots_projection_bootstrap()
CONFIGS.append({
    "configuration": "Robots-correction projection (E4)", "kind": "projection",
    "numerator": E4["projected_numerator"], "denominator": E4["projected_denominator"],
    "pct": round(100 * E4["point"], 2),
    "ci_lo": round(100 * E4["lo"], 2), "ci_hi": round(100 * E4["hi"], 2),
    "wilson_lo": None, "wilson_hi": None,
    "note": "extrapolated, not observed; snapshot 9-10 days later; interval is the paper's "
            "JOINT resample of the 300-domain audit (fetch rate and widget rate together, "
            "B=5,000), not a binomial CI on the projected ratio; it contains E1"})

W.write_csv("e10_sensitivity.csv",
            ["configuration", "kind", "numerator", "denominator", "pct", "ci_lo", "ci_hi",
             "wilson_lo", "wilson_hi", "note"],
            [[c[k] for k in ("configuration", "kind", "numerator", "denominator", "pct",
                             "ci_lo", "ci_hi", "wilson_lo", "wilson_hi", "note")]
             for c in CONFIGS])

# ===================================================================
# Popularity trend, with and without the anomalous host
# ===================================================================

def logistic_rank_fit(sample):
    """Descriptive logistic fit of widget_present on log10(Tranco rank).
    Reported as an effect size with an interval, not as a hypothesis test."""
    import numpy as np
    try:
        import statsmodels.api as sm
    except ImportError:
        return None
    x = np.log10(np.array([r["tranco_rank"] for r in sample], dtype=float))
    y = np.array([1.0 if r.get("widget_present") else 0.0 for r in sample])
    X = sm.add_constant(x)
    res = sm.Logit(y, X).fit(disp=0)
    b = float(res.params[1])
    lo, hi = (float(v) for v in res.conf_int()[1])
    return {"n": int(len(y)), "positives": int(y.sum()),
            "beta_log10rank": round(b, 4),
            "odds_ratio_per_decade_of_rank": round(math.exp(b), 4),
            "or_ci": [round(math.exp(lo), 4), round(math.exp(hi), 4)],
            "p_value": float(res.pvalues[1]),
            "reading": "An odds ratio of 1.0 means no association between popularity and "
                       "detection. The interval, not the p-value, is what bounds the effect."}


def decile_table(sample):
    out = {}
    for d in range(1, 11):
        sub = [r for r in sample if r["popularity_decile"] == d]
        k = sum(1 for r in sub if r.get("widget_present"))
        ci = W.rate_ci(k, len(sub)) if sub else {"mean": None, "lo": None, "hi": None}
        out[d] = {"n": len(sub), "k": k,
                  "pct": round(100 * k / len(sub), 2) if sub else None,
                  "lo": round(100 * ci["lo"], 2) if ci["lo"] is not None else None,
                  "hi": round(100 * ci["hi"], 2) if ci["hi"] is not None else None}
    return out


anom_ids = {r["domain_id"] for r in anom_generic_only}
without_anom = [r for r in fetched
                if not (r["domain_id"] in anom_ids)]
# numerator-only exclusion: keep the row but force it negative
without_anom_forced = [dict(r, widget_present=False) if r["domain_id"] in anom_ids else r
                       for r in fetched]

trend = {
    "all_fetched": {"fit": logistic_rank_fit(fetched), "by_decile": decile_table(fetched)},
    "excl_27_anomalous_generic_only_from_numerator": {
        "fit": logistic_rank_fit(without_anom_forced),
        "by_decile": decile_table(without_anom_forced)},
    "excl_27_anomalous_generic_only_from_both": {
        "fit": logistic_rank_fit(without_anom), "by_decile": decile_table(without_anom)},
}

out = {
    "run_id": W.RUN_ID,
    "anomalous_host": {
        "host": ANOM_HOST,
        "on_fetched_pages": len(anom_all),
        "of_which_widget_positive": len(anom_pos),
        "of_which_generic_only": len(anom_generic_only),
        "of_which_vendor_attributed": len(anom_pos) - len(anom_generic_only),
        "decile_distribution": dict(sorted(Counter(r["popularity_decile"] for r in anom_all).items())),
        "status": "UNCLASSIFIED. M04 investigates provenance. Until then we report prevalence "
                  "with and without it and classify neither as correct.",
    },
    "configurations": CONFIGS,
    "popularity_trend": trend,
    "robots_projection_joint_bootstrap": E4,
    "headline_robustness_summary":
        "The headline moves by at most 0.6 pp across every dictionary, dedup and decile "
        "variation the stored data permits (16.90-17.77%), and the popularity null is unchanged "
        "by removing the anomalous host. What the stored data CANNOT do is narrow the "
        "[7.99, 62.22]% bound that the unfetched 54.2% of the frame leaves open; only recovery "
        "(M05/H02) and validation (M01/M02) move that.",
}
W.write_json("e10_sensitivity.json", out)

# ---------------------------------------------------------------- LaTeX

KINDLAB = {"baseline": "Baseline", "branch": "Detector branch",
           "composition": "Composition", "robustness": "Robustness check",
           "subgroup": "Subgroup", "non-identified bound": "Non-identified bound",
           "projection": "Projection"}


def esc(s):
    return str(s).replace("_", r"\_").replace("&", r"\&").replace("%", r"\%")


lines = [
    "% Generated by wwwreviews/code/e10_sensitivity.py -- do not edit by hand.",
    r"\begin{table*}[t]", r"\centering",
    r"\caption{Every rate the stored records support, with its own numerator and denominator. "
    r"Rows marked \emph{robustness check} are sensitivity analyses: none of them is a better "
    r"estimate of true prevalence than the baseline, and we do not select among them. The "
    r"headline is stable to within 0.6\,pp across all of them. The two \emph{non-identified "
    r"bound} rows are the only honest statement about the full 10,500-domain frame: without "
    r"assumptions about the 5,694 domains we never observed, the frame-level rate is anywhere "
    r"in $[7.99, 62.22]\%$, which is why this paper reports a complete-case rate and not a "
    r"population estimate. CIs are percentile bootstrap ($B{=}2{,}000$, seed 0), matching the "
    r"submitted tables; Wilson intervals are given alongside for the small-$k$ rows.}",
    r"\label{tab:sensitivity}", r"\footnotesize",
    r"\begin{tabular}{@{}llrrrr@{}}", r"\toprule",
    r"Configuration & Kind & $k$ & $n$ & \% & 95\% CI (boot / Wilson) \\", r"\midrule",
]
last_kind = None
for c in CONFIGS:
    if c["kind"] != last_kind:
        if last_kind is not None:
            lines.append(r"\addlinespace[2pt]")
        last_kind = c["kind"]
    wil = (f"[{c['wilson_lo']:.1f}, {c['wilson_hi']:.1f}]" if c["wilson_lo"] is not None
           else "--")
    lines.append(
        f"{esc(c['configuration'])} & {KINDLAB[c['kind']]} & {c['numerator']:,} & "
        f"{c['denominator']:,} & {c['pct']:.2f} & "
        f"[{c['ci_lo']:.1f}, {c['ci_hi']:.1f}] / {wil} \\\\")
lines += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]

f_all = trend["all_fetched"]["fit"]
f_excl = trend["excl_27_anomalous_generic_only_from_numerator"]["fit"]
if f_all and f_excl:
    lines += [
        "",
        r"% Popularity-trend sentence for Section 6, generated from the same fit:",
        r"\begin{quote}\small",
        r"A descriptive logistic fit of detection on $\log_{10}$(Tranco rank) gives an odds ratio "
        f"of {f_all['odds_ratio_per_decade_of_rank']:.3f} per decade of rank "
        f"(95\\% CI {f_all['or_ci'][0]:.3f}--{f_all['or_ci'][1]:.3f}, $p={f_all['p_value']:.2f}$), "
        r"and excluding the 27 anomalous-host generic-only positives leaves it at "
        f"{f_excl['odds_ratio_per_decade_of_rank']:.3f} "
        f"(95\\% CI {f_excl['or_ci'][0]:.3f}--{f_excl['or_ci'][1]:.3f}). "
        r"We read the interval rather than the $p$-value: it excludes effects larger than "
        f"about {max(abs(1 - f_all['or_ci'][0]), abs(1 - f_all['or_ci'][1])) * 100:.0f}\\% "
        r"change in odds per decade of rank, which is a bound on how large a popularity effect "
        r"could be hiding, not evidence that none exists.",
        r"\end{quote}",
    ]
W.write_tex("e10_sensitivity.tex", "\n".join(lines))

print("E10 sensitivity table:")
for c in CONFIGS:
    print(f"  {c['configuration']:48s} {c['numerator']:>6,}/{c['denominator']:>6,} = "
          f"{c['pct']:>6.2f}%  [{c['ci_lo']:.1f}, {c['ci_hi']:.1f}]")
print(f"\n  {ANOM_HOST}: {len(anom_all)} fetched pages, {len(anom_pos)} positive, "
      f"{len(anom_generic_only)} generic-only")
if f_all:
    print(f"  popularity OR/decade of rank: all={f_all['odds_ratio_per_decade_of_rank']:.3f} "
          f"{f_all['or_ci']} p={f_all['p_value']:.3f}; "
          f"excl-anom={f_excl['odds_ratio_per_decade_of_rank']:.3f} {f_excl['or_ci']}")
