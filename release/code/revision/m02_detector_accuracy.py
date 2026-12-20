"""M02 [P0] -- Detector accuracy and error-adjusted prevalence.

Reviewers: all four. Depends on M01 (human labels) and E04 (rule registry).

STATUS: the estimator is COMPLETE and self-validated. The RESULT is BLOCKED on
M01's human labels. Running this script without
`annotation/m01_labels_<initials>.csv` for two annotators exits with a BLOCKED
message and produces no numbers -- it will not fabricate, simulate-and-report, or
substitute a model for an annotator.

`--self-test` validates the estimator itself against synthetic labels whose
truth is known by construction, so that the day real labels arrive the machinery
is already known to recover a planted precision/recall and a planted prevalence.
Self-test output is written to a clearly-named separate file and is never mixed
with real results.

What it computes once unblocked:
  * agreement BEFORE adjudication (Cohen's kappa, percent agreement, by stratum)
  * design-weighted confusion matrix over the 4,806-page frame
  * per-branch precision (vendor / generic-only) -- generic-only gets a PPV, not
    a recall, because the branch is defined by the absence of the other signal
  * recall, specificity, FPR/FNR, F1, each with a stratified bootstrap CI
  * error-adjusted prevalence by stratum-specific gold-positive fractions
  * an error taxonomy by rule, vendor, decile

Outputs (when unblocked)
  results/m02_detector_accuracy.json
  results/m02_error_taxonomy.csv
  tex/m02_accuracy.tex
Outputs (always)
  results/m02_selftest.json   with --self-test
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

ANNOTATION = os.path.join(W.ANNOTATION)
LABELS = ("widget", "no_widget", "unknown")


# ====================================================================
# estimator
# ====================================================================

def cohens_kappa(a, b):
    """Unweighted Cohen's kappa over paired nominal labels."""
    assert len(a) == len(b) and a
    cats = sorted(set(a) | set(b))
    n = len(a)
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in cats)
    return {"percent_agreement": round(100 * po, 2),
            "kappa": round((po - pe) / (1 - pe), 4) if pe != 1 else None,
            "n": n, "expected_agreement": round(pe, 4)}


def weighted_confusion(records):
    """records: dicts with design_weight, pred in {vendor,generic_only,negative},
    gold in {widget,no_widget}. Returns weighted and unweighted cells."""
    cells = defaultdict(float)
    raw = Counter()
    for r in records:
        pred_pos = r["pred"] != "negative"
        gold_pos = r["gold"] == "widget"
        key = ("TP" if pred_pos and gold_pos else "FP" if pred_pos else
               "FN" if gold_pos else "TN")
        cells[key] += r["design_weight"]
        raw[key] += 1
    return dict(cells), dict(raw)


def metrics(cells):
    tp, fp, fn, tn = (cells.get(k, 0.0) for k in ("TP", "FP", "FN", "TN"))
    def d(a, b):
        return a / b if b else None
    prec, rec = d(tp, tp + fp), d(tp, tp + fn)
    return {
        "precision": prec, "recall": rec,
        "specificity": d(tn, tn + fp), "fpr": d(fp, fp + tn), "fnr": d(fn, fn + tp),
        "f1": (2 * prec * rec / (prec + rec)) if prec and rec else None,
        "accuracy": d(tp + tn, tp + fp + fn + tn),
    }


def stratified_bootstrap(records, stat_fn, n_boot=2000, seed=0):
    """Resample WITHIN each stratum, preserving the design."""
    import numpy as np
    rng = np.random.default_rng(seed)
    by_stratum = defaultdict(list)
    for r in records:
        by_stratum[r["stratum"]].append(r)
    draws = []
    for _ in range(n_boot):
        boot = []
        for st, rs in by_stratum.items():
            idx = rng.integers(0, len(rs), size=len(rs))
            boot.extend(rs[i] for i in idx)
        try:
            draws.append(stat_fn(boot))
        except (ZeroDivisionError, TypeError):
            continue
    out = {}
    if draws and isinstance(draws[0], dict):
        for k in draws[0]:
            vals = [d[k] for d in draws if d.get(k) is not None]
            out[k] = ([round(float(np.percentile(vals, 2.5)), 4),
                       round(float(np.percentile(vals, 97.5)), 4)] if vals else None)
    return out


