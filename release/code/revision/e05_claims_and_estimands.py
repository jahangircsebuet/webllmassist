"""E05 [P0] -- Correct unsupported deployment claims and define the estimands.

Reviewers: all four.

Every claim below was read out of writeup/webllmassist.tex. For each one this
script records the exact location, what is wrong with it, the replacement
wording, and which artifact licenses the replacement. Numbers interpolated into
the revised wording are read from the E01 reproduction, never retyped.

Outputs
  results/e05_claim_changes.csv   original -> revised, with reviewer + evidence
  results/e05_estimands.json      the four estimands, stated formally
  tex/e05_estimands.tex           estimand definition box for Section 3
  tex/e05_abstract_revised.tex    rewritten abstract
  tex/e05_claim_changes.tex       claim-change table for the response letter
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wla_common as W  # noqa: E402

with open(os.path.join(W.RESULTS, "e01_recomputed_tables.json"), encoding="utf-8") as f:
    T = json.load(f)["tables"]
flow = T["T1_flow"]
N_FETCH = flow["fetched"]
N_POS = flow["positives"]
N_VEND = flow["vendor"]
N_GEN = flow["generic_only"]
PREV = flow["prevalence_ci"]
FP_RATE = 100 * N_VEND / N_FETCH
GEN_RATE = 100 * N_GEN / N_FETCH

# ==========================================================================
# Estimands: say exactly what each reported number is an estimate OF.
# ==========================================================================

ESTIMANDS = {
    "E1_detector_positive_prevalence": {
        "name": "Observed detector-positive prevalence",
        "definition": "The proportion of successfully fetched landing pages on which the "
                      "WebLLMAssist detector (rules VH-001..VH-030 and GS-001..GS-008, E04) "
                      "fired at least once.",
        "estimate": f"{N_POS}/{N_FETCH} = {100 * PREV['mean']:.1f}% "
                    f"(bootstrap 95% CI {100 * PREV['lo']:.1f}-{100 * PREV['hi']:.1f}%)",
        "analysis_unit": "one landing page per registrable domain, deduplicated first-ok-wins",
        "population": "Tranco top-100,000 snapshot domains surviving the CF-001 content and "
                      "IB-001 infrastructure name filters (93,761 eligible), sampled 1,050 per "
                      "popularity decile across two draws (seed 1337, n=3,000; seed 4242, "
                      "n=7,500)",
        "measurement_window": f"{W.SNAPSHOT_ORIG} (original cohort) and {W.SNAPSHOT_EXT} "
                              "(extension cohort)",
        "denominator_excludes": "3,412 robots-skipped, 2,087 errored and 195 never-attempted "
                                "domains -- 54.2% of the sampled frame",
        "what_it_is_NOT": "It is not the prevalence of chat widgets (the detector is not "
                          "validated against human labels), not the prevalence of generative-AI "
                          "assistants (no site-level capability evidence was collected), and not "
                          "a population estimate for the top-100k (the missing 54.2% are not "
                          "missing at random).",
        "validated": False,
        "blocking_task": "M01/M02 -- requires human gold labels before precision/recall, and "
                         "therefore before any error-adjusted prevalence, can be stated.",
    },
    "E2_vendor_fingerprint_rate": {
        "name": "Vendor-fingerprint-only positive rate",
        "definition": "The proportion of successfully fetched landing pages carrying a hostname "
                      "from the original 20-vendor dictionary.",
        "estimate": f"{N_VEND}/{N_FETCH} = {FP_RATE:.2f}%",
        "what_it_is_NOT": "NOT a validated lower bound on widget prevalence. It is the output of "
                          "a second, narrower unvalidated detector. Calling it a lower bound "
                          "would assume the generic branch has perfect recall over the vendor "
                          "branch's complement and that the dictionary itself has no false "
                          "positives; E04 shows the dictionary matches analytics-adjacent hosts "
                          "(the HubSpot case, M03) and misses self-hosted widgets entirely. Its "
                          "relation to the true rate is unknown in both directions.",
        "validated": False,
    },
    "E3_generic_only_rate": {
        "name": "Generic-DOM-only positive rate",
        "definition": "The proportion of successfully fetched landing pages where a generic CSS "
                      "selector matched and no vendor hostname did.",
        "estimate": f"{N_GEN}/{N_FETCH} = {GEN_RATE:.2f}% "
                    f"({100 * N_GEN / N_POS:.1f}% of all positives)",
        "what_it_is_NOT": "This branch carries two thirds of the headline. On hand-built "
                          "fixtures it fires on 'Help' navigation links, knowledge-base search "
                          "inputs, WhatsApp deep links and unrelated ids containing the "
                          "substring 'chat' (4 of 10 clear negatives; e04_fixture_confusion.json). "
                          "Its PPV on real pages is unmeasured.",
        "validated": False,
    },
    "E4_robots_corrected_prevalence": {
        "name": "Robots-correction-extrapolated prevalence",
        "definition": "A projection, not an observation: (839 + 432)/(4,806 + 3,025) formed by "
                      "applying a 300-domain sample's re-fetch rate (266/300) and widget rate "
                      "(38/266) to all 3,412 robots-skipped domains.",
        "estimate": "1,271/7,831 ~= 16.2% (bootstrap 95% CI 14.6-17.9%)",
        "what_it_is_NOT": "Not a replacement headline and not a corrected measurement. It "
                          "compounds two separately-estimated rates, is computed from a "
                          "re-fetch 9-10 days after the original snapshot, and its interval "
                          "contains the uncorrected 17.5%, so the two are not distinguishable "
                          "at this sample size. It also leaves the 2,087 errored and 195 "
                          "never-attempted domains entirely unaddressed.",
        "validated": False,
        "snapshot_mismatch": "original crawl 2026-10-14/19 vs re-fetch 2026-10-24",
    },
}

# ==========================================================================
# Claim-level corrections
# ==========================================================================
# fields: id, location, reviewers, original (verbatim), problem, revised, evidence

CLAIMS = [
    ("C01", "Abstract, l.17-22", "EEEn, bXTg, Vm2q",
     "separating confirmed/probable generative deployments from behaviorally-inferred or "
     "undocumented ones",
     "The study never confirms, and cannot confirm, a generative deployment. No behavioural "
     "evidence was collected at all -- the design forbids interacting with a widget -- so there "
     "is nothing 'behaviorally-inferred' to separate. The sentence promises three evidence "
     "classes the pipeline does not produce.",
     "separating what a widget's vendor publicly discloses about its own product from what our "
     "crawl can observe on the page, and reporting site-level deployment as unknown throughout",
     "e03_schema_v2.json: deployment_evidence == 'unknown' for all 10,500 rows"),

    ("C02", "Abstract, l.31", "all four",
     "we find a chat-widget prevalence of 17.5\\% (95\\% CI 16.5--18.5\\%)",
     "States an unvalidated detector's output as a property of the web. Two thirds of it comes "
     "from a DOM heuristic with no measured precision, and the denominator is 45.8% of the "
     "sampled frame.",
     f"our detector fires on {100 * PREV['mean']:.1f}% of successfully fetched landing pages "
     f"({N_POS}/{N_FETCH}; bootstrap 95% CI {100 * PREV['lo']:.1f}--{100 * PREV['hi']:.1f}%). "
     "Because the detector is not yet validated against human labels and 54.2% of the sampled "
     "frame was never fetched, we report this as an observed detector-positive rate on a "
     "complete-case denominator, not as web-wide chat-widget prevalence",
     "estimand E1; e04_fixture_confusion.json; Table 3 (fetch x decile)"),

    ("C03", "Abstract, l.34-41; Table 2 discussion", "EEEn, Vm2q, bXTg",
     "with no clear effect of site popularity across nine of the ten popularity deciles",
     "Treats overlapping confidence intervals as evidence of no effect. With ~500 domains per "
     "decile the study has little power to exclude a modest gradient, and the comparison is made "
     "on a denominator whose composition shifts with decile (robots-skips rise from 28.5% in "
     "decile 1 to 40.3% in decile 9).",
     "we detect no monotone association between popularity decile and detector-positive rate; "
     "the observed range is 15.5--20.5%, which bounds how large an association could be hiding "
     "rather than establishing that none exists, and the per-decile denominators are differently "
     "composed (Table 3)",
     "M09 supplies the effect-size model; E10 the exclusion sensitivities"),

    ("C04", "Abstract l.44; Conclusion l.1752", "bXTg, Vm2q, dTak",
     "a corrected prevalence estimate of \\textasciitilde16.2\\%",
     "An extrapolation from a 300-domain sample, 9-10 days after the original snapshot, "
     "presented in the same register as the measured 17.5%. The word 'corrected' asserts that "
     "it is nearer the truth, which the data do not establish; the interval contains 17.5%.",
     "extrapolating the 300-domain re-fetch to the full robots-skipped set projects ~16.2% "
     "(bootstrap 95% CI 14.6--17.9%). We label this a projection from a later snapshot, not a "
     "corrected measurement: its interval contains the observed 17.5%, it compounds two "
     "estimated rates, and it addresses only the robots-skipped stratum, leaving the 2,087 "
     "errored and 195 never-attempted domains out",
     "estimand E4; e02_reconciliation.json"),

    ("C05", "Table 11 last row; Section 6 'Which signal is carrying it'", "bXTg, Vm2q",
     f"All fingerprinted & {N_VEND} & {FP_RATE:.2f} ... as a de facto floor",
     "The submitted text and plan both invite reading the 5.78% fingerprint-only rate as a "
     "conservative lower bound on true prevalence. It is not a bound: the dictionary has "
     "unmeasured false positives (M03's HubSpot case) and cannot see self-hosted or bespoke "
     "widgets at all, so it can err in either direction.",
     "the vendor-fingerprint branch alone fires on 5.78% of fetched pages. This is a second, "
     "narrower unvalidated detector rather than a validated lower bound: it carries its own "
     "false positives (M03) and is blind to self-hosted assistants, so its relation to the true "
     "rate is unknown in both directions",
     "estimand E2; e04_rule_registry.json known_defects"),

    ("C06", "Method, 'evidence_level F'", "dTak, Vm2q",
     "F = no signal found -> treat as traditional/no-widget for this pilot",
     "Converts a non-detection into a positive finding of absence. 3,967 pages carry this label "
     "and the detector's recall is unmeasured.",
     "no rule fired. We record this as a predicted negative (detection_evidence = 'none'), not "
     "as an observed absence of a chat widget; recall is unmeasured until M01/M02",
     "e03_schema_v2.json"),

    ("C07", "Table 1 rows 'Level A (of fetched)' / 'Level C (of fetched)'", "EEEn, bXTg, dTak, Vm2q",
     "Level A (of fetched) & 224 & 4.7 ... Level C (of fetched) & 54 & 1.1",
     "Prints a VENDOR-level disclosure level as though it were a per-site measurement. A row "
     "counted at 'Level A' means only that some vendor whose hostname appeared on that page "
     "names a model family in its own marketing. It is not evidence that this site runs that "
     "vendor's generative tier, or any generative feature.",
     "224 fetched pages carry a fingerprint for a vendor that names a model family publicly, and "
     "54 for a vendor making a generic generative claim. These counts describe the VENDORS "
     "attributed to those pages; site-level deployment remains unknown for all of them",
     "e03_crosstab.csv: deployment_evidence is 'unknown' in every cell"),

    ("C08", "Conclusion, l.1748", "all four",
     "a passive, ethically-scoped, and reproducible pipeline for measuring generative-AI "
     "chat-widget prevalence on the public web",
     "The pipeline measures chat-widget-shaped signals, not generative-AI widgets. Nothing in it "
     "distinguishes a generative assistant from a 2015 rule-based live-chat box.",
     "a passive, ethically-scoped and reproducible pipeline for measuring chat-widget signals on "
     "a popularity-stratified sample of the public web, paired with a separately-researched "
     "registry of what the detected vendors disclose about their own products",
     "estimands E1-E3"),

    ("C09", "Abstract l.42-47; Contribution (5); RQ3", "bXTg, dTak, Vm2q",
     "87.7\\% of those 3,412 skips are a stdlib 401/403-vs-disallow conflation rather than "
     "genuine publisher opt-out ... so the 32.5\\% figure is predominantly a measurement "
     "artifact",
     "Right conclusion, two wrong mechanisms. (a) The paper groups the 6 5xx cases with the 403s "
     "as a second conflation; excluding on 5xx is what RFC 9309 Sec. 2.3.1.4 REQUIRES, so those "
     "exclusions are correct behaviour, not artifact. (b) It attributes the 5xx path to "
     "disallow_all; the actual mechanism is can_fetch()'s 'not self.last_checked' guard. Calling "
     "the whole thing a 'bug' also overstates it: RFC 9309 Sec. 2.3.1.3 only says a crawler MAY "
     "fetch after a 4xx, so disallowing is permitted, just stricter than the protocol and "
     "stricter than the paper intended.",
     "263 of 300 sampled skips (87.7%) are a 403 on the robots.txt request itself, which the "
     "stdlib parser maps to disallow_all. RFC 9309 Sec. 2.3.1.3 places 4xx responses in the "
     "'unavailable' class, where a crawler MAY fetch, so these exclusions are a conservative "
     "library default rather than either a publisher opt-out or a protocol requirement. A "
     "further 6 are 5xx, which RFC 9309 Sec. 2.3.1.4 requires us to treat as complete disallow; "
     "those are correct and we no longer count them as conflated. Only 21 of 300 (7.0%) are a "
     "genuine Disallow directive",
     "e02_robots_semantics.csv (verified against the pinned parser); "
     "e02_reconciliation.json rfc9309_conformance"),

    ("C10", "Title and throughout", "dTak, Vm2q",
     "Generative-AI Disclosure on the Web",
     "'on the Web' overstates the frame in the title. The population is a two-draw stratified "
     "sample of the Tranco top-100k minus two name filters, and the disclosure measurement is "
     "about 32 vendors, not about websites.",
     "Keep the title but state the frame in the first line of Section 3: 'the Tranco top-100,000 "
     "snapshot of 2026-10-14, minus name-based content and infrastructure exclusions, sampled "
     "1,050 per popularity decile'. Vendor disclosure is reported as a property of 32 vendors.",
     "e04_filter_audit.json (93,761 eligible of 100,000)"),

    ("C11", "Section 6.1 heading 'What the denominator is made of'", "dTak, Vm2q",
     "What the denominator is made of",
     "Informal heading for the paper's single most important validity section; reviewers reading "
     "for missingness do not find it.",
     "Crawl Coverage and Missingness",
     "E08"),

    ("C12", "Abstract l.52-67 and Conclusion 'methodology enhancement' paragraph", "Vm2q, dTak",
     "This revision adds a comprehensive breakdown ... visualised with heatmaps, a vendor radar "
     "chart, rank boxplots ... / the document's much larger proposed program: ... a 46-analysis "
     "figure/table matrix, and a staged G0--G12 build plan",
     "Internal revision-log and project-planning language in the abstract and conclusion of a "
     "submitted paper. Reviewers dTak and Vm2q both name this as a readability problem; the "
     "G0-G12 / 46-analysis material describes work that was never done and does not belong in "
     "the paper at all.",
     "Delete both passages. Keep one sentence of factual limitation in the abstract (the share "
     "of detections carrying a vendor fingerprint) and move the artifact description to a short "
     "Reproducibility paragraph.",
     "E08 figure/table consolidation plan"),
]

W.write_csv("e05_claim_changes.csv",
            ["claim_id", "location", "reviewers", "original_claim", "problem",
             "revised_claim", "supporting_artifact"],
            [list(c) for c in CLAIMS])
W.write_json("e05_estimands.json", {"run_id": W.RUN_ID, "estimands": ESTIMANDS,
                                    "n_claim_changes": len(CLAIMS)})

# ==========================================================================
# LaTeX
# ==========================================================================

ESTIMAND_TEX = r"""% Generated by wwwreviews/code/e05_claims_and_estimands.py
\subsection{What we estimate, and what we do not}
\label{sec:estimands}

