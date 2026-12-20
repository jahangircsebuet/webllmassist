"""E08 [P1] -- Figures, paper flow, intended audience.

Reviewers: dTak, Vm2q, EEEn.

Three reviewers say the paper is hard to read: 14 figures and 14 tables for a
short paper, results that cannot be followed without the appendix, an abstract
carrying revision-log language, and no statement of who the paper is for.

This script produces the consolidation plan (every figure and table judged
against a single stated message), the result-to-question map, the pipeline
figure reviewers asked to see in the methodology (which does not exist in the
submitted source at all and is authored here), and the rewritten introduction.

Outputs
  results/e08_figure_table_plan.csv
  results/e08_result_to_rq_map.csv
  tex/e08_workflow_figure.tex    TikZ pipeline figure for Section 4
  tex/e08_intro_revised.tex      rewritten introduction
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

# label, kind, submitted placement, one-line message, decision, rationale
ITEMS = [
    ("tab:prevalence", "table", "main", "Cohort flow and the headline rate, in one place.",
     "KEEP (main, core 1/4)",
     "The flow table is the paper. Restructured to put the four fetch outcomes above the "
     "detector rows so the denominator is read before the numerator, and the Level A/C rows "
     "move out (they are vendor facts, not site facts -- claim C07)."),
    ("tab:decile", "table", "main", "Prevalence by popularity decile.",
     "MERGE into tab:sensitivity",
     "Ten rows to say 'no gradient'. The sensitivity table already carries the decile "
     "exclusions, and fig:prevdecile shows the same thing better."),
    ("tab:fetchxdecile", "table", "main", "Where the missing 54.2% of the frame went, by decile.",
     "KEEP (main, core 2/4)",
     "The single most important validity table and the one three reviewers asked for. Stays in "
     "the main text under a heading that names it (Crawl Coverage and Missingness)."),
    ("tab:trancodecile", "table", "main", "The strata tile the frame without gaps.",
     "MOVE to appendix",
     "A sanity check that passed. One sentence in the main text, numbers in the appendix."),
    ("tab:errortypes", "table*", "main", "2,087 errors by exact status; 105 crashes all in "
                                         "decile 2.",
     "MOVE to appendix, keep the crash finding in text",
     "Seven rows x ten deciles to carry one real finding. The finding (a contiguous crawler "
     "failure, not a property of those domains) is a sentence in Run Integrity."),
    ("tab:detmethod", "table", "main", "Which branch carries the estimate, by decile.",
     "MERGE into tab:sensitivity",
     "The pooled 33.1% vendor share belongs in the estimand definitions; the per-decile spread "
     "(15.6-43.8%) is one sentence."),
    ("tab:robotsaudit", "table*", "main", "Replay audit by status and scheme.",
     "REPLACE with tab:robotsstages (main, core 3/4)",
     "Superseded by the three-stage table, which answers the 263-vs-262 question the submitted "
     "pair of tables raised and which reviewers read as a contradiction (E02)."),
    ("tab:recrawl", "table*", "main", "Corrected re-fetch by replay category.",
     "MERGE into tab:robotsstages",
     "Its four rows are now columns of the stage table, where the stage a number comes from is "
     "explicit."),
    ("tab:vendors", "table", "main", "Detected vendors and their disclosure level.",
     "MERGE into tab:vendorfull",
     "tab:vendors and tab:vendorfull are the same 13 vendors twice, once with and once without "
     "percentage columns."),
    ("tab:tophosts", "table*", "main", "Top hostnames on positive pages are analytics, not chat.",
     "MOVE to appendix, keep two sentences",
     "The real content is the argument for a curated dictionary over a frequency heuristic, "
     "plus the bzrcdn.openai.com row. Both are sentences; the 15-row ranking is appendix "
     "material."),
    ("tab:vendorfull", "table*", "main", "Per-vendor hit ranking; HubSpot is half the "
                                         "fingerprinted detections.",
     "KEEP (main, core 4/4)",
     "Head-heaviness is load-bearing: it is why M03's HubSpot audit matters, and why 'the vendor "
     "mix' is substantially a statement about one vendor."),
    ("tab:evidencedist", "table*", "main", "Disclosure level across the 32-vendor registry.",
     "REPLACE with tab:evidencesplit (main)",
     "The submitted version pairs a 32-vendor numerator with a 20-vendor site count. The "
     "replacement keeps the three vendor sets in separate columns (E09)."),
    ("tab:rescan", "table*", "main", "Per-vendor detail of the 12-vendor rescan.",
     "MOVE to appendix; summary row into tab:registrysensitivity",
     "Eight rows of post-hoc rescan detail for a +0.31 pp effect."),
    ("tab:dupagree", "table*", "main", "The 928 duplicated domains agree 97.1% of the time.",
     "MOVE to appendix, keep one sentence",
     "A passed integrity check. Nine rows to say 'the dedup tie-break touches two pages'."),
    ("fig:fetchheat", "figure", "main", "Fetch-outcome composition shifts with popularity even "
                                        "though the success rate does not.",
     "KEEP (main, core 1/3)",
     "The one figure that makes the missingness argument visible; pairs with tab:fetchxdecile."),
    ("fig:trancobox", "figure", "main", "Strata tile the frame.", "MOVE to appendix",
     "Visualises a passed sanity check."),
    ("fig:errorheat", "figure*", "main", "One dark cell: the decile-2 crash burst.",
     "MOVE to appendix",
     "A full-width heatmap whose entire message is one cell."),
    ("fig:detmethoddecile", "figure", "main", "The generic branch dominates in every decile.",
     "KEEP (main, core 2/3)",
     "Directly answers the reviewers' central question -- which signal carries the headline -- "
     "and shows it holds in every stratum."),
    ("fig:prevdecile", "figure", "main", "Decile estimates against the pooled rate.",
     "MERGE with fig:rankwidget",
     "Two figures of the same null. Keep the continuous-rank version with the decile points "
     "overlaid."),
    ("fig:rankwidget", "figure", "main", "No gradient on a continuous rank axis.",
     "KEEP (main, core 3/3, merged)",
     "Keeps the null visible without binning, and the log-bin artefact at the head is worth "
     "showing honestly."),
    ("fig:robotsaudit", "figure", "main", "88% of skips were 403s.", "CUT",
     "A four-slice chart of four numbers already in tab:robotsstages."),
    ("fig:recrawlcmp", "figure", "main", "Recovered domains detect slightly lower, not higher.",
     "MOVE to appendix",
     "Two point estimates with overlapping intervals; the direction is the finding and it is a "
     "sentence."),
    ("fig:vendorrank", "figure", "main", "Hit-count ranking of 13 vendors.", "CUT",
     "A bar chart of tab:vendorfull's first column."),
    ("fig:evidencedist", "figure", "main", "Evidence levels across the registry.", "CUT",
     "A ring chart of three numbers (17/14/1)."),
    ("fig:vendorstack", "figure", "main", "Disclosure level and deployment share are orthogonal.",
     "MOVE to appendix",
     "Real message, but it is the same point as the fig:vendorradar panel and one sentence "
     "carries it."),
    ("fig:vendorradar", "figure", "main", "Disclosure is maximal where deployment is minimal.",
     "CUT",
     "A radar chart of 13 vendors on three axes, one of which (A=1, C=0.5) numericises an "
     "ordinal label. Reviewers singled this out as decorative; we agree."),
    ("fig:dupagree", "figure*", "main", "Duplicated domains agree.", "CUT",
     "Full-width log-scale bar chart of tab:dupagree."),
    ("fig:cumdrift", "figure*", "main", "Detection rate does not drift over crawl order.",
     "MOVE to appendix",
     "A passed check, but worth keeping somewhere because the run spanned a restart."),
    ("fig:pipeline", "figure", "NOT IN THE SUBMITTED SOURCE", "What the pipeline does to a "
                                                              "domain, and where each number "
                                                              "in the paper comes from.",
     "ADD to main methodology (new)",
     "Reviewers asked for the workflow figure in the methodology. The submitted LaTeX source "
     "contains no workflow figure at all -- 14 figures, none of them a pipeline diagram -- so "
     "it is authored here rather than moved."),
]

W.write_csv("e08_figure_table_plan.csv",
            ["label", "float_kind", "submitted_placement", "single_message", "decision",
             "rationale"],
            [list(i) for i in ITEMS])

counts = {}
for i in ITEMS:
    key = i[4].split("(")[0].strip().rstrip(",")
    counts[key] = counts.get(key, 0) + 1

RQ_MAP = [
    ("RQ1 detection validity", "tab:rulereg", "the complete rule set with IDs"),
    ("RQ1 detection validity", "tab:ruledefects", "replayability and the three detector defects"),
    ("RQ1 detection validity", "tab:sensitivity", "branch rates with their own denominators"),
    ("RQ1 detection validity", "fig:detmethoddecile", "the generic branch dominates everywhere"),
    ("RQ2 prevalence/distribution", "tab:prevalence", "cohort flow and headline rate"),
    ("RQ2 prevalence/distribution", "tab:fetchxdecile", "what the denominator excludes, by decile"),
    ("RQ2 prevalence/distribution", "tab:sensitivity", "stability across every analysis choice"),
    ("RQ2 prevalence/distribution", "fig:rankwidget", "no gradient on a continuous rank axis"),
    ("RQ2 prevalence/distribution", "fig:fetchheat", "missingness composition shifts with rank"),
    ("RQ3 disclosure gap", "tab:evidencesplit", "disclosure by vendor set, denominators separated"),
    ("RQ3 disclosure gap", "tab:vendorfull", "deployment share is head-heavy"),
    ("RQ3 disclosure gap", "tab:schemav2", "deployment unknown for all 10,500 rows"),
    ("R1 robustness (post hoc)", "tab:robotsstages", "three dated audit stages, one table"),
    ("R1 robustness (post hoc)", "tab:robotssemantics", "what skipped_robots_disallow encodes"),
    ("R1 robustness (post hoc)", "tab:sensitivity", "the 16.2% projection, labelled as such"),
]
W.write_csv("e08_result_to_rq_map.csv", ["question", "table_or_figure", "what_it_shows"],
            [list(r) for r in RQ_MAP])

# ======================================================================
# The pipeline figure (authored here -- absent from the submitted source)
# ======================================================================

FIG = r"""% Generated by wwwreviews/code/e08_figures_and_flow.py -- do not edit by hand.
% Pipeline figure for the main methodology section. The submitted LaTeX source
% contains no workflow figure; this one is authored for the revision.
% Requires \usepackage{tikz} and \usetikzlibrary{arrows.meta,positioning,fit}
\begin{figure*}[t]
\centering
\begin{tikzpicture}[
  font=\footnotesize,
  node distance=3mm,
  stage/.style={draw, rounded corners=2pt, align=center, inner sep=3pt,
                minimum height=8mm, text width=22mm, fill=black!4},
  exitbox/.style={draw, dashed, rounded corners=2pt, align=center, inner sep=3pt,
              minimum height=7mm, text width=24mm},
  arr/.style={-{Stealth[length=2mm]}, thick},
  lbl/.style={font=\scriptsize\itshape, inner sep=1pt},
]
\node[stage] (frame) {Tranco top-100k\\snapshot};
\node[stage, right=7mm of frame] (filter) {Name filters\\\textsc{cf-001}, \textsc{ib-001}};
\node[stage, right=7mm of filter] (sample) {Stratified draw\\1,050 per decile};
\node[stage, right=7mm of sample] (robots) {\texttt{robots.txt}\\check};
\node[stage, right=7mm of robots] (fetch) {Headless fetch\\landing page only};
\node[stage, right=7mm of fetch] (detect) {Detector\\\textsc{vh}$+$\textsc{gs} rules};