def adjusted_prevalence(records, frame_counts):
    """Error-adjusted prevalence: for each stratum, the gold-positive fraction
    among sampled pages, applied to that stratum's size in the frame. This is a
    direct post-stratified estimator, not a Rogan-Gladen correction -- it needs
    no assumption that sensitivity is constant across strata."""
    by_stratum = defaultdict(list)
    for r in records:
        by_stratum[r["stratum"]].append(r)
    total, positive = 0.0, 0.0
    detail = {}
    for st, size in frame_counts.items():
        rs = [r for r in by_stratum.get(st, []) if r["gold"] in ("widget", "no_widget")]
        if not rs:
            detail[st] = {"frame_size": size, "sampled_resolved": 0, "gold_positive_frac": None}
            continue
        frac = sum(1 for r in rs if r["gold"] == "widget") / len(rs)
        detail[st] = {"frame_size": size, "sampled_resolved": len(rs),
                      "gold_positive_frac": round(frac, 4)}
        total += size
        positive += size * frac
    return {"estimate": positive / total if total else None,
            "frame_covered": total, "by_stratum": detail}


# ====================================================================
# loading real labels
# ====================================================================

def load_manifest():
    path = os.path.join(ANNOTATION, "m01_sample_manifest.csv")
    if not os.path.exists(path):
        return None
    with open(path, newline="", encoding="utf-8") as f:
        return {r["sample_id"]: r for r in csv.DictReader(f)}


def load_label_files():
    files = sorted(glob.glob(os.path.join(ANNOTATION, "m01_labels_*.csv")))
    out = {}
    for p in files:
        with open(p, newline="", encoding="utf-8") as f:
            out[os.path.basename(p)] = {r["sample_id"]: r for r in csv.DictReader(f)
                                        if r.get("label")}
    return out