Three reviewers read our headline figure as a statement about generative-AI
adoption on websites. It is not one, and the fault is ours: the submitted
paper moved between four distinct quantities without naming them. We state
them explicitly here and use these names everywhere below.

\begin{description}\itemsep2pt
\item[E1 --- observed detector-positive prevalence.] The share of
\emph{successfully fetched landing pages} on which at least one detector rule
(Appendix~\ref{tab:rulereg}) fired: """ + f"{N_POS}/{N_FETCH} = {100 * PREV['mean']:.1f}\\%" + r"""
(bootstrap 95\% CI """ + f"{100 * PREV['lo']:.1f}--{100 * PREV['hi']:.1f}\\%" + r""").
This is the only quantity we measure directly. It is \emph{not} chat-widget
prevalence --- the detector has no human-validated precision or recall
(M01/M02 are required before that claim) --- and it is \emph{not} a population
estimate, because 54.2\% of the sampled frame was never fetched and is not
missing at random.

\item[E2 --- vendor-fingerprint-only rate.] """ + f"{N_VEND}/{N_FETCH} = {FP_RATE:.2f}\\%" + r""".
A second, narrower detector, not a validated lower bound on E1's target. It
carries its own false positives (Section~\ref{sec:hubspot}) and is blind to
self-hosted assistants, so it can err in either direction.