\foreach \a/\b in {frame/filter, filter/sample, sample/robots, robots/fetch, fetch/detect}
  \draw[arr] (\a) -- (\b);

\node[lbl, above=0.5mm of frame] {1{,}000{,}000 rows};
\node[lbl, above=0.5mm of filter] {93{,}761 eligible};
\node[lbl, above=0.5mm of sample] {10{,}500 sampled};
\node[lbl, above=0.5mm of detect] {4{,}806 scanned};

% ---- the three places domains leave the study
\node[exitbox, below=8mm of robots.south west, anchor=north west] (skip)
  {\textbf{3{,}412} skipped\\\scriptsize 263/300 audited are a 403, not\\\scriptsize an opt-out
   (Tab.~\ref{tab:robotssemantics})};
\node[exitbox, below=8mm of fetch.south, anchor=north] (err)
  {\textbf{2{,}087} errored\\\scriptsize 105 are one crawler crash burst};
\node[exitbox, below=8mm of sample.south, anchor=north] (never)
  {\textbf{195} never attempted\\\scriptsize termination bug; all decile 10};
\draw[arr, dashed] (robots.south) -- ++(0,-3mm) -| (skip.north);
\draw[arr, dashed] (fetch.south) -- (err.north);
\draw[arr, dashed] (sample.south) -- (never.north);