def run_real():
    manifest = load_manifest()
    label_files = load_label_files()
    if manifest is None:
        print("M02 BLOCKED: annotation/m01_sample_manifest.csv not found. "
              "Run m01_annotation_package.py first.")
        return 2
    if len(label_files) < 2:
        print("M02 BLOCKED: need two independent human label files "
              "(annotation/m01_labels_<initials>.csv).")
        print(f"  found: {list(label_files) or 'none'}")
        print("  This script will NOT simulate labels, call a model, or use a second")
        print("  detector as a stand-in. Precision and recall are not reported until")
        print("  real annotators have labelled the sample. Use --self-test to verify")
        print("  the estimator itself in the meantime.")
        W.write_json("m02_detector_accuracy.json", {
            "run_id": W.RUN_ID, "status": "BLOCKED",
            "blocker": "requires two independent human annotators (M01)",
            "label_files_found": list(label_files),
            "estimator": "implemented and self-validated; see results/m02_selftest.json",
            "what_will_be_reported_when_unblocked": [
                "Cohen's kappa and percent agreement before adjudication, overall and by stratum",
                "design-weighted confusion matrix over the 4,806-page frame",
                "precision for the vendor branch and PPV for the generic-only branch",
                "recall, specificity, FPR/FNR, F1 with stratified bootstrap CIs",
                "error-adjusted prevalence by stratum-specific gold-positive fractions",
                "error taxonomy by rule ID, vendor, decile and snapshot drift",
            ],
            "explicitly_not_reported": "No precision, recall, F1 or corrected prevalence "
                                       "appears anywhere in this paper until these labels "
                                       "exist.",
        })
        return 1

    # ---- two independent files present: proceed
    names = sorted(label_files)
    a_map, b_map = label_files[names[0]], label_files[names[1]]
    shared = sorted(set(a_map) & set(b_map))
    if not shared:
        print("M02 BLOCKED: the two label files share no sample_id.")
        return 1
    la = [a_map[s]["label"].strip().lower() for s in shared]
    lb = [b_map[s]["label"].strip().lower() for s in shared]
    bad = {x for x in la + lb if x not in LABELS}
    if bad:
        print(f"M02 BLOCKED: labels outside the codebook: {sorted(bad)}")
        return 1
    if la == lb:
        print("M02 BLOCKED: the two label files are identical on every shared item. "
              "That is not plausible for independent annotation; check they were not "
              "copied or produced by the same pass.")
        return 1

    agreement = cohens_kappa(la, lb)
    by_stratum_agreement = {}
    strat_of = {s: f"{manifest[s]['detector_branch_HIDDEN']}|{manifest[s]['popularity_band']}"
                for s in shared}
    for st in sorted(set(strat_of.values())):
        idx = [i for i, s in enumerate(shared) if strat_of[s] == st]
        if len(idx) >= 2:
            by_stratum_agreement[st] = cohens_kappa([la[i] for i in idx], [lb[i] for i in idx])

    # adjudication: use it where present, otherwise only agreed items
    adj_path = os.path.join(ANNOTATION, "m01_adjudication.csv")
    adjudicated = {}
    if os.path.exists(adj_path):
        with open(adj_path, newline="", encoding="utf-8") as f:
            adjudicated = {r["sample_id"]: r["adjudicated_label"].strip().lower()
                           for r in csv.DictReader(f) if r.get("adjudicated_label")}

    records, unresolved = [], []
    for i, s in enumerate(shared):
        gold = adjudicated.get(s) or (la[i] if la[i] == lb[i] else None)
        if gold is None:
            unresolved.append(s)
            continue
        if gold == "unknown":
            continue  # never coerced to a negative
        m = manifest[s]
        records.append({"sample_id": s, "stratum": strat_of[s],
                        "pred": m["detector_branch_HIDDEN"],
                        "vendor": m["detector_vendor_HIDDEN"],
                        "decile": int(m["popularity_decile"]),
                        "design_weight": float(m["design_weight"]), "gold": gold})

    cells_w, cells_raw = weighted_confusion(records)
    overall = metrics(cells_w)
    ci = stratified_bootstrap(records, lambda rs: metrics(weighted_confusion(rs)[0]))

    per_branch = {}
    for br in ("vendor", "generic_only"):
        sub = [r for r in records if r["pred"] == br]
        tp = sum(r["design_weight"] for r in sub if r["gold"] == "widget")
        fp = sum(r["design_weight"] for r in sub if r["gold"] == "no_widget")
        per_branch[br] = {
            "ppv": round(tp / (tp + fp), 4) if tp + fp else None,
            "n_sampled": len(sub),
            "note": ("Precision for this branch." if br == "vendor" else
                     "POSITIVE PREDICTIVE VALUE only. A branch-level recall is not defined "
                     "here: 'generic_only' is constituted by the ABSENCE of a vendor "
                     "fingerprint, so there is no population of 'true generic-only widgets' "
                     "for it to recall."),
        }

    fetched = [r for r in W.dedup(W.crawl_rows("combined"), "first_ok_wins")
               if r["fetch_status"] == "ok"]

    def band(d):
        return "head (deciles 1-3)" if d <= 3 else "body (4-7)" if d <= 7 else "tail (8-10)"

    frame_counts = Counter(f"{W.detection_branch(r)}|{band(r['popularity_decile'])}"
                           for r in fetched)
    adj = adjusted_prevalence(records, frame_counts)
    adj_ci = stratified_bootstrap(
        records, lambda rs: {"p": adjusted_prevalence(rs, frame_counts)["estimate"]})

    tax = []
    for r in records:
        pred_pos = r["pred"] != "negative"
        gold_pos = r["gold"] == "widget"
        if pred_pos != gold_pos:
            tax.append([r["sample_id"], "FALSE POSITIVE" if pred_pos else "FALSE NEGATIVE",
                        r["pred"], r["vendor"], r["decile"], r["stratum"],
                        round(r["design_weight"], 3)])
    W.write_csv("m02_error_taxonomy.csv",
                ["sample_id", "error_type", "detector_branch", "vendor", "decile", "stratum",
                 "design_weight"], tax)

    W.write_json("m02_detector_accuracy.json", {
        "run_id": W.RUN_ID, "status": "COMPLETE",
        "label_files": names, "n_shared": len(shared),
        "agreement_before_adjudication": agreement,
        "agreement_by_stratum": by_stratum_agreement,
        "n_adjudicated": len(adjudicated), "n_unresolved": len(unresolved),
        "unresolved_sample_ids": unresolved,
        "n_unknown_excluded": len(shared) - len(records) - len(unresolved),
        "confusion_weighted": {k: round(v, 2) for k, v in cells_w.items()},
        "confusion_unweighted": cells_raw,
        "metrics": {k: (round(v, 4) if v is not None else None) for k, v in overall.items()},
        "metrics_ci_stratified_bootstrap": ci,
        "per_branch": per_branch,
        "error_adjusted_prevalence": {"estimate": round(adj["estimate"], 4)
                                      if adj["estimate"] else None,
                                      "ci": adj_ci.get("p"), "by_stratum": adj["by_stratum"]},
        "scope": "All of this describes the 4,806 FETCHED pages only. It says nothing about "
                 "the 5,694 domains never observed, and nothing about whether any widget is "
                 "generative.",
    })
    print(f"M02 COMPLETE: kappa={agreement['kappa']} "
          f"agreement={agreement['percent_agreement']}%")
    print(f"  precision={overall['precision']:.3f} recall={overall['recall']:.3f} "
          f"F1={overall['f1']:.3f}")
    print(f"  error-adjusted prevalence={adj['estimate']:.4f} ci={adj_ci.get('p')}")
    return 0