\item[E3 --- generic-DOM-only rate.] """ + f"{N_GEN}/{N_FETCH} = {GEN_RATE:.2f}\\%" + r""",
which is """ + f"{100 * N_GEN / N_POS:.1f}\\%" + r""" of all detections. On
hand-built fixtures this branch also fires on ``Help'' navigation links,
knowledge-base search inputs and unrelated element ids containing the
substring \texttt{chat}. Its precision on real pages is unmeasured.

\item[E4 --- robots-correction projection.] $\approx$16.2\% (bootstrap 95\% CI
14.6--17.9\%). A projection, not an observation: it applies a 300-domain
sample's re-fetch and detection rates to all 3,412 robots-skipped domains, from
a snapshot 9--10 days later, and its interval contains E1. It says nothing
about the 2,087 errored or 195 never-attempted domains.
\end{description}

\noindent\textbf{Population and window.} The sampling frame is the Tranco
top-100,000 snapshot of 2026-10-14, reduced to 93,761 eligible domains by two
name-based regexes (CF-001 content, IB-001 infrastructure;
Appendix~\ref{tab:rulereg}), from which 1,050 domains per popularity decile were
drawn in two passes (seed 1337, $n{=}3{,}000$, crawled 2026-10-14/15; seed 4242,
$n{=}7{,}500$, crawled 2026-10-18/19). The analysis unit is one landing page per
registrable domain. We make no claim about pages below the landing page, about
domains outside the top-100k, or about the domains the two regexes removed ---
and we note that IB-001's \texttt{nic.} term silently removed every
\texttt{*clinic.*} domain, healthcare included, from the frame.

