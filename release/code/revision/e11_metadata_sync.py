"""E11 [P1] -- Synchronise manuscript and submission metadata.

Reviewers: dTak, Vm2q (clarity); independent audit finding.

Reconciles the two manuscript versions in the repository, records the exact
provenance of every input (hash, mtime, seed, version), and lists the metadata
that is NOT recoverable from the artifacts and must come from the authors.

Nothing here touches OpenReview. Changing a submission record requires author
authorization and the venue's revision process; this script only prepares the
local, internally-consistent version.

Outputs
  results/e11_metadata_sync.json
  results/e11_input_provenance.csv
  tex/e11_limitations.tex          revised limitations paragraph
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

INPUTS = [
    ("data/tranco_full.csv", "Tranco list snapshot (full 1M; top-100k used)"),
    ("data/domain_manifest.jsonl", "original cohort manifest, seed 1337, 300/decile"),
    ("data/domain_manifest_extended.jsonl", "extension manifest, seed 4242, 750/decile"),
    ("data/vendor_evidence.json", "32-vendor disclosure registry"),
    ("output/widgets.jsonl", "original crawl output"),
    ("output/widgets_extended.jsonl", "extension crawl output"),
    ("output/robots_audit_sample.jsonl", "stage-1 preliminary robots check (requests + UA)"),
    ("output/robots_audit_urllib_replay.jsonl", "stage-2 true-code-path robots replay"),
    ("output/recrawl_skipped_corrected.jsonl", "stage-3 recheck + corrected re-fetch"),
    ("writeup/webllmassist.tex", "manuscript treated as the submitted baseline"),
    ("writeup/refs.bib", "bibliography"),
    ("paper/webllmassist.tex", "SUPERSEDED 3,000-domain draft"),
]

rows = []
for rel, desc in INPUTS:
    path = os.path.join(W.REPO_ROOT, rel)
    if not os.path.exists(path):
        rows.append([rel, desc, "MISSING", "", "", ""])
        continue
    h = hashlib.sha256()
    n = 0
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
            n += len(chunk)
    lines = sum(1 for _ in open(path, "rb")) if rel.endswith((".jsonl", ".csv")) else ""
    mt = datetime.fromtimestamp(os.path.getmtime(path), timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    rows.append([rel, desc, h.hexdigest()[:16], f"{n:,}", str(lines), mt])

W.write_csv("e11_input_provenance.csv",
            ["path", "description", "sha256_prefix", "bytes", "lines", "mtime_utc"], rows)

VERSIONS = {
    "superseded_draft": {
        "path": "paper/webllmassist.tex",
        "scope": "3,000 sampled domains, 1,330 fetched, 1,005 robots-skipped",
        "headline": "16.8% (95% CI 14.7-18.8%)",
        "status": "flagged superseded 2026-10-21 (paper/SUPERSEDED.md), retained not deleted",
        "known_error_also_present_here": "'Independently researching the 20 vendors behind the "
                                         "widgets we detect' -- only 13 of the 20 were ever "
                                         "detected. The 10,500-domain version corrects this to "
                                         "'the 13 vendors actually behind the widgets we detect "
                                         "(of a 20-vendor fingerprint dictionary)'.",
    },
    "submitted_baseline": {
        "path": "writeup/webllmassist.tex",
        "scope": "10,500 sampled, 10,305 attempted, 4,806 fetched",
        "headline": "17.5% (95% CI 16.5-18.5%)",
        "status": "treated as the submission of record for this review response, per the "
                  "action plan",
    },
    "openreview_abstract_discrepancy": {
        "symptom": "The OpenReview abstract field reportedly describes the earlier "
                   "3,000-domain study while the submitted PDF describes the 10,500-domain "
                   "one.",
        "what_this_repository_can_establish": "Both versions exist here and the discrepancy is "
                   "consistent with the abstract having been entered from paper/webllmassist.tex "
                   "before writeup/webllmassist.tex was finalised. The two differ in every "
                   "headline quantity (3,000 vs 10,500 sampled; 1,330 vs 4,806 fetched; 16.8% "
                   "vs 17.5%).",
        "what_it_CANNOT_establish": "The actual content of the OpenReview record, when it was "
                   "entered, or whether the venue permits revising it. No OpenReview state was "
                   "read or modified by this work.",
        "required_action": "AUTHOR DECISION. Confirm the venue's revision policy, then either "
                   "update the abstract field to match the revised abstract "
                   "(tex/e05_abstract_revised.tex) or state the discrepancy explicitly in the "
                   "response letter. Do not change the record without author authorization.",
    },
}

UNRECOVERABLE = [
    {"item": "Tranco list ID",
     "why_it_matters": "Tranco lists are versioned and change daily; Le Pochat et al. recommend "
                       "citing the permanent per-list identifier so the frame is reproducible.",
     "state": "NOT RECORDED anywhere in the repository. data/tranco_full.csv is a bare "
              "rank,domain CSV with no header, no list ID and no download log. Its mtime "
              "(2026-10-14 02:14 UTC) bounds the download date but does not identify the list.",
     "action": "Authors must supply the list ID (or the tranco-list.eu permalink) from their "
               "download record, or the paper must disclose that the exact list version is "
               "unrecoverable."},
    {"item": "Per-domain exclusion log for CF-001 / IB-001",
     "why_it_matters": "M08 validates the exclusion filter; without a log the pre-filter frame "
                       "must be reconstructed by re-running the regexes.",
     "state": "Neither sampler logs exclusions; only the surviving manifest is written. "
              "Re-running the rules over the pinned snapshot reproduces 93,761 eligible "
              "domains and no manifest domain violates them, which bounds but does not replace "
              "the log.",
     "action": "Report as a known reproducibility gap; add exclusion logging before any "
               "further collection."},
    {"item": "Which generic selector fired, per positive page",
     "why_it_matters": "561 of 839 detections come from this branch and reviewers ask what it "
                       "fires on.",
     "state": "Never written to the output record, and no DOM or screenshot was retained. "
              "Unrecoverable without a fresh fetch, which would be a different snapshot.",
     "action": "Disclosed in Table tab:ruledefects; the detector is changed to log rule IDs "
               "before any future run."},
    {"item": "Record of any manual edit to the content-exclusion keyword list",
     "why_it_matters": "Reviewer dTak asks specifically about the manual filter correction.",
     "state": "The regex in version control is byte-identical in both samplers, so the rule "
              "that ran is known. Whether the list was edited mid-study is not recorded.",
     "action": "State what is known (the rule) and what is not (its edit history)."},
    {"item": "Playwright / Chromium / CPython versions used for the October crawl",
     "why_it_matters": "Detector behaviour depends on the browser; H05 compares across "
                       "collection conditions.",
     "state": "Not pinned in any lockfile and not recorded in the crawl logs. The audit "
              f"environment is CPython {sys.version.split()[0]}, which is NOT necessarily the "
              "crawl environment.",
     "action": "Authors supply from their environment history if available; otherwise disclose "
               "as unpinned and add a lockfile (M10)."},
]

RECOVERED = {
    "sampling": {
        "frame": "Tranco top-100,000 of a 1,000,000-row snapshot downloaded 2026-10-14 02:14 UTC",
        "eligible_after_filters": 93761,
        "original_cohort": {"seed": 1337, "per_decile": 300, "n": 3000,
                            "discovery_source": "tranco_top100k_stratified",
                            "manifest_written": "2026-10-14 12:11"},
        "extension_cohort": {"seed": 4242, "per_decile": 750, "n": 7500,
                             "discovery_source": "tranco_top100k_stratified_extended",
                             "manifest_written": "2026-10-18 17:23",
                             "note": "excludes the original cohort's domains by name"},
        "combined": {"n": 10500, "per_decile": 1050},
    },
    "collection_windows": {
        "original_crawl": "2026-10-14 to 2026-10-15 07:57 (output/widgets.jsonl mtime)",
        "extension_crawl": "2026-10-18 to 2026-10-19 16:17",
        "vendor_registry_research": "October 2026 (registry _methodology field); "
                                    "file last written 2026-10-21 04:14",
        "robots_stage_1": "2026-10-24 14:12",
        "robots_stage_2": "2026-10-24 15:51",
        "robots_stage_3_recrawl": "2026-10-24 17:49 to 18:21",
        "gap_between_crawl_and_recrawl": "9-10 days -- the re-fetch is a different snapshot and "
                                         "is labelled as such throughout",
    },
    "analysis_parameters": {
        "dedup_policy": "first_ok_wins",
        "bootstrap": "percentile, B=2,000, seed 0 (B=5,000 for the robots projection)",
        "robots_audit_sample": "n=300, random.seed(42), drawn after a first_row_wins dedup "
                               "(the analysis uses first_ok_wins; the two frames differ by 1 "
                               "domain, 0 of them sampled -- see e02)",
        "detector_version": "02_detect_widgets.py, 20-vendor dictionary, 8 generic selectors",
        "extended_rescan": "03_rescan_extended_vendors.py, 12 vendors, offline, exact-hostname",
    },
    "placeholder_metadata_in_the_manuscript": {
        "author_block": "commented out for double-blind submission (correct, leave as is)",
        "acmart_options": "[sigconf,review,anonymous] -- correct for a review copy; the "
                          "camera-ready would drop 'review,anonymous'",
        "printacmref": "disabled via \\settopmatter{printacmref=false} and a redefined "
                       "copyright footnote -- acceptable in a review copy, must be restored "
                       "for camera-ready",
        "action": "No change to the review copy's overlays. These are listed so they are not "
                  "forgotten at camera-ready.",
    },
}

W.write_json("e11_metadata_sync.json", {
    "run_id": W.RUN_ID,
    "audit_date": "2026-12-17",
    "manuscript_versions": VERSIONS,
    "recovered_metadata": RECOVERED,
    "unrecoverable_requires_authors": UNRECOVERABLE,
    "bibliography": "8 of 16 arXiv-checkable references carry wrong given names and 2 are "
                    "incomplete (e07_citation_verification.csv). An arXiv-accurate replacement "
                    "file is emitted at results/e07_refs_corrected.bib; the 15 non-arXiv "
                    "entries still need a manual check against the publisher record.",
})

LIM = r"""% Generated by wwwreviews/code/e11_metadata_sync.py -- do not edit by hand.
\subsection{Limitations}
\label{sec:limitations}

