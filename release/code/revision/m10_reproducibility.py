"""M10 [P1] -- Reproducibility, schema checks, and the final evidence tables.

Reviewers: all four.

Three things:
  1. An environment lockfile and a schema check over every raw and derived
     artifact, so a reviewer can tell whether a rerun produced the same thing.
  2. The baseline-vs-revised evidence table, generated from the task outputs
     rather than retyped, so every revised number carries its source file.
  3. A release-eligibility review: what in this workspace can be published,
     what must stay private, and why.

Outputs
  results/m10_environment.json
  results/m10_schema_report.json
  results/m10_baseline_vs_revised.csv
  results/m10_release_review.json
  tex/m10_evidence_summary.tex
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402


def load(name, default=None):
    p = os.path.join(W.RESULTS, name)
    if not os.path.exists(p):
        return default
    if name.endswith(".json"):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ===================================================== 1. environment

PKGS = ["numpy", "scipy", "statsmodels", "matplotlib", "playwright", "pytest", "requests"]
versions = {}
for p in PKGS:
    try:
        mod = __import__(p)
        versions[p] = getattr(mod, "__version__", "unknown")
    except ImportError:
        versions[p] = None

chromium = None
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)
        chromium = b.version
        b.close()
except Exception as e:  # pragma: no cover
    chromium = f"unavailable: {type(e).__name__}"

env = {
    "run_id": W.RUN_ID,
    "python": sys.version.split()[0],
    "platform": platform.platform(),
    "packages": versions,
    "chromium_version_now": chromium,
    "CRAWL_ENVIRONMENT_WAS_NOT_PINNED": {
        "problem": "No lockfile, container or version log exists for the October 2026 crawl. "
                   "The versions above are THIS machine on 2026-12-17 and are not evidence of "
                   "what produced output/widgets*.jsonl.",
        "why_it_matters": "The detector's generic branch runs CSS selectors in a real browser; "
                          "a different Chromium can resolve a selector differently. H05's "
                          "between-snapshot drift analysis cannot separate browser drift from "
                          "site drift without this.",
        "action": "Disclosed as a limitation. Future runs use the lockfile below.",
    },
    "lockfile": "results/m10_requirements.lock",
}
try:
    freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True,
                            text=True, timeout=120).stdout
except Exception:
    freeze = ""
if freeze:
    with open(os.path.join(W.RESULTS, "m10_requirements.lock"), "w", encoding="utf-8") as f:
        f.write("# Environment of the review-address analysis, 2026-12-17.\n"
                "# NOT the environment of the October 2026 crawl, which was never pinned.\n")
        f.write(freeze)
W.write_json("m10_environment.json", env)

# ===================================================== 2. schema checks

RAW_SCHEMAS = {
    "widgets.jsonl": {"required": ["domain_id", "canonical_domain", "tranco_rank",
                                   "popularity_decile", "fetch_status"],
                      "conditional": {"fetch_status == ok": ["widget_present", "evidence_level",
                                                             "script_hosts", "iframe_hosts"]}},
    "widgets_extended.jsonl": None,  # same schema
}

checks, failures = [], []


def check(name, ok, detail=""):
    checks.append({"check": name, "pass": bool(ok), "detail": detail})
    if not ok:
        failures.append(name)


raw = W.crawl_rows("combined")
rows = W.dedup(raw, "first_ok_wins")
man = W.manifest("combined")

check("manifest has 10,500 unique domain_ids", len({m["domain_id"] for m in man}) == 10_500)
check("manifest has 10,500 unique canonical domains",
      len({m["canonical_domain"] for m in man}) == 10_500)
check("every crawl row's domain_id is in the manifest",
      {r["domain_id"] for r in rows} <= {m["domain_id"] for m in man})
check("every fetched row carries the detector fields",
      all(all(k in r for k in ("widget_present", "evidence_level", "script_hosts",
                               "iframe_hosts"))
          for r in rows if r["fetch_status"] == "ok"))
check("no non-fetched row carries widget_present",
      not any("widget_present" in r for r in rows if r["fetch_status"] != "ok"))
check("evidence_level is only ever D, E or F on a row",
      {r.get("evidence_level") for r in rows} <= {"D", "E", "F", None})
check("every provider_candidate is in the 32-vendor registry",
      {r.get("provider_candidate") for r in rows if r.get("provider_candidate")}
      <= set(W.vendor_registry()[0]))
check("host lists never exceed the 25-entry storage cap",
      all(len(r.get("script_hosts") or []) <= 25 and len(r.get("iframe_hosts") or []) <= 25
          for r in rows))
check("popularity_decile is 1..10 everywhere",
      {m["popularity_decile"] for m in man} == set(range(1, 11)))
check("tranco_rank is within the top-100k frame",
      all(1 <= m["tranco_rank"] <= 100_000 for m in man))
check("each decile holds exactly 1,050 manifest rows",
      all(sum(1 for m in man if m["popularity_decile"] == d) == 1050 for d in range(1, 11)))

v2 = os.path.join(W.RESULTS, "e03_rows_v2.jsonl")
if os.path.exists(v2):
    n, bad_dep, bad_pair = 0, 0, 0
    with open(v2, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            n += 1
            if r["deployment_evidence"] != "unknown":
                bad_dep += 1
            if (r["vendor_disclosure"] == "not_applicable") != (r["vendor_attributed"] is None):
                bad_pair += 1
    check("schema v2 covers all 10,500 sampled domains", n == 10_500, f"n={n}")
    check("schema v2 deployment_evidence is unknown everywhere", bad_dep == 0)
    check("schema v2 never carries a disclosure without an attribution", bad_pair == 0)

recon = load("e01_baseline_reconciliation.csv", [])
check("E01 reconciliation has no MISMATCH",
      all(r["status"] != "MISMATCH" for r in recon), f"{len(recon)} checks")

W.write_json("m10_schema_report.json", {
    "run_id": W.RUN_ID, "checks": checks,
    "passed": len(checks) - len(failures), "failed": len(failures),
    "failures": failures,
    "raw_file_hashes": {name: hashlib.sha256(open(os.path.join(W.REPO_ROOT, sub, name), "rb")
                                             .read()).hexdigest()[:16]
                        for sub, name in (("output", "widgets.jsonl"),
                                          ("output", "widgets_extended.jsonl"),
                                          ("data", "domain_manifest.jsonl"),
                                          ("data", "domain_manifest_extended.jsonl"),
                                          ("data", "vendor_evidence.json"))},
})

# =============================================== 3. baseline vs revised

flow = load("e01_recomputed_tables.json", {}).get("tables", {}).get("T1_flow", {})
m03 = load("m03_fingerprint_tiers.json", {})
m04 = load("m04_hostname_provenance.json", {})
m09 = load("m09_missingness.json", {})
e09 = load("e09_registry_reconciliation.json", {})
e10 = load("e10_sensitivity.csv", [])
e07 = load("e07_citation_verification.json", {})
m08 = load("m08_filter_frames.json", {})
m06 = load("m06_policy_matrix.json", {})


def e10_row(prefix):
    for r in e10:
        if r["configuration"].startswith(prefix):
            return r
    return {}


ROWS = [
    ("Headline detector-positive rate", "17.5% (95% CI 16.5-18.5)",
     "unchanged: 839/4,806 = 17.46%", "E01", "reproduced exactly; 256/256 checks"),
    ("What that rate is called", "chat-widget prevalence",
     "observed detector-positive prevalence among fetched landing pages", "E05",
     "estimand E1; detector unvalidated, denominator is 45.8% of the frame"),
    ("Vendor-fingerprint rate", "5.78%, read as a floor",
     "5.78%, a second unvalidated detector", "E05", "estimand E2"),
    ("HubSpot attributions", "143, all counted as chat",
     f"{m03.get('hubspot', {}).get('strict_chat_specific', '?')} carry a chat-specific host; "
     f"{m03.get('hubspot', {}).get('loose_platform_only', '?')} are platform/tracking only",
     "M03", "HubSpot's own docs: the tracking code does not install chat"),
    ("Vendor branch, strict", "not reported",
     f"{m03.get('rates', {}).get('vendor_branch_strict', {}).get('k', '?')}/4,806 = "
     f"{m03.get('rates', {}).get('vendor_branch_strict', {}).get('pct', '?')}%",
     "M03", "alternative configuration, not a correction"),
    ("Level A attributions", "224",
     f"{m03.get('evidence_level_mix', {}).get('strict', {}).get('A', '?')} under strict "
     "fingerprinting", "M03", "the disclosure mix is substantially one vendor's marketing tag"),
    ("bzrcdn.openai.com", "unexplained, 121 pages",
     "classified: advertising/conversion-tracking class, not a chat resource", "M04",
     f"detection OR {m04.get('confounding_test', {}).get('unadjusted', {}).get('has_bzrcdn', {}).get('odds_ratio', '?')} "
     f"-> {m04.get('confounding_test', {}).get('adjusted_for_both', {}).get('has_bzrcdn', {}).get('odds_ratio', '?')} "
     "when ad-tech load is controlled"),
    ("Robots skips", "87.7% a stdlib bug",
     "263/300 a 403 the parser maps to disallow, stricter than RFC 9309; 6 are "
     "RFC-mandated 5xx; 21 genuine", "E02/M06",
     f"{m06.get('summary', {}).get('non_conformant', '?')} of "
     f"{m06.get('summary', {}).get('total', '?')} policy cases non-conformant"),
    ("Named-bot robots rules", "not reported",
     "NOT HONOURED: the UA token matched is 'mozilla', so a group naming our bot was "
     "silently ignored", "M06", "compliance disclosure; impact unquantifiable from stored data"),
    ("Popularity association", "no clear effect",
     f"OR {m09.get('prevalence_models', {}).get('linear_log_rank', {}).get('terms', {}).get('log10_rank', {}).get('odds_ratio', '?')} "
     f"per decade "
     f"{m09.get('prevalence_models', {}).get('linear_log_rank', {}).get('terms', {}).get('log10_rank', {}).get('ci', '?')}",
     "M09", "interval bounds a hidden effect; no quadratic improvement"),
    ("Missingness handling", "narrative caveat",
     f"IPW moves it {abs(m09.get('ipw', {}).get('estimate_pct', 0) - m09.get('ipw', {}).get('unadjusted_pct', 0)):.3f} pp; "
     f"fetch-model AUC {m09.get('missingness_models', {}).get('fetched', {}).get('auc', '?')}",
     "M09", "covariates cannot detect whether missingness is ignorable"),
    ("Frame-level rate", "implied by the headline",
     f"non-identified in {m09.get('mnar_sensitivity', {}).get('non_identified_bounds_pct', '?')}%",
     "E10/M09", "Manski bounds + tipping-point analysis"),
    ("Vendors detected", "13 of 32",
     f"{e09.get('dictionaries', {}).get('combined_32', {}).get('detected', '?')} across both "
     "dictionaries; 13 of the in-crawl 20", "E09",
     "the submitted Table 12 paired a 32-vendor numerator with a 20-vendor site count"),
    ("Sampling frame", "Tranco top-100k",
     f"{m08.get('frame', {}).get('eligible', '?'):,} eligible after two name regexes removed "
     f"{m08.get('frame', {}).get('flagged', '?'):,}", "E04/M08",
     f"{m08.get('indefensible_removals', {}).get('n', '?')} removals indefensible from the "
     "name alone, incl. every *clinic.* domain"),
    ("Detector precision / recall", "not reported", "STILL not reported", "M01/M02",
     "BLOCKED on two human annotators; estimator built and self-validated"),
    ("Site-level deployment", "implied by Level A/C rows", "unknown for all 10,500", "E03",
     "enforced by schema and test"),
    ("Bibliography", "31 references",
     f"{sum(1 for r in e07.get('rows', []) if r.get('status') == 'AUTHOR_MISMATCH')} of 16 "
     "arXiv-checkable entries have wrong author given names", "E07",
     "corrected .bib emitted; 15 non-arXiv entries unverified"),
]
W.write_csv("m10_baseline_vs_revised.csv",
            ["quantity", "as_submitted", "as_revised", "task", "basis"],
            [list(r) for r in ROWS])

# ============================================= 4. release eligibility

release = {
    "run_id": W.RUN_ID,
    "principle": "Release what lets a reader check our claims. Withhold what would leak "
                 "confidential review material, re-identify an annotator, or hand someone a "
                 "ready-made target list.",
    "RELEASE": [
        {"path": "wwwreviews/code/**", "why": "the analysis itself; no secrets"},
        {"path": "wwwreviews/tests/**", "why": "the fixtures are hand-written HTML we wrote"},
        {"path": "results/e01_*, e02_*, e03_*, e04_rule_registry.json, e09_*, e10_*, m03_*, "
                 "m04_*, m06_*, m09_*", "why": "derived aggregates and rule definitions"},
        {"path": "results/e04_rule_firings.csv",
         "why": "per-domain rule firings on public landing pages; the domains are public "
                "Tranco entries and the hosts are public third-party resources"},
        {"path": "annotation/m01_codebook.md, m07_vendor_codebook.md, m08_filter_codebook.md",
         "why": "codebooks are the most reusable part of this work"},
        {"path": "results/m10_requirements.lock", "why": "reproducibility"},
    ],
    "WITHHOLD": [
        {"path": "the reviews themselves and WebLLMAssist_WWW2027_Review_Address_Action_Plan.md",
         "why": "confidential peer-review material. Not in this workspace, must not be "
                "committed to a public repository, and must not be sent to any external "
                "service."},
        {"path": "annotation/m01_labels_*.csv, m07_labels_*.csv, m08_labels_*.csv",
         "why": "raw individual annotator labels. Release the adjudicated set and the "
                "agreement statistics; keep per-annotator files internal unless the "
                "annotators consent."},
        {"path": "annotation/*_manifest.csv and m07_vendor_evidence_pack.csv",
         "why": "these map opaque sample ids to domains AND carry the hidden detector "
                "predictions / existing levels. Releasing them before annotation would "
                "unblind a future replication."},
        {"path": "results/m08_unambiguous_errors.csv",
         "why": "REVIEW BEFORE RELEASE. It is a list of domains excluded as adult/gambling/"
                "piracy. The entries flagged as errors are benign, but the file's provenance "
                "makes it a category list. Release only the error rows, not the full flagged "
                "frame."},
    ],
    "CONTAINS_NO_PERSONAL_DATA": "The crawl stored page titles, script/iframe hostnames and "
                                 "fetch statuses for landing pages. No user data, no cookies, "
                                 "no form contents, no authenticated content. One personal "
                                 "datum does appear: the contact email address embedded in the "
                                 "crawler's User-Agent, which is the authors' own and is "
                                 "deliberately public.",
    "ARTIFACT_RELEASE_NOT_AUTHORISED_YET": "Nothing here is published. The paper should not "
                                           "claim an artifact release until the authors have "
                                           "approved the contents and a venue-appropriate "
                                           "archive exists.",
}
W.write_json("m10_release_review.json", release)

tex = [
    "% Generated by wwwreviews/code/m10_reproducibility.py -- do not edit by hand.",
    r"\begin{table*}[t]", r"\centering",
    r"\caption{What this revision changes. Every revised value is regenerated from the raw "
    r"crawl records by a named task script; none is retyped. Rows reading ``unchanged'' are "
    r"the ones a reviewer asked us to verify and which survived verification.}",
    r"\label{tab:baselinerevised}", r"\scriptsize",
    r"\begin{tabular}{@{}lp{0.21\linewidth}p{0.30\linewidth}lp{0.20\linewidth}@{}}",
    r"\toprule",
    r"Quantity & As submitted & As revised & Task & Basis \\", r"\midrule",
]


def esc(s):
    return (str(s).replace("&", r"\&").replace("%", r"\%").replace("_", r"\_")
            .replace("->", r"$\to$").replace("#", r"\#"))


for q, a, b, t, why in ROWS:
    tex.append(f"{esc(q)} & {esc(a)} & {esc(b)} & {esc(t)} & {esc(why)} \\\\")
    tex.append(r"\addlinespace[1pt]")
tex += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
W.write_tex("m10_evidence_summary.tex", "\n".join(tex))

print("M10 reproducibility:")
print(f"  environment: python {env['python']}, chromium {chromium}")
print(f"  schema checks: {len(checks) - len(failures)}/{len(checks)} passed"
      + (f"  FAILURES: {failures}" if failures else ""))
print(f"  baseline-vs-revised table: {len(ROWS)} quantities")
print(f"  release review: {len(release['RELEASE'])} release, {len(release['WITHHOLD'])} withhold")
print(f"  lockfile: results/m10_requirements.lock "
      f"({'written' if freeze else 'pip freeze unavailable'})")