\noindent\textbf{Deployment state.} For all 10,500 sampled domains, site-level
generative-AI deployment is \texttt{unknown}. A vendor's disclosure level is a
fact about that vendor's current flagship product, and we never propagate it to
a site. No count in this paper should be read as sites running generative AI.
"""
W.write_tex("e05_estimands.tex", ESTIMAND_TEX)

ABSTRACT_TEX = r"""% Generated by wwwreviews/code/e05_claims_and_estimands.py
% Revised abstract: scoped claims, no revision-log language, ~210 words.
\begin{abstract}
Websites increasingly advertise generative, LLM-backed chat assistants, but a
page cannot be asked what is behind its chat box: many widgets remain
rule-based, and vendor marketing routinely uses AI-adjacent language without
naming a model. We report a passive, robots-respecting measurement of what can
in fact be observed from outside. Across a popularity-stratified sample of
10,500 Tranco top-100k domains (10,305 attempted, """ + f"{N_FETCH:,}" + r""" fetched;
3,412 skipped at robots.txt, 2,087 errored, 195 left unattempted by a crawler
defect we disclose), a DOM-and-hostname detector fires on
""" + f"{100 * PREV['mean']:.1f}\\% of fetched landing pages ({N_POS}/{N_FETCH:,}, " \
      f"95\\% CI {100 * PREV['lo']:.1f}--{100 * PREV['hi']:.1f}\\%)" + r""", with no monotone