We state the limits that bound what the numbers above can mean, in order of how
much they bound them.

\textbf{The detector is not validated.} No human-labelled sample exists for this
study, so we report no precision, recall or $F_1$, and the 17.5\% figure is a
detector-positive rate rather than a widget-prevalence estimate. Two thirds of
detections come from eight CSS selectors that, on hand-built fixtures, also fire
on ``Help'' navigation links, knowledge-base search inputs and element ids that
merely contain the substring \texttt{chat}. A stratified, blinded annotation of
roughly 500 domains is the first thing this work needs, and until it exists
every rate here should be read as instrument output.

\textbf{Most of the frame was never observed.} 5,694 of 10,500 sampled domains
(54.2\%) produced no measurement: 3,412 excluded at \texttt{robots.txt}, 2,087
errored, and 195 never attempted because a termination check counted duplicated
rows as progress. Those 195 fall entirely in popularity decile 10, so the one
stratum with the lowest observed rate is also the only incompletely sampled one.
Without assumptions about the unobserved domains the frame-level rate is
non-identified across $[7.99, 62.22]\%$, which is why we report a complete-case
rate and no population estimate.

\textbf{Site-level deployment is unknown everywhere.} We never interact with a
widget, so nothing in this study distinguishes a generative assistant from a
rule-based live-chat box shipped a decade ago. A vendor's disclosure level
describes that vendor's current flagship product, not the tier a given customer
has enabled, and we never propagate it to a site: \texttt{deployment\_evidence}
is \texttt{unknown} for all 10,500 rows.

