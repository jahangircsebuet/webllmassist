"""E03 [P0] -- Disentangle the overloaded evidence labels into an explicit schema.

Reviewers: dTak, Vm2q, bXTg; EEEn (vendor-vs-site distinction).

The submitted artifacts use ONE letter namespace for two unrelated constructs:

  row-level  evidence_level in {D, E, F}   -- which DETECTOR BRANCH fired
  vendor-level evidence_level in {A,C,D,F,G} -- what the VENDOR DISCLOSES

so "D" means "a vendor hostname fingerprint matched this page" in one place
and "the vendor's marketing is AI-adjacent but non-committal" in another, and
"F" means "no signal found on this page" in one place and "the vendor
explicitly claims no AI" in the other. "E" exists only in the row namespace,
which is why Section 8's reference to "Level E" has no definition in the
vendor hierarchy -- reviewer dTak is right that it is undefined there.

This script defines schema v2 with three ORTHOGONAL fields, migrates every
crawl row into it, and asserts the migration is lossless with respect to the
submitted counts. Crucially, deployment_evidence is NEVER inherited from a
vendor's disclosure: in this study it is `unknown` for every row.

Outputs
  results/e03_schema_v2.json        machine-readable codebook + migration map
  results/e03_rows_v2.jsonl         all 10,305 attempted domains, re-coded
  results/e03_migration_map.csv     legacy label -> v2 fields, with counts
  results/e03_crosstab.csv          detection_evidence x vendor_disclosure
  tex/e03_codebook.tex              appendix codebook table
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

SCHEMA_VERSION = "webllmassist-evidence-schema/2.0"

# --------------------------------------------------------------- codebook

DETECTION_EVIDENCE = {
    "not_observed": "The landing page was never successfully fetched, so the detector never "
                    "ran. NOT a negative. Applies to robots-skipped, errored and "
                    "never-attempted domains.",
    "none": "Page fetched; neither a vendor hostname fingerprint nor a generic DOM selector "
            "matched. This is a PREDICTED negative from an unvalidated detector, not an "
            "observed absence of a chat widget.",
    "generic_dom_only": "Page fetched; at least one GENERIC_SELECTORS CSS selector matched and "
                        "no vendor hostname fingerprint did. The weakest positive evidence we "
                        "collect; it can fire on a human-staffed live-chat widget, a help "
                        "launcher, or a hidden/inactive element.",
    "vendor_fingerprint": "Page fetched; a hostname in the original 20-vendor dictionary "
                          "appeared in a script[src] or iframe[src] attribute. Evidence that a "
                          "vendor's resource is referenced, not that a chat UI is live.",
    "extended_vendor_fingerprint": "A hostname in the 12-vendor post-hoc extended dictionary "
                                   "matched during the offline rescan. Recorded separately "
                                   "because it was never part of the pipeline that produced the "
                                   "headline estimate.",
}

VENDOR_DISCLOSURE = {
    "not_applicable": "No vendor was attributed to this page, so there is no vendor to ask.",
    "model_family_named": "legacy A -- the vendor's own public materials name a specific model "
                          "family (GPT / Claude / Gemini / Llama).",
    "generative_claim": "legacy C -- the vendor says 'generative AI' / 'AI agent' without "
                        "naming a model family.",
    "non_committal": "legacy D -- AI-adjacent but non-committal vendor language. No vendor in "
                     "the registry currently sits here.",
    "no_ai_claim": "legacy F -- the vendor explicitly presents a rule-based product or makes no "
                   "generative-AI claim (Chatra).",
    "no_evidence_found": "legacy G -- no clear public vendor evidence was found. No vendor in "
                         "the registry currently sits here.",
}

DEPLOYMENT_EVIDENCE = {
    "unknown": "This study collected NO site-level evidence that the detected widget is "
               "running a generative-AI tier, is enabled for visitors, or is even a chat UI. "
               "Every row carries this value. It is never upgraded by the attributed vendor's "
               "disclosure level, and never downgraded to 'absent' by a non-detection.",
}

#: Legacy row-level letter -> v2. Only these three ever appear on a crawl row.
LEGACY_ROW_MAP = {
    "D": {"detection_evidence": "vendor_fingerprint",
          "legacy_meaning": "technical vendor fingerprint, no first-party verification"},
    "E": {"detection_evidence": "generic_dom_only",
          "legacy_meaning": "structural/behavioural DOM signal only (UNDEFINED in the "
                            "vendor hierarchy -- the source of the 'Level E' confusion)"},
    "F": {"detection_evidence": "none",
          "legacy_meaning": "no signal found; the submitted text calls this "
                            "'traditional/no-widget', which overstates it"},
    None: {"detection_evidence": "not_observed",
           "legacy_meaning": "field absent because the page was never fetched"},
}

#: Legacy vendor-level letter -> v2.
LEGACY_VENDOR_MAP = {
    "A": "model_family_named", "C": "generative_claim", "D": "non_committal",
    "F": "no_ai_claim", "G": "no_evidence_found",
}

COLLISIONS = [
    ("D", "row: vendor fingerprint matched", "vendor: AI-adjacent but non-committal",
     "same letter, unrelated constructs"),
    ("F", "row: no detector signal", "vendor: explicitly no generative-AI claim",
     "same letter, opposite polarity (one is 'we saw nothing', the other is "
     "'they say there is nothing')"),
    ("E", "row: generic DOM selector only", "vendor: no such level exists",
     "cited in Section 8 as a vendor level; it has no definition there"),
    ("A/C/G", "row: never used", "vendor: disclosure levels",
     "the summary JSON reports A and C as if they were row-level categories "
     "alongside E_generic_only and F_no_signal, mixing the two namespaces in one "
     "distribution"),
]

# ------------------------------------------------------------- migration

registry, _ = W.vendor_registry()
raw = W.crawl_rows("combined")
rows = W.dedup(raw, "first_ok_wins")
man = W.manifest("combined")
attempted = {r["domain_id"] for r in rows}

out_rows = []
legacy_counts = Counter()
for r in rows:
    legacy = r.get("evidence_level")  # None when the page was never fetched
    legacy_counts[legacy] += 1
    det = LEGACY_ROW_MAP[legacy]["detection_evidence"]
    vendor = r.get("provider_candidate")
    if vendor and vendor in registry:
        vd = LEGACY_VENDOR_MAP[registry[vendor]["evidence_level"]]
        vd_src = registry[vendor].get("source_url", "")
    else:
        vd, vd_src = "not_applicable", ""
    out_rows.append({
        "schema_version": SCHEMA_VERSION,
        "domain_id": r["domain_id"],
        "canonical_domain": r["canonical_domain"],
        "tranco_rank": r["tranco_rank"],
        "popularity_decile": r["popularity_decile"],
        "cohort": r["cohort"],
        "snapshot": W.SNAPSHOT_ORIG if r["cohort"] == "original" else W.SNAPSHOT_EXT,
        # --- field 1: what the detector observed on the page
        "detection_evidence": det,
        "detector_version": "02_detect_widgets.py@20-vendor-dict",
        # --- field 2: what the attributed vendor publicly discloses (about ITSELF)
        "vendor_attributed": vendor or None,
        "vendor_disclosure": vd,
        "vendor_disclosure_source": vd_src,
        "vendor_registry_version": "data/vendor_evidence.json@32-vendor",
        # --- field 3: what we know about THIS SITE's actual deployment
        "deployment_evidence": "unknown",
        # --- provenance
        "fetch_status": r["fetch_status"],
        "fetch_outcome_class": W.fetch_class(r),
        "legacy_row_evidence_level": legacy,
        "legacy_widget_present": r.get("widget_present"),
    })

# never-attempted domains carry an explicit row rather than silently vanishing
for m in man:
    if m["domain_id"] not in attempted:
        out_rows.append({
            "schema_version": SCHEMA_VERSION,
            "domain_id": m["domain_id"], "canonical_domain": m["canonical_domain"],
            "tranco_rank": m["tranco_rank"], "popularity_decile": m["popularity_decile"],
            "cohort": "extension", "snapshot": W.SNAPSHOT_EXT,
            "detection_evidence": "not_observed",
            "detector_version": "02_detect_widgets.py@20-vendor-dict",
            "vendor_attributed": None, "vendor_disclosure": "not_applicable",
            "vendor_disclosure_source": "", "vendor_registry_version": "data/vendor_evidence.json@32-vendor",
            "deployment_evidence": "unknown",
            "fetch_status": "never_attempted", "fetch_outcome_class": "never_attempted",
            "legacy_row_evidence_level": None, "legacy_widget_present": None,
        })

path = os.path.join(W.RESULTS, "e03_rows_v2.jsonl")
os.makedirs(W.RESULTS, exist_ok=True)
with open(path, "w", encoding="utf-8") as f:
    for r in out_rows:
        f.write(json.dumps(r) + "\n")

# --------------------------------------------------- lossless assertions

det_counts = Counter(r["detection_evidence"] for r in out_rows)
vd_counts = Counter(r["vendor_disclosure"] for r in out_rows)
assert len(out_rows) == 10500, len(out_rows)
assert det_counts["vendor_fingerprint"] == 278, det_counts
assert det_counts["generic_dom_only"] == 561, det_counts
assert det_counts["none"] == 3967, det_counts
assert det_counts["not_observed"] == 3412 + 2087 + 195, det_counts
assert vd_counts["model_family_named"] == 224, vd_counts
assert vd_counts["generative_claim"] == 54, vd_counts
assert all(r["deployment_evidence"] == "unknown" for r in out_rows)
# no row may carry a vendor disclosure without a vendor attribution
assert all((r["vendor_disclosure"] == "not_applicable") == (r["vendor_attributed"] is None)
           for r in out_rows)

# ------------------------------------------------------------- crosstab

ct = defaultdict(Counter)
for r in out_rows:
    ct[r["detection_evidence"]][r["vendor_disclosure"]] += 1
vd_order = ["model_family_named", "generative_claim", "non_committal", "no_ai_claim",
            "no_evidence_found", "not_applicable"]
det_order = ["vendor_fingerprint", "generic_dom_only", "none", "not_observed"]
W.write_csv("e03_crosstab.csv",
            ["detection_evidence"] + vd_order + ["all"],
            [[d] + [ct[d][v] for v in vd_order] + [sum(ct[d].values())] for d in det_order]
            + [["all"] + [sum(ct[d][v] for d in det_order) for v in vd_order] + [len(out_rows)]])

W.write_csv("e03_migration_map.csv",
            ["namespace", "legacy_label", "legacy_meaning", "v2_field", "v2_value", "n_rows"],
            [["row", str(k), v["legacy_meaning"], "detection_evidence", v["detection_evidence"],
              legacy_counts.get(k, 0)] for k, v in LEGACY_ROW_MAP.items()]
            + [["vendor", k, (registry_meaning := {
                "A": "names a specific model family", "C": "generic generative-AI claim",
                "D": "AI-adjacent, non-committal", "F": "explicitly no AI claim",
                "G": "no public evidence found"}[k]), "vendor_disclosure", v,
                sum(1 for x in out_rows if x["vendor_disclosure"] == v)]
               for k, v in LEGACY_VENDOR_MAP.items()]
            + [["both", c[0], f"{c[1]} || {c[2]}", "COLLISION", c[3], ""] for c in COLLISIONS])

W.write_json("e03_schema_v2.json", {
    "schema_version": SCHEMA_VERSION,
    "run_id": W.RUN_ID,
    "principle": "Three orthogonal axes. A value on one axis never implies a value on another. "
                 "In particular deployment_evidence is 'unknown' for all 10,500 rows: this "
                 "study has no site-level evidence of actual generative-AI deployment, and a "
                 "vendor's disclosure level is a fact about the vendor, not about the site.",
    "fields": {
        "detection_evidence": DETECTION_EVIDENCE,
        "vendor_disclosure": VENDOR_DISCLOSURE,
        "deployment_evidence": DEPLOYMENT_EVIDENCE,
    },
    "migration": {"row_level": {str(k): v for k, v in LEGACY_ROW_MAP.items()},
                  "vendor_level": LEGACY_VENDOR_MAP},
    "label_collisions_in_submitted_artifacts": [
        {"letter": c[0], "row_namespace": c[1], "vendor_namespace": c[2], "problem": c[3]}
        for c in COLLISIONS],
    "level_E_resolution": "Row-level 'E' = generic_dom_only. It was never a vendor-hierarchy "
                          "level. Section 8's reference to 'Level E' must either be removed or "
                          "rewritten as 'generic DOM-selector evidence'; we take the latter.",
    "counts": {"detection_evidence": dict(det_counts), "vendor_disclosure": dict(vd_counts),
               "legacy_row_labels": {str(k): v for k, v in legacy_counts.items()}},
    "distinction_no_evidence_vs_non_generative":
        "'none' (detector saw nothing) and 'no_ai_claim' (vendor says its product is not "
        "generative) are different findings and are now on different axes. The submitted "
        "summary JSON reported both under the letter F.",
})

# ---------------------------------------------------------------- LaTeX

def esc(s):
    return (s.replace("\\", "").replace("_", r"\_").replace("&", r"\&")
             .replace("%", r"\%").replace("'", "'"))


lines = [
    "% Generated by wwwreviews/code/e03_schema_migration.py -- do not edit by hand.",
    r"\begin{table*}[t]",
    r"\centering",
    r"\caption{Evidence schema v2. The submitted artifacts recorded two unrelated constructs in "
    r"one letter namespace, so that \textsf{D} and \textsf{F} each denoted two different things "
    r"and \textsf{E} denoted a row-level category with no definition in the vendor hierarchy. "
    r"The three axes below are independent by construction: a value on one never licenses a "
    r"value on another. \texttt{deployment\_evidence} is \texttt{unknown} for all 10,500 rows, "
    r"which is the honest statement of what a passive landing-page crawl can establish.}",
    r"\label{tab:schemav2}",
    r"\footnotesize",
    r"\begin{tabular}{@{}llrp{0.45\linewidth}@{}}",
    r"\toprule",
    r"Axis & Value & $N$ & Meaning \\",
    r"\midrule",
]
for i, (axis, vals) in enumerate([("detection\\_evidence", DETECTION_EVIDENCE),
                                  ("vendor\\_disclosure", VENDOR_DISCLOSURE),
                                  ("deployment\\_evidence", DEPLOYMENT_EVIDENCE)]):
    if i:
        lines.append(r"\midrule")
    first = True
    for v, desc in vals.items():
        n = det_counts.get(v, vd_counts.get(v, len(out_rows) if axis.startswith("deployment") else 0))
        lines.append(f"{axis if first else ''} & \\texttt{{{esc(v)}}} & {n:,} & {esc(desc)} \\\\")
        first = False
lines += [
    r"\midrule",
    r"\multicolumn{4}{@{}p{0.98\linewidth}@{}}{\footnotesize\emph{Legacy migration.} Row-level "
    r"\textsf{D}$\to$\texttt{vendor\_fingerprint}, \textsf{E}$\to$\texttt{generic\_dom\_only}, "
    r"\textsf{F}$\to$\texttt{none}, absent$\to$\texttt{not\_observed}. Vendor-level "
    r"\textsf{A}$\to$\texttt{model\_family\_named}, \textsf{C}$\to$\texttt{generative\_claim}, "
    r"\textsf{D}$\to$\texttt{non\_committal}, \textsf{F}$\to$\texttt{no\_ai\_claim}, "
    r"\textsf{G}$\to$\texttt{no\_evidence\_found}.} \\",
    r"\bottomrule",
    r"\end{tabular}",
    r"\end{table*}",
]
W.write_tex("e03_codebook.tex", "\n".join(lines))

print(f"E03: wrote {len(out_rows):,} re-coded rows to results/e03_rows_v2.jsonl")
print(f"  detection_evidence: {dict(det_counts)}")
print(f"  vendor_disclosure:  {dict(vd_counts)}")
print(f"  deployment_evidence: all 'unknown' ({len(out_rows):,} rows)")
print(f"  legacy row labels:  {dict(legacy_counts)}")
print("  all lossless assertions passed")