association with popularity. We are deliberate about what that number is: the
detector is not yet validated against human labels, only
""" + f"{100 * N_VEND / N_POS:.1f}\\% ({N_VEND}/{N_POS})" + r""" of detections carry a vendor
fingerprint at all, and 54.2\% of the sampled frame never reached the
denominator, so we report it as an observed detector-positive rate rather than
as chat-widget or generative-AI prevalence. Two findings do survive that
scoping. First, 263 of 300 audited robots.txt skips (87.7\%) are a 403 on the
\texttt{robots.txt} request that Python's standard parser maps to a blanket
disallow --- a library default stricter than RFC~9309, not a publisher opt-out
--- so crawler-policy implementation, not publisher intent, controls a third of
our coverage. Second, all 20 fingerprinted vendors now publicly claim at least
generic generative-AI capability and 11 name a model family, which makes vendor
identity a near-useless discriminator for the question that motivated the
registry: whether a given site is actually running a generative assistant. For
every site in this study, that remains unknown, and we report it as such.
\end{abstract}
"""
W.write_tex("e05_abstract_revised.tex", ABSTRACT_TEX)


def esc(s):
    return (str(s).replace("&", r"\&").replace("%", r"\%").replace("_", r"\_")
            .replace("#", r"\#"))


lines = [
    "% Generated by wwwreviews/code/e05_claims_and_estimands.py",
    r"\begin{table*}[t]", r"\centering",
    r"\caption{Claim-scope corrections made in this revision. Every row was located in the "
    r"submitted manuscript; the right-hand column names the artifact that licenses the "
    r"replacement wording.}",
    r"\label{tab:claimchanges}", r"\scriptsize",
    r"\begin{tabular}{@{}llp{0.33\linewidth}p{0.33\linewidth}@{}}",
    r"\toprule",
    r"ID & Reviewers & Problem with the submitted claim & Revised claim \\",
    r"\midrule",
]
for cid, loc, rev, orig, prob, revd, ev in CLAIMS:
    lines.append(f"{cid} & {esc(rev)} & {esc(prob[:260])} & {esc(revd[:260])} \\\\")
    lines.append(r"\addlinespace[2pt]")
lines += [r"\bottomrule", r"\end{tabular}", r"\end{table*}"]
W.write_tex("e05_claim_changes.tex", "\n".join(lines))

print(f"E05: {len(CLAIMS)} claim-scope corrections, {len(ESTIMANDS)} estimands defined")
for cid, loc, rev, *_ in CLAIMS:
    print(f"  {cid}  {rev:24s} {loc}")
print(f"  E1 = {ESTIMANDS['E1_detector_positive_prevalence']['estimate']}")
print(f"  E2 = {ESTIMANDS['E2_vendor_fingerprint_rate']['estimate']}")
print(f"  E3 = {ESTIMANDS['E3_generic_only_rate']['estimate']}")
print(f"  E4 = {ESTIMANDS['E4_robots_corrected_prevalence']['estimate']}")