\textbf{The vendor registry is single-coder.} One author assigned all 32
disclosure levels from vendor marketing pages in October 2026, with no second
annotator, no codebook released at the time, and no agreement statistic. We
therefore no longer describe it as independently researched. Vendor claims also
drift: at least one entry (Drift) documents a product being sunset.

\textbf{The frame is narrower than ``the web''.} It is the Tranco top-100k minus
two name-based regexes. One of those regexes (\textsc{ib-001}, term
\texttt{nic.}) silently removes every domain of the form \texttt{*clinic.*},
healthcare included, which we discovered during this audit and disclose as a
frame restriction rather than a sampling result.

\textbf{Three detector defects we found but did not fix.} Vendor attribution on
a multi-vendor page is decided by set iteration order and is not reproducible
across interpreter runs (10 pages); stored hostname lists are truncated at 25
entries, so 8 vendor attributions cannot be re-derived from the released record;
and fingerprint matching is an unanchored substring test. Fixing any of these
would change the reported numbers, so we report them against the numbers as
submitted.

\textbf{Reproducibility gaps in our own provenance.} The Tranco list identifier
was not recorded, the samplers log no per-domain exclusion decisions, the
generic selector that fired was never written to the output record, and the
browser and interpreter versions used for the October crawl were not pinned. We
list these rather than imply the pipeline is turnkey-reproducible; the analysis
from the raw crawl records forward is reproducible and is released as such.
"""
W.write_tex("e11_limitations.tex", LIM)

print("E11 metadata sync:")
print(f"  provenance recorded for {len(rows)} inputs")
print(f"  manuscript versions: superseded 3,000-domain (16.8%) vs submitted 10,500-domain (17.5%)")
print(f"  metadata items NOT recoverable from artifacts: {len(UNRECOVERABLE)}")
for u in UNRECOVERABLE:
    print(f"    - {u['item']}")
print("  OpenReview: no record read or modified; abstract reconciliation flagged as an "
      "author decision")
