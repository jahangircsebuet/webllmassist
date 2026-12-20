"""E06 [P1] -- Reframe the research questions and contributions.

Reviewers: dTak, Vm2q, EEEn (novelty).

The submitted paper lists six contributions, three of which are artifacts or
plot inventories rather than evaluated claims, and presents RQ3 as a research
question although it was added after the data were collected, in response to a
defect found in the paper's own earlier audit. This script produces the reduced
contribution list, maps each surviving contribution to the table or figure that
evaluates it, and rewrites the RQ block with no implication of preregistration.

Outputs
  results/e06_rq_contribution_map.csv
  results/e06_contribution_audit.json
  tex/e06_rqs_contributions.tex
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

with open(os.path.join(W.RESULTS, "e07_positioning.json"), encoding="utf-8") as f:
    POS = json.load(f)

# ------------------------------------------- audit of the submitted six

SUBMITTED = [
    {"n": 1, "text": "a reproducible, ethically-scoped crawling pipeline that samples the public "
                     "web by popularity decile and passively detects chat-widget presence",
     "verdict": "MERGE into the method section",
     "why": "An artifact, not an evaluated claim. Nothing in the paper tests whether the "
            "pipeline is reproducible or better than OpenWPM-style alternatives; it is "
            "described, not evaluated."},
    {"n": 2, "text": "an evidence hierarchy separating vendor-level public disclosure from "
                     "page-level technical fingerprints, reported as two distinct numbers",
     "verdict": "KEEP, restated",
     "why": "This is a real claim, but as submitted the hierarchy conflates two namespaces "
            "(E03) and the two numbers are not in fact kept distinct in Table 1. Survives as "
            "the three-axis schema of E03 once that is fixed."},
    {"n": 3, "text": "a prevalence measurement at a 10,500-domain sampled scale",
     "verdict": "WITHDRAW",
     "why": "Scale is not a contribution: 4,806 fetched pages is the smallest corpus among the "
            "comparable studies in Table tab:relatedcmp (1M, 11,364, top-100k, >10,000). The "
            "measurement itself survives as a reported quantity, not as a contribution."},
    {"n": 4, "text": "an independently-researched, 20-vendor generative-AI disclosure registry, "
                     "finding near-universal self-disclosed generative status",
     "verdict": "KEEP, scoped",
     "why": "Real and useful, but 'independently-researched' is not supportable until M07: one "
            "author assigned all 32 levels, with no second coder and no agreement statistic. "
            "Restated as a single-coder registry pending independent annotation, and the "
            "'every vendor' claim is scoped to the original 20 (Chatra breaks it)."},
    {"n": 5, "text": "answering RQ3 directly: replaying the exact robots.txt request our crawler "
                     "issues shows 87.7% return a 401/403",
     "verdict": "KEEP, promoted",
     "why": "The strongest result in the paper and the one with the clearest reuse value. "
            "Promoted from contribution 5 of 6 to the lead, with the RFC 9309 comparison that "
            "the submitted version lacked (E02)."},
    {"n": 6, "text": "an expanded analysis suite released with this revision ... heatmaps, a "
                     "vendor radar chart, rank boxplots, and a cumulative-drift line chart",
     "verdict": "WITHDRAW",
     "why": "A list of plots is not a contribution, and naming chart types in a contribution "
            "list is what reviewers dTak and Vm2q flag as revision-log writing. The individual "
            "findings inside it (the decile-2 crash burst, the duplicate-row agreement, the "
            "drift check) move into a Run Integrity subsection; the plots move to the appendix."},
]

# ---------------------------------------------- the reframed questions

RQS = [
    {"id": "RQ1", "question": "Does a passive, hostname-and-DOM detector of the kind routinely "
                              "used in web censuses actually support claims about chat-widget "
                              "prevalence, and what does it cost to find out?",
     "kind": "detection validity",
     "status": "original study question, reframed",
     "answered_by": "Tables tab:rulereg, tab:ruledefects, tab:sensitivity",
     "answer": "Partly, and the cost is high. 66.9% of detections come from the weaker branch; "
               "on hand-built fixtures that branch fires on Help links and search inputs; the "
               "firing selector was never logged for any of those 561 pages; and no human-label "
               "validation exists yet (M01/M02 pending)."},
    {"id": "RQ2", "question": "On a popularity-stratified sample of the Tranco top-100k, how "
                              "often does such a detector fire, and does the rate vary with "
                              "popularity?",
     "kind": "prevalence and distribution",
     "status": "original study question (submitted RQ1)",
     "answered_by": "Tables tab:prevalence, tab:decile, tab:fetchxdecile, tab:sensitivity",
     "answer": "17.5% of 4,806 fetched landing pages (95% CI 16.5-18.5%), stable to within "
               "0.6 pp across every dictionary, dedup and decile variation; no monotone "
               "popularity association (OR 0.90 per decade of rank, 95% CI 0.77-1.06). We read "
               "the interval as a bound on a hidden effect, not as evidence of none -- "
               "especially since a comparable top-100k census with a validated 43-heuristic "
               "detector does find a popularity gradient for its feature."},
    {"id": "RQ3", "question": "Having detected a widget, can vendor-level disclosure tell us "
                              "whether the site is running a generative assistant?",
     "kind": "disclosure-deployment evidence gap",
     "status": "original study question (submitted RQ2), sharpened",
     "answered_by": "Tables tab:evidencesplit, tab:schemav2",
     "answer": "No, and that is the finding. All 20 fingerprinted vendors now claim at least "
               "generic generative capability and 11 name a model family, so vendor identity "
               "carries almost no information about an individual deployment. Site-level "
               "deployment is unknown for 10,500 of 10,500 sampled domains."},
]

ROBUSTNESS = {
    "id": "R1 (robustness analysis, not a research question)",
    "question": "Is the 32.5% robots.txt-skip rate publisher opt-out, or an artifact of how our "
                "own robots client handles non-200 responses?",
    "status": "POST HOC. Added after data collection, prompted by a defect we found in this "
              "paper's own earlier audit. It was not pre-specified, there is no preregistration "
              "of any kind for this study, and we no longer present it as a third research "
              "question.",
    "answered_by": "Tables tab:robotsstages, tab:robotssemantics, tab:recrawl",
    "answer": "Predominantly an artifact of the client, but not in the way we first described "
              "it. 263/300 are a 403 that the stdlib parser maps to blanket disallow -- "
              "stricter than RFC 9309 Sec. 2.3.1.3, which places 4xx in the 'unavailable' class "
              "where a crawler MAY fetch. A further 6 are 5xx, where RFC 9309 Sec. 2.3.1.4 "
              "requires complete disallow, so those exclusions were correct and we withdraw our "
              "earlier framing of them as a second conflation. Only 21/300 (7.0%) are a genuine "
              "Disallow directive.",
    "why_it_is_still_worth_reporting": "It generalises past this paper: any census using "
                                       "urllib.robotparser inherits the same bias, and the "
                                       "effect is large enough (a third of coverage) to change "
                                       "a published rate.",
}

CONTRIBUTIONS = [
    {"n": 1, "contribution": "A measurement-bias result for web censuses: a scrupulously "
                             "robots-respecting crawler can have a third of its coverage decided "
                             "by a standard-library default stricter than RFC 9309.",
     "evaluated_by": "tab:robotsstages, tab:robotssemantics, tab:recrawl",
     "evidence": "263/300 403-conflated, 21/300 genuine, 6/300 RFC-mandated 5xx; parser "
                 "behaviour verified against a local mock server, not asserted",
     "from_submitted": "5"},
    {"n": 2, "contribution": "A disclosure-saturation result: vendor-level AI disclosure has "
                             "become near-universal and has therefore stopped discriminating "
                             "between deployments, which makes vendor registries structurally "
                             "unable to answer the disclosure-gap question.",
     "evaluated_by": "tab:evidencesplit, tab:vendors",
     "evidence": "20/20 original-dictionary vendors at >= generic generative claim, 11/20 "
                 "naming a model family, 1/12 extended vendors (Chatra) breaking the pattern",
     "from_submitted": "4"},
    {"n": 3, "contribution": "A three-axis evidence schema that keeps detection, vendor "
                             "disclosure and site deployment separate, plus the measured "
                             "statement of what a passive landing-page crawl cannot establish.",
     "evaluated_by": "tab:schemav2, tab:sensitivity, tab:ruledefects",
     "evidence": "deployment_evidence unknown for 10,500/10,500 rows; frame-level rate "
                 "non-identified in [7.99, 62.22]%; 561/839 detections from a branch that "
                 "false-positives on Help links",
     "from_submitted": "2, and the honest half of 6"},
    {"n": 4, "contribution": "The released artifact: crawler, rule registry with per-page firing "
                             "records, 32-vendor disclosure registry, and the reconciliation "
                             "suite that regenerates every number in this paper from the raw "
                             "records.",
     "evaluated_by": "e01_baseline_reconciliation.csv (256/256 submitted values reproduced)",
     "evidence": "every table in the paper regenerated from immutable crawl records under a "
                 "named dedup policy",
     "from_submitted": "1, 3 and 6, demoted from claims to an artifact"},
]

W.write_csv("e06_rq_contribution_map.csv",
            ["contribution_n", "contribution", "maps_to_question", "evaluated_by_table",
             "evidence", "derived_from_submitted_contribution"],
            [[c["n"], c["contribution"],
              {1: "R1", 2: "RQ3", 3: "RQ1", 4: "artifact (no claim)"}[c["n"]],
              c["evaluated_by"], c["evidence"], c["from_submitted"]] for c in CONTRIBUTIONS])

W.write_json("e06_contribution_audit.json", {
    "run_id": W.RUN_ID,
    "submitted_contributions_audit": SUBMITTED,
    "reframed_questions": RQS,
    "robustness_analysis": ROBUSTNESS,
    "revised_contributions": CONTRIBUTIONS,
    "preregistration": "NONE. No hypothesis, analysis plan or sample size was registered before "
                       "data collection for any part of this study. The revised text makes no "
                       "statement that could be read as implying otherwise, and R1 is labelled "
                       "post hoc wherever it appears.",
    "counts": {"submitted": len(SUBMITTED), "kept": sum(1 for s in SUBMITTED
                                                        if s["verdict"].startswith("KEEP")),
               "withdrawn": sum(1 for s in SUBMITTED if s["verdict"] == "WITHDRAW"),
               "merged": sum(1 for s in SUBMITTED if s["verdict"].startswith("MERGE")),
               "revised": len(CONTRIBUTIONS)},
})

# ----------------------------------------------------------------- LaTeX

lines = [
    "% Generated by wwwreviews/code/e06_rqs_contributions.py -- do not edit by hand.",
    r"\subsection{Research Questions and Contributions}",
    r"\label{sec:rqs}",
    "",
    r"We ask three questions, in the order in which an answer to one makes the next",
    r"meaningful.",
    "",
    r"\begin{description}\itemsep3pt",
]
for rq in RQS:
    lines.append(rf"\item[{rq['id']} ({rq['kind']}).] {rq['question']}")
lines += [
    r"\end{description}",
    "",
    r"A fourth analysis is \emph{not} one of our research questions, and we were wrong to",
    r"present it as one. After the crawl, while auditing why a third of our sample was",
    r"excluded at \texttt{robots.txt}, we found a defect in this paper's own earlier audit of",
    r"that exclusion; the corrected audit became the submitted version's ``RQ3''. It was not",
    r"pre-specified --- no part of this study was preregistered --- and we now report it as a",
    r"post-hoc robustness analysis (R1), which is what it is:",
    "",
    r"\begin{quote}",
    r"\textbf{R1 (post-hoc robustness).} Is the 32.5\% \texttt{robots.txt}-skip rate publisher",
    r"opt-out, or an artifact of how our own robots client handles non-200 responses?",
    r"\end{quote}",
    "",
    r"\noindent\textbf{Contributions.} The submitted version listed six, of which two were",
    r"artifact descriptions and one was an inventory of chart types; we reduce them to four,",
    r"each tied to the table that evaluates it.",
    "",
    r"\begin{enumerate}\itemsep3pt",
]
for c in CONTRIBUTIONS:
    tabs = ", ".join(rf"Table~\ref{{{t.strip()}}}" for t in c["evaluated_by"].split(",")
                     if t.strip().startswith("tab:"))
    tail = f" ({tabs})" if tabs else " (reconciliation suite, released with the artifact)"
    lines.append(rf"\item {c['contribution']}{tail}")
lines += [
    r"\end{enumerate}",
    "",
    r"\noindent Two claims from the submitted version are withdrawn: that scale was a",
    r"contribution (at 4,806 fetched pages this is the smallest corpus among the comparable",
    r"censuses in Table~\ref{tab:relatedcmp}), and that the pre-generative study of Waheed et",
    r"al.~\cite{waheed2022empirical} was the only prior crawl-based chatbot census (Kaya et",
    r"al.~\cite{kaya2026prompt} enumerate AI chat plugins across more than ten thousand sites).",
    r"We also no longer describe the vendor registry as independently researched: one author",
    r"assigned all 32 disclosure levels, with no second coder and no agreement statistic, and",
    r"independent re-annotation is outstanding.",
]
W.write_tex("e06_rqs_contributions.tex", "\n".join(lines))

print("E06 contribution audit:")
for s in SUBMITTED:
    print(f"  ({s['n']}) {s['verdict']:28s} {s['text'][:70]}...")
print(f"\n  6 submitted -> {len(CONTRIBUTIONS)} revised contributions")
print(f"  RQ3 (robots) reclassified as post-hoc robustness analysis R1")
for rq in RQS:
    print(f"  {rq['id']} [{rq['kind']}] -> {rq['answered_by']}")