% ---- the three independent evidence axes the detector feeds
\node[exitbox, right=6mm of detect, text width=33mm, draw, solid] (axes)
  {\textbf{Three axes, never merged}\\[1mm]
   \scriptsize\textsf{detection\_evidence}\\\scriptsize 278 vendor, 561 generic, 3{,}967 none\\[0.5mm]
   \scriptsize\textsf{vendor\_disclosure}\\\scriptsize from the 32-vendor registry\\[0.5mm]
   \scriptsize\textsf{deployment\_evidence}\\\scriptsize \textbf{unknown} for all 10{,}500};
\draw[arr] (detect) -- (axes);

\node[lbl, below=1mm of axes.south, text width=36mm, align=center]
  {a vendor's disclosure is never\\propagated to a site};
\end{tikzpicture}
\caption{What the pipeline does to one domain, and where every number in this paper comes
from. Solid boxes are processing stages; dashed boxes are the three ways a sampled domain
leaves the study without ever being scanned, which together account for 5,694 of the 10,500
sampled domains (54.2\%). The right-hand box is the point of
Section~\ref{sec:estimands}: the detector produces evidence on one axis only, the vendor
registry on a second, and the third --- whether a given site actually runs a generative
assistant --- stays \texttt{unknown} for every domain in this study.}
\label{fig:pipeline}
\end{figure*}
"""
W.write_tex("e08_workflow_figure.tex", FIG)

# ======================================================================
# Rewritten introduction
# ======================================================================

INTRO = r"""% Generated by wwwreviews/code/e08_figures_and_flow.py -- do not edit by hand.
% Rewritten introduction: problem, stakes, challenge, prior gap, method,
% contributions. Replaces the four subsections of the submitted Section 1.
\section{Introduction}
\label{sec:intro}

A procurement officer at a mid-size insurer is comparing two customer-service
platforms. Both vendor sites say ``AI agent''. One ships a large language model;
the other ships the same decision-tree product it shipped in 2017 with new
copy on the pricing page. She cannot tell which is which from the outside, and
neither can a regulator asked whether a disclosure rule is being complied with,
nor a researcher who wants to sample ``sites running generative assistants'' as
a study population. This is the problem we measure: the gap between what is
\emph{claimed} about conversational AI on the web and what can be
\emph{observed} about it.

The stakes are not hypothetical. Overstated and understated AI claims both move
consumer trust, and asymmetrically: deceptive denial of AI use draws harsher
moral judgment than deceptive boasting~\cite{nyilasy2025aiwashing}. Structured
audits of startup marketing find unsubstantiated capability claims and
opaque performance reporting at scale~\cite{pranav2026auditing}. Meanwhile the
widgets themselves are now a live attack surface: third-party AI chat plugins
deployed across more than ten thousand websites fail to isolate untrusted
content, and roughly 13\% of e-commerce sites studied had already exposed their
chatbots to it~\cite{kaya2026prompt}. Any of these questions --- consumer
protection, disclosure compliance, security exposure --- needs a prior answer to
``which sites actually run one of these, and how would you know?''

That question is harder than it looks, and the difficulty is the subject of this
paper. A widget cannot be asked what is behind it without interacting with it,
which a passive measurement study must not do. What a crawler sees is a script
tag, an iframe, and some DOM attributes. From those, three different things are
routinely and wrongly collapsed into one: whether a chat-shaped UI is present,
what the vendor behind it says about its own product, and whether this
particular deployment runs a generative model. We built a detector that answers
the first, a registry that answers the second, and no instrument at all for the
third --- and the main lesson of this paper is how much care the resulting
numbers need.

The closest prior work establishes the pieces but not the gap. Third-party
fingerprinting at web scale is well developed~\cite{englehardt2016online}, and a
contemporaneous census of the same Tranco top-100k frame shows what a validated
feature detector costs: 43 heuristics across five signal categories, refined on a
1,500-site development set~\cite{bhardwaj2026passkey}. Claim auditing is
developed on the other side, at firm level and by hand~\cite{pranav2026auditing},
as is hands-on evaluation of a handful of deployed AI
products~\cite{rauh2026companionapps}. Plugin enumeration at scale already
exists~\cite{kaya2026prompt}. What is missing is a study that holds the
detection, disclosure, and deployment axes apart on the same sample and reports
honestly what each one can carry.

We report such a study, and we report it as a cautionary one. We draw 1,050
domains per popularity decile from the Tranco top-100k, respect
\texttt{robots.txt}, fetch one landing page per domain with a headless browser,
send no message into any widget, and record hostname and DOM evidence. Our
detector fires on 17.5\% of the 4,806 pages we successfully fetched. Two thirds
of those detections come from generic DOM selectors whose precision we have not
yet measured; 54.2\% of the sampled frame never reached the denominator at all;
and for every one of the 10,500 sampled domains, whether the site runs a
generative assistant remains unknown. We give the estimand definitions
(Section~\ref{sec:estimands}) before any of these numbers, because the submitted
version of this paper moved between them and three reviewers reasonably read the
headline as a claim about generative-AI adoption. It is not one.

Two results survive that scoping, and they are the reason to read on. First, a
third of our coverage was decided not by publishers and not by the Robots
Exclusion Protocol but by a standard-library default: 263 of 300 audited
\texttt{robots.txt} exclusions are a 403 response that Python's
\texttt{urllib.robotparser} maps to a blanket disallow, where RFC~9309
\S2.3.1.3 places 4xx responses in the class a crawler \emph{may} fetch. Any
census built on the same library inherits the same bias. Second, vendor-level
disclosure has saturated: all 20 vendors in our fingerprint dictionary now
publicly claim at least generic generative-AI capability and 11 name a specific
model family. A vendor registry --- the instrument we built to answer the
disclosure-gap question --- therefore cannot answer it, because vendor identity
no longer discriminates between deployments. Site-level evidence is not an
improvement on this approach; it is the only approach left.

This paper is written for two audiences with one decision each. For
web-measurement researchers: whether to trust a feature-prevalence number
produced by an unvalidated detector over a robots-filtered frame --- our answer
is a reusable accounting of what that costs. For regulators and auditors
assessing AI-disclosure compliance: whether vendor-level claims can stand in for
site-level evidence --- our answer is that they can no longer, and we show by how
much.
"""
W.write_tex("e08_intro_revised.tex", INTRO)

W.write_json("e08_flow_plan.json", {
    "run_id": W.RUN_ID,
    "submitted": {"tables": sum(1 for i in ITEMS if i[1].startswith("table")) - 0,
                  "figures": sum(1 for i in ITEMS if i[1].startswith("figure")) - 1},
    "decision_counts": counts,
    "after_consolidation": {
        "main_tables": [i[0] for i in ITEMS if i[4].startswith("KEEP") and i[1].startswith("table")]
                        + ["tab:robotsstages", "tab:evidencesplit"],
        "main_figures": [i[0] for i in ITEMS if i[4].startswith("KEEP") and i[1].startswith("figure")]
                        + ["fig:pipeline"],
        "target": "4 core tables + 3 core figures + the new pipeline figure in the main text; "
                  "everything else to the appendix or cut (reviewer suggestion, not a quota)",
    },
    "section_renames": {"6.1 What the denominator is made of": "Crawl Coverage and Missingness",
                        "Results": "organised by RQ1 / RQ2 / RQ3 / R1, in that order"},
    "abstract_and_conclusion_cuts": [
        "the 'This revision adds a comprehensive breakdown...' passage listing chart types",
        "the G0-G12 / 46-analysis / provider-customer-graph paragraph in the conclusion, which "
        "describes work that was never done",
    ],
    "workflow_figure": "ABSENT from writeup/webllmassist.tex. Authored in "
                       "tex/e08_workflow_figure.tex for the main methodology section.",
})

print("E08 consolidation plan:")
for k, v in sorted(counts.items(), key=lambda x: -x[1]):
    print(f"  {k:12s} {v}")
print(f"  submitted: 14 tables + 14 figures")
n_tab = len([i for i in ITEMS if i[4].startswith("KEEP") and i[1].startswith("table")]) + 2
n_fig = len([i for i in ITEMS if i[4].startswith("KEEP") and i[1].startswith("figure")]) + 1
print(f"  after: {n_tab} main tables + {n_fig} main figures "
      f"(the latter including the new pipeline figure)")
print("  NOTE: no workflow figure exists in the submitted source; one is authored here.")