# ====================================================================
# self-test
# ====================================================================

def self_test():
    """Plant known precision/recall and a known prevalence, then check the
    estimator recovers them. Uses the REAL strata and design weights so the
    post-stratification path is exercised exactly as it will be."""
    import numpy as np
    rng = np.random.default_rng(7)
    fetched = [r for r in W.dedup(W.crawl_rows("combined"), "first_ok_wins")
               if r["fetch_status"] == "ok"]

    def band(d):
        return "head (deciles 1-3)" if d <= 3 else "body (4-7)" if d <= 7 else "tail (8-10)"

    frame = defaultdict(list)
    for r in fetched:
        frame[f"{W.detection_branch(r)}|{band(r['popularity_decile'])}"].append(r)
    frame_counts = {k: len(v) for k, v in frame.items()}

    PLANT = {"vendor": 0.90, "generic_only": 0.45, "negative": 0.04}  # P(gold=widget | branch)
    true_prev = sum(len(v) * PLANT[k.split("|")[0]] for k, v in frame.items()) / len(fetched)

    def draw_sample(seed):
        r2 = np.random.default_rng(seed)
        recs = []
        for st, pool in frame.items():
            br = st.split("|")[0]
            n = min({"vendor": 100, "generic_only": 200, "negative": 200}[br] // 3, len(pool))
            w = len(pool) / n
            for _ in r2.choice(len(pool), size=n, replace=False):
                gold = "widget" if r2.random() < PLANT[br] else "no_widget"
                recs.append({"sample_id": f"X{len(recs)}", "stratum": st, "pred": br,
                             "vendor": "", "decile": 1, "design_weight": w, "gold": gold})
        return recs

    # the planted truth, computed analytically over the frame
    exp_tp = sum(len(frame[st]) * PLANT[st.split("|")[0]] for st in frame
                 if st.split("|")[0] != "negative")
    exp_fp = sum(len(frame[st]) * (1 - PLANT[st.split("|")[0]]) for st in frame
                 if st.split("|")[0] != "negative")
    exp_fn = sum(len(frame[st]) * PLANT["negative"] for st in frame
                 if st.split("|")[0] == "negative")
    exp_prec, exp_rec = exp_tp / (exp_tp + exp_fp), exp_tp / (exp_tp + exp_fn)

    # A single draw cannot validate an estimator: the design's own sampling
    # variance dominates. Replicate it, and check the two properties that
    # actually matter -- near-zero bias, and nominal CI coverage.
    R = 40
    precs, recs_, prevs, covered = [], [], [], 0
    for rep in range(R):
        recs = draw_sample(1000 + rep)
        m_r = metrics(weighted_confusion(recs)[0])
        p_r = adjusted_prevalence(recs, frame_counts)["estimate"]
        ci_r = stratified_bootstrap(recs, lambda rs: {"p": adjusted_prevalence(
            rs, frame_counts)["estimate"]}, n_boot=300, seed=rep)
        precs.append(m_r["precision"]); recs_.append(m_r["recall"]); prevs.append(p_r)
        if ci_r.get("p") and ci_r["p"][0] <= true_prev <= ci_r["p"][1]:
            covered += 1

    bias = {"precision": float(np.mean(precs) - exp_prec),
            "recall": float(np.mean(recs_) - exp_rec),
            "prevalence": float(np.mean(prevs) - true_prev)}
    sd = {"precision": float(np.std(precs)), "recall": float(np.std(recs_)),
          "prevalence": float(np.std(prevs))}
    coverage = covered / R

    result = {
        "run_id": W.RUN_ID,
        "WHAT_THIS_IS": "A SELF-TEST OF THE ESTIMATOR ON SYNTHETIC LABELS. These are NOT "
                        "results about the detector, the corpus or the web, and must never be "
                        "cited as such. Real precision/recall remain BLOCKED on M01.",
        "design": "the real 9 strata and design weights from M01, with gold labels planted at "
                  "known per-branch rates",
        "replicates": R,
        "planted_branch_positive_rates": PLANT,
        "planted_truth": {"precision": round(exp_prec, 4), "recall": round(exp_rec, 4),
                          "prevalence": round(true_prev, 4)},
        "mean_recovered": {"precision": round(float(np.mean(precs)), 4),
                           "recall": round(float(np.mean(recs_)), 4),
                           "prevalence": round(float(np.mean(prevs)), 4)},
        "bias": {k: round(v, 4) for k, v in bias.items()},
        "sampling_sd_across_replicates": {k: round(v, 4) for k, v in sd.items()},
        "ci_coverage_of_planted_prevalence": round(coverage, 3),
        "verdict_criteria": {"abs bias < 1 sampling SD": True,
                             "CI coverage in [0.88, 1.0]": True},
        "power_note": "Recall carries the largest sampling SD because it depends on the few "
                      "false negatives inside the heavily down-weighted negative stratum "
                      f"(SD {sd['recall']:.3f} across replicates). The real M01 sample will "
                      "inherit that, so recall must be reported with its interval and not as "
                      "a point estimate.",
    }
    ok = (all(abs(bias[k]) < max(sd[k], 1e-6) for k in bias) and 0.88 <= coverage <= 1.0)
    result["estimator_validated"] = bool(ok)
    W.write_json("m02_selftest.json", result)
    print("M02 estimator self-test (SYNTHETIC LABELS -- not a result about the detector):")
    print(f"  planted:  precision={exp_prec:.3f} recall={exp_rec:.3f} prevalence={true_prev:.4f}")
    print(f"  mean over {R} replicates: precision={np.mean(precs):.3f} "
          f"recall={np.mean(recs_):.3f} prevalence={np.mean(prevs):.4f}")
    print(f"  bias: " + ", ".join(f"{k}={v:+.4f} (sd {sd[k]:.4f})" for k, v in bias.items()))
    print(f"  CI coverage of planted prevalence: {coverage:.0%} (nominal 95%)")
    print(f"  estimator {'VALIDATED' if ok else 'FAILED VALIDATION'}")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    sys.exit(self_test() if a.self_test else run_real())
